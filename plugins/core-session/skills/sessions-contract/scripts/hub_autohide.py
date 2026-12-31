#!/usr/bin/env python3
"""hub_autohide.py — AutoHide。擁有者：卡 260101-demo-0e386e。

中心卷軸重排時（hub_body._hub_resort 呼叫 housekeep），依中心設定帳開關（scroll_ledger_ops.SWITCHES，預設全關）
把三類單位只藏不刪（展開看得到；pointer-status 依 scroll-hide-cases.ndjson（規則帳 scroll-hide-ledger.json）說原因）：
  stale_out      過期（AutoStaleOut）：D／T 單位，來源 turn 之後同卡（來源 ACS）已有更新輪次，且
                   D＝該待裁已裁決或作廢（sv.decided_ids／scroll_refs.voided_ids；同查來源編號與中心副本編號）；
                   T＝後續輪點名該「要你做」（指標 `{acs} | n | Tk` 或 uid）且附完成字樣。
  other_hub_out  他中心內容（OtherHubOut）：單位來源（回報副本／轉寫的來源 ACS、子卡副本本身）是另一個中心的中心 ACS
                   → 只在擁有中心呈現。根因：OriginShowLaw（hub_route.origin_hub）只判 D／T，且 _card_hubs 明文略過中心 ACS，
                   writer-callback-{另一中心} 副本永遠判不出起因 → 進得了卷軸。
  dismiss_out    你批註清掉（UserDismiss，scroll_dismiss 記帳）：/session-reply 在塊上批「過期／已清掉／不應顯示」→
                   送出當下記進 dismiss_book；之後同 uid／來源 uid 的副本再進正本 → 你隱藏（hidden_user），不再回來。
例外：你改過未送／等答／點名展開（protect、manual）、待批；已被其他規則藏起者不改標（避免兩規則互搶標籤）。
開關關掉或條件不再成立 → 本模組標的「過期／他中心內容」解除（交預算決定畫不畫）；你隱藏不自動解除（展開才回來）。"""
import re
from pathlib import Path

STALE_TAG = "過期"
OTHER_TAG = "他中心內容"
OPEN_TAG = "已了結"   # 舊 OpenOnly（432）標籤：模組已退場（I50 #65），留在 TAGS 只為解除舊標、不再新標
TAGS = (STALE_TAG, OTHER_TAG, OPEN_TAG)
DONE_RE = re.compile(r"✅|已完成|完成了|做完|已做|已處理|已清|已執行|已跑|已貼|done\b", re.I)
_UID = re.compile(r"^(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/0*(?P<n>\d+)(?:/(?P<item>[^/]+))?$")
_RUN = {}


def _sw(name, key):
    import scroll_ledger_ops as ops
    return bool(ops.switch(name, key))


def src_uid(e, center_dir):
    """單位的來源 uid：子卡副本＝自己的 uid；中心轉寫副本＝alias（SrcUid）；其他＝正本 uid。"""
    if e.get("hub"):
        return e.get("uid")
    import scroll_model as _m
    return e.get("alias") or _m.alias_of(e, center_dir) or e.get("uid")


def src_acs(e, center_dir):
    """他中心判定用的來源 ACS：子卡副本＝acs；中心自己的單位＝回報副本／轉寫來源（含換不到來源 uid 的路徑來源）；其餘 None。"""
    if e.get("hub"):
        return e.get("acs")
    m = _UID.match(str(src_uid(e, center_dir) or ""))
    a = m.group("acs") if m else None
    if a and a != Path(center_dir).name:
        return a
    import scroll_src
    return scroll_src._path_src(e.get("path") or "", Path(center_dir).name)


def other_hub(e, center_dir, name, hubs):
    """→ 擁有該內容的另一中心名；否則 None。hubs＝{中心 ACS: 中心名}。"""
    h = hubs.get(src_acs(e, center_dir) or "")
    return h if h and h != name else None


def _dir_of(acs, center_dir):
    if acs == Path(center_dir).name:
        return Path(center_dir)
    if acs not in _RUN.setdefault("dirs", {}):
        try:
            import hub_collect as _hc
            _RUN["dirs"][acs] = _hc._child_dir("", acs)
        except Exception:  # noqa: BLE001
            _RUN["dirs"][acs] = None
    return _RUN["dirs"][acs]


def _turn_files(d):
    key = ("files", str(d))
    if key not in _RUN:
        import session_views as sv
        t = Path(d) / "turns"
        out = []
        for f in (list(t.glob("*.md")) + list(t.glob("*/*.md"))) if t.is_dir() else []:
            m = sv.TURN_NAME_RE.match(f.name)
            if m:
                out.append((int(m.group("b") or m.group("a")), f))
        _RUN[key] = sorted(out, key=lambda x: x[0])
    return _RUN[key]


