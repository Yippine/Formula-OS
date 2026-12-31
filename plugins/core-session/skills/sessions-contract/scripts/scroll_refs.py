#!/usr/bin/env python3
"""scroll_refs.py — 已回／已裁／已刪判定與重產（I44 P4 自 scroll.py 逐字搬出）：ReplyRef、DecidedOut、DeletedOut／StaleBase、prune、render／rebuild／tail。"""
import contextlib
import datetime
import difflib
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import sys
import turn_verdicts as _tv
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402
import scroll_model as _m  # noqa: E402
import scroll_state as _st  # noqa: E402  I45 狀態帳讀寫入口
import scroll_rank as _rk  # noqa: E402  I46 排序帳本（讀 rank）
import scroll_flush as _fl, scroll_decided as _dc  # noqa: E402  DecidedAskOut（261112）


# ---------------------------------------------------------------- ReplyRef／DecidedOut（261028 D389.1）

def _unit_range(e):
    """單位所屬 turn 範圍 (a, b)：路徑檔名是 turn 檔才有；附帶報告／其他 → None。"""
    p = e.get("path") or ""
    m = sv.TURN_NAME_RE.match(os.path.basename(p))
    if not m or not ("/turns/" in p or p.startswith("turns/")):   # 報告檔名也可能數字開頭（261027-r02-…），不在 turns/ 下不算 turn
        return None
    return int(m.group("a")), int(m.group("b") or m.group("a"))


def _user_reply_files(acs_dir):
    """→ [(idx, Path)]：本 ACS 使用者回覆檔＝writer-main／writer-{本 ACS}／舊名 writer-discuss（含中心討論端轉來的使用者原話）
    ∪ 各端 user turn（貼路徑＋回覆的原始輸入）。首行 ⟨develop|…⟩／⟨callback|…⟩／⟨{他 ACS}|…⟩ 或含「非使用者原話」＝子端回報，不算。"""
    acs_dir = Path(acs_dir)
    acs = acs_dir.name
    kinds = {"writer-main", "writer-discuss", "writer-%s" % acs, "user"}
    t = acs_dir / "turns"
    files = sorted(list(t.glob("*.md")) + list(t.glob("*/*.md")), key=sv.turn_key) if t.is_dir() else []   # TurnNumLaw：數字序
    out = []
    for f in files:
        m = sv.TURN_NAME_RE.match(f.name)
        if not m or m.group("plain") or (m.group("kind") or "") not in kinds:
            continue
        if m.group("kind") != "user":
            try:
                head = f.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
            except OSError:
                continue
            hm = _m.REPORT_HEAD_RE.match(head.strip())
            tag = hm.group("tag").strip() if hm else ""
            if "非使用者原話" in head or tag in ("develop", "callback") or (_m.ACS_ID_RE.match(tag) and tag != acs):
                continue
        out.append((int(m.group("a")), f))
    return out


def reply_refs(acs_dir):
    """ReplyRef：使用者回覆檔引用到的 turn → [(acs, a, b, 來源 rel)]。只認兩種寫法，不猜語意：
    ① 行首（去掉 > 引用符）貼 turn 檔路徑（.ai-core/sessions/{acs}/turns/…、turns/…、或單檔名；含 sessions/{X}/ → X 的單位）；
    ② 「(針對 turn N …)」標記（中心討論端轉送的固定寫法）。只算比該回覆檔更早的 turn；行內夾在句中的路徑不算（防 AI 原文誤中）。"""
    acs_dir = Path(acs_dir)
    own = acs_dir.name
    out = []
    for idx, f in _user_reply_files(acs_dir):
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
        except OSError:
            continue
        src = _m.rel_of(acs_dir, f)
        for ln in lines:
            s = re.sub(r"^(?:\s*>)+", "", ln).strip()
            for mk in _m.REF_MARK_RE.finditer(s):
                n = int(mk.group(1))
                if n < idx:
                    out.append((own, n, n, src))
            m = _m.REF_LINE_RE.match(s)
            if not m:
                continue
            p = m.group("p")
            tm = sv.TURN_NAME_RE.match(os.path.basename(p))
            if not tm or ("/" in p and "turns/" not in p):
                continue
            a, b = int(tm.group("a")), int(tm.group("b") or tm.group("a"))
            acs = p.rsplit("sessions/", 1)[1].split("/", 1)[0] if "sessions/" in p else own
            if a < idx or acs != own:
                out.append((acs, a, b, src))
    return out


