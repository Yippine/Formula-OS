#!/usr/bin/env python3
"""scroll_said.py — SaidOnly 本體（自 scroll_parse 搬出）：送出時只搬你真的打的字。

DrawnBase（261116 個人中心 19:16 consume 事故，卷軸收錄卡 discuss 204–210）：比對基準＝這塊在卷軸上機器畫的版本——
本單位現行渲染、原文退回版、正本裡同標頭的中心轉寫單位、中心白話檔裡同完整編號且 src 指回本卡的塊；逐行比對前一律過顯示層正規化
（六類標籤、完整編號、粗體／項目符號／跳脫），機器重排（拆行／併行）的殘字與仍在你本文裡的原文都不算你的字／不算刪掉。
"""
import collections
import difflib
import re
from pathlib import Path

import drive_link
import scroll_model as _m
import scroll_parse as _pa
from scroll_said_rows import PICK_RE, _align, _foreign, _k, _not_drawn, _picks, _shuffled, _surplus, new_rows


def said_baseline(entry, mine, ledger_dir):
    """SaidBaseline（261105 strategy-tree 卷軸回饋）：卷軸當初寫進的版本未必等於現在的渲染（引擎版本漂移／產生時引擎缺席退回原文）。
    候選＝現行渲染、原文退回版；sha 等於該單位 body_sha（寫入當時的渲染）者優先，否則取與你的本文最像者——免把版本差當成你的改動。"""
    cands = []
    for x in [entry] + _same_head(entry, ledger_dir):   # SameHead（個人中心 19:16）：同一標頭畫過的中心轉寫版（alias／顯示值＝本單位）也是機器版本
        for fn in (_m.render_body, _pa._render_raw):
            try:
                cands.append(fn(x, ledger_dir))
            except Exception:  # noqa: BLE001
                pass
    cands += _center_versions(entry, ledger_dir)   # 中心轉寫單位已送出／移出正本時，從中心白話檔找同編號＋同來源的塊
    if not cands:
        return None
    bs = entry.get("body_sha")
    hit = next((c for c in cands if bs and _m.sha(_m.norm(c)) == bs), None)
    lines = [[l.rstrip() for l in c.strip("\n").split("\n")] for c in ([hit] if hit is not None else cands)]
    nk = [_pa._marks_off(l) for l in mine]
    return max(lines, key=lambda c: difflib.SequenceMatcher(None, [_pa._marks_off(l) for l in c], nk, autojunk=False).ratio())


@__import__("pass_memo").memo
def _raw_items(p):
    """原始 plain 檔 → (去 frontmatter 本文, {item: 第一節})；讀不到往外拋。"""
    body, got = _m.strip_frontmatter(p.read_text(encoding="utf-8")), {}
    for k, t in _m.split_items(body):
        got.setdefault(k, t)
    return body, got


def raw_body(entry, ledger_dir):
    """RawBase（261105 I37 追加，video-motion-origin 254）：單位對應的原始 plain 檔本文（去 frontmatter；item 單位取該段）；讀不到 → None。"""
    try:
        body, got = _raw_items(_m.abs_of(_m._entry_dir(entry, ledger_dir), entry["path"]))
    except (OSError, KeyError, TypeError):
        return None
    return drive_link.redact(got.get(entry["item"]) if entry.get("item") else body, entry.get("dead_links"))


_CV_SCAN = 400   # 只掃最近這麼多份中心白話（依修改時間）


