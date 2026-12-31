#!/usr/bin/env python3
"""scroll_restore.py — RestoreUnseen（261122 個人中心送出墓碑還原；規格 .ai-core/tmp/hub-scroll-tomb-restore-261122.json required_changes）。

事故：0.16.23 前「推導類了結」（同卡新輪＝已取代、TASKLIST 對號＝非 T 已完成）也走「已過期 → 保留期滿 → 送出同流程」進送出墓碑，
你沒看過、沒動作、也沒確定事實結案的 1336 筆單位因此被當成已送出（load_guard 強制 sent、TombHash 擋雙胞），約 360 筆已移出正本。

$$\\text{RestoreUnseen}=\\{u\\mid u\\in\\text{名單}\\ \\wedge\\ \\text{derived}(\\text{sent\\_book}[u])\\}\\to\\text{pop 墓碑(uid＋alias)}\\to
\\begin{cases}\\text{正本有}\\Rightarrow\\text{hidden\\_rule}\\\\ \\text{正本無}\\Rightarrow\\text{依來源檔重建}\\to\\text{hidden\\_rule}\\end{cases}\\to\\text{SCROLL-events ev=restore\\_unseen}$$

- 只收名單（--from／選擇器）且墓碑 how 為推導過期者（scroll_tomb.derived，雙重確認）；事實類墓碑、你的動作狀態一律不動；
- 放回＝規則隱藏可復原（state_why 推導過期還原、rendered=False），不設 manual／pin_top（不偽造你點名）；
- D／T 帶 restored_unseen 鍵 → 一般重排 R6:restored 優先畫（仍守 LineCap）；其餘 Q／S／N 只回帳本未看、不上畫面；
- 預設乾跑；--apply 才持鎖寫帳本（本指令不重排，之後跑一般重排 `scroll.py hub {中心} --apply`）。"""
import json
import re
from pathlib import Path

import scroll as sc
import scroll_events as _ev
import scroll_state as _st
import scroll_tomb as _tb

UID_RE = re.compile(r"^(?P<acs>[^/]+)/(?P<turn>\d+)/(?P<item>[^/]+)$")