def _ref_hit(e, refs):
    r = _unit_range(e)
    if r is None or e.get("group") == "待批":
        return None
    acs = e.get("acs")
    for ra, a, b, src in refs:
        if ra == acs and a <= r[1] and r[0] <= b:
            return src
    return None


def voided_ids(acs_dir, ids):
    """VoidOut（261029 D414.1 交辦）：ids 中見「verdict: D…=void」（作廢、被他項取代）者 → set。只認 verdict 行，plain 不算。"""
    if not ids:
        return set()
    return _tv.index(acs_dir)["void"] & set(ids)


CB_FILE_RE = re.compile(r"-writer-callback-(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\.plain\.md$")
CB_SRC_RE = re.compile(r"T1 第 0*(\d+) 輪|/turns/(?:develop/)?0*(\d+)-ai\.md")
CAND_RE = re.compile(r"(?<![A-Za-z\d.])([CD])(\d{1,2})(?:\s*[–\-~～到至]\s*\1?(\d{1,2}))?(?![\d.])")
ANSWER_LINE_RE = re.compile(r"^\s*((?:[CD]\d{1,2}(?:\s*[–\-~～到至]\s*[CD]?\d{1,2})?\s*[、,，／/ ]?\s*)+)(?:全)?\s*\S")
ALL_YES_RE = re.compile(r"^\s*(?:y|yes|全\s*y|全可|都可|都好|全部可|照\s*rec)\s*$", re.I)
_LANDED_CACHE = {}


def _cands(text):
    """「C1–C3」「C1 C3」「（D7）」→ {"C1","C2","C3"}／{"D7"}。"""
    out = set()
    for kind, a, b in CAND_RE.findall(text or ""):
        a, b = int(a), int(b or a)
        out |= {"%s%d" % (kind, k) for k in range(a, max(a, b) + 1)}
    return out


def _turn_lines(f):
    try:
        return f.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return []