def _center_versions(entry, ledger_dir):
    """子卡單位在中心卷軸上可能畫的是中心轉寫版（標題完整編號＝{字母}{子卡輪}.{序}、src 指回該子卡）→ [渲染後的塊文字]。"""
    m = re.match(r"^(?P<acs>[^/]+)/0*(?P<n>\d+)/(?P<l>[A-Z])(?P<k>\d*)$", str(entry.get("uid") or ""))
    if not m or ledger_dir is None or m.group("acs") == Path(ledger_dir).name:
        return []
    fid = re.compile(r"^##\s*(?:\S+\s*)?%s0*%s\.%s(?!\d)\s*[｜|]" % (m.group("l"), m.group("n"), m.group("k") or "1"), re.M)
    ext = __import__("scroll_facts").PLAIN_EXT
    try:
        files = sorted((Path(ledger_dir) / "turns").glob("*-ai" + ext), key=lambda f: f.stat().st_mtime, reverse=True)[:_CV_SCAN]
    except OSError:
        return []
    out = []
    for f in files:
        try:
            t = f.read_text(encoding="utf-8")
        except OSError:
            continue
        if m.group("acs") not in t or not fid.search(t):
            continue
        for _k, blk in _m.split_items(_m._render_file(f, ledger_dir) or ""):
            if fid.search(blk):
                out.append(drive_link.redact(blk, entry.get("dead_links")))
    return out


def _same_head(entry, ledger_dir):
    """正本裡顯示成同一標頭的其他單位（中心轉寫：alias／src_disp／disp_uid＝本單位 uid）→ [entry]；讀不到 → []。"""
    try:
        ents = __import__("scroll_store").load(ledger_dir).get("entries") or []
    except Exception:  # noqa: BLE001
        return []
    u = entry.get("uid")
    return [x for x in ents if x.get("uid") != u and u in (x.get("alias"), x.get("src_disp"), _m.disp_uid(x) if x.get("item") else None)]


def _in_flat(line, flat, least=6):
    """這行攤平後（≥ least 字，短回覆如「y」不算）整段出現在對方攤平文字裡 → True（重排殘字）。"""
    k = _pa._marks_off(line)
    return len(k) >= least and k in flat


def _yours(mine, mach):
    """AtRebuild（i45）：「@」塊裡，拿掉哪些行之後剩下的剛好逐字拼回原文 → 那些行（含「@」）就是你的字，回行號集合；
    照抄原文當答案的行只認緊鄰「@」者。沒有「@」、或拼不回（你改過原文、版本差）→ None，由 _copied 退回扣抵。"""
    import scroll_snooze as sn
    whole = "".join(map(_k, mach))
    lines = {_k(l) for l in mach}
    ks = [_k(l) for l in mine]
    at = [i for i, l in enumerate(mine) if l.strip() and ks[i] not in lines and sn.mark([l.strip()])]
    if not at:
        return None
    seq = [i for i, k in enumerate(ks) if k and k in whole and i not in at]
    extra = {i for i, l in enumerate(mine) if l.strip() and i not in seq and (ks[i] or l.strip() not in {x.strip() for x in mach})
             and (ks[i] or _pa._marks_off(l))}
    extra |= _picks(mine, mach) - set(at)   # LonePick：「@」旁單獨一行的「2.」也是你的字
    text = "".join(ks[i] for i in seq)
    more = len(text) - len(whole)
    if more < 0:
        return None
    if text == whole:
        return extra | set(at)
    best = None
    for p in {sum(i < a for i in seq) for a in at}:   # 「@」落在第幾行原文之後
        for lo in range(p + 1):
            hi, n = lo, 0
            while hi < len(seq) and n < more:
                n += len(ks[seq[hi]])
                hi += 1
            if n == more and hi >= p and "".join(ks[i] for i in seq[:lo] + seq[hi:]) == whole:
                best = min(best, (hi - lo, -lo, hi)) if best else (hi - lo, -lo, hi)   # 上下同字：取「@」下方那行
    return extra | set(at) | set(seq[-best[1]:best[2]]) if best else None


def _only_yours(mine, idx):
    """你的行原樣串起來，每段前面引一行原文當定位。"""
    out, on = [], False
    for i, l in enumerate(mine):
        if i in idx:
            if not on:
                ctx = next((x for n, x in reversed(list(enumerate(mine[:i]))) if x.strip() and n not in idx), "")
                out += (["> %s" % ctx.strip()[:120]] if ctx else [])
            on = True
            out.append(l)
        elif on:
            out.append("")
            on = not l.strip()
    return "\n".join(out).strip()


