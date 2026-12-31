#!/usr/bin/env python3
"""scroll_resolve.py — ResolveUnitLaw（i28 P1／R7）：卷軸選擇器唯一入口。

卷軸上同一單位有三種寫法：uid（{acs}/{turn}/{item}）、alias（子卡原號）、顯示值 disp_uid（標頭 `{acs} | {turn} | {item}`）／src_disp。
吃選擇器的入口（scroll unit、hub --add/--drop、expand、pin、answer／ask-clear、AskChain）一律走 sel_specs＋unit_hit／resolve_unit，
禁止各自比對 e["acs"]／e["uid"]（scroll_entry_lint E1 擋）。/session-reply 範圍選擇器走 resolve_sel：`{acs}/{turn}/{item}`（含顯示值）交 resolve_unit，其餘（範圍／整 turn／ACS 脈絡）留 scroll_model.resolve_ids。"""
import json
import re
from pathlib import Path

from scroll_model import ACS_ID_RE, SEL_RE, resolve_ids, _sel_tokens, alias_map, disp_uid
import scroll_refs as _rf

def sel_specs(tokens):
    """選擇器 token → [{sel, acs, lo, hi, item}]；acs 必填（中心跨 ACS，D316.2）。{repo}: 前綴剝除（RepoSel）。不合語法 → RuntimeError。"""
    out = []
    for t in _sel_tokens(tokens):
        t = re.sub(r"^[A-Za-z][\w.-]*:(?=\d{6}-(?:\d{6}-)?)", "", t)
        if ACS_ID_RE.match(t) and "/" not in t:
            out.append({"sel": t, "acs": t, "lo": None, "hi": None, "item": None})
            continue
        m = SEL_RE.match(t)
        if not m or not m.group("aacs"):
            raise RuntimeError("選擇器要寫成 [{repo}:]{acs}[/turn[/item]] 或 {acs}/A-B：%s" % t)
        lo = int(m.group("aturn"))
        hi = int(m.group("bturn")) if m.group("bturn") else lo
        item = (m.group("aitem") or "").upper() or None if not m.group("bturn") else None
        out.append({"sel": t, "acs": m.group("aacs"), "lo": min(lo, hi), "hi": max(lo, hi), "item": item})
    return out


def unit_keys(e):
    """單位可被點名的鍵 → [(acs, (lo, hi)|None, item)]：本體（acs＋turn 範圍＋item）∪ alias ∪ 顯示值 ∪ src_disp。"""
    up = str(e.get("uid") or "").split("/")
    r = _rf._unit_range(e) or ((int(up[1]), int(up[1])) if len(up) > 1 and up[1].isdigit() else None)   # 帳上只有 uid（無 path）也認
    out = [(e.get("acs") or up[0], r, (e.get("item") or (up[2] if len(up) > 2 else "")).upper())]
    for u in {e.get("alias"), disp_uid(e) if e.get("uid") else None, e.get("src_disp")} - {None, "", e.get("uid")}:
        p = str(u).split("/")
        if len(p) >= 2 and p[1].isdigit():
            out.append((p[0], (int(p[1]), int(p[1])), (p[2] if len(p) > 2 else "").upper()))
    return out


def uid_hit(spec, uid):
    """選擇器是否點到某裸 uid（manual_done 等只記 uid、無 entry 的帳）。"""
    p = str(uid).split("/")
    return unit_hit(spec, {"acs": p[0], "uid": uid})


def unit_hit(spec, e):
    """唯一點名判定：spec 是否點到單位 e（任一鍵命中）。"""
    for acs, r, item in unit_keys(e):
        if acs != spec["acs"]:
            continue
        if spec["lo"] is None:
            return True
        if not r or r[1] < spec["lo"] or r[0] > spec["hi"]:
            continue
        if not spec["item"] or item == spec["item"]:
            return True
    return False


def _drawn_rank(e):
    import scroll_state as _st
    return 2 if _st.visible(e) and e.get("rendered") else (1 if _st.visible(e) else 0)


