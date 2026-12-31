#!/usr/bin/env python3
"""scroll_atom.py — AtomicWriter。擁有者：卡 260101-demo-0e386e。

/session-reply 送出時，writer turn 不再把多個單位打包成一份：
  1. 一個回覆單位＝至少一份 writer（不跨單位打包）。
  2. 單位內你的回覆若錨在多處 AI 原文（「（刪掉原文：…）」或保留的「> 原文」行），依錨點切成節點，每個節點一份 writer；
     節點＝錨點（AI 原文，當上下文）＋你緊接著寫的字。你寫的字太短（< NODE_MIN）的節點併入下一個，免碎成一句一份。
  3. 每份都重複單位標頭＋「第 k/m 段」，單獨讀也知道在回哪一塊；內容全由腳本逐字搬運。
  4. 討論端補充：`--supplement "seg 3: …"` 掛到第 3 份，不帶 seg 的照舊掛最後一份。"""
import re

NODE_MIN = 40
SAID_NOTE = "（只附你寫的字；AI 原文見上方路徑）"
ANCHOR_RE = re.compile(r"^(?:（刪掉原文：|>)")
CHAT_HEAD = "（對話框原話）"
SEG_SUP_RE = re.compile(r"^\s*seg\s*(\d+)\s*[:：]\s*", re.I)


def _user_len(lines):
    return sum(len(l.strip()) for l in lines)


def nodes(block):
    """單位回覆塊 → [節點塊]；不是「只附你寫的字」格式或切不出 2 個以上節點 → [block]。"""
    if SAID_NOTE not in block:
        return [block]
    head, _, body = block.partition(SAID_NOTE)
    head = head.strip("\n")
    pieces, anchors, said = [], [], []
    for line in body.strip("\n").split("\n"):
        if ANCHOR_RE.match(line.strip()):
            if said:
                pieces.append((anchors, said))
                anchors, said = [], []
            anchors.append(line)
        elif line.strip() or said or anchors:
            if line.strip() or said:
                said.append(line)
            else:
                anchors.append(line)
    if anchors or said:
        pieces.append((anchors, said))
    merged = []
    for a, s in pieces:   # 太短的節點併進下一個（最後一個太短 → 併回前一個）
        if merged and _user_len(merged[-1][1]) < NODE_MIN:
            merged[-1] = (merged[-1][0], merged[-1][1] + [""] + a + s)
        else:
            merged.append((list(a), list(s)))
    if len(merged) > 1 and _user_len(merged[-1][1]) < NODE_MIN:
        a, s = merged.pop()
        merged[-1] = (merged[-1][0], merged[-1][1] + [""] + a + s)
    merged = [(a, s) for a, s in merged if _user_len(s)]
    if len(merged) < 2:
        return [block]
    m = len(merged)
    return ["%s\n\n（第 %d/%d 段；%s）\n\n%s" % (head, k, m, SAID_NOTE.strip("（）"),
                                           "\n".join(a + s).strip("\n")) for k, (a, s) in enumerate(merged, 1)]


def groups(blocks, limit, split_paras, quote):
    """compose_turns 分組：每個單位（再依節點）各自成份，不跨單位打包；超長節點照舊依段落切。→ [[quoted]]"""
    out, chat = [], None
    for b in blocks:
        if b.startswith(CHAT_HEAD) and chat is None:   # ChatFile：對話框原話置頂、併進第一份，不單獨成份
            chat = quote(b)
            continue
        for n in nodes(b):
            for c in split_paras(n, limit):
                out.append([quote(c)])
    if chat is not None:
        out = [[chat] + out[0]] + out[1:] if out else [[chat]]
    return out or [[]]


def place_supplement(sup, n):
    """補充行 → {份序: [行]}：「seg k: …」掛第 k 份（超出範圍 → 最後一份），其餘掛最後一份。"""
    out = {}
    for x in sup or []:
        x = x.strip()
        if not x:
            continue
        m = SEG_SUP_RE.match(x)
        k = min(max(int(m.group(1)), 1), n) if m else n
        out.setdefault(k, []).append("+ 討論端補充：" + SEG_SUP_RE.sub("", x) if m else "+ " + x)
    return out