def landed_by(e, tdir):
    """DecidedLanded：中心卷軸裡子卡結案回報（{n}-writer-callback-{子}.plain.md）的「要你決定」塊
    → 子卡在回報來源 T1（第 N 輪）之後：① 使用者回覆檔（含中心轉交原話）開頭點名第 N 輪或該回報檔，且逐項表態到塊內每個候選
    （C1–C3／D7 開頭的行、整行 y／全可）；或 ② 開發端 T1 `verdict:` 行寫了 D{N}.{候選}＝… → 回證據 turn（子卡 repo 根相對）；判不出 → None。"""
    m = re.match(r"D(\d+)$", e.get("item") or "")
    cm = CB_FILE_RE.search(e.get("path") or "")
    if not m or not cm or e.get("group") == "待批":
        return None
    src = _m.abs_of(tdir, (e.get("path") or "").replace(".plain.md", ".md"))
    head = "\n".join(_turn_lines(src)[:3])
    sm = CB_SRC_RE.search(head)
    if not sm:
        return None
    n = int(sm.group(1) or sm.group(2))
    body = _m.render_body(e, tdir)
    title = body.split("\n", 1)[0]
    ids = {x for x in _cands(body) if x[0] == "C"} or {x for x in _cands(" ".join(re.findall(r"（(D\d+[^）]*)）", title)))} \
        or {"D%s" % m.group(1)}
    key = (cm.group("acs"), n, src.name, tuple(sorted(ids)))
    if key in _LANDED_CACHE:
        return _LANDED_CACHE[key]
    try:
        cdir = sv.acs_dir_of(cm.group("acs"))[0]
    except Exception:  # noqa: BLE001
        cdir = None
    hit = None
    if cdir is not None and (cdir / "turns").is_dir():
        got, last = set(), None
        refs = (re.compile(r"第\s*0*%d\s*輪|turn\s*0*%d\b|/0*%d-ai\.(?:plain\.)?md" % (n, n, n)), src.name[:-3])
        for idx, f in _user_reply_files(cdir):
            if idx <= n:
                continue
            lines = _turn_lines(f)
            hd = "\n".join(lines[:3])
            if not (refs[0].search(hd) or refs[1] in hd):
                continue
            for ln in lines:
                t = re.sub(r"^(?:\s*>)+", "", ln).strip()
                if ALL_YES_RE.match(t):
                    got |= ids
                elif ANSWER_LINE_RE.match(t):
                    got |= _cands(ANSWER_LINE_RE.match(t).group(1)) & ids
            if ids <= got:
                last = f
                break
        if last is None:
            vre = re.compile(r"D0*%d\.(C?\d+)\s*=\s*\w" % n)
            for f in sorted((cdir / "turns").glob("**/*-ai.md"), key=sv.turn_key):
                tm = sv.TURN_NAME_RE.match(f.name)
                if not tm or int(tm.group("a")) <= n:
                    continue
                for ln in _turn_lines(f):
                    if re.search(r"verdict\s*[:：]", ln, re.I):
                        got |= {x if x.startswith("C") else "D" + x for x in vre.findall(ln)} & ids
                if ids <= got:
                    last = f
                    break
        if last is not None:
            hit = "%s（%s）" % (_m.rel_of(cdir, last), "、".join(sorted(ids)))
    _LANDED_CACHE[key] = hit
    return hit


def _d_id(e):
    """plain 的「要你決定」單位（item D{k}，turn 檔 n）→ D{n}.{k}；其他 → None。"""
    m = re.match(r"D(\d+)$", e.get("item") or "")
    r = _unit_range(e)
    return "D%d.%d" % (r[0], int(m.group(1))) if m and r and r[0] == r[1] else None


TURN_KEY_RE = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/0*(?P<n>\d+)(?:/|$)")


def turn_key(e, ledger_dir, hub_acs=None):
    """SupersedeOut 用：單位的（來源 ACS, turn）。中心轉寫副本以來源 uid（alias）為準；中心自己的非轉寫單位（hub_acs）
    來自多張子卡、turn 號不代表同一件事 → None；非 turn 檔（附帶報告）→ None。"""
    a = e.get("alias") or _m.alias_of(e, ledger_dir)
    if a:
        m = TURN_KEY_RE.match(a)
        return (m.group("acs"), int(m.group("n"))) if m else None
    acs = e.get("acs") or ""
    if not acs or (hub_acs and acs == hub_acs and not own_ai_unit(e)):
        return None
    r = _unit_range(e)
    return (acs, r[1]) if r else None


OWN_AI_RE = re.compile(r"^\d+(?:-\d+)?(?:-ai)?(?:\.plain)?\.md$")


def own_ai_unit(e):
    """HubOwnSupersede（261105 雙中心 Feed 流 192「已經清掉的 item block 又再次出現」）：中心自己的 ai／plain 輪（develop T1、
    discuss 回覆）＝中心單一序列，turn 號有意義 → 參與 SupersedeOut；中心轉寫的子卡回報（writer-callback／writer-main 等）
    來自多張子卡 → 仍不收（無 alias 時 turn 號不代表同一件事）。"""
    return bool(OWN_AI_RE.match(os.path.basename(e.get("path") or "")))


UNLANDED_GRACE_S = 300


