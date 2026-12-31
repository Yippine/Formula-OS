#!/usr/bin/env python3
"""prod_cardmerge.py — 本卡狀態檔（SESSION.md 前言／ndjson）三方機械合併純函式；自 prod_share.py 抽出（SizeLaw）。"""
import re

LIST_KEYS = ("claude_session_ids",)

def _fm_split(t):
    """SESSION.md → (前言行 list, 其後全文)；無前言 → (None, t)。"""
    if not t.startswith("---\n"):
        return None, t
    end = t.find("\n---", 4)
    if end < 0:
        return None, t
    return t[4:end].split("\n"), t[end:]


def _fm_fields(lines):
    """頂層 key → 該欄完整文字（含縮排續行）；保序。"""
    out, key = {}, None
    for ln in lines:
        m = re.match(r"^([A-Za-z_][\w-]*):", ln)
        if m:
            key = m.group(1)
            out[key] = ln
        elif key:
            out[key] += "\n" + ln
        else:
            out.setdefault("\0pre", "")
            out["\0pre"] += ln + "\n"
    return out


def _list_union(a, b):
    def items(v):
        return re.findall(r'"([^"]+)"|\b([0-9a-f-]{8,})\b', v or "")
    seen, out = set(), []
    for t in items(a) + items(b):
        x = t[0] or t[1]
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _merge_session_md(base, ours, theirs):
    """前言欄位級三方合併：遠端為底，本機改過的欄位覆上（遠端也改且不同 → 本機勝，因為認領／登記是本窗的現況）；
    claude_session_ids 取聯集；正文兩邊都改 → None（交回衝突）。"""
    bl, bb = _fm_split(base or "")
    ol, ob = _fm_split(ours)
    tl, tb = _fm_split(theirs)
    if ol is None or tl is None:
        return None
    bf = _fm_fields(bl or [])
    of, tf = _fm_fields(ol), _fm_fields(tl)
    body = tb if ob == bb else ob if tb == bb or tb == ob else None
    if body is None:
        return None
    res = dict(tf)
    for k, v in of.items():
        if bf.get(k) != v:
            res[k] = v
    for k in bf:
        if k not in of and k in res and bf[k] == tf.get(k):
            del res[k]            # 本機刪掉、遠端沒動 → 刪
    for k in LIST_KEYS:
        if k in of or k in tf:
            ids = _list_union(tf.get(k), of.get(k))
            res[k] = "%s: [%s]" % (k, ", ".join('"%s"' % x for x in ids))
    lines = []
    for k, v in res.items():
        lines.append(v.rstrip("\n") if k != "\0pre" else v.rstrip("\n"))
    return "---\n" + "\n".join(lines) + body


def _merge_lines(base, ours, theirs):
    """ndjson／jsonl（只追加的紀錄）：遠端全留＋本機新增行接在後面。"""
    bset = set((base or "").splitlines())
    tl = (theirs or "").splitlines()
    tset = set(tl)
    add = [l for l in (ours or "").splitlines() if l not in bset and l not in tset]
    return "\n".join(tl + add) + "\n"
