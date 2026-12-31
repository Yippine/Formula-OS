"""video_slate_archive — 終態封存段（ledger_store compact，P3 261129）的寫端適配。

$$wrapper(inner)=\\lambda(doc,t).\\;doc\\leftarrow live\\cup archived\\to inner(doc)\\to\\begin{cases}archived\\;item\\;changed\\Rightarrow reject\\\\else\\;strip\\;archived\\;from\\;doc\\end{cases}$$
inner 看到全史（序號／防重複／凍結判定要用）；落筆只寫現值，封存條目唯讀（要改先 ledger_store.py undo 對應 compact 的 CHANGELOG）。
"""
import copy

import ledger_store as S


def wrapper(ctx, inner, ensure_doc):
    def wrap(doc, t):
        path = S.C.archived_path(S.resolve(ctx, t)["path"])
        arch = (S.load_doc(t, path) or {}).get("items") or []
        if arch:
            doc["items"] = list(doc.get("items") or []) + copy.deepcopy(arch)
        want = {x.get("id"): x for x in ensure_doc({"items": copy.deepcopy(arch)})["items"]}   # 與 inner 同一套正規化後再比
        inner(doc)
        if want:
            now = {x.get("id"): x for x in doc.get("items") or []}
            bad = [i for i, x in want.items() if now.get(i) != x]
            if bad:
                raise S.C.LedgerError(S.C.EXIT_INVALID, "已封存的終態條目不可改（%s；歷史唯讀，先 ledger_store.py undo 對應 compact）" % "、".join(bad[:3]))
            doc["items"] = [x for x in doc["items"] if x.get("id") not in want]
        return {}
    return wrap