def deleted_by_user(rendered, placed, exempt=(), acs_dir=None):
    """DeletedOut：
    rendered＝已渲染單位、placed＝閱讀面上仍找得到標頭的 uid → 整塊（標頭＋本文）被刪的單位＝你砍掉的（看過），不再補回——不論在卷軸哪個位置。
    DeleteSticks：
    撤掉舊例外「尾端連續缺塊照舊補回」（以位置猜「可能是舊緩衝」，猜錯就把你刪的塊畫回來）。只有兩種缺塊不算你刪的：
    ① unlanded＝機器以為畫了、其實那次寫盤沒落地（寫盤被你存檔擋下，你的畫面上從沒出現過）；
    ② exempt＝stale_exempt 證實你存回的是舊 buffer 時，機器最後一次落地才新出現的單位（你的舊畫面上沒有）。
    待批（需明確 y）照舊補回；標記 dismissed 的單位（先前已判刪除、閱讀面本來就不畫）恆算刪除。"""
    exempt = set(exempt or ())
    seen = seen_before(acs_dir) if acs_dir is not None else set()   # SeenBefore：快照或先前落地出現過＝你看過，unlanded／exempt 例外不再放過
    disk = on_disk_ever(acs_dir) if acs_dir is not None else None   # NeverLandedSpare（261123 drain／resort 競態）

    pre = None
    if acs_dir is not None and any(e.get("land_pre") for e in rendered):
        pre = _m.sha(_store.read_md(acs_dir) or "")

    def spared(e):
        if disk is not None and not (_store._ids_of(e) & disk):   # NeverLandedSpare：標頭從沒落地到磁碟（你的畫面）＝你不可能刪它；
            return True                                            # drain 標 rendered 後 note_unlanded 尚未存檔、resort 先讀到正本的空窗（3515/D3 等 5 塊誤判）
        if pre is not None and e.get("land_pre") == pre:   # ReplyLand：現檔＝插入前原樣＝你存回沒重載的舊畫面，不是刪
            return True
        if e.get("unlanded") and __import__("time").time() - float(e.get("unlanded_at") or 0) < UNLANDED_GRACE_S:
            return True   # i18 F8（991：15:40:18 沒落地、15:40:20 判刪除）：剛沒落地的塊不算你刪的（不管先前畫過沒）
        return (e.get("unlanded") or e["uid"] in exempt) and not (_store._ids_of(e) & seen)
    return [e for e in _rk.ranked(rendered) if e["uid"] not in placed and e.get("group") != "待批"
            and (_st.is_deleted(e) or not spared(e))]


def hdr_ids(text):
    """閱讀面上所有單位標頭的 uid 字樣（中心轉寫副本顯示來源 uid＝alias）→ set。"""
    lines = (text or "").split("\n")
    out = set()
    for i in range(len(lines)):
        m = _m.match_head(lines, i)
        if m and m.group("uid"):
            out.add(m.group("uid"))
    return out


_SNAP_SEEN = {}


def on_disk_ever(acs_dir):
    """標頭曾落地到磁碟（＝曾在你的畫面）的 uid 集合：寫盤前快照 ∪ landed_ever ∪ 最近一次落地 landed_ids ∪ 現檔標頭。"""
    try:
        d = _store.load(acs_dir)
        last = set(d.get("landed_ids") or [])
    except Exception:  # noqa: BLE001
        last = set()
    return seen_before(acs_dir) | last | hdr_ids(_store.read_md(acs_dir) or "")


def seen_before(acs_dir):
    """快照標頭 ∪ 正本 landed_ever（之前各次機器落地畫過的標頭，不含最近一次）。"""
    try:
        ever = set(_store.load(acs_dir).get("landed_ever") or [])
    except Exception:  # noqa: BLE001
        ever = set()
    return snap_seen(acs_dir) | ever


def snap_seen(acs_dir):
    """SeenBefore：
    .scroll-snapshots 每份＝機器寫盤前的磁碟現檔（你當時畫面上的卷軸）；任一份出現過的標頭＝你看過。"""
    out = set()
    try:
        files = sorted((Path(acs_dir) / _store.SNAP_DIR).glob("SCROLL-*.md"))
        key = (str(acs_dir), tuple(f.name for f in files))
        if key in _SNAP_SEEN:
            return _SNAP_SEEN[key]
        for f in files:
            out |= hdr_ids(f.read_text(encoding="utf-8"))
        _SNAP_SEEN[key] = out
    except OSError:
        pass
    return out