def load_list(path):
    """名單檔 → uid list：JSON（list，或 dict 的 c_uids／uids）或純文字一行一個。"""
    txt = Path(path).expanduser().read_text(encoding="utf-8")
    try:
        d = json.loads(txt)
    except ValueError:
        return [x.strip() for x in txt.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    if isinstance(d, dict):
        d = d.get("c_uids") or d.get("uids") or []
    return [x if isinstance(x, str) else (x or {}).get("uid") for x in d if x]


def _hc():
    import hub_collect
    return hub_collect


def candidates(data, sels, names):
    """→ ([(uid, 墓碑)], [{uid, why}] 略過)。名單與選擇器取交集（只給一種就用一種）；墓碑須為推導過期。"""
    book = data.get("sent_book") or {}
    want = list(dict.fromkeys(names or []))
    specs = _hc().parse_sel(sels) if sels else None
    if not want:
        want = [k for k in book if UID_RE.match(k)]
    out, skip = [], []
    for u in want:
        if specs and not any(_hc().uid_hit(x, u) for x in specs):
            continue
        t = book.get(u)
        if t is None:
            skip.append({"uid": u, "why": "墓碑已不在（已過期刪除或已還原）"})
        elif not _tb.derived(u, _tb.norm(t)):
            skip.append({"uid": u, "why": "墓碑非推導過期（how=%s）" % (_tb.norm(t).get("how") or "reply")})
        else:
            out.append((u, _tb.norm(t)))
    return out, skip


def _src_of(acs_dir, uid):
    """uid → (rel, 原檔, group)｜None：照 reopen_own 同一套 turn 原檔（白話優先、無則 ai 原檔）逐 item 比 uid。"""
    m = UID_RE.match(uid)
    if not m:
        return None
    n = int(m.group("turn"))
    for _n, f in _hc()._turn_sources(acs_dir, n, n):
        rel = sc.rel_of(acs_dir, f)
        for k in sc.file_items(f):
            if k and sc._uid_of(m.group("acs"), rel, k) == uid:
                mm = __import__("session_views").TURN_NAME_RE.match(f.name)
                grp = "已回報" if (mm and (mm.group("kind") or "").startswith("writer-callback")) else "plain"
                return rel, f, k, grp
    return None


def _card_of(name, acs, memo):
    if "cards" not in memo:
        memo["cards"] = _hc().taken_cards(name)
    return next((c for c in memo["cards"] if acs in c["acs"]), None)


def rebuild(center_dir, name, uid, data, memo):
    """正本已無的單位依來源檔重建（中心自己的輪＝中心單位；子卡＝中心副本 hub 欄，basis=taken）→ (entry, None)｜(None, 原因)。"""
    import session_views as sv
    acs = uid.split("/", 1)[0]
    if acs == center_dir.name:
        d = Path(center_dir)
    else:
        try:
            d = sv.acs_dir_of(acs)[0]
        except Exception:  # noqa: BLE001
            d = None
    if d is None or not (Path(d) / "SESSION.md").is_file():
        return None, "來源 ACS 不在"
    got = _src_of(d, uid)
    if got is None:
        return None, "來源項已不在"
    rel, f, k, grp = got
    base = {"uid": uid, "item": k, "group": grp, "path": rel, "acs": acs, "sha": sc.file_sha(f)}
    if acs == center_dir.name:
        e = dict(base, ts=sc.now_iso(), body_sha=None, rendered=False)
    else:
        card = _card_of(name, acs, memo)
        if card is None:
            return None, "卡不在本中心卡片檔"
        kid = next((x for x in (sc.load(d).get("entries") or []) if x.get("uid") == uid), None)
        e = _hc()._hub_entry(dict(base, **{k2: v for k2, v in (kid or {}).items() if k2 in ("seq", "ts", "note", "id")}), card, d, center_dir)
        e["hub"]["basis"] = "taken"
    data["seq"] = int(data.get("seq") or 0) + 1
    e["seq"] = data["seq"]
    return e, None


def _pop_tombs(book, e, uid, center_dir):
    keys = [uid, e.get("alias")]
    try:
        keys.append(sc.alias_of(e, center_dir))
    except Exception:  # noqa: BLE001 — 算不出 alias 只清 uid
        pass
    for k in keys:
        if k and k in book and _tb.derived(k, _tb.norm(book[k])):
            book.pop(k, None)


def restore(center_dir, name, data, cands, now=None):
    """持鎖內（scroll_store.mutate）：逐筆放回 → rows[{uid, kind, before, after, rebuilt, ok, why}]。"""
    by = {e["uid"]: e for e in data.get("entries") or []}
    book, memo, rows = data.setdefault("sent_book", {}), {}, []
    for uid, t in cands:
        e, rebuilt, why = by.get(uid), False, None
        if e is None:
            e, why = rebuild(center_dir, name, uid, data, memo)
            rebuilt = e is not None
        if e is None:
            rows.append({"uid": uid, "ok": False, "rebuilt": False, "why": why})
            continue
        before = _st.state_of(e) if not rebuilt else None
        ok = _st.restore_unseen(e, now)
        if not ok:
            rows.append({"uid": uid, "before": before, "after": _st.state_of(e), "ok": False, "rebuilt": False,
                         "why": "狀態 %s 是你的動作或已可見，不動" % _st.state_of(e)})
            continue
        if rebuilt:
            data["entries"].append(e)
        _pop_tombs(book, e, uid, center_dir)
        _ev.push(data, uid, "restore_unseen", why=t.get("how"), rebuilt=rebuilt or None, prio=_st.restored_prio(e) or None)
        rows.append({"uid": uid, "kind": str(e.get("item") or "")[:1], "before": before, "after": _st.state_of(e), "ok": True,
                     "rebuilt": rebuilt, "prio": _st.restored_prio(e)})
    return rows


def _summary(rows):
    ok = [r for r in rows if r.get("ok")]
    kinds = {}
    for r in ok:
        kinds[r.get("kind") or "?"] = kinds.get(r.get("kind") or "?", 0) + 1
    fails = {}
    for r in rows:
        if not r.get("ok"):
            fails[r.get("why")] = fails.get(r.get("why"), 0) + 1
    return {"restored": len(ok), "rebuilt": sum(1 for r in ok if r["rebuilt"]), "in_ledger": sum(1 for r in ok if not r["rebuilt"]),
            "prio_dt": sum(1 for r in ok if r.get("prio")), "by_kind": kinds, "failed": fails}


def run(center_dir, name, sels, from_file, apply=False):
    """scroll unit {中心} restore-unseen [sel…] [--from 名單] [--apply]。"""
    names = load_list(from_file) if from_file else []
    if not sels and not names:
        return {"result": "rejected", "why": "restore-unseen 要給名單（--from）或選擇器；只放回推導過期墓碑"}
    data0 = sc.load(center_dir)
    cands, skip = candidates(data0, sels, names)
    out = {"center": center_dir.name, "op": "restore-unseen", "n_list": len(names), "n_candidates": len(cands),
           "skipped": skip[:50], "n_skipped": len(skip)}
    if not apply:
        by = {e["uid"]: e for e in data0.get("entries") or []}
        out.update(result="dry-run", in_ledger=sum(1 for u, _t in cands if u in by), to_rebuild=sum(1 for u, _t in cands if u not in by),
                   dt=sorted(u for u, _t in cands if u.rsplit("/", 1)[-1][:1].upper() in "DT"))
        return out
    with _ev.op("ledger:restore-unseen"), __import__("scroll_store").ledger_first():
        rows = __import__("scroll_store").mutate(center_dir, lambda d: restore(center_dir, name, d, candidates(d, sels, names)[0]))
    s = _summary(rows)
    try:
        sc.write_log(center_dir, "ledger_op", "restore-unseen", ids=[r["uid"] for r in rows if r.get("ok")][:20], why="restored=%d" % s["restored"])
    except Exception:  # noqa: BLE001 — 記帳失敗不影響回報
        pass
    out.update(s, result="ok" if s["restored"] and not s["failed"] else ("partial" if s["restored"] else "rejected"),
               units=[r for r in rows if not r.get("ok")][:50], next="scroll.py hub %s --apply（一般重排；D／T 依 R6:restored 畫出）" % name)
    return out
