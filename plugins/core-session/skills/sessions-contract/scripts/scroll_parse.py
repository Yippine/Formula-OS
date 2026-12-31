#!/usr/bin/env python3
"""scroll_parse.py — 卷軸解析與單位分類（I44 P4 自 scroll.py 逐字搬出）：標頭對位、FffdHeal、parse、改動判定、提問／同意／AckUpto 口令。"""
import contextlib
import datetime
import difflib
import importlib.util
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402
import drive_link  # noqa: E402
import scroll_model as _m  # noqa: E402
import scroll_ingest as _in  # noqa: E402
import scroll_refs as _rf  # noqa: E402
import scroll_rank as _rk  # noqa: E402  I46 排序帳本（讀 rank）


# ---------------------------------------------------------------- consume（/session-reply）

def _hdr_hit(m, e):
    """標頭對單位：新式比 uid；舊式（無 uid）只對整檔單位比路徑。"""
    if m.group("uid"):
        return m.group("uid") == e.get("uid")
    return not e.get("item") and m.group("path") == e["path"]


# 261030 雙中心 Feed 流 148：目錄列不再帶 📍 記號 → 機器列改以形狀認：表頭「| Priority | Card |」、資料列「| 分數 | 卡名 | ACS id |」
# （第三格＝ACS id 的表格只有中心目錄會產，使用者自己寫的表格不受影響）；舊版「| 📍」列仍認
TOC_ROW = r"\|\s*精力（小時）\s*\|.*|\|\s*本(?:週|月|年)\s*\|\s*(?:[\d.]+|—)\s*\|.*|\|\s*(?:個人|公司|合計|[a-z][\w-]*)(?:（本中心）)?\s*\|\s*[\d.]+(?:／[\d.]+(?:（\d+%）)?)?\s*\|.*|\|\s*📍.*|\|\s*Priority\s*\|\s*Card\s*\|.*|\|\s*(?:\d{1,3}|—)\s*\|[^|\n]*\|\s*\d{6}(?:-\d{6})?-[\w-]+\s*\|.*"   # 舊式 ACS id 無時分秒（260729-github-…）也算機器列
LEAD_RE = re.compile(r"^\s*(?:#\s*(?:卡片：|各卡最新進度).*|##\s*(?:精力（小時）|卡片)\s*|-\s*📍.*|（每卡一[行列][：；，].*|（精力[：・].*|（行數上限.*|（另藏.*|（省略的待裁.*|" + TOC_ROW + r"|\|(?:\s*-{3,}\s*\|)+)\s*$")   # 含 261029 表格目錄（| 📍 列）   # 中心卷軸區首
GHOST_LINK_RE = re.compile(r"\]\([^)\s]*#L\d+\)\s*$")

FFFD_RUN_RE = re.compile(_store.FFFD + "+")
HEAL_CTX = 12