def late_landed(data, present=(), now=None):
    """LateLand：
    22:40:18 回報才把 6 則新單位寫上卷軸，22:40:19 你送出的是之前存的版本（缺這 6 則）→ DeletedOut 把「缺」當「你刪＝已閱」清掉。
    送出前 LATE_LAND_S 秒內同一次落地的一批單位，在你送出的卷軸裡一則都沒有＝你的版本早於那次落地 → 照舊保留（未讀留卷軸）；
    同批有留有缺＝你看到了、刪了其中幾塊 → 照算刪。present＝你送出版本裡的單位 uid。→ 要保留的 uid 集合。"""
    import time as _t
    at = data.get("landed_at") or {}
    now = _t.time() if now is None else now
    batches = {}
    for k, v in at.items():
        if now - float(v or 0) < _store.LATE_LAND_S:
            batches.setdefault(int(v), set()).add(k)
    if not batches:
        return set()
    ents = data.get("entries") or []
    present = set(present)
    have = set().union(*[_store._ids_of(e) for e in ents if e["uid"] in present]) if present else set()
    fresh = set().union(*[ids for ids in batches.values() if not (ids & have)] or [set()])
    return {e["uid"] for e in ents if _store._ids_of(e) & fresh}


def stale_exempt(data, ghosts, acs_dir=None):
    """StaleBase 精準版（261109 DeleteSticks，取代「現檔帶殘標頭且 md_conflict 未掛＝舊 buffer → 整批不套 DeletedOut」）：
    殘標頭本身不證明舊 buffer——送出／重排寫盤被你存檔擋下時，殘標頭本來就還在磁碟上（
    你刪的 537 塊三次被畫回）。只有殘標頭是機器上一次落地時「已經拿掉」的（不在 landed_ids）才證實你存回舊 buffer；
    此時只放過 landed_new（你舊畫面上沒有的單位），其餘缺塊照樣算你刪的。帳不存在（舊資料）→ 不放過任何單位（刪除優先）。
    → 要照舊補回的 uid 集合（空＝不是舊 buffer）。"""
    landed = set(data.get("landed_ids") or [])
    if not landed or not ghosts:
        return set()
    if not any(g not in landed for g, _b in ghosts if g):
        return set()
    new = set(data.get("landed_new") or [])
    if acs_dir is not None:   # SeenBefore：只有從沒在你畫面上出現過的才算新單位（照舊補回）；看過又不見＝你刪的
        new -= snap_seen(acs_dir) | set(data.get("landed_ever") or [])
    return {e["uid"] for e in data.get("entries") or [] if _store._ids_of(e) & new}


