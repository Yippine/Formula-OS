"""不經首頁檔的三個指令：task-list 列目前的塊、task-replied 在對話框回過了、task-snooze 改稍後再看的時間。由 hub_feed.run 在鎖內呼叫。test=tests/test_hub_feed_actions.py"""
import hub_feed as hf
import hub_feed_asks as asks
import hub_feed_marks as marks
import hub_feed_page as pg
import hub_feed_rules as ru


def run(f, op, args, quote, apply):
    bk, text = hf.book(f.center, "home"), hf.read(f.center, "home")
    page = hf.page_for(bk["pages"], text) if text and text.strip() else None
    if text and text.strip() and not page:
        return dict(hf.BLOCKED)
    d = pg.diff(page, text, bk["pages"]) if page else None
    blocks = {b[0]: b for b in page["blocks"] + page["held"]} if page else {}
    if op == "task-list":
        return dict(result="ok", lines=[u + "｜" + blocks[u][2][0].split("：", 1)[-1]
                                        for u in (d["raw"] if d else []) if u in blocks])
    recs = {r["uid"]: r for r in f.data["recs"]}
    if op == "task-snooze":
        if len(args) != 2 or args[0] not in recs:
            return dict(result="error", why="請指定有效 uid 與時間或 off")
        u, value = args
        active = bk.setdefault("snoozed", {})
        if value == "off":
            active.pop(u, None)
        else:
            spec = marks.when(value, f.now)
            if not spec["until"]:
                return dict(result="error", why="時間無法辨識")
            active[u] = dict(active.get(u, {}), **spec, seg=hf.seg_of(recs[u]))
        res = dict(result="ok", apply=apply, uid=u, until=active.get(u, {}).get("until"))
        if apply:
            hf.save_book(f.center, "home", bk)
    else:
        res = dict(result="ok", apply=apply, seen=[], held=[], missing=[], asked=[])
        f.unsure = pg.unsure(page, text) if page else set()
        parts, flags, selected, raw = [], {}, [], {}
        for u in dict.fromkeys(args):
            if u not in f.ledger or u not in recs:
                res["missing"].append(u)
                continue
            b = blocks.get(u) or next((b for p in bk["pages"] for b in p["blocks"] if b[0] == u), None)
            if not b:
                res.setdefault("unavailable", []).append(u)
                continue
            if d and (u in d["said"] or u in d["host"] or u in d["held"]):
                res["held"].append(u)
            words = ["閱"] if quote.strip() == "看過" else quote.splitlines()
            if any(asks.question(w) for w in words):
                flags[u] = "asked"
                res["asked"].append(u)
            selected.append(b)
            parts.append((u, b[2][0], words))
            raw[u] = [b[2][0], *words, *b[2][1:]]
            res["seen"].append(u)
        if apply and selected:
            subset = dict(blocks=selected, held=[])
            said = {u: w for u, _, w in parts}
            positions = {u: range(1, len(w) + 1) for u, w in said.items()}
            _, changes = hf._questions(f, subset, dict(raw=raw, said=said, positions=positions), flags, recs)
            bk["owed"] += [b[:2] for b in selected]
            bk["moves"] += hf._moves(f, subset, parts, flags)
            bk["ask_changes"] = changes
            bk["owed_at"] = ru.iso(f.now)
            hf.save_book(f.center, "home", bk)
            hf.pay(f, "home", bk)
            res["moved"] = f.moved
    if apply:
        out = hf.render(hf.Feed(f.center, f.hub), "home", apply=True)
        res["rerender"] = {k: out[k] for k in ("result", "why", "kept") if k in out}
    return res