def heal_fffd(text, refs):
    """text 內每段 U+FFFD 連續段：取前後最多 HEAL_CTX 字（不含其他亂碼）當錨，在 refs（機器原文）中找唯一對應的 1–2 字換回；
    找不到或不唯一 → 原樣保留（不猜）。→ (修好的文字, 修了幾段)。"""
    if not text or _store.FFFD not in text:
        return text, 0
    refs = [r for r in (refs or []) if r]
    if not refs:
        return text, 0
    runs = list(FFFD_RUN_RE.finditer(text))
    out, fixed = text, 0
    for m in reversed(runs):
        s, e = m.span()
        hit = None
        for same_line in (False, True):
            left, right = out[max(0, s - HEAL_CTX):s], out[e:e + HEAL_CTX]
            left, right = left.rsplit(_store.FFFD, 1)[-1], right.split(_store.FFFD, 1)[0]
            if same_line:
                left, right = left.rsplit("\n", 1)[-1], right.split("\n", 1)[0]
            if len(left) + len(right) < 4:
                continue
            pat = re.compile(re.escape(left) + r"([^\n%s]{1,%d})" % (_store.FFFD, max(1, (e - s + 1) // 2)) + re.escape(right))
            found = {x.group(1) for r in refs for x in pat.finditer(r)}
            if len(found) == 1:
                hit = found.pop()
                break
        if hit is not None:
            out = out[:s] + hit + out[e:]
            fixed += 1
    return out, fixed


def _heal_refs(entry, ledger_dir):
    refs = []
    for fn in (_m.render_body, raw_body):
        try:
            r = fn(entry, ledger_dir)
        except Exception:  # noqa: BLE001
            r = None
        if r:
            refs.append(r)
    return refs


def parse(text, entries, ghosts=None, live=None, ledger_dir=None):
    """→ (preface, [(entry, body, how, 標頭行)], unplaced[entry])；how∈{exact, by_order}。
    新式標頭以 uid 全文精確比對（位置不限）；舊式依 seq 順序往後找路徑；對不上的單位以 --- 後首行依單位序對回，數量不符 → 併入前一單位。
    GhostGuard：標頭對到「已不在正本」的單位（已送出／已移出，常見於編輯器舊 buffer 強制覆蓋帶回）、
    同一 uid 的第二個標頭、或舊式 [`路徑`](…#L行) 對不到單位 → 殘標頭：當切節邊界（其下文字不混進前一單位、不復活成新單位），
    整塊略過、下次重寫即消失；ghosts（list）收 (uid|路徑, 本文)。live＝正本全部 uid（預設＝entries）；機器原文本來就有的同字行不算。"""
    lines = text.split("\n")
    ents = _rk.ranked(entries)   # I46：閱讀面序＝rank
    anchor, used = {}, set()
    hdrs = [(i, m) for i in range(len(lines)) for m in [_m.match_head(lines, i)] if m]
    span = {i: m.span for i, m in hdrs}
    by_uid, amap = __import__("scroll_head_pick").head_index(hdrs, entries, ledger_dir)   # HeadOwnFirst（i28 S10）
    for e in ents:
        i = by_uid.get(e.get("uid"))
        if i is not None and i not in used:
            anchor[e["seq"]] = (i, "exact")
            used.add(i)
    pos = 0
    for e in ents:
        if e["seq"] in anchor:
            pos = max(pos, anchor[e["seq"]][0] + 1)
            continue
        for i, m in hdrs:
            if i >= pos and i not in used and not m.group("uid") and _hdr_hit(m, e):
                anchor[e["seq"]] = (i, "exact")
                used.add(i)
                pos = i + 1
                break
    live = set(live) if live is not None else {e.get("uid") for e in entries}
    ghost_at = {}
    for i, m in hdrs:
        if i in used:
            continue
        u = amap.get(m.group("uid"), m.group("uid"))
        if u and _m.ACS_ID_RE.match(u) and (u not in live or by_uid.get(u) != i):
            ghost_at[i] = u
        elif not u and GHOST_LINK_RE.search(lines[i]):
            ghost_at[i] = m.group("path")
    if ghost_at and ledger_dir is not None:   # 機器原文裡本來就有的同字行（plain 引用他單位標頭）不算殘標頭
        mach = set()
        for e in entries:
            try:
                mach |= {l.strip() for l in _m.render_body(e, ledger_dir).split("\n") if l.strip()}
            except Exception:  # noqa: BLE001
                pass
        ghost_at = {i: g for i, g in ghost_at.items() if lines[i].strip() not in mach}
    used |= set(ghost_at)
    # 依單位序對回：相鄰錨點之間的未錨定單位，以「--- 後第一個非空行」當標頭
    order = [e for e in ents]
    k = 0
    while k < len(order):
        if order[k]["seq"] in anchor:
            k += 1
            continue
        j = k
        while j < len(order) and order[j]["seq"] not in anchor:
            j += 1
        gap = order[k:j]
        lo = anchor[order[k - 1]["seq"]][0] + 1 if k > 0 else 0
        hi = anchor[order[j]["seq"]][0] if j < len(order) else len(lines)
        cands, after_sep = [], False
        for i in range(lo, hi):
            if _m.SEP_RE.match(lines[i]):
                after_sep = True
            elif lines[i].strip():
                if after_sep and i not in used:
                    cands.append(i)
                after_sep = False
        if len(cands) == len(gap):
            for e, i in zip(gap, cands):
                anchor[e["seq"]] = (i, "by_order")
        k = j
    placed = sorted(((i, how, e) for e in ents for (i, how) in [anchor.get(e["seq"], (None, None))] if i is not None),
                    key=lambda x: x[0])

    def strip_tail(block):
        k = len(block)   # 尾端機器區首（下一單位前的目錄／卡片標題）不屬本節：連同其間空行與分隔線剝掉
        while k and (not block[k - 1].strip() or _m.SEP_RE.match(block[k - 1]) or LEAD_RE.match(block[k - 1])):
            k -= 1
        if any(LEAD_RE.match(l) for l in block[k:]):
            block = block[:k]
        while block and not block[-1].strip():
            block.pop()
        if block and _m.SEP_RE.match(block[-1]):
            block.pop()
        while block and not block[-1].strip():
            block.pop()
        while block and not block[0].strip():
            block.pop(0)
        return "\n".join(block)

    bounds = sorted([x[0] for x in placed] + list(ghost_at))
    nxt = {b_: (bounds[k + 1] if k + 1 < len(bounds) else len(lines)) for k, b_ in enumerate(bounds)}
    first = bounds[0] if bounds else len(lines)
    preface = lead_strip(toc_strip(strip_tail(lines[:first])), entries)
    secs = []
    for i, how, e in placed:
        k = span.get(i, 1)
        body = strip_tail(lines[i + k:nxt[i]])
        if _store.FFFD in body and ledger_dir is not None:   # FffdHeal：亂碼段以機器原文換回，不算使用者改字
            body = heal_fffd(body, _heal_refs(e, ledger_dir))[0]
        secs.append((e, body, how, "\n".join(lines[i:i + k])))   # 標頭原文
    found = [(ghost_at[i], strip_tail(lines[i + span.get(i, 1):nxt[i]])) for i in sorted(ghost_at)]
    if ghosts is not None:
        ghosts += found
    if found and ledger_dir is not None:
        preface = ghost_rescue(preface, found, ledger_dir)
    unplaced = [e for e in ents if e["seq"] not in anchor]
    return preface, secs, unplaced


TOC_BLOCK_HEAD_RE = re.compile(r"^\s*#\s*各卡最新進度\s*$")


def lead_strip(preface, entries):
    """MachineLeadGuard（261106 交辦 238，個人中心 913–919：版首新增行不在 LEAD_RE 白名單 → 整張目錄被當成你的總回覆送出 7 則雜訊）：
    總回覆區裡逐字等於正本記錄的機器區首（entries 的 hub_lead）的行一律剔除——機器寫的版首不靠字樣白名單辨識，以「寫出去的原文」比對。"""
    if not preface or not preface.strip():
        return preface
    mach = {l.strip() for e in entries or () for l in str(e.get("hub_lead") or "").splitlines() if l.strip()}
    if not mach:
        return preface
    out = [l for l in preface.split("\n") if not (l.strip() and (l.strip() in mach or _m.SEP_RE.match(l)))]
    if not any(l.strip() for l in out):
        return ""
    return "\n".join(out).strip("\n")


def toc_strip(preface):
    """TocOnce（版首目錄每次中心重寫就多疊一份）：總回覆區裡機器產生的整張目錄（標題到分隔線，中間只有說明行與表格）
    一律不算你的字——目錄恆由正本重產一份。目錄區塊中間夾了你寫的別種行 → 整塊保留（Preserve）。"""
    if not preface or "各卡最新進度" not in preface:
        return preface
    lines, out, i = preface.split("\n"), [], 0
    while i < len(lines):
        if TOC_BLOCK_HEAD_RE.match(lines[i]):
            j = i + 1
            while j < len(lines) and not _m.SEP_RE.match(lines[j]) and not TOC_BLOCK_HEAD_RE.match(lines[j]):
                j += 1
            body = lines[i + 1:j]
            if all(not l.strip() or l.lstrip().startswith(("|", "## 精力（小時）", "## 卡片", "待精力帳本", "（每卡", "（精力", "（行數上限", "（另藏", "（省略的待裁", "- 📍")) for l in body):
                i = j + 1 if j < len(lines) and _m.SEP_RE.match(lines[j]) else j
                continue
        out.append(lines[i])
        i += 1
    return "\n".join(out).strip("\n")


GHOST_RESCUE_HEAD = "（單位 %s 已送出後你又寫的字，尚未送出，下次 /session-reply 一併送）"


def ghost_rescue(preface, found, ledger_dir):
    """GhostRescue（已送單位下又打的字隨殘標頭整塊消失）：送出當下沒見過的行 → 移到卷軸最上（總回覆），不丟字。
    只收帶 b 的新帳（舊帳分不出新字）；已在 preface 的不重收。"""
    import scroll_hub
    known = scroll_hub.sent_shown(ledger_dir)
    have = {l.strip() for l in (preface or "").split("\n")}
    out = []
    for uid, body in found:
        if uid not in known:
            continue
        new = __import__("scroll_facts").not_in_source([l.strip() for l in (body or "").split("\n")   # LayoutBlind（i17 E）：AI 原文換行重排的殘字不算你的新字
               if l.strip() and l.strip() not in have and not LAYOUT_SKIP_RE.match(l.strip())
               and scroll_hub._line_hash(l.strip())[1:] not in known[uid]], uid, ledger_dir, _marks_off)
        if new:
            out.append((GHOST_RESCUE_HEAD % uid) + "\n" + "\n".join(new))
            have |= set(new)
    return "\n\n".join(x for x in [(preface or "").strip()] + out if x) if out else preface


LAYOUT_SKIP_RE = re.compile(r"^(?:\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?"   # 表格分隔列（含編輯器補齊的 ---- 寬度）
                            r"|\*\*[🔴🏠📚📋][^*]*\*\*"                              # hub 卷軸分區標題（機器產生）
                            r"|>\s*📇.*"                                              # hub 卡片狀態行（開窗中等機器狀態會變）
                            r"|#\s*(?:卡片：|各卡最新進度).*|##\s*(?:精力（小時）|卡片)\s*|-\s*📍.*"                  # hub 卡區首標題／各卡最新進度目錄（機器產生）
                            r"|（每卡一[行列][：；，].*|（精力[：・].*|（行數上限.*|（另藏.*|（省略的待裁.*|" + TOC_ROW +                          # hub 目錄說明行／表格目錄列
                            r"|`?\.?ai-core/sessions/\S+\.md`?|（已被第\s*\S+\s*輪取代[^）]*）|⤷ 已被 `[^`]+` 取代"   # SupersedeMark 提示行（i144：機器註記不算你的字）；單獨一行的 turn 路徑（標頭殘段）；StaleMark 機器註記（i17：不算你的字）
                            r")$")


def substance(text):
    """LayoutBlind：只留實質文字——去空白／換行、表格補齊、分隔線、機器狀態行、標頭殘段；項目重排不算（行排序後比）。"""
    out = []
    for l in (text or "").splitlines():
        s = l.strip()
        if not s or _m.SEP_RE.match(s) or LAYOUT_SKIP_RE.match(s):
            continue
        out.append(_marks_off(s))
    return "\n".join(sorted(x for x in out if x))


LINK_RE = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")
ESC_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|<>~])")
BULLET_RE = re.compile(r"^(?:[-*+]|\d+[.)])(?=\s|$)")


def _unmarked(s):
    """去項目符號、markdown 跳脫與顯示層類名／完整編號，連結外殼還在（scroll_unsent 從這一份抓網址：與 _marks_off 剝掉的連結逐一相同）。"""
    hk = __import__("hub_kinds")   # FullIdLaw／SixLabelLaw 顯示層（i17 G／A11）：Q081.2＝Q2、📌 要你做＝📌 待辦，不算你改字
    return hk.FULLID_RE.sub(r"\1\2\3", BULLET_RE.sub("", ESC_RE.sub(r"\1", hk.six_labels(s.strip()))))


def _marks_off(s):
    """LayoutBlind 擴充：_unmarked 再去連結外殼 [x](y)→x、反引號、粗體 ** 與全部空白（連結↔反引號路徑互換＝同字）。"""
    return re.sub(r"\s+", "", LINK_RE.sub(r"\1", _unmarked(s)).replace("`", "").replace("**", ""))


def substance_flat(text):
    """LayoutBlind 第二判準：整段攤平成一串（項目符號後換行、粗體標籤「**背景**：」後換段／空白、行內折行都不算改字）。"""
    out = []
    for l in (text or "").splitlines():
        s = l.strip()
        if not s or _m.SEP_RE.match(s) or LAYOUT_SKIP_RE.match(s):
            continue
        out.append(_marks_off(s))
    return "".join(out)


def _acks(entry):
    return _m.ACK if entry.get("group") == "待批" else _m.CONSENT


PROGRESS_RE = re.compile(r"^\s*進度：")
H1_RE = re.compile(r"^\s*#\s+(.*?)\s*$")


def raw_body(entry, ledger_dir):
    """RawBase 本體在 scroll_said。"""
    return __import__("scroll_said").raw_body(entry, ledger_dir)


def substance_core(text):
    """LayoutBlind 第三判準的攤平：substance_flat 再略過機器進度行與 H1 標題（新版重繪會加 H1、把進度行移到標題前）；
    粗體 ** 與連結外殼已由 _marks_off 去掉。"""
    out = []
    for l in (text or "").splitlines():
        s = l.strip()
        if not s or _m.SEP_RE.match(s) or LAYOUT_SKIP_RE.match(s) or PROGRESS_RE.match(s) or H1_RE.match(s):
            continue
        out.append(_marks_off(s))
    return "".join(out)


@drive_link.compare_drawn
def classify(entry, body, ledger_dir):
    nb = _m.norm(body)
    if not nb:   # 機器本來就只給標頭（HeaderOnly）＝沒動，不算清空同意；有本文被你清空才是 deleted（已閱）
        return "unchanged" if entry.get("body_sha") == _m.sha(_m.norm("")) else "deleted"
    acks = _acks(entry)
    if nb.strip().lower() in acks:
        return "ack"
    if nb.strip() in _m.HIDE and entry.get("group") != "待批":
        return "hide"
    if entry.get("body_sha") and _m.sha(nb) == entry["body_sha"]:
        return "unchanged"
    try:   # 只有排版差異（編輯器重排、表格補齊、機器狀態行變動）＝未改
        mach, raw = _m.render_body(entry, ledger_dir), raw_body(entry, ledger_dir)
        if __import__("scroll_said_rows").picked(nb, mach, None if _m.sha(_m.norm(mach)) == entry.get("body_sha") else raw):   # LonePick：只多一行「2.」＝你選了第 2 項
            return "reply"
        if substance(nb) == substance(mach) or substance_flat(nb) == substance_flat(mach):
            return "unchanged"
        # 第三判準（261105 I37 追加）：你的本文是舊版重繪（≈原檔排版）而新版重繪改了版面（加 H1、拆粗體、路徑包連結、標點後斷行）
        # → 與原始 plain 本文或新版重繪的「核心攤平」相等＝未改
        if (core := substance_core(nb)) and core in (substance_core(mach), substance_core(raw)):   # raw 讀不到＝空字，不會相等
            return "unchanged"
        # SourceDrift（261106 交辦 238 補，795 原檔 frontmatter 被改壞，重繪多出 ---／title 行 → 未動的 795/S 被當成你的回覆整段送出）：
        # 卷軸本文比機器重繪多出來的行全都逐字出自原檔（含 frontmatter）＝版本漂移，不是你寫的字
        if drift_only(nb, mach, entry, ledger_dir):
            return "unchanged"
    except Exception:  # noqa: BLE001
        pass
    try:   # 原文＋只加「閱／已閱」＝已閱
        mach = _m.norm(_m.render_body(entry, ledger_dir))
        if _m.sha(mach) == entry.get("body_sha"):
            added = [l[2:] for l in difflib.ndiff(mach.splitlines(), nb.splitlines()) if l.startswith("+ ")]
            removed = [l for l in difflib.ndiff(mach.splitlines(), nb.splitlines()) if l.startswith("- ")]
            if not removed and added and all(a.strip().lower() in acks for a in added if a.strip()):
                return "ack"
            if (not removed and added and entry.get("group") != "待批"
                    and all(a.strip() in _m.HIDE for a in added if a.strip()) and any(a.strip() for a in added)):
                return "hide"
    except Exception:  # noqa: BLE001
        pass
    return "reply"


FM_LINE_RE = re.compile(r"^(?:-{3,}|[a-z_]+:\s.*|[a-z_]+:)$")


def drift_only(nb, mach, entry, ledger_dir):
    """沒有任何你新寫的字：卷軸本文每一行都出自機器重繪或單位原檔（整檔含 frontmatter），且相對重繪少掉的行只有
    frontmatter 樣式行（原檔 frontmatter 壞掉、重繪多出 ---／title:／tags: 的漂移）→ True。少掉一般內容行（可能是你刪的）→ False。"""
    try:
        src = _m.abs_of(_m._entry_dir(entry, ledger_dir), entry["path"]).read_text(encoding="utf-8")
    except (OSError, KeyError, TypeError):
        return False
    src = drive_link.redact(src, entry.get("dead_links"))
    have = {_marks_off(l.strip()) for l in _m.norm(mach).splitlines() if l.strip()}
    pool = {_marks_off(l.strip()) for l in src.splitlines() if l.strip()}
    flat = _marks_off(src.replace("\n", " "))
    mine = {_marks_off(l.strip()) for l in nb.splitlines() if l.strip()}
    if any(a and a not in have and a not in pool and a not in flat for a in mine):
        return False   # 有原檔與重繪都沒有的字＝你寫的
    gone = [l.strip() for l in _m.norm(mach).splitlines() if l.strip() and _marks_off(l.strip()) not in mine]
    return all(FM_LINE_RE.match(g) for g in gone) and not __import__("scroll_said").copies(entry, nb, ledger_dir)   # i50：照抄原文當答案＝你的字


@drive_link.compare_drawn
def ask_hint(entry, body, ledger_dir):
    """AskExplain：標頭後獨立一行「?」＝請講白話／補背景；「? 原文行」＝請解釋那一行 → writer turn 提示字樣。"""
    try:
        mach = {_marks_off(l) for l in _m.norm(_m.render_body(entry, ledger_dir)).splitlines() if l.strip()}
    except Exception:  # noqa: BLE001
        mach = set()
    lines = [l.strip() for l in (body or "").splitlines()]
    out = []
    if any(l in ("?", "？") for l in lines):
        out.append("請把這塊講白話、補背景上下文")
    asked = [l[1:].strip() for l in lines if l.startswith(_in.ASK_LEAD) and len(l) > 1 and _marks_off(l[1:]) in mach]
    if asked:
        out.append("請白話解釋標「?」的原文行：" + "／".join(asked[:3]))
    return "（%s）" % "；".join(out) if out else ""


def _render_raw(entry, ledger_dir):
    """引擎缺席時的渲染（_render_file_src 退回原文）；供 said_baseline 比對用。"""
    m = sys.modules[_m.readable.__module__]   # I44 P4：引擎快取 _RD 住在 readable 所在模組（拆檔後不在本模組）
    old, m._RD = m._RD, False
    try:
        return _m.render_body(entry, ledger_dir)
    finally:
        m._RD = old


def said_baseline(entry, mine, ledger_dir):
    return __import__("scroll_said").said_baseline(entry, mine, ledger_dir)


@drive_link.compare_drawn
def user_said(entry, body, ledger_dir):
    """SaidOnly 本體在 scroll_said（DrawnBase）。"""
    return __import__("scroll_said").user_said(entry, body, ledger_dir)


@drive_link.compare_drawn
def is_ask(entry, body, ledger_dir):
    """AskMark（D414.1）：單位本文有你加的行（AI 原文沒有）以「？」／「?」開頭 → 提問。原文本來就有的 ? 行不算。"""
    try:
        mach = {l.strip() for l in _m.norm(_m.render_body(entry, ledger_dir)).splitlines()}
    except Exception:  # noqa: BLE001
        mach = set()
    return any(l.strip().startswith(_in.ASK_LEAD) and l.strip() not in mach and not consent_line(l.strip()[1:])
               for l in (body or "").splitlines())


CONSENT_WORD_RE = re.compile(r"已閱|沒問題|靜默同意|無意見|(?<!不)同意")
TURN_WORD_RE = re.compile(r"但|可是|不過|除非")   # 「? 解釋已閱 但…」還有話要說，不是單純表態
QUESTION_WORD_RE = re.compile(r"[?？]|嗎|什麼|為什麼|怎麼|是否|哪")
ASK_CONSENT_RE = re.compile(r"(?:[?？]\s*(?:的\s*)?(?:item\s*)?(?:block|塊)|提問塊|[?？]\s*(?:解釋|說明|回答)|[?？]\s*的).{0,60}?"
                            r"(?:靜默同意|已閱|沒問題|同意)|(?:靜默同意|已閱|沒問題)")


def consent_line(rest):
    """AskConsent（261106 交辦 237）：「?」開頭但內容是表態（已閱／沒問題／靜默同意）、
    沒有任何疑問字 → 不是提問，是對先前提問答覆的認可。"""
    return bool(CONSENT_WORD_RE.search(rest or "")) and not QUESTION_WORD_RE.search(rest or "") and not TURN_WORD_RE.search(rest or "")


def ask_consent_hits(said, waiting, ledger_dir, bodies_now):
    """AskConsent：你在總回覆或任一塊寫「靜默同意／已閱／沒問題」——
    ① 該行點到某個等答塊（uid／scroll 指標／路徑）→ 該塊已閱；
    ② 泛指「前面的 ? 塊」「? 解釋已閱」→ 已答過（塊內有「答：」或「已答」）的等答塊全部已閱。→ [entry]。"""
    hits, lines = [], [l for l in (said or "").splitlines() if CONSENT_WORD_RE.search(l)]
    if not lines:
        return hits
    generic = any(ASK_CONSENT_RE.search(l) and re.search(r"[?？]|提問", l) for l in lines)
    for e in waiting:
        r = _rf._unit_range(e) or (None, None)
        keys = {e["uid"], e.get("alias") or "", e.get("path") or "", sv.uid_pointer(e["uid"]),
                sv.uid_pointer(e.get("alias") or "")}
        if r[0] is not None and e.get("item"):
            keys.add("%03d/%s" % (r[0], e["item"]))
        named = any(k and k.strip(" |/") and k in l for k in keys for l in lines)
        body = bodies_now.get(e["uid"]) or ""
        answered = bool(re.search(r"^\s*(?:答：|（?已答)", body, re.M))
        if named or (generic and answered):
            hits.append(e)
    return hits


ANSWERED_RE = re.compile(r"^\s*(?:答：|（?已答)", re.M)


def _ack_over_sha(base_sha, body):
    """提問塊（提問時本文 sha＝base_sha）上只加「閱／已閱／y／可／同意／ok」行 → 已閱（答完標即清）；本文只剩這類字亦同。
    AnsweredSeen：收 CONSENT 全集，不只 ACK。"""
    nb = _m.norm(body)
    if nb in _m.CONSENT:
        return True
    lines = nb.splitlines()
    rest = [l for l in lines if l.strip() not in _m.CONSENT]
    return len(rest) < len(lines) and _m.sha(_m.norm("\n".join(rest))) == base_sha


def _quote(text):
    return "\n".join(("> " + l) if l.strip() else ">" for l in text.split("\n"))


def _pending_resolved(pid, text):   # I44 P4：原與 :273 的 _resolved(path) 同名、執行期覆蓋前者（rel_of 後援路徑因此 TypeError），改名
    from accept_extra import on_hold, own_text   # 「D5.1 可 但先備份」（含分兩行寫）還沒定案，待批留著
    return any(not on_hold(own_text(text[m.start(1):], pid))
               for m in re.finditer(r"%s\s*[=:：]?\s*((?:y|yes|ok|accept|同意|可)(?![A-Za-z]))" % re.escape(pid), text or "", re.I))


def pending_src_uid(p, acs_dir):
    """pending_y 一筆 → 來源 plain 決策項 uid（`{acs}/{turn}/D1`）；查無 → None。"""
    e = {"group": "待批", "id": p.get("id"), "path": p.get("src") or "", "acs": Path(acs_dir).name}
    return _m.alias_of(e, acs_dir) if e["path"] else None


def pending_replied_src(reply, acs_dir):
    """PendingReplied：
    待批以來源 plain 決策項顯示（PendingAsPlain），你回覆那一塊（不論標頭是 plain 單位或待批單位）＝已回應待批 →
    移出 pending_y、不再以同一標頭重列；回覆原話照常轉開發端，非 y 由開發端判讀（不當作同意，需要時開發端重新提出）。
    → 本次有回覆的單位 uid（含 alias）集合。"""
    out = set()
    for e in reply:
        out.add(e["uid"])
        a = e.get("alias") or _m.alias_of(e, acs_dir)
        if a:
            out.add(a)
    return out


def ack_upto(line):
    """AckUpto 口令行 → turn 上限 N；非口令 → None。NFKC（全形數字皆可）；須帶 以下／以前／之前（「270 閱」不算；≤／<= 符號寫法不收）。"""
    s = unicodedata.normalize("NFKC", line or "").strip()
    s = re.sub(r"^(?:>\s*)+", "", s).strip().strip("`").strip()
    for rx in _m.ACK_UPTO_RES:
        m = rx.match(s)
        if m:
            return int(m.group("n"))
    return None


def _card_ack(line, cards):
    """中心卷軸「{卡名} 270 以下閱」→ (卡名, N)；不帶卡名 → (None, N)；非口令 → (None, None)。卡名長者先比（防前綴撞名）。"""
    n = ack_upto(line)
    if n is not None:
        return None, n
    s = unicodedata.normalize("NFKC", line or "").strip()
    s = re.sub(r"^(?:>\s*)+", "", s).strip().strip("`").strip()
    for c in sorted(cards, key=len, reverse=True):
        cn = unicodedata.normalize("NFKC", c)
        if s.lower().startswith(cn.lower()):
            n = ack_upto(s[len(cn):].lstrip(" ：:｜|，,"))
            if n is not None:
                return c, n
    return None, None


_ACK_SRC = {}


def ack_unit(e, ledger_dir):
    """AckUpto 認卡（i28 S9，A2 報告 R2）：v2 中心轉寫單位（item 帶 `<!-- src: 子卡 | 輪 | item -->`）→ (子卡卡名, 子 acs, 子卡輪號)，
    「{卡} N 以下閱」與卡節內口令比的是來源子卡的輪號（各 ACS 編號互不相干）；子卡 raw → (hub.card, acs, None＝照單位自己的輪)；中心自己 → None。"""
    hb = e.get("hub") or {}
    if hb.get("card"):
        return hb["card"], e.get("acs"), None
    if not e.get("item") or e.get("group") == "待批" or ledger_dir is None:
        return None
    try:
        import scroll_src
        f = _m.abs_of(_m._entry_dir(e, Path(ledger_dir)), e.get("path") or "")
        key = (str(ledger_dir), e["uid"], str(f), f.stat().st_mtime_ns)
    except (OSError, KeyError, TypeError, ValueError):
        return None
    if key not in _ACK_SRC:
        src = None
        try:
            src = scroll_src.item_src(e, Path(ledger_dir))
        except Exception:  # noqa: BLE001
            pass
        hit = None
        if src and src[0] != e.get("acs"):
            try:
                hit = sv.find_card_by_acs(sv.cards_data(__import__("argparse").Namespace(cards=None)), src[0])[1]
            except Exception:  # noqa: BLE001
                hit = None
            hit = (hit or src[0], src[0], src[1])
        _ACK_SRC[key] = hit
    return _ACK_SRC[key]


def ack_card(e, ledger_dir):
    """口令分卡用的卡名（中心自己＝""）。"""
    u = ack_unit(e, ledger_dir)
    return u[0] if u else ""


def _ack_alias(data, ledger_dir):
    """口令前綴 → 卡名：卡名、子 ACS 全名、ACS 去日期的 slug 皆可（D316.2：寫清楚 acs）；中心轉寫單位依來源子卡（i28 S9）。"""
    alias = {}
    for e in data.get("entries") or []:
        u = ack_unit(e, ledger_dir) if (e.get("hub") or data.get("hub")) else None
        if not u:
            continue
        alias[u[0]] = u[0]
        if u[1]:
            alias[u[1]] = u[0]
            alias.setdefault(_m.ACS_ID_RE.sub("", u[1]), u[0])
    return alias


def _ack_scopes(lines, hits, data, ledger_dir=None):
    """中心卷軸口令分卡（D316.2）：→ {卡名|"": N}；卡名＝口令所帶卡名，否則口令所在節的卡（中心自己的節／總回覆區＝""）。"""
    by_uid = {e["uid"]: e for e in data.get("entries") or []}
    amap = _m.alias_map(data.get("entries") or [])
    by_path = {}
    for e in data.get("entries") or []:
        by_path.setdefault(e.get("path"), e)
    owner, cur = {}, ""
    hit_at = {i: (c, n) for i, c, n in hits}
    for i, l in enumerate(lines):
        if i in hit_at:
            owner[i] = cur
            continue
        m = _m.match_head(lines, i)
        if m:
            u = m.group("uid")
            e = by_uid.get(amap.get(u, u)) if u else by_path.get(m.group("path"))
            if e is not None:
                cur = ack_card(e, ledger_dir)
    scopes = {}
    for i, (c, n) in hit_at.items():
        k = c if c is not None else owner.get(i, "")
        scopes[k] = max(n, scopes.get(k, n))
    return scopes


def _strip_ack_cmds(text, data, ledger_dir):
    """閱讀面裡使用者寫的 AckUpto 口令行 → (去掉口令行的文字, N 最大值|None, [口令原文], 分卡範圍|None)；機器渲染本文裡原有的同字行不算（防原文誤中）。
    分卡範圍只在中心卷軸（有 entry.hub）產生，一般卷軸＝None（全卷軸生效）。"""
    lines = (text or "").split("\n")
    alias = _ack_alias(data, ledger_dir)
    is_hub = bool(alias) or bool(data.get("hub"))
    hits3 = [(i, alias.get(c, c), n) for i, l in enumerate(lines)
             for c, n in [_card_ack(l, list(alias)) if is_hub else (None, ack_upto(l))] if n is not None]
    hits = [(i, n) for i, _c, n in hits3]
    if not hits:
        return text, None, [], None
    mach = set()
    for e in data.get("entries") or []:
        if e.get("rendered"):
            try:
                mach |= {l.strip() for l in _m.render_body(e, ledger_dir).split("\n") if l.strip()}
            except Exception:  # noqa: BLE001 — 原檔缺失不擋口令
                pass
    hits3 = [h for h in hits3 if lines[h[0]].strip() not in mach]
    if not hits3:
        return text, None, [], None
    drop = {i for i, _c, _n in hits3}
    scopes = _ack_scopes(lines, hits3, data, ledger_dir) if is_hub else None
    return ("\n".join(l for i, l in enumerate(lines) if i not in drop), max(n for _i, _c, n in hits3),
            [lines[i].strip() for i in sorted(drop)], scopes)