def _copied(mine, mach):
    """AtCopied（i45）：_yours 拼不回時的退路——離「@」遠的行先扣原文，扣完還多出來、且緊鄰「@」（中間只隔你的字）的才算你照抄的
    → Counter{正規化行: 次數}；沒有「@」→ 空（一般塊判法不變）。你句子裡引用的片語不參與扣抵。"""
    import scroll_snooze as sn
    ls = [(l.strip(), _pa._marks_off(l)) for l in mine if l.strip()]
    at = [i for i, (l, _k_) in enumerate(ls) if sn.mark([l])]
    if not at:
        return collections.Counter()
    whole, left = {_pa._marks_off(l) for l in mach}, _pa._marks_off("".join(mach))
    old = [i for i, (l, k) in enumerate(ls) if i not in at and k and (k in whole or _in_flat(l, left))]
    more = set()
    for i in sorted(old, key=lambda i: (-min(abs(i - a) for a in at), -len(ls[i][1]))):
        k = ls[i][1]
        if k in left:
            left = left.replace(k, "\0", 1)
        else:
            more.add(i)
    near, keep = set(at), set(old) - more
    for step in (1, -1):
        for a in at:
            i = a + step
            while 0 <= i < len(ls) and i not in keep:
                near.add(i)
                i += step
    return collections.Counter(ls[i][1] for i in more & near)


def _cut_to_sha(lines, want, most=12, limit=120):
    """渲染已變、手上沒有當時的原文：拿掉連續幾行後指紋剛好等於寫入當時的 body_sha → 那幾行的行號；找不到 → None。"""
    ls = [(i, l) for i, l in enumerate(lines) if l.strip()]
    for n in range(1, min(most, len(ls) - 1) + 1 if len(ls) <= limit else 0):
        for a in range(len(ls) - n, -1, -1):
            if _m.sha(_m.norm("\n".join(l for _i, l in ls[:a] + ls[a + n:]))) == want:
                return [i for i, _l in ls[a:a + n]]
    return None


def _copy_rows(entry, body, ledger_dir):
    """CopiedAnswer（i50）：沒寫「@」、照抄 AI 原文當答案 → (你的本文行, 照抄的行號, 認得出原版時你全部的行號｜None)。
    只認得出寫入當時原版（body_sha）時才算：多出來的行不可能是機器畫的。認不出原版（舊 buffer、版本漂移）、只換行序、
    整塊重複一份、只多出進度行與 H1（重繪會搬動）→ 不算。"""
    want = entry.get("body_sha")
    mine = [l.rstrip() for l in (body or "").strip("\n").split("\n")]
    mach = said_baseline(entry, mine, ledger_dir) if want else None
    if mach is None:
        return mine, [], None
    foreign = None
    if _m.sha(_m.norm("\n".join(mach))) == want:
        mine, mach = _no_notes(entry, mine), _no_notes(entry, mach)
        ks, whole = [_k(l) for l in mine], "".join(map(_k, mach))
        inside = [i for i, k in enumerate(ks) if k and k in whole]   # 原文沒有的行本來就認得出是你的字
        got = _surplus([ks[i] for i in inside], whole)
        more = [inside[j] for j in got or []]
        if got is None:
            more = _shuffled(mine, mach, inside) or []
        at = [inside.index(i) for i in more]
        if at and "".join(ks[i] for i in more) == whole and at[-1] - at[0] == len(at) - 1:   # 整塊原序連著重複一份；換了順序、逐行插開＝你的字
            return mine, [], None
        more = _not_drawn(mine, mach, ks, more)
        foreign = _foreign(mine, mach, inside)
    else:
        more = _cut_to_sha(mine, want) or []
    more = [i for i in more if _k(mine[i])]
    said = [i for i in more if not _pa.PROGRESS_RE.match(mine[i]) and not _pa.H1_RE.match(mine[i])]
    return mine, said, foreign | set(more) if said and foreign is not None else None   # 確定你有照抄時，多出來的進度行／H1 也是你打的