def _decided(d, ids):
    key = ("dec", str(d))
    got = _RUN.setdefault(key, {})
    need = {i for i in ids if i not in got}
    if need:
        import session_views as sv
        import scroll_refs as _rf
        hit = set(sv.decided_ids(d, need)) | set(_rf.voided_ids(d, need))
        got.update({i: i in hit for i in need})
    return any(got.get(i) for i in ids)


UID_REF_RE = re.compile(r"(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/0*(?P<turn>\d+)/(?P<item>T\d+)(?![\w])")


def _done_index(d):
    """來源 ACS 各輪點名「要你做」且附完成字樣者 → {(acs, n, Tk): 最早標完成的輪號}（每次重排每目錄掃一次）。"""
    key = ("done", str(d))
    if key not in _RUN:
        import session_views as sv
        got = {}
        for k, f in _turn_files(d):
            if f.name.endswith(".plain.md"):
                continue
            try:
                t = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if not DONE_RE.search(t):
                continue
            ms = sorted(list(sv.SP_RE.finditer(t)) + list(UID_REF_RE.finditer(t)), key=lambda m: m.start())
            for i, m in enumerate(ms):
                it = (m.group("item") or "").upper()
                stop = ms[i + 1].start() if i + 1 < len(ms) else len(t)
                if it.startswith("T") and DONE_RE.search(t[m.end():min(stop, m.end() + 600)]):
                    kk = (m.group("acs"), int(m.group("turn").split("-")[0]), it)
                    got[kk] = min(got.get(kk, k), k)
        _RUN[key] = got
    return _RUN[key]


PATCH_HEAD_RE = re.compile(r"^子卡開發端補件（")
PATCH_ROW_RE = re.compile(r"^- (?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?) \| 0*(?P<n>\d+) \| (?P<item>[A-Z]\d+)：")


def _patch_index(d):
    """PatchAnswered（261114 work 中心急件 495）：中心補件單（舊 ShapeGate／結構補件 writer）列出的子卡單位
    → {(n, item): 補件單輪號}；每次重排每目錄掃一次。"""
    key = ("patch", str(d))
    if key not in _RUN:
        got = {}
        for k, f in _turn_files(d):
            if "-writer-" not in f.name:
                continue
            try:
                t = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if not PATCH_HEAD_RE.match(t):
                continue
            for ln in t.split("\n"):
                m = PATCH_ROW_RE.match(ln)
                if m:
                    got.setdefault((int(m.group("n")), m.group("item")), k)
        _RUN[key] = got
    return _RUN[key]


def patch_answered(d, n, item):
    """補件已回＝事實取代：中心補件單點名 `n | item`，之後子卡開發端 ai turn 明寫回了該項（`n 的 item`／`D{n}.{k}`／`n | item`）
    → 該項的新版本在那一輪，原 raw 單位已取代（2162「有異動才移除」：補件回覆本身就是異動）。"""
    w = _patch_index(d).get((n, item)) if d is not None else None
    if w is None:
        return False
    pats = [r"(?<!\d)%d\s*的\s*%s(?!\d)" % (n, item), r"(?<!\d)%d\s*\|\s*%s(?!\d)" % (n, item)]
    if item.startswith("D"):
        pats.append(r"(?<![\w.])D0*%d\.%s(?![\d.])" % (n, item[1:]))
    rx = re.compile("|".join(pats))
    for k, f in _turn_files(d):
        if k <= w or not f.name.endswith("-ai.md"):
            continue
        try:
            if rx.search(f.read_text(encoding="utf-8", errors="replace")):
                return True
        except OSError:
            continue
    return False


def todo_done(d, acs, n, item):
    """T 單位：turn n 之後的輪次點名 `{acs} | n | Tk`（或 uid `{acs}/n/Tk`）且該處附完成字樣 → True。"""
    k = _done_index(d).get((acs, n, item.upper()))
    return k is not None and k > n


def stale(e, center_dir):
    """過期：D／T 單位、來源卡已有更新輪次，且 D 已裁決／作廢、T 已標完成；通知／進度類（非 D／T）＝子卡之後已有新一輪
    （舊版只認 D／T，開跑／進度通知永遠不過期）。"""
    item = str(e.get("item") or "")
    if e.get("group") == "待批" or not item:
        return False
    if not re.match(r"^[DT]\d+$", item):
        import scroll_query as _sq
        src = _sq._src(e, center_dir)
        return bool(src and _sq.notice_superseded(src[0], src[1], src[2], _dir_of(src[0], center_dir), center_dir,
                                                       body=_sq._body(e, center_dir)))
    m = _UID.match(str(src_uid(e, center_dir) or ""))
    if not m:
        return False
    acs, n = m.group("acs"), int(m.group("n"))
    d = _dir_of(acs, center_dir)
    files = _turn_files(d) if d is not None else []
    if not files or files[-1][0] <= n:
        return False
    if item.startswith("D"):
        own = _UID.match(str(e.get("uid") or ""))
        ok = _decided(d, {"D%d.%s" % (n, item[1:])})
        if not ok and own and not e.get("hub") and own.group("acs") == Path(center_dir).name and int(own.group("n")) != n:
            ok = _decided(Path(center_dir), {"D%d.%s" % (int(own.group("n")), item[1:])})   # 中心副本自己的編號被裁
        return ok or patch_answered(d, n, item)
    return todo_done(d, acs, n, item) or patch_answered(d, n, item)