def prune_plan(tdir, data, text):
    """純計算（ReplyRef＋DecidedOut）：→ {drops[entry], answered[uid], decided[uid], pending_decided[id], preserved[uid]}。
    ① 使用者回覆檔已引用的 turn → 該 turn 的單位視為已回；② 待批單位／pending_y 的 D 編號經 sv.decided_ids 判已裁（verdict: 行、
    writer「> D… y」原話；silent／clarify 不算）→ 移出不重列。Preserve 優先：使用者在卷軸上改過未送的單位一律不動（列 preserved）。"""
    ents = data.get("entries") or []
    pend = data.get("pending_y") or []
    out = {"drops": [], "answered": [], "decided": [], "pending_decided": [], "preserved": [], "landed": [], "superseded": []}
    if not ents and not pend:
        return out
    tdir = Path(tdir)
    sup = {}

    def _superseded(e):   # RepeatGate：舊輪被同 ACS 新輪 --supersedes 取代 → 移出（只留新的一份）
        a, t = e.get("acs") or tdir.name, _m._turn_of(e.get("path") or "")
        if not t.isdigit():
            return False
        if a not in sup:
            d = tdir if a == tdir.name else _m._entry_dir(e, tdir)
            sup[a] = sv.superseded_of(d) if d is not None else set()
        return int(t) in sup[a]

    _LANDED_CACHE.clear()   # 每次判定重讀子卡 turn（快取只為同一輪多塊共用）
    refs = reply_refs(tdir) if sv.scroll_pref_for_acs(tdir, "reply_ref", _m.REPLY_REF_ENABLED) else []
    own_ids = {p["id"] for p in pend} | {e.get("id") for e in ents if e.get("group") == "待批" and e.get("acs") in (None, tdir.name)}
    decided = set(sv.decided_ids(tdir, own_ids - {None})) if own_ids - {None} else set()
    for e in ents:   # 中心聚合他 ACS 的待批：以該單位來源 ACS 的 turn 判
        if e.get("group") == "待批" and e.get("acs") not in (None, tdir.name) and e.get("id"):
            decided |= set(sv.decided_ids(_m._entry_dir(e, tdir), {e["id"]}))
    decided |= voided_ids(tdir, own_ids - {None})   # 作廢＝不再待裁
    d_of = {e["uid"]: _d_id(e) for e in ents if e.get("group") != "待批"}
    asked_done = _dc.asks_done(ents, tdir, d_of)   # VoidOut＋DecidedAskOut：plain「要你決定」單位的 D 編號在來源 ACS 已裁／作廢 → 移出
    edited = set()
    if (text or "").strip():
        _pre, units = _fl.edited_units(tdir, data, text)
        edited = {u for u, v in units.items() if v[2]}
    for e in ents:
        why = None
        if e.get("manual") or (e.get("hub") or {}).get("basis") == "manual":
            continue   # ReopenLaw（261106 I39）：你點名重看的單位＝要重看／重裁，已裁／貼過路徑／被取代都不移出，送出才清
        if e.get("group") == "待批":
            why = "decided" if e.get("id") in decided else None
        elif e["uid"] in asked_done:
            why = "decided"
        elif d_of.get(e["uid"]) and landed_by(e, tdir):   # DecidedLanded：子卡已表態／已落地的回報候選塊
            why = "decided"
            out["landed"].append({"uid": e["uid"], "by": landed_by(e, tdir)})
        elif _ref_hit(e, refs):
            why = "answered"
        elif _superseded(e):
            why = "superseded"
        if not why:
            continue
        if e["uid"] in edited:
            out["preserved"].append(e["uid"])
            continue
        out["drops"].append(e)
        out[why].append(e["uid"])
    out["pending_decided"] = [p["id"] for p in pend if p["id"] in decided]
    return out


