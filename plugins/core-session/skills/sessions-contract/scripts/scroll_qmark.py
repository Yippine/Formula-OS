#!/usr/bin/env python3
"""scroll_qmark.py — 已答提問塊的原文保留（AnswerKeepsOriginal＋QMarkKeep，自 scroll_reply 拆出）。
擁有者：卡 260101-demo-0e386e。純計算：輸入卷軸塊的行串，回答後應留下的行串。"""
import re
from pathlib import Path

import scroll_ingest as _in
import scroll_model as _m
import scroll_parse as _pa


def answered_trim(blk, entry=None, tdir=None):
    out = _answered_trim(blk, entry, tdir)
    return _restore_title(out, entry, tdir)


def _answered_trim(blk, entry=None, tdir=None):
    """AnswerKeepsOriginal（使用者回饋；
    推翻 AnsweredOnly：答案只附在塊尾，原 item 本文保留。
    QMarkKeep：
      ① 你的「?」／「？」行一律保留（它是你的原文）；
      ② 「?」在塊首（任何原文行之前）＝整塊要解釋 → 原文整塊保留；被舊版拿掉原文的已答塊依來源檔補回（回溯修復）；
      ③ 「?」只標在中間某句／某段之前（或「? 原文那句」）＝只有那句／那段要解釋，其餘靜默同意 → 原文只留「?」＋被標的那句或那段。
    blk＝標頭之後的行；無「答：」或讀不到原文 → 原樣。純計算 → 新行串。"""
    ans = next((i for i, l in enumerate(blk) if l.strip() == "答："), None)
    if ans is None or entry is None:
        return blk
    pre = blk[:ans]
    try:
        unit = _m._render_unit(entry, tdir)
    except Exception:  # noqa: BLE001 — 原文讀不到就不動
        return blk
    rows = (unit or "").split("\n")
    mach = {_pa._marks_off(l) for l in rows if l.strip()}
    if not mach:
        return blk
    pre = strip_reply(pre, mach, sent_set(entry, tdir))   # ReplyStrip（i11）：已送出的夾帶回覆清掉，? 片段與原文照留
    blk = pre + blk[ans:]
    ans = len(pre)
    out = qmark_keep(pre, mach)
    if out is not None:
        return out + [""] + blk[ans:]
    if any(_m.H2_RE.match(l) or _is_orig(l, mach) for l in pre if not _is_q(l, mach)):
        return blk   # 原文仍在（「?」在塊首或無「?」）→ 整塊照留
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    head = list(pre)
    while head and not head[-1].strip():
        head.pop()
    return head + [""] + rows + [""] + blk[ans:]


def _restore_title(out, entry, tdir):
    """QMarkTitle（261119）：已答塊「答：」之前一定有 item 標題行——部分模式只留「?」＋被標段會裁掉標題（舊行為、含舊版已裁的塊），這裡依來源檔把標題行逐字補回（原 type 名不動）。"""
    ans = next((i for i, l in enumerate(out) if l.strip() == "答："), None)
    if ans is None or entry is None:
        return out
    if any(_m.H2_RE.match(l) for l in out[:ans]):
        return out
    try:
        rows = (_m.render_body(entry, tdir) or "").split("\n")   # 顯示層標題（FullIdLaw／SixLabelLaw 後）
    except Exception:  # noqa: BLE001 — 顯示層算不出就退回來源原文標題
        try:
            rows = (_m._render_unit(entry, tdir) or "").split("\n")
        except Exception:  # noqa: BLE001
            return out
    t = next((l for l in rows if _m.H2_RE.match(l)), None)
    if not t:
        return out
    i = 0
    while i < ans and not out[i].strip():
        i += 1
    return out[:i] + [t, ""] + out[i:]


_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


def _is_orig(l, mach):
    return bool(l.strip()) and _pa._marks_off(l) in mach


def _q_rest(l):
    return l.strip()[1:].strip()


def _is_q(l, mach):
    """你的「?」行：行首 ?／？，且整行不是原文本來就有的行。"""
    return l.lstrip().startswith(_in.ASK_LEAD) and not _is_orig(l, mach)


def _indent(l):
    return len(l) - len(l.lstrip())


def _segment(pre, j, mach, qs):
    """被標的那句／那段：j 起；項目符號 → 連同縮排更深的子行；一般段落 → 到下一個空行。→ 行號集合。"""
    seg = {j}
    first = pre[j]
    if _BULLET_RE.match(first) or (j in qs and _BULLET_RE.match(_q_rest(first) + " ")):
        base = _indent(first)
        k = j + 1
        while k < len(pre) and k not in qs and (not pre[k].strip() or _indent(pre[k]) > base):
            seg.add(k)
            k += 1
    elif j not in qs:
        k = j + 1
        while k < len(pre) and pre[k].strip() and k not in qs:
            seg.add(k)
            k += 1
    while seg and not pre[max(seg)].strip():
        seg.discard(max(seg))
    return seg


