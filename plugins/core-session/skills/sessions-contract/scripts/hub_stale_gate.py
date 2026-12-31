#!/usr/bin/env python3
"""HubStaleGate：
發布前用各中心「實際資料」乾跑一次卷軸重排，比對目前卷軸——重排後才冒出來、且已過時（來源時間超過 STALE_S）的舊單位數必須為 0；重排結果裡「（檔案已不存在）」佔位塊數也必須為 0
（MissingBlock，work 卷軸 45 塊指向已封存到別的 repo 的卡）。

做法：同一行程內以沙盒攔下所有寫入（SCROLL.md／SCROLL.json／子卷軸／帳／快照一律不落地，只記在記憶體），
跑 scroll_hub.hub(中心, apply=True, force=True)，拿重排後的閱讀面與目前磁碟上的閱讀面比標頭。
例外（不算違規）：你點名展開／置頂、延後到期喚醒、提問答案接上、你 show 叫回（user_caused，依帳本事實不看年齡）、待批、
你改過未送（重排本來就留原位，不會「新冒出」）。

用法：python3 hub_stale_gate.py [中心名…]（預設＝本機全部正式中心）；--json 只印 JSON。exit 0＝通過、1＝有新冒出的過時單位、2＝執行錯誤。
formula-os-release 的 fos_build release_gates 在發布 core-session 時呼叫（HubStaleGate）。
"""
import argparse
import builtins
import copy
import io
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import session_views as sv  # noqa: E402
import scroll as sc  # noqa: E402
import scroll_hub as sh  # noqa: E402
import scroll_store as store  # noqa: E402
import fsio  # noqa: E402


MISSING_MARK = "（檔案已不存在）"


def head_keys(text):
    """閱讀面每個單位標頭 → [(顯示 uid, 連結)]。連結（路徑＋#行錨）＝塊的身分：同一塊換顯示字樣
    （中心轉寫改顯示來源 uid）連結不變。"""
    lines = (text or "").split("\n")
    out = []
    for i in range(len(lines)):
        m = sc.scroll_model.match_head(lines, i)
        if m and m.group("uid"):
            lm = sc.scroll_model.LINK_HEAD_RE.match(lines[i])
            out.append((m.group("uid"), lm.group("link") if lm else None))
    return out


def new_heads(cur, after):
    """LabelOnly（work 卷軸重排閘擋下甲廠 187/T1）：
    重排後新冒出＝顯示 uid 與連結都不在目前卷軸上；只換字樣、連結相同的同一塊不算。"""
    old = head_keys(cur)
    ids, links = {u for u, _ in old}, {l for _, l in old if l}
    return {u for u, l in head_keys(after) if u not in ids and not (l and l in links)}


def missing_blocks(text):
    """整行＝「（檔案已不存在）」才算佔位塊（本文提到這幾個字，例如回報標題，不算）。"""
    return sum(1 for l in (text or "").split("\n") if l.strip() == MISSING_MARK)


class Sandbox:
    """攔下所有檔案寫入：寫入模式的 open → 記憶體緩衝；_atomic_write／os.replace／unlink／rename → 不落地。
    SCROLL.md 的最後一次寫入內容記在 md[路徑]；中心正本最後一次 save 的 data 記在 data[路徑]。"""

    def __init__(self):
        self.md, self.data, self._undo = {}, {}, []

    def _patch(self, obj, name, fn):
        self._undo.append((obj, name, getattr(obj, name)))
        setattr(obj, name, fn)

    def __enter__(self):
        real_open = builtins.open
        box = self

        def fake_open(file, mode="r", *a, **k):
            if isinstance(file, int) or not any(c in mode for c in "wax+"):
                return real_open(file, mode, *a, **k)
            return io.BytesIO() if "b" in mode else io.StringIO()

        def fake_atomic(path, text, mode=None):
            p = str(Path(path).resolve())
            if p.endswith(os.sep + sc.MD_NAME):
                box.md[p] = text

        def fake_save(acs_dir, data):
            box.data[str(Path(acs_dir).resolve())] = copy.deepcopy(data)

        self._patch(builtins, "open", fake_open)
        self._patch(io, "open", fake_open)
        self._patch(sv, "_atomic_write", fake_atomic)
        self._patch(fsio, "_atomic_write", fake_atomic)   # I44 P1：卷軸寫入經 scroll_store → fsio
        self._patch(sc, "save", fake_save)
        self._patch(sc, "snapshot", lambda *a, **k: None)
        self._patch(store, "save", fake_save)              # store 內部互呼（write_batch → save）不經 sc.*
        self._patch(store, "snapshot", lambda *a, **k: None)
        for name in ("replace", "rename", "unlink", "remove"):
            self._patch(os, name, lambda *a, **k: None)
        self._patch(Path, "write_text", lambda self_, *a, **k: None)
        self._patch(Path, "unlink", lambda self_, *a, **k: None)
        self._patch(Path, "mkdir", lambda self_, *a, **k: None)
        return self

    def __exit__(self, *exc):
        for obj, name, orig in reversed(self._undo):
            setattr(obj, name, orig)
        return False