def prune_apply(tdir, data, text, pp, apply=False):
    """把 prune_plan 的結果套進 data（記憶體）並重寫閱讀面：同「送出即清空」——推進 consumed_seq、不留內容；留下的單位原文原位保留
    （Preserve；改過的記帳），使用者已刪掉的單位維持不見；缺檔／全文刪除時只動正本不重寫（交 ReplyEdge）。
    apply → 寫 SCROLL.md＋SCROLL-edits.ndjson（呼叫者負責 save）。→ {mode, removed, text}（text＝重寫後閱讀面，dry-run 供 consume 模擬）"""
    gone = {e["uid"] for e in pp["drops"]}
    real = bool([l for l in (text or "").split("\n") if l.strip() and not _m.SEP_RE.match(l)])
    preface, units = _fl.edited_units(tdir, data, text) if real else ("", {})
    if real:
        _fl._note_user_saved(tdir, data, text)
    data["consumed_seq"] = max([int(data.get("consumed_seq") or 0)] + [e["seq"] for e in pp["drops"]])
    data["entries"] = _st.drop_entries(data, gone)   # P4：移出的等答停放，回來併回
    done = set(pp["pending_decided"])
    data["pending_y"] = [p for p in data.get("pending_y") or [] if p["id"] not in done]
    landed = [x for x in pp.get("landed") or [] if x["uid"] in gone and x["uid"] not in (pp.get("preserved") or [])]
    if landed:   # 下一份 /session-reply writer 末段一行「已落地，免再看」（送出後清）
        data["landed_note"] = (data.get("landed_note") or []) + landed
    res = {"mode": "noop", "removed": len(gone), "text": text}
    if not gone or not real:
        return res
    keep = {u: (v[0], v[1]) for u, v in units.items() if u not in gone}
    snap = _fl._snap(data["entries"])
    # DeletedOut（261104）：你整塊砍掉的單位不補回——標 dismissed（閱讀面不畫），下次 /session-reply 當已閱清掉
    cut = {e["uid"] for e in deleted_by_user([e for e in data["entries"] if e.get("rendered")], set(units), (), tdir)}
    for e in data["entries"]:
        if e["uid"] in cut:
            _st.dismiss(e, tdir)
        elif e["uid"] not in keep:   # HeaderGone：沒落地／舊 buffer 才缺的單位（deleted_by_user 不收）照舊依正本補回
            e["rendered"] = False
    md_entries = _rk.ranked([e for e in data["entries"] if not _st.is_deleted(e)])
    new = _fl.compose(tdir, md_entries, preface, keep)
    if apply:
        _fl.log_edits(tdir, data, text, (preface, {u: v for u, v in units.items() if u in keep}))
        _store.ledger_prune(tdir, {e["uid"] for e in data["entries"]} | {"%s/_preface" % data.get("acs")})
        if not _store.write_md(tdir, new, data, base=text):   # 使用者剛存檔：不覆蓋；已移出單位留在閱讀面成殘標頭（GhostGuard 下次略過）
            _fl._restore(snap)
            res.update(mode="conflict", text=_store.read_md(tdir))
            return res
    res.update(mode="rewritten", text=new)
    return res


def render(acs_dir, apply=False, force=False):
    acs_dir = _m.target_dir(Path(acs_dir))
    with (contextlib.nullcontext() if force else _store.background()), _store.scroll_lock(acs_dir, apply):   # ReplyOnly：render＝擴充存檔後／背景接尾；--force＝明說
        data = _store.load(acs_dir)
        todo = [e["path"] for e in data["entries"] if not e.get("rendered")]
        res = {"result": "ok", "scroll": _m.rel_of(acs_dir, _store.md_path(acs_dir)), "pending_render": todo, "apply": bool(apply)}
        if apply:
            res["flush"] = _fl.flush(acs_dir, data, force)
            _store.save(acs_dir, data)
    if apply and not force:   # WriteMoment：前景請求（無背景補寫程序）解鎖後就地觸發
        import scroll_moment
        scroll_moment.settle_fg(acs_dir)
    return res


def rebuild(acs_dir, apply=False, only=None, discard=None):
    """KeepEdit：--discard 是你明說要丟掉機器現存的字 → 該次寫盤 keep_off（只此一處）。"""
    if discard:
        with __import__("scroll_surge").keep_off():
            return _rebuild(acs_dir, apply, only, discard)
    return _rebuild(acs_dir, apply, only, discard)