def copies(entry, body, ledger_dir):
    """照抄的行（判準見 _copy_rows）→ Counter{正規化行: 次數}；沒有 → 空。"""
    mine, more, _moved = _copy_rows(entry, body, ledger_dir)
    return collections.Counter(_pa._marks_off(mine[i]) for i in more)


def _no_notes(entry, lines):
    """「⏰ 你延後時寫的：…」整行原樣＝機器行，兩邊都不參與比對：重打那句、只刪掉前綴都算你的字，刪掉整行不算刪原文。"""
    notes = {_pa._marks_off(x) for x in __import__("scroll_snooze").note_lines(entry)}
    return [l for l in lines if _pa._marks_off(l) not in notes] if notes else lines


def _extra(entry, body, ledger_dir, mine, base):
    """你照抄原文當答案的行 → Counter{正規化行: 次數}：先認「@」旁邊的（_copied），沒有才看整塊多出來的（_copy_rows）。"""
    more = _copied(mine, base)
    if more:
        return more
    own, rows, _yours_rows = _copy_rows(entry, body, ledger_dir)
    return collections.Counter(_pa._marks_off(own[i]) for i in rows)


def _sent_rows(entry, body, ledger_dir, mine, base, sm):
    """照原本選的基準逐行比對時會送出的行號：原文沒有的字，加上照抄計數認定你多寫了一次的行（i57 第五次審查）。"""
    flat, more, out = _pa._marks_off("".join(base)), _extra(entry, body, ledger_dir, mine, base), set()
    for i in sorted(new_rows(sm)):
        k = _pa._marks_off(mine[i])
        if more[k] > 0:
            more[k] -= 1
            out.add(i)
        elif not _in_flat(mine[i], flat):
            out.add(i)
    return out


def _pick(entry, body, ledger_dir):
    """→ (你的本文行, 比對基準行, SequenceMatcher｜None＝幾乎全改比不出, _yours 行號｜None, 原本選的基準行, 原本就認得出是你寫的行號)；讀不到原文 → None。"""
    mine = [l.rstrip() for l in (body or "").strip("\n").split("\n")]   # 保留空行：段落／程式碼區塊結構照原樣轉
    mach = said_baseline(entry, mine, ledger_dir)
    if mach is None:
        return None
    mine, mach = _no_notes(entry, mine), _no_notes(entry, mach)
    sm = _align(mach, mine)   # DrawnBase（個人中心 19:16 consume 事故）：逐行比對用顯示層正規化（六類標籤、完整編號、粗體／項目符號／跳脫），版面差不算你的字
    raw = _pa.raw_body(entry, ledger_dir)   # RawBase：你的本文若是原檔排版（舊版重繪），以原檔逐行比對才不會把版面差異當成你寫的字
    idx, want = _yours(mine, mach), mach
    if raw is not None:
        rl = [l.rstrip() for l in raw.strip("\n").split("\n")]
        sr = _align(rl, mine)
        idx = _yours(mine, rl) if idx is None else idx
        if sr.ratio() > sm.ratio():
            mach, sm = rl, sr
    ok, base, sure = sm.ratio() >= 0.3, mach, set()
    if any(PICK_RE.fullmatch(l.strip()) for l in mine):   # LonePick（i57）：基準與門檻照原本選法，只多認出單獨的「2.」
        if _m.sha(_m.norm("\n".join(want))) == entry.get("body_sha"):
            mach = want   # 畫的就是這版：原檔有、畫面沒畫的空編號不可抵你寫的「2.」
        sure = _sent_rows(entry, body, ledger_dir, mine, base, sm)
        sm = _align(mach, mine, sure)
    return mine, mach, sm if ok else None, idx, base, sure