USER_WINDOW_S = 6 * 3600


def user_caused(e, now):
    """UserCausedOut：這次出現是你的動作造成的 → 不算過時新冒出。
    以帳本事實判斷（不看單位年齡）：你點名展開／置頂（manual、basis=manual、pin_top）、延後到期喚醒（woke_ts）、
    提問答案接上（answered_at）、你 show／expand 叫回（state_why 空且最近一次轉移帶 reopen／wake）。"""
    if e.get("manual") or (e.get("hub") or {}).get("basis") == "manual" or e.get("_man") or e.get("pin_top"):
        return True
    if now - float(e.get("woke_ts") or 0) < USER_WINDOW_S or now - float(e.get("answered_at") or 0) < USER_WINDOW_S:
        return True
    for t in reversed(e.get("_ev") or []):   # 本次重排內的狀態轉移事件（scroll_events.trail：reopen＝你叫回、wake＝延後到期）
        if isinstance(t, dict) and t.get("ev") == "state" and t.get("reopen") in ("reopen", "wake"):
            return True
    return False


def check(center, now=None):
    """→ {hub, center, rebuilt, new_total, new_old[ {id, age_h} ]}；不寫任何檔。"""
    now = time.time() if now is None else now
    center_dir, name = sh.resolve_center(center)
    md_p = str(sc.md_path(center_dir).resolve())
    cur = sc._read_disk(center_dir) or ""
    with Sandbox() as box:
        r = sh.hub(center, True, force=True)
    after = box.md.get(md_p)
    res = {"hub": name, "center": center_dir.name, "mode": r.get("mode"), "why": r.get("why"), "rebuilt": after is not None,
           "new_total": 0, "new_old": [], "missing_blocks": 0}
    if after is None:
        return res
    res["missing_blocks"] = missing_blocks(after)
    new_ids = new_heads(cur, after)
    res["new_total"] = len(new_ids)
    data = box.data.get(str(Path(center_dir).resolve())) or sc.load(center_dir)
    by_id = {}
    for e in data.get("entries") or []:
        for k in (e.get("uid"), e.get("alias")):
            if k:
                by_id.setdefault(k, e)
    amap = __import__("scroll_model").alias_map(data.get("entries") or [], center_dir)
    for i in sorted(new_ids):
        e = by_id.get(i) or by_id.get(amap.get(i))
        if e is None or e.get("group") == "待批" or user_caused(e, now):
            continue
        t = sh.unit_time(e, center_dir)
        if t and now - t > sh.STALE_S:
            res["new_old"].append({"id": i, "age_h": round((now - t) / 3600, 1)})
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="HubStaleGate：乾跑中心卷軸重排，新冒出的過時單位須為 0（不寫任何檔）")
    ap.add_argument("hubs", nargs="*", help="中心名或中心 ACS（預設＝本機全部正式中心）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    hubs = a.hubs or sorted(sv.formal_hubs())
    out, bad = [], 0
    for h in hubs:
        try:
            r = check(h)
        except Exception as e:  # noqa: BLE001
            r = {"hub": h, "error": repr(e)[-300:]}
            bad = max(bad, 2)
        if r.get("new_old") or r.get("missing_blocks"):
            bad = max(bad, 1)
        out.append(r)
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        for r in out:
            if r.get("error"):
                print("✗ %s：執行錯誤 %s" % (r["hub"], r["error"]))
                continue
            mark = "✗" if r["new_old"] or r["missing_blocks"] else "✓"
            print("%s %s（%s）：重排後新冒出 %d 個單位，其中過時 %d 個；「檔案已不存在」佔位塊 %d 個%s" % (
                mark, r["hub"], r["center"], r["new_total"], len(r["new_old"]), r["missing_blocks"],
                ("：" + "、".join("%s（%.0f 小時）" % (x["id"], x["age_h"]) for x in r["new_old"][:10])) if r["new_old"] else ""))
    return bad


if __name__ == "__main__":
    sys.exit(main())