def _rebuild(acs_dir, apply=False, only=None, discard=None):
    """依正本重產閱讀面（Preserve）：使用者改過的單位原文原位保留並記帳；only＝只重產這些單位（其餘一字不動）；
    discard＝即使改過也重產（改動先記帳 edit，可從 SCROLL-edits.ndjson 取回）。"""
    acs_dir = _m.target_dir(Path(acs_dir))
    with _store.scroll_lock(acs_dir, apply):
        data = _store.load(acs_dir)
        only_ids = __import__("scroll_resolve").resolve_sel(only, data, acs_dir)[0] if only else None
        disc_ids = __import__("scroll_resolve").resolve_sel(discard, data, acs_dir)[0] if discard else []
        text = _store.read_md(acs_dir)
        preface, units = _fl.edited_units(acs_dir, data, text)
        keep, kept_edit, redo, discarded = {}, [], [], []
        targeted = only_ids is not None
        for e in data["entries"]:
            u = e["uid"]
            sel = only_ids is None or _m.uid_match(u, only_ids)
            dis = bool(disc_ids) and _m.uid_match(u, disc_ids)
            if u in units:
                hdr, body, ed = units[u]
                if ed and not dis:
                    keep[u] = (hdr, body)
                    kept_edit.append(u)
                elif ed and dis:
                    discarded.append(u)
                    redo.append(u)
                elif sel or dis:
                    redo.append(u)
                else:
                    keep[u] = (hdr, body)
            elif sel or dis:
                redo.append(u)
        if targeted:   # --only：卷軸裡不見的單位（使用者刪掉＝已閱）且未點名 → 維持不見
            entries = [e for e in data["entries"] if e["uid"] in keep or e["uid"] in redo]
        else:
            entries = data["entries"]
        res = {"result": "ok", "scroll": _m.rel_of(acs_dir, _store.md_path(acs_dir)), "sections": len(entries),
               "rebuilt": redo, "preserved": kept_edit, "discarded": discarded, "preface_kept": bool(preface.strip()),
               "apply": bool(apply)}
        if only_ids is not None and not any(_m.uid_match(e["uid"], only_ids) for e in data["entries"]):
            res["result"] = "no_match"
            return res
        if apply:
            logged = _fl.log_edits(acs_dir, data, text, (preface, units))
            snap = _fl._snap(data["entries"])
            if not _store.write_md(acs_dir, _fl.compose(acs_dir, entries, preface, keep), data, base=text):
                _fl._restore(snap)   # 讀檔後使用者又存檔：不覆蓋，重產延到下一次
                res.update(result="deferred", why="conflict", ledger_logged=logged)
                return res
            if kept_edit or preface.strip():   # 保留的回覆仍要被下一次 /session-reply 讀到
                data["edited"] = True
                data["seen_upto"] = max([e["seq"] for e in data["entries"] if e["uid"] in keep] or [0])
            else:
                data["seen_upto"], data["edited"] = 0, False
            res["ledger_logged"] = logged
            _store.save(acs_dir, data)
        return res


@_store._home.when_frozen(_store._home.no_tail, _store._home.no_tail)
def tail(acs_dir, mark=None):
    """擴充用：未渲染節 → 文字；mark＝已成功接進 buffer 的 seq（寫回 rendered＋body_sha）。"""
    acs_dir = _m.target_dir(Path(acs_dir))
    with _store.scroll_lock(acs_dir, True):
        data = _store.load(acs_dir)
        todo = [e for e in data["entries"] if _st.to_draw(e)]   # DeletedOut／LineCap
        cap = _fl.hub_cap(acs_dir)
        if cap is not None and mark is None:   # ReplyOnly（261110 I43）：中心卷軸版面只在你 /session-reply／明說重排時寫，擴充不在 buffer 接尾
            return {"result": "ok", "seqs": [], "sections": [], "reply_only": True}
        if cap is not None:   # LineCap：擴充接進 buffer 前同樣守上限（以磁碟現檔估）
            cur, secs, fit = _store.read_md(acs_dir) or "", [], []
            for e in todo:
                txt = _m.section(e, acs_dir)[0]
                if _fl.nlines(cur + _fl.tail_join(cur, secs + [txt])) <= cap:
                    secs.append(txt)
                    fit.append(e)
            todo = fit
        if mark is not None:
            hit = [e for e in todo if e["seq"] in set(mark)]
            for e in hit:
                e["body_sha"] = _m.section(e, acs_dir)[1]
                e["rendered"] = True
            if hit:
                _store.save(acs_dir, data)
            return {"result": "ok", "marked": [e["seq"] for e in hit]}
        return {"result": "ok", "seqs": [e["seq"] for e in todo], "sections": [_m.section(e, acs_dir)[0] for e in todo]}