@drive_link.compare_drawn
def copied(entry, body, ledger_dir):
    """scroll_snooze.other_words 用 → (認得出全部是你的行時那些行｜None, _copied 的計數)。"""
    got = _pick(entry, body, ledger_dir)
    if got and got[3] is not None:
        return [got[0][i].strip() for i in sorted(got[3])], None
    near = _copied(got[0], got[4]) if got and got[2] else collections.Counter()
    if got and got[2] and not near:
        own, _rows, yours = _copy_rows(entry, body, ledger_dir)
        if yours:   # 與 user_said 認同一組行號：兩邊各認各的，交集會空掉而誤判成只有時間標記
            return [own[i].strip() for i in sorted(yours)], None
    return None, near


def user_said(entry, body, ledger_dir):
    """SaidOnly（261029 D427.2=y）：回覆塊只轉你寫的字——對 AI 原文逐行比對，新增／改寫的行原樣附上（前面引一行原文當定位），
    刪掉的原文行列成「（刪掉原文：…）」；比不出（原文讀不到或幾乎全改）→ 回 None，呼叫端照舊附整塊；比得出但沒有你的字 → ""。原文本身不再轉（開發端看路徑）。"""
    got = _pick(entry, body, ledger_dir)
    if got is None:
        return None
    mine, mach, sm, idx, base, sure = got
    if idx is not None:
        return _only_yours(mine, idx)
    if sm is None:
        return None
    more = _copied(mine, base)
    if not more:
        own, rows, yours = _copy_rows(entry, body, ledger_dir)
        if yours:   # 原文都在：逐行比對會把搬動的行當成新寫／刪掉，直接照行號取你的字
            return _only_yours(own, yours)
        more = collections.Counter(_pa._marks_off(own[i]) for i in rows)
    flat, mflat = _pa._marks_off("".join(mach)), _pa._marks_off("".join(mine))   # Reflow：機器把一行拆成多行（或合併）時，攤平後原文裡就有的行不算你寫的字、仍在你本文裡的原文不算刪掉
    out = []
    more = more - collections.Counter(_pa._marks_off(mine[i]) for i in sure)   # sure 的行一律送，名額先扣掉，不讓前面機器畫的同字行用走
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            continue
        new = []
        for i, l in enumerate(mine[b1:b2], b1):
            k = _pa._marks_off(l)
            if i not in sure and more[k] > 0:
                more[k] -= 1
            elif i not in sure and _in_flat(l, flat):
                continue
            new.append(l)
        new = new if any(l.strip() for l in new) else []
        if op == "replace" and new and difflib.SequenceMatcher(None, "".join(mach[a1:a2]), "".join(new)).ratio() < 0.4:
            gone = [l.strip() for l in mach[a1:a2] if l.strip() and not _in_flat(l, mflat)]   # 不像改寫＝刪掉原文＋另寫新話：分開列
            if gone:
                out += ["（刪掉原文：%s）" % "／".join(x[:80] for x in gone[:5]), ""]
            op = "insert"
        if op in ("insert", "replace") and new:
            ctx = next((x for x in reversed(mach[:a1]) if x.strip()), "") if op == "insert" else "、".join(x for x in mach[a1:a2] if x.strip())
            if ctx.strip():
                out.append("> %s%s" % ("原文：" if op == "replace" else "", ctx.strip()[:120]))
            out += new
            out.append("")
        elif op == "delete" or (op == "replace" and not new):
            gone = [l.strip() for l in mach[a1:a2] if l.strip() and not _in_flat(l, mflat)]
            if gone:
                out += ["（刪掉原文：%s）" % "／".join(x[:80] for x in gone[:5]), ""]
    said = "\n".join(out).strip()
    return said   # ""＝比得出、你沒寫任何字（全是機器版本差：中心轉寫、六類換名、重排）；None 只留給比不出