def qmark_keep(pre, mach):
    """QMarkKeep 部分模式判定＋裁切：「?」標在中間（之前已有原文行）、或「? 原文那句」→ 回只留「?」＋被標段（＋你寫的其他字）的行串；
    「?」在塊首、沒有「?」、或已經裁過（冪等）→ None（呼叫端照整塊規則處理）。"""
    qs = [i for i, l in enumerate(pre) if _is_q(l, mach)]
    if not qs:
        return None
    origs = [i for i, l in enumerate(pre) if not _is_q(l, mach) and _is_orig(l, mach)]
    inline = [i for i in qs if _q_rest(pre[i]) and _pa._marks_off(_q_rest(pre[i])) in mach]
    if origs and qs[0] < origs[0] and not inline:
        return None   # ②「?」在塊首＝整塊要解釋
    if not origs and not inline:
        return None   # 原文整塊被舊版拿掉 → 交呼叫端補回整塊
    keep = set()
    for qi in qs:
        keep.add(qi)
        if qi in inline:
            keep |= _segment(pre, qi, mach, set(qs))
            continue
        j = next((k for k in range(qi + 1, len(pre)) if pre[k].strip()), None)
        if j is not None and j not in qs and _is_orig(pre[j], mach):
            keep |= _segment(pre, j, mach, set(qs))
    keep |= {i for i, l in enumerate(pre) if l.strip() and not _is_orig(l, mach)}   # 你寫的其他字照留
    if keep >= {i for i, l in enumerate(pre) if l.strip()}:
        return None   # 沒有可拿掉的原文（已裁過）→ 原樣
    out, last = [], None
    for i, l in enumerate(pre):
        if i not in keep:
            continue
        if last is not None and i != last + 1 and out and out[-1].strip():
            out.append("")
        out.append(l)
        last = i
    lead = [""] if pre and not pre[0].strip() else []
    while out and not out[-1].strip():
        out.pop()
    return lead + out


# ---------------------------------------------------------------- ReplyStrip
# 使用者回饋。
# ? 片段＝「?」行起、同一段（空行為界；``` 圍欄內的空行不算），遇原文行或下一個「?」行即止；
# 夾帶回覆＝你寫的、不屬於任何 ? 片段、而且已逐字送進 writer turn 的行（AskSent 行雜湊）→ 答題時清掉；沒送出的字一律照留。
# AI 原文行照 AnswerKeepsOriginal／QMarkKeep 既有規則（? 在塊首＝你留下的原文整段保留；? 標在某句＝只留那句）。
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
SENT_SCAN = 80   # 舊單位沒有 ask_sent：掃本 ACS 最近幾份 writer turn 的引文行


def sent_set(entry, tdir):
    """這塊已逐字送出的行雜湊：單位欄 ask_sent（scroll_ask.mark_asked）；舊單位 → 近期 writer turn 的「> 」引文行。"""
    import scroll_ask as _ak
    got = set((entry or {}).get("ask_sent") or [])
    if got or tdir is None:
        return got
    try:
        fs = sorted(Path(tdir).glob("turns/**/*-writer-*.md"), key=lambda f: f.stat().st_mtime)[-SENT_SCAN:]
    except OSError:
        return got
    for f in fs:
        try:
            got |= {_ak.line_key(l.lstrip()[1:]) for l in f.read_text(encoding="utf-8").split("\n") if l.lstrip().startswith(">")}
        except OSError:
            continue
    return got


def q_fragment(pre, qi, mach):
    """「?」行 qi 的 ? 片段 → 行號集合。"""
    seg, fence = {qi}, False
    for k in range(qi + 1, len(pre)):
        l = pre[k]
        if _FENCE_RE.match(l) or fence:
            fence = fence != bool(_FENCE_RE.match(l))
            seg.add(k)
            continue
        if not l.strip() or _is_orig(l, mach) or _is_q(l, mach):
            break
        seg.add(k)
    return seg


def strip_reply(pre, mach, sent):
    """答題時清掉已送出的夾帶回覆（非 ? 片段、非原文、行雜湊在 sent）；沒有「?」行或沒有送出紀錄 → 原樣。純計算。"""
    import scroll_ask as _ak
    qs = [i for i, l in enumerate(pre) if _is_q(l, mach)]
    if not qs or not sent:
        return pre
    keep = set().union(*(q_fragment(pre, i, mach) for i in qs))
    drop = {i for i, l in enumerate(pre) if l.strip() and i not in keep and not _is_orig(l, mach) and _ak.line_key(l) in sent}
    if not drop:
        return pre
    out = []
    for i, l in enumerate(pre):
        if i in drop or (not l.strip() and out and not out[-1].strip()):
            continue
        out.append(l)
    while out and not out[-1].strip():
        out.pop()
    return out + ([""] if pre and not pre[-1].strip() else [])
