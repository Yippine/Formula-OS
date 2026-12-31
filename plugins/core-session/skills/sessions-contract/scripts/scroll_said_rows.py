#!/usr/bin/env python3
"""scroll_said_rows.py — SaidOnly 的行歸屬（自 scroll_said 搬出）：原文認得出來時，逐行判哪些是機器畫的、哪些是你打的。

架構：只收行清單與行號，不讀檔；被 scroll_said、scroll_parse.classify 使用；test=tests/test_scroll_said_never_lost.py
"""
import difflib
import re

import scroll_parse as _pa


def _k(line):
    """@ 塊逐行拼回原文用：表格分隔列等機器版面行 → ""；編輯器換寫（行尾反斜線、** 改成 __）不算差異。"""
    l = line.strip()
    return "" if _pa.LAYOUT_SKIP_RE.match(l) else _pa._marks_off(l.rstrip("\\")).replace("__", "").replace("*", "")


PICK_RE = re.compile(r"\d+\\?[.)]")   # 單獨一行的「2.」「2)」：正規化後是空字，卻常是你選的選項；「2」「(2)」「A」本來就留得住


def _drawn_key(l):
    """版面行的比對字：補齊寬度、對齊冒號、換符號不計；「2\\.」跟「2.」算不同字（照抄時不可互抵）。"""
    return re.sub(r"[-*_]+", "-", re.sub(r"[\s:]", "", l))


def _row_key(l):
    """同 _drawn_key，再去掉「1\\.」的跳脫：只用來認「機器畫的編號被編輯器加了反斜線」。"""
    return _drawn_key(re.sub(r"\\(?=[.)])", "", l))


def _align(mach, mine, new=None):
    """逐行比對（正規化後的字）→ SequenceMatcher。new=None＝原本對法。給了 new（原本對法認得出是你寫的行號）且你寫了單獨的「2.」時：
    「2.」留原樣，不可跟空行配成同一行，前面加記號免得跟「- 2.」「**2.**」去掉符號後的字相撞；new 裡的行一律不准再配回原文（結構上不會比原本少送）。"""
    a, b = [_pa._marks_off(l) for l in mach], [_pa._marks_off(l) for l in mine]
    if new is not None:
        for ks, lines in ((a, mach), (b, mine)):
            ks[:] = ["\0" + _row_key(l) if PICK_RE.fullmatch(l.strip()) else k for l, k in zip(lines, ks)]
        for i in new:
            b[i] = "\1" + b[i] if mine[i].strip() else b[i]
    return difflib.SequenceMatcher(None, a, b, autojunk=False)


def new_rows(sm):
    """比對結果裡沒配到原文的本文行號。"""
    return {i for op, _a1, _a2, b1, b2 in sm.get_opcodes() if op != "equal" for i in range(b1, b2)}


def _picks(mine, mach):
    """LonePick（i57）：你單獨寫一行「2.」當答案 → 行號。原文自己就有的、機器把「2. 乙案」折成兩行的不算。"""
    if not any(PICK_RE.fullmatch(l.strip()) for l in mine):
        return set()
    cut = {l.strip() for l in mach} - {l.strip() for l in mine}   # 不在你本文裡的原文行：可能被折成兩行

    def split(i):
        nxt = next((_k(x) for x in mine[i + 1:] if x.strip()), "")
        return bool(nxt) and any(_row_key(l).startswith(_row_key(mine[i])) and _k(l).startswith(nxt) for l in cut)
    return {i for i in _foreign(mine, mach, [i for i, l in enumerate(mine) if _k(l)], _row_key) if PICK_RE.fullmatch(mine[i].strip()) and not split(i)}


def picked(text, *bases):
    """整塊只多了一行「2.」也是回覆（classify 用）：跟每一份機器版本（讀不到的略過）比都是多出來的才算。"""
    got = [_picks((text or "").splitlines(), b.splitlines()) for b in bases if b is not None]
    return bool(got) and all(got)


def _surplus(ks, whole):
    """各行正規化字 ks 拿掉哪些行後剛好逐字拼回 whole → 多出來的行號（同字取後面那行）；拼不回 → None。"""
    reach = [{0}]
    for k in ks:
        reach.append(reach[-1] | {p + len(k) for p in reach[-1] if k and whole.startswith(k, p)})
    pos, out = len(whole), []
    if pos not in reach[-1]:
        return None
    for i in range(len(ks) - 1, -1, -1):
        if pos in reach[i]:
            out += [i] if ks[i] else []
        else:
            pos -= len(ks[i])
    return out[::-1]


def _shuffled(mine, mach, inside):
    """Reordered（i52）：換了行序、_surplus 拼不回時——原文每一段都找得到你本文的某一行來抵，抵完多出來的行號；原文有缺 → None。
    整行相同的先抵（原樣未動者優先），剩下的（被拆行／併行）先照出現順序、不成再由長到短。"""
    ks, raw = {i: _k(mine[i]) for i in inside}, {l.strip() for l in mach}
    segs, rest = [k for k in map(_k, mach) if k], []
    for i in sorted(inside, key=lambda i: mine[i].strip() not in raw):
        if ks[i] in segs:
            segs.remove(ks[i])
        else:
            rest.append(i)
    for key in (lambda i: i, lambda i: (-len(ks[i]), i)):
        left, more = "".join(segs), []
        for i in sorted(rest, key=key):
            if ks[i] in left:
                left = left.replace(ks[i], "\0", 1)
            else:
                more.append(i)
        if not left.strip("\0"):
            return sorted(more)
    return None


def _not_drawn(mine, mach, ks, more):
    """同一句有兩行時，跟原文一字不差的那行是機器畫的，另一行（少了「- 」之類）才是你打的。"""
    raw, out = {l.strip() for l in mach}, list(more)
    for n, i in enumerate(more):
        if mine[i].strip() in raw:
            out[n] = next((j for j, k in enumerate(ks) if k == ks[i] and j not in out and mine[j].strip() not in raw), i)
    return out


def _foreign(mine, mach, inside, key=_drawn_key):
    """原文都在（可換過行序）時你新寫的行號（「# …」「進度：…」、只寫「1.」也照送）。拼原文用不到的版面行（表格分隔列、---、圍欄、單獨的「1.」、取代註記；
    補齊寬度、對齊冒號、換符號不計）原文有幾行就抵幾行，字原樣相同的先抵、再看前後鄰行；多出來的是你的字。"""
    def rows(lines):
        ls = [(i, key(l), _k(l)) for i, l in enumerate(lines) if l.strip()]
        ks = [""] + [k for _i, k, _t in ls] + [""]
        return [(i, k, lines[i].strip(), {(-1, ks[n]), (1, ks[n + 2])}) for n, (i, k, t) in enumerate(ls) if not t]

    left, got = rows(mach), rows(mine)
    pairs = sorted((a != b, -len(near & at), i, j) for i, k, a, near in got for j, h, b, at in left if k == h)
    paired, used = set(), set()
    for _raw, _n, i, j in pairs:
        if i not in paired and j not in used:
            paired.add(i)
            used.add(j)
    return {i for i, l in enumerate(mine) if i not in inside and l.strip() and i not in paired}
