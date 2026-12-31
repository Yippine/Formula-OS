#!/usr/bin/env python3
"""center_notice.py — 常駐程式（硬體監控、背景鏈看守）要中心處理的通知：帶內容送達，不只響鈴。

為何不用 claim_watch.alarm：它預設乾跑（DRY）仍回 True，且只響鈴不帶內容 → 紅燈與斷電通知從沒送到（261224）。
  notice(key, msg, source, center=None)
                            ① 內容寫進指定中心收件（預設個人中心，writer＝callback-{source}：不算使用者介入）並響鈴，中心開發端離線則由既有流程開窗
                            ② 寫 {monitor 狀態目錄}/notice/{中心 ACS}.json → 中心窗的 hub-supervise 監看（monitor.py）幾秒內被叫醒
                               （背景程式不能對在線視窗按鈴，只會得到「待送鈴」）
                            ③ 同 key every_s 秒內只送一次；只有真的寫進收件才記帳，失敗不記，下次照送
  額度事件由 quota-wake 投遞討論端，僅待送鈴時寫監看檔，回傳原收件人和確認標記。
  → {"ok": 內容是否送達, "result": 一句話, "path"?, "ring"?}
CLI：center_notice.py --key K --source S --msg 文字 [--center 中心名或ACS] [--ring-tries N]；exit 0 已送達或同 key 剛送過、1 失敗。"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

from sv_state_paths import state_paths

sys.path.insert(0, str(Path(__file__).resolve().parent))

EVERY_S = 7200
HEAD = "（監控程式自動產生，非使用者原話；來源：%s）"


def _notice_dir():
    return state_paths().monitor_root() / "notice"


def _ring_ok(n):
    r = str((n or {}).get("result") or "")
    return bool(r) and not any(x in r for x in ("錯誤", "失敗"))


def _ns(to="develop"):
    return argparse.Namespace(config=None, cards=None, to=to, from_role=None, live_ccs="", card=None, force=False)


def _send(center, body, writer):
    import session_views as sv
    to = "discuss" if writer == "callback-quota-wake" else "develop"
    role = "develop" if to == "discuss" else "discuss"
    return (sv.send_multi([center], [body], writer=writer, role=role, to=to, notify=True, apply=True,
                          notify_args=_ns(to)) or [{}])[0]


def _ring(center):
    import session_views as sv
    return (sv.notify_run_multi(_ns(), [center]) or [{}])[0]


def _wake_file(center, row):
    """給中心窗監看讀的喚醒檔（失敗不影響收件內容）。"""
    try:
        d = _notice_dir()
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / (".%s.%d" % (center, os.getpid()))
        tmp.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, d / (center + ".json"))
    except OSError:
        pass


def notice(key, msg, source, every_s=EVERY_S, now=None, ring_tries=1, send=None, ring=None, sleep=time.sleep, *, center=None):
    import claim_watch as cw
    import scroll_hub as sh
    import scroll_store
    now = now or time.time()
    if not shutil.which("claude"):   # systemd 使用者服務的 PATH 沒有 ~/.local/bin → 開窗會找不到 claude
        os.environ["PATH"] = "%s:%s" % (Path.home() / ".local/bin", os.environ.get("PATH", ""))
    if center is None:
        target = cw._personal_center()
        if not target:
            return {"ok": False, "result": "沒有個人中心"}
        cdir = Path(sh.resolve_center(target)[0])
    else:
        try:
            cdir = Path(sh.resolve_center(center)[0])
        except (RuntimeError, OSError, ValueError) as e:
            return {"ok": False, "result": f"無法解析中心 {center!r}：{e}"}
        # 名稱解析後使用 ACS；顯式的 repo:ACS 保留 repo 前綴。
        target = center if center.rpartition(":")[2] == cdir.name else cdir.name
    acs = target.rpartition(":")[2]
    quota = source == "quota-wake"
    receipt = {"to": target, "mark": f"[quota:{key}]"} if quota else {}
    if source in ("resgate", "claim-watch", "monitor") and msg.strip().rstrip("。") in (
            "已恢復", "恢復正常", "已恢復正常", "缺席解除", "異常解除", "異常已解除", "缺席已解除"):
        scroll_store.append_lines(cdir / cw.CLAIM_LOG, [json.dumps({
            "t": now, "kind": "recovery", "source": source, "key": key, "msg": msg}, ensure_ascii=False) + "\n"])
        # 同一警報若仍在等中心窗接手，標記原通知已失效，不覆蓋另一件急件。
        try:
            path = _notice_dir() / (acs + ".json")
            old = json.loads(path.read_text(encoding="utf-8"))
            if old.get("key") == key and old.get("source") == source and old["t"] <= now:
                path.with_suffix(".cleared").write_text(json.dumps([source, key, old["t"]]), encoding="utf-8")
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return {"ok": True, "ring": False, "result": "已記錄恢復"}
    rows = cw._log(cdir)
    last = cw._last(rows, "notice", key)
    if last and any(row.get("source") == source and row.get("key") == key and row.get("kind") == "recovery"
                    and row.get("t", 0) >= last for row in rows):
        last = 0  # 已解除後再發作是新警報
    if last and now - last < every_s:
        return {"ok": True, **receipt, "result": "同一件事 %d 分鐘內已通知過" % (every_s // 60)}
    if quota:
        msg = receipt["mark"] + "\n" + msg.strip()
    try:
        r = (send or _send)(target, HEAD % source + "\n\n" + msg.strip() + "\n", "callback-" + source)
    except Exception as e:  # noqa: BLE001 — 常駐程式呼叫，任何失敗都要回報而不是中斷
        return {"ok": False, "result": "送件失敗：%r" % e}
    if not r.get("paths") or r.get("error"):
        return {"ok": False, "result": "送件失敗：%s" % (r.get("error") or r.get("status") or "沒有寫入收件")}
    n, path = r.get("notify") or {}, r["paths"][0]
    wake = {"t": now, "source": source, "key": key, "msg": msg.strip(), "path": path}
    if quota:
        # 監看本身就在討論端。只有待送鈴才交它叫醒，不再轉叫開發端；補鈴由排程統一判斷。
        if n.get("result") == "待送鈴":
            _wake_file(acs, wake)
        ring_tries = 1
    else:
        _wake_file(acs, dict(wake, send_to=n.get("send_to"), message=n.get("message")))
    scroll_store.append_lines(cdir / cw.CLAIM_LOG, [json.dumps({
        "t": now, "ts": dt.datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"), "kind": "notice", "key": key,
        "to": target, "msg": msg, "path": path, "result": str(n.get("result"))[:200]}, ensure_ascii=False) + "\n"])
    for _ in range(ring_tries - 1):   # 剛開機時開窗可能失敗；內容已在收件，只重試響鈴
        if _ring_ok(n):
            break
        sleep(60)
        if any(row.get("source") == source and row.get("t", 0) >= now and row.get("kind") == "recovery"
               and row.get("key") == key for row in cw._log(cdir)):
            break
        try:
            n = (ring or _ring)(target)
        except Exception as e:  # noqa: BLE001
            n = {"result": "錯誤：%r" % e}
    return {"ok": True, **receipt, "result": "已寫入中心收件；響鈴：%s" % (n.get("result") or "無回傳"), "path": path, "ring": _ring_ok(n)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="把通知內容送進中心收件並叫醒中心（預設個人中心）")
    ap.add_argument("--key", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--msg", required=True)
    ap.add_argument("--center", help="中心名稱或 ACS")
    ap.add_argument("--ring-tries", type=int, default=1)
    a = ap.parse_args(argv)
    out = notice(a.key, a.msg, a.source, ring_tries=a.ring_tries, center=a.center)
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