def resolve_unit(tokens, data, ledger_dir=None, specs=None):
    """ResolveUnitLaw → (hits, miss, suggest)。單一單位點名（turn＋item）命中多塊（子卡原文與中心轉寫同標頭）→ 只取卷軸上畫著的那塊
    （修 `| 009 | T` 點到被藏的子卡原文）；範圍／整卡點名全收。查不到 → suggest＝[{sel, state, at, note:「你是否指 X（狀態 Y）」}]。"""
    specs = sel_specs(tokens) if specs is None else specs
    ents = data.get("entries") or []
    hits, seen, miss, sugg = [], set(), [], []
    for x in specs:
        got = [e for e in ents if unit_hit(x, e)]
        if len(got) > 1 and x["item"] and x["lo"] == x["hi"]:
            top = max(_drawn_rank(e) for e in got)
            got = [e for e in got if _drawn_rank(e) == top]
        if not got:
            miss.append(x["sel"])
            sugg += suggest_unit(x, ents, ledger_dir)
        elif x["item"] and x["lo"] == x["hi"] and not any(_drawn_rank(e) for e in got):   # ReplayE3（i28 S12）：點到的塊不在卷軸上（已送出／過期）→ 照命中但附「你是否指」狀態，不默默點到看不見的塊
            sugg += [dict(s, note="你是否指 %s（狀態 %s，不在卷軸上）" % (pointer_of(s["sel"]), s["state"]))
                     for s in ({"sel": e["uid"], "state": __import__("scroll_state").state_of(e), "at": e.get("state_at")} for e in got)]
        for e in got:
            if e["uid"] not in seen:
                seen.add(e["uid"])
                hits.append(e)
    return hits, miss, sugg


def suggest_unit(spec, ents, ledger_dir=None, n=3):
    """查不到時的「你是否指」：同 ACS、turn 對得上（不看 item）的帳本單位 ∪ 送出帳（SCROLL-sent.ndjson，含 alias）。"""
    import scroll_state as _st
    loose = dict(spec, item=None)
    out = [{"sel": e["uid"], "state": _st.state_of(e), "at": e.get("state_at") or e.get("ts")} for e in ents if unit_hit(loose, e)]
    p = __import__("scroll_store").ledger_path(ledger_dir, "SCROLL-sent.ndjson") if ledger_dir else None
    if p and p.is_file():
        rows = []
        for ln in p.read_text(encoding="utf-8").splitlines()[-2000:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if any(uid_hit(spec, u) for u in (r.get("uid"), r.get("alias")) if u):
                rows.append({"sel": r.get("uid"), "state": "sent", "at": r.get("ts")})
        out += rows[::-1]
    got, keep = set(), []
    for s in out:
        if s["sel"] and s["sel"] not in got:
            got.add(s["sel"])
            keep.append(dict(s, note="你是否指 %s（狀態 %s）" % (pointer_of(s["sel"]), s["state"])))
    return keep[:n]


def real_uid(sel, data, ledger_dir=None):
    """單一單位選擇器（uid／alias／顯示值 `{acs} | {turn} | {item}`）→ 帳本內部 uid（answer／ask-clear／AskChain 用）；查無 → 原值。"""
    amap = alias_map(data.get("entries") or [], ledger_dir)
    if sel in amap or any(e.get("uid") == sel for e in data.get("entries") or []):
        return amap.get(sel, sel)
    try:
        hits = resolve_unit([sel], data, ledger_dir)[0]
    except RuntimeError:
        return sel
    return hits[0]["uid"] if len(hits) == 1 else sel


def pointer_of(uid):
    return " | ".join(str(uid).split("/"))



def _single_unit_spec(t):
    """token 是否為「帶 acs 的單一單位點名（turn＋item）」→ spec；否則 None（範圍／無 item／ACS 脈絡 token 留給 resolve_ids）。"""
    try:
        x = sel_specs([t])[0]
    except RuntimeError:
        return None
    return x if x["lo"] is not None and x["lo"] == x["hi"] and x["item"] else None


def resolve_sel(raw, data, ledger_dir=None):
    """/session-reply 範圍選擇器入口（i28 S7）→ (uid 清單, 對不到的 token[], suggest[])，前兩項同 scroll_model.resolve_ids。
    單一單位點名（`{acs} | {turn} | {item}` 顯示值、alias、uid）→ resolve_unit（同標頭多塊取畫著的；查無附「你是否指」）；
    其餘 token 照舊交 resolve_ids。單位點名查無時再退 resolve_ids 一次（舊前綴相容），仍無才算 miss。"""
    toks = _sel_tokens(raw)
    rest, held, units = [], None, []
    for t in toks:
        spec = _single_unit_spec(t)
        if spec is not None:
            held = None   # 前一個孤立 ACS token 只是脈絡，本 token 自帶 acs
            units.append((t, spec))
            continue
        if held is not None:
            rest.append(held)
            held = None
        if "/" not in t and ACS_ID_RE.match(t):
            held = t
        else:
            rest.append(t)
    if held is not None:
        rest.append(held)
    ids, miss = resolve_ids(rest, data) if rest else ([], [])
    sugg = []
    for t, spec in units:
        hits, m2, sg = resolve_unit(None, data, ledger_dir, specs=[spec])
        if not hits:
            i2, m3 = resolve_ids([t], data)
            if i2 and not m3:
                ids += [u for u in i2 if u not in ids]
                continue
            miss.append(t)
            sugg += sg
        ids += [e["uid"] for e in hits if e["uid"] not in ids]
    return ids, miss, sugg
