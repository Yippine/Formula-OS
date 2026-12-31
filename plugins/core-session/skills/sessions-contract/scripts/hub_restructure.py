#!/usr/bin/env python3
"""hub_restructure.py — ShapeGate 補件迴路。

使用者回饋。

流程：
  ① 卷軸重排（IdGate＋FormGate＝scroll_idgate／scroll_formgate，節點 select.idgate，腳本自動）：標頭 item≠標題編號、
     或不合七類格式（無類型標籤、缺必填欄、整輪只有總結段）的塊撤出卷軸（標「結構補件」），總帳記 shape_gap；
     總結 S／無結果通知直接不顯示（標「總結」／「無結果」），不經本迴路
  ② 本模組（腳本自動，重排後接著跑）：未送過的缺口依「來源卡」分組 → 一律投遞給**中心開發端**（session send --hold：只進信箱不響鈴）：照草稿行補 `{補}` 欄寫 hub-turn（來源是子卡時先讀子卡 plain 補資訊）；
     總帳記 restructure_sent（同一 item 只送一次）；
  ③ 中心討論端 hub_render 依 hub-turn 產新 hub plain（過 plain-write 六類閘）→ 下次重排新版上卷軸；舊塊因不合格續留佇列外不再顯示。

用法：python3 hub_restructure.py {中心 acs} [--apply]（預設乾跑，印計畫 JSON）
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ITEM_RE = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[a-z0-9-]+)/(?P<n>\d+)/(?P<item>[A-Z][\d.]*)$")


def _plain_of(acs, n, center_dir):
    import scroll_query as sq
    d = sq._dir_of(acs, center_dir)
    if d is None:
        return None
    for f in sorted(Path(d, "turns").glob("**/%s-ai.plain.md" % n)) + sorted(Path(d, "turns").glob("**/%03d-ai.plain.md" % n)):
        return f
    return None


def _block(plain, item):
    import hub_intake as hi
    try:
        blocks = hi.parse_plain(plain.read_text(encoding="utf-8"))
    except OSError:
        return None
    return next((b for b in blocks if b["id"] == item or b["id"].split(".")[0] == item), None)


def pending(center_dir):
    """→ {來源 acs: [{uid, turn, item, title, gap, line}]}：總帳 shape_gap 非空且未送過者。"""
    import hub_intake as hi
    import hub_ledgers as hl
    c = hl.ctx_center(center_dir)
    if c is None:
        return {}
    out = {}
    for uid, v in hl.items_view(c).items():
        gap = v.get("shape_gap") or []
        m = ITEM_RE.match(uid)
        if not gap or v.get("restructure_sent") or v.get("seen") or v.get("hide") or not m:   # 只對還會上卷軸的補件：已看／你不顯示的不退件
            continue
        acs, n, item = m.group("acs"), int(m.group("n")), m.group("item")
        p = _plain_of(acs, n, center_dir)
        b = _block(p, item) if p else None
        line = hi.turn_line("%s | %d | %s" % (acs, n, item), b, hi.missing(b)) if b else None
        if b and "無類型標籤" in gap and line:
            line += "（補類型：提醒／通知／待辦／待裁／優化／觀察擇一）"
        out.setdefault(acs, []).append({"uid": uid, "turn": n, "item": item, "title": v.get("title") or (b or {}).get("title"),
                                        "gap": gap, "line": line, "plain": str(p) if p else None})
    return out


def letter(acs, rows, center):
    src = "中心自己" if acs == center else "子卡 %s" % acs
    head = ("中心開發端補件（結構補件，來源：%s）：下列 item 不合七類格式（缺類型標籤／必填欄、編號不一致、只有總結段等），未上中心卷軸。"
            "請先讀來源 plain 補齊資訊，照草稿行補 `{補}` 欄寫一則 hub-turn（hub-turn-template）；中心討論端以 hub_render 重寫 hub plain"
            "（過寫入閘）後新版自動上卷軸，子卡原塊由中心版取代。" % src)
    lines = [head, ""]
    for r in sorted(rows, key=lambda r: (r["turn"], r["item"])):
        lines.append("- %s | %d | %s：%s｜缺口：%s" % (acs, r["turn"], r["item"], r["title"] or "", "、".join(r["gap"])))
        if r["line"]:
            lines.append("  草稿行：`%s`" % r["line"])
    lines += ["", "必填欄（TypeFlowLaw 261123）：📣 通知＝背景／之前／結果；🔔 提醒、⚖️ 待裁、🔧 優化、👀 觀察＝背景／現況／建議；"
              "子卡 ⚠️ 要你決定＝背景／建議、📌 要你做＝內容（中心搬進 hub plain 時改標 **現況**、缺欄補位）。"]
    return "\n".join(lines) + "\n"


def run(center_dir, apply=False):
    import hub_ledgers as hl
    center_dir = Path(center_dir)
    center = center_dir.name
    plan = pending(center_dir)
    res = {"result": "ok", "center": center, "apply": bool(apply),
           "groups": [{"acs": a, "items": [r["uid"] for r in rows]} for a, rows in plan.items()], "sent": []}
    if not apply or not plan:
        return res
    sv = Path(__file__).resolve().parent / "session_views.py"
    c = hl.ctx_center(center_dir)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    for acs, rows in plan.items():
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
            fh.write(letter(acs, rows, center))
        try:
            # WriterSystem（I49 S1）：補件單是機器寫的，不得寫成 writer-{中心}（舊：被當成你在子卡說話 → 同卡已畫的塊判看過消失）
            r = subprocess.run([sys.executable, str(sv), "send", center, "--role", "develop", "--writer", "system",
                                "--from-file", fh.name, "--to", "develop", "--hold", "結構補件，下次進場處理", "--apply"],
                               capture_output=True, text=True, timeout=120, env={**os.environ, "RELAY_ROLE_GATE": "machine"})
            got = json.loads(r.stdout) if r.stdout.strip().startswith("[") else []
        except (subprocess.SubprocessError, ValueError) as err:
            got = [{"status": "錯誤", "error": repr(err)[:200]}]
        finally:
            Path(fh.name).unlink(missing_ok=True)
        ok = bool(got) and all(x.get("status") in ("已推播", "已投遞") for x in got)
        res["sent"].append({"acs": acs, "ok": ok, "paths": [p for x in got for p in x.get("paths") or []],
                            "error": None if ok else (got[0].get("error") if got else (r.stderr or "")[-200:])})
        if ok:
            hl.record(c, [{"uid": x["uid"], "restructure_sent": now} for x in rows], node="select.shape")   # 新舊型別都認的節點：部署落後時 select.idgate 驗證失敗→已送記不上→每 10 分鐘重送
    if any(not s["ok"] for s in res["sent"]):
        res["result"] = "錯誤"
    return res


KICK_GAP_S = 10 * 60
SYNC_ENV = "HUB_RESTRUCTURE_SYNC"   # 呼叫端隨後同步跑補件（scroll_ledger_ops.apply）→ 不另起背景，免重複投遞


def kick(res, apply=True):
    """auto chain：卷軸重排寫盤後背景跑本模組 --apply（不拖慢重排）；同中心 10 分鐘內最多一次；測試中不跑。→ res 原樣。"""
    import os
    import time
    if (not apply or not isinstance(res, dict) or res.get("mode") in ("deferred", "frozen", "rejected")
            or os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get(SYNC_ENV) or not res.get("center")):
        return res
    try:
        import session_views as sv
        d = Path(sv.acs_dir_of(res["center"])[0])
        mark = d / ".restructure-last"
        if not d.is_dir() or (mark.is_file() and time.time() - mark.stat().st_mtime < KICK_GAP_S):
            return res
        mark.touch()
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(d), "--apply"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:  # noqa: BLE001 — 補件失敗不擋重排
        pass
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("center")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    import session_views as sv
    d = Path(a.center) if Path(a.center).is_dir() else Path(sv.acs_dir_of(a.center)[0])
    print(json.dumps(run(d, a.apply), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