def _prime(entries, center_dir):
    """一次批查各來源 ACS 的已裁／作廢（decided_ids 每呼叫掃整個 turns 目錄，不可逐單位查）。"""
    want = {}
    for e in entries:
        item = str(e.get("item") or "")
        m = _UID.match(str(src_uid(e, center_dir) or "")) if re.match(r"^D\d+$", item) else None
        if not m:
            continue
        want.setdefault(m.group("acs"), set()).add("D%d.%s" % (int(m.group("n")), item[1:]))
        own = _UID.match(str(e.get("uid") or ""))
        if own and own.group("acs") == Path(center_dir).name:
            want.setdefault(own.group("acs"), set()).add("D%d.%s" % (int(own.group("n")), item[1:]))
    for acs, ids in want.items():
        d = _dir_of(acs, center_dir)
        try:
            if d is not None:
                _decided(d, ids)
        except Exception:  # noqa: BLE001
            pass


def _formal_hubs():
    try:
        import session_views as sv
        return {a: h for h, acss in (sv.formal_hubs() or {}).items() for a in acss}
    except Exception:  # noqa: BLE001 — 判不出不藏
        return {}


def want_tag(e, center_dir, name, on, hubs):
    if on.get("other_hub_out") and other_hub(e, center_dir, name, hubs):
        return OTHER_TAG
    if on.get("stale_out") and stale(e, center_dir):
        return STALE_TAG
    return None


def apply(data, center_dir, name, protect=()):
    """重排時套用三類自動隱藏 → {uid: 標籤}（含 dismiss 的「已隱藏」）。開關全關且無 dismiss 帳 → 只解除本模組舊標籤。"""
    import scroll_state as _st
    import scroll_dismiss as _ud
    _RUN.clear()
    on = {k: _sw(name, k) for k in ("stale_out", "other_hub_out", "dismiss_out")} if name else {}
    hubs = _formal_hubs() if on.get("other_hub_out") else {}
    if on.get("stale_out"):
        _prime(data.get("entries") or [], center_dir)
    out = {}
    for e in data.get("entries") or []:
        if e["uid"] in protect or e.get("manual") or (e.get("hub") or {}).get("basis") == "manual" or e.get("group") == "待批":
            continue
        if on.get("dismiss_out") and _ud.hit(data, e) and _ud.hide(data, e):
            out[e["uid"]] = _st.hide_tag(e)
            continue
        t = _settle(e, center_dir, name, on, hubs)
        if t:
            out[e["uid"]] = t
    _RUN.clear()
    return out


def _settle(e, center_dir, name, on, hubs):
    """單一單位：該藏 → 標本模組標籤；不再該藏 → 解除本模組舊標籤；被其他規則藏起 → 不動。→ 標籤｜None。"""
    import scroll_state as _st
    cur = _st.hide_tag(e)
    if cur and cur not in TAGS:
        return None
    try:
        t = want_tag(e, center_dir, name, on, hubs)
    except Exception:  # noqa: BLE001 — 判不出不藏
        t = None
    if t and cur != t:
        _st.hide(e, t)
    elif not t and cur in TAGS:
        e["rendered"] = False
        _st.unhide(e)
    return t


def housekeep(data, center_dir, name, protect=(), edited=()):
    """hub_body 重排呼叫點：單一判定 show()＋Order＋Budget（scroll_visible）∪ IdGate → 藏的 uid 集合。"""
    import scroll_visible as _sv
    return set(_sv.apply(data, center_dir, name, edited)[1]) | _id_gate(data, center_dir, name, protect)


def _id_gate(data, center_dir, name, protect):
    """IdGate（261114 D478.1／481）：標頭 item≠標題編號 → 撤出卷軸＋退件；兩中心恆開、查詢開關開關皆生效。"""
    try:
        import scroll_idgate as _ig
        return _ig.id_out(data, center_dir, name, protect)
    except Exception:  # noqa: BLE001 — 守門失效不擋排版（WorkFirst）
        return set()


def must_keep(data, center_dir):
    """LineCap 必留：等答 ∪ ScrollQuery 查詢結果（開關關＝空）∪ engine=v2 選取結果。"""
    import scroll_state as _st
    import scroll_query as _sq
    return set(_st.asked_map(data)) | _sq.keep(center_dir) | __import__("scroll_visible").keep(center_dir)
