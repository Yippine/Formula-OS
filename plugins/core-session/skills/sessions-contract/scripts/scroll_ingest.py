#!/usr/bin/env python3
"""scroll_ingest.py — 新單位進正本（I44 P4 自 scroll.py 逐字搬出）：append／resplit／sync（含 ReplyRef 前置掃描、AnswerInline 自動答覆）、PasteReply。"""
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
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402
import scroll_store as _store  # noqa: E402
import scroll_model as _m  # noqa: E402
import scroll_state as _st  # noqa: E402  I45 狀態帳讀寫入口
import scroll_flush as _fl  # noqa: E402
import scroll_refs as _rf, scroll_decided as _dc  # noqa: E402
import scroll_parse as _pa  # noqa: E402
import scroll_reply as _rp  # noqa: E402


# ---------------------------------------------------------------- append／sync

def _add_entries(data, items, src_acs, base_dir=None):
    """items＝[{group, path, id?, note?}] → 去重後拆成單位加進正本（未渲染）；回傳新 entries。
    同檔已有單位在卷軸 → 整檔略過；單位順序＝split_items（S → D → T → Q），seq 依此遞增。"""
    have = {e["path"] for e in data["entries"] if e.get("group") != "待批"}
    have_ids = {e.get("id") for e in data["entries"] if e.get("group") == "待批"}
    uids = {e.get("uid") for e in data["entries"]}
    base_dir = Path(base_dir) if base_dir else None
    out = []
    for it in items:
        if it.get("group") == "待批":
            if it.get("id") in have_ids:
                continue
            have_ids.add(it.get("id"))
            keys = [None]
        elif it["path"] in have:
            continue
        else:
            have.add(it["path"])
            keys = _m.file_items(_m.abs_of(base_dir, it["path"])) if base_dir else [None]
        for k in keys:
            e = {"seq": 0, "uid": None, "item": k, "group": it.get("group") or "已回覆", "path": it["path"],
                 "acs": src_acs, "ts": _m.now_iso(), "sha": it.get("sha"), "body_sha": None, "rendered": False}
            for f in ("id", "note"):
                if it.get(f):
                    e[f] = it[f]
            uid = _m._uid_of(src_acs, it["path"], k, e)
            if uid in uids and e["group"] != "待批":   # turn 號撞名（極少）→ 改用檔名段
                stem = os.path.basename(it["path"]).split(".")[0]
                uid = "%s/%s" % (src_acs, stem) + ("/%s" % k if k else "")
            uids.add(uid)
            data["seq"] = int(data.get("seq") or 0) + 1
            e["seq"], e["uid"] = data["seq"], uid
            data["entries"].append(e)
            out.append(e)
    return out


def resplit(acs_dir, apply=False):
    """Resplit：舊「整個 turn 一個單位」的節，若原檔現在已有 Q／D／T 編號 → 換成逐 item 單位（原位、uid＝acs/turn/item）。
    使用者改過未送的節不動（Preserve）；擴充編輯中延後。換完以 rebuild 重產閱讀面。"""
    acs_dir = _m.target_dir(Path(acs_dir))
    with _store.scroll_lock(acs_dir, apply):
        data = _store.load(acs_dir)
        text = _store.read_md(acs_dir)
        edited = set()
        if (text or "").strip():
            _p, units = _fl.edited_units(acs_dir, data, text)
            edited = {u for u, v in units.items() if v[2]}
        out, changed, skipped = [], [], []
        uids = {e["uid"] for e in data["entries"]}
        for e in data["entries"]:
            if e.get("item") or e.get("group") == "待批" or e.get("hub"):
                out.append(e)
                continue
            keys = _m.file_items(_m.abs_of(_m._entry_dir(e, acs_dir), e["path"]))
            if keys == [None]:
                out.append(e)
                continue
            if e["uid"] in edited:
                skipped.append(e["uid"])
                out.append(e)
                continue
            uids.discard(e["uid"])
            new = []
            for k in keys:
                ne = dict(e, item=k, body_sha=None, rendered=False)
                ne["uid"] = "%s/%s" % (e["uid"], k)
                if ne["uid"] in uids:
                    continue
                uids.add(ne["uid"])
                new.append(ne)
            changed.append({"from": e["uid"], "to": [x["uid"] for x in new]})
            out += new
        res = {"result": "ok" if changed else "無需拆分", "acs": acs_dir.name, "resplit": changed, "preserved": skipped,
               "apply": bool(apply)}
        if not changed or not apply:
            return res
        if _store.hold(acs_dir, data):   # 擴充編輯中／QuietGuard 安靜期 → 延後
            res["result"] = "deferred"
            return res
        for e in out:   # 原位換入；seq 依新順序重編（consumed_seq 不動，恆小於新 seq）
            data["seq"] = int(data.get("seq") or 0) + 1
            e["seq"] = data["seq"]
        data["entries"] = out
        _store.save(acs_dir, data)
    res["rebuild"] = _rf.rebuild(acs_dir, apply=True).get("result")
    return res


def append(acs_dir, items, apply=False, force=False):
    """指定項目接尾（ScrollTarget 生效時寫進中心卷軸）。"""
    acs_dir = Path(acs_dir)
    src = acs_dir.name
    tdir = _m.target_dir(acs_dir)
    for it in items:
        if it.get("group") != "待批":
            it.setdefault("sha", _m.file_sha(_m.abs_of(acs_dir, it["path"])))
    with _store.scroll_lock(tdir, apply):
        data = _store.load(tdir)
        new = _add_entries(data, items, src, acs_dir)
        res = {"result": "ok" if new else "無新節", "scroll": _m.rel_of(tdir, _store.md_path(tdir)), "target": tdir.name,
               "added": list(dict.fromkeys(e["path"] for e in new)), "units": [e["uid"] for e in new],
               "apply": bool(apply)}
        if not apply:
            return res
        _m.attach_alias(data["entries"], tdir)   # PinHead：新收的中心轉寫副本先換來源 uid，ReplyLand 第一次畫就用子卡指標
        res["flush"] = _fl.flush(tdir, data, force)
        _store.save(tdir, data)
    if not force and _fl.hub_cap(tdir) is not None:   # WriteMoment：前景請求解鎖後就地觸發
        import scroll_moment
        scroll_moment.settle_fg(tdir)
    return res


def _turn_files(acs_dir):
    """→ [(idx, group, rel)] 卷軸候選：plain（develop 目錄）、回報 plain（writer-callback）、討論端／solo 端 ai turn。"""
    acs_dir = Path(acs_dir)
    dev = sv._tw_dir(acs_dir, "develop", "ai")
    inbox = sv._tw_dir(acs_dir, "discuss", "writer")
    base = acs_dir / "turns"
    out, seen = [], set()

    def scan(d, want):
        if not d.is_dir():
            return
        for f in d.iterdir():
            m = sv.TURN_NAME_RE.match(f.name)
            if not m or not f.is_file() or f in seen:
                continue
            kind = m.group("kind") or ""
            g = None
            if want == "dev" and m.group("plain") and kind in ("", "ai"):
                g, idx = "plain", int(m.group("b") or m.group("a"))
            elif want in ("dev", "inbox") and m.group("plain") and kind.startswith("writer-callback"):
                g, idx = "已回報", int(m.group("a"))
            elif want == "ai" and not m.group("plain") and kind == "ai":
                g, idx = "已回覆", int(m.group("a"))
            if g:
                seen.add(f)
                out.append((idx, g, f))

    scan(dev, "dev")
    if inbox != dev:
        scan(inbox, "inbox")
    if base.is_dir():
        for d in sorted(base.iterdir()):
            if d.is_dir() and (d.name in ("discuss", "solo") or d.name.startswith("discuss-")):
                scan(d, "ai")
    return out


def _skip_body(f):
    try:
        body = f.read_text(encoding="utf-8")
    except OSError:
        return True
    return bool(sv.PLAIN_CLAIM_RE.match(body)) or __import__("plain_skip").is_marker(body) or not body.strip() or bool(_m.ONLY_PUSHED_RE.match(body.strip()))


def _bootstrap_floor(acs_dir):
    """首次 sync：本輪＝使用者最後一次回覆之後；回覆＝親寫（writer-main）∪ 討論端轉送（writer-{本 ACS}，舊名 writer-discuss），
    取最後一筆為界（D258.1）；查無 → 0。"""
    best = 0
    acs_dir = Path(acs_dir)
    kinds = {"writer-main", "writer-discuss", "writer-%s" % acs_dir.name}
    inbox = sv._tw_dir(acs_dir, "discuss", "writer")
    if inbox.is_dir():
        for f in inbox.iterdir():
            m = sv.TURN_NAME_RE.match(f.name)
            if m and (m.group("kind") or "") in kinds and not m.group("plain"):
                best = max(best, int(m.group("a")))
    return best


def _report_refs(acs_dir, f):
    """ReportOrder：plain 內引用、turns/ 以外、存在的 *.plain.md（如 tasks/…/r22-….plain.md）。"""
    try:
        body = f.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for m in _m.PLAIN_REF_RE.findall(body):
        if "/turns/" in m or m.startswith("turns/"):
            continue
        p = _m.abs_of(acs_dir, m)
        if p.is_file():
            r = _m.rel_of(acs_dir, p)
            if r not in out:
                out.append(r)
    return out


def _pending_from_plain(acs_dir, f, plain_rel):
    """PendingY：plain 對應的 develop T1 中，涉 FOS skill 改動的 ⊢ 待裁 D… 行。"""
    m = sv.TURN_NAME_RE.match(f.name)
    if not m:
        return []
    a, b = int(m.group("a")), int(m.group("b") or m.group("a"))
    out = []
    for n in range(a, b + 1):
        t = f.parent / ("%03d-ai.md" % n)
        try:
            lines = t.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for ln in lines:
            pm = _m.PENDING_LINE_RE.match(ln)
            if pm and _m.SKILLISH_RE.search(pm.group(2)):
                out.append({"group": "待批", "path": plain_rel, "id": pm.group(1),
                            "note": pm.group(2).strip(" :：")[:240]})
    return out


def sync_plan(acs_dir, data_src):
    """→ (items, sync_state)：本輪新檔（idx>floor 且未收過），依編號排序；plain 之後緊接其引用報告。"""
    acs_dir = Path(acs_dir)
    st = data_src.get("sync") or {"floor": _bootstrap_floor(acs_dir), "seen": [], "refs": []}
    seen, refs = set(st.get("seen") or []), list(st.get("refs") or [])
    late, late_skip, late0 = set(st.get("late") or []), dict(st.get("late_replied") or {}), set(st.get("late") or [])
    since, replied = _taken_ts(data_src), None
    items, pend, maxidx = [], [], st["floor"]
    for idx, g, f in sorted(_turn_files(acs_dir), key=lambda x: (x[0], _m.GROUP_ORDER.get(x[1], 9), x[2].name)):
        rel = _m.rel_of(acs_dir, f)
        maxidx = max(maxidx, idx)
        if rel in seen or rel in late or rel in late_skip or _skip_body(f):
            continue
        if idx <= st["floor"] and g == "plain" and _late_plain(f, st, data_src, acs_dir.name, idx):
            late.add(rel)   # LatePlain：上次 sync 之後才寫好的舊輪號白話檔（補寫的 hub plain），該輪從沒進過卷軸 → 照收
        elif idx <= st["floor"]:
            # TakeoverLate（261029 r09 ⑦）：接管後才產生的 turn，其 plain 不得因 floor（最後一則使用者回覆）被當已回覆略過；
            # 只認證據略過：使用者回覆檔點名該 turn（行首路徑／uid／「N plain」「turn N」「第 N 輪」）
            if not (since and g == "plain" and _src_ts(f) >= since):
                continue
            if replied is None:
                replied = _replied_turns(acs_dir, data_src)
            if idx in replied:
                late_skip[rel] = replied[idx]
                continue
            late.add(rel)
        else:
            seen.add(rel)
        items.append({"group": g, "path": rel, "_idx": idx})
        if g == "plain":
            for r in _report_refs(acs_dir, f):
                if r not in refs:
                    refs.append(r)
                    items.append({"group": "plain", "path": r, "note": "附帶報告", "_idx": idx})
            pend += _pending_from_plain(acs_dir, f, rel)
    __import__("scroll_masstouch").PREV[0] = st.get("mass_deferred")
    items, pend, late = __import__("scroll_masstouch").guard(acs_dir, items, pend, late, late0)   # MassTouchGuard（261116）；並剝 _idx
    floor = max(st["floor"], maxidx - _m.SYNC_WINDOW)
    st = {"floor": floor, "refs": refs[-200:], "ts": __import__("scroll_masstouch").next_ts(st), "mass_deferred": __import__("scroll_masstouch").DEFERRED[0],   # MassTouch 暫緩一次
          "seen": _dc.keep_seen(seen, floor, since, _rel_idx)}   # SeenKeep：接管中已收過的舊檔不剔除（防 TakeoverLate 重收）
    if late or late_skip:
        st["late"] = sorted(late)[-500:]
        st["late_replied"] = dict(sorted(late_skip.items())[-500:])
    return items, pend, st


def _late_plain(f, st, data, acs, idx):
    """LatePlain（中心補寫的 2128 hub plain 從沒變成卷軸單位）：floor 以下（超出回補窗 60 號）
    的白話檔，若檔案本身在上次 sync 之後才寫好、且該輪任何單位都沒進過卷軸（正本、送出墓碑都沒有）→ True。上次 sync 時間未知 → False。"""
    last = st.get("ts")
    if not last:
        return False
    t = __import__("scroll_facts")._fm_created(Path(f))   # OldTurnRewrite（i17 C）：看白話檔 frontmatter created 不看 mtime——全域改寫只刷 mtime／內容，不是補寫
    if t is None or t < float(last):
        return False
    pre = ("%s/%d/" % (acs, idx), "%s/%03d/" % (acs, idx))
    known = [e.get("uid") or "" for e in data.get("entries") or []] + list((data.get("sent_book") or {}).keys())
    return not any(u.startswith(pre) for u in known)


def _taken_ts(data):
    """接管時點（epoch 秒）；未接管／無時點 → None。"""
    if not data.get("taken_by") or not data.get("taken_at"):
        return None
    try:
        import datetime
        return datetime.datetime.fromisoformat(str(data["taken_at"])).timestamp()
    except ValueError:
        return None


def _src_ts(f):
    """plain 的來源 turn（同名去白話副檔名）寫成時間＝raw turn 的 frontmatter created；raw 不在 → 白話檔 created；讀不到 → 0（不當接管後新 turn）。
    OldTurnRewrite（i17 C）：不看 mtime——全域改寫把舊 turn mtime 刷新，舊輪會被當接管後新寫的 turn 重收。"""
    import scroll_facts as sf
    f = Path(f)
    src = f.with_name(f.name.replace(sf.PLAIN_EXT, ".md"))
    return (sf._fm_created(src) if src.is_file() else None) or sf.created_at(f) or 0.0


def _replied_turns(acs_dir, data):
    """→ {turn: 證據 rel}：使用者已回覆的 turn。子 ACS 回覆檔：行首路徑（reply_refs）＋「031 plain」「turn 31」「第 31 輪」；
    接管中心回覆檔：行首路徑指向本 ACS、或含本 ACS uid（{acs}/031）。"""
    acs_dir = Path(acs_dir)
    own = acs_dir.name
    out = {}
    for acs, a, b, src in _rf.reply_refs(acs_dir):
        if acs == own:
            for n in range(a, b + 1):
                out.setdefault(n, src)
    num_re = re.compile(r"(?:turn\s*0*(\d+)\b|第\s*0*(\d+)\s*輪|(?<!\d)0*(\d+)\s*plain|(?<!\d)(\d{3,})-ai\.)", re.I)   # TurnNumLaw：不設位數上限
    for idx, f in _rf._user_reply_files(acs_dir):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in num_re.finditer(text):
            n = int(next(x for x in m.groups() if x))
            if n < idx:
                out.setdefault(n, _m.rel_of(acs_dir, f))
    try:
        cdir = sv.acs_dir_of(data["taken_by"])[0] if data.get("taken_by") else None
    except (RuntimeError, OSError):
        cdir = None
    if cdir is not None and Path(cdir).is_dir():
        uid_re = re.compile(r"%s/0*(\d+)(?:[/`\s]|$)" % re.escape(own))
        for acs, a, b, src in _rf.reply_refs(cdir):
            if acs == own:
                for n in range(a, b + 1):
                    out.setdefault(n, src)
        for _idx, f in _rf._user_reply_files(cdir):
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError:
                continue
            for ln in lines:
                if ln.lstrip(" >").startswith("`%s/" % own):   # consume 寫的單位標頭行＝使用者回覆過該單位
                    m = uid_re.search(ln)
                    if m:
                        out.setdefault(int(m.group(1)), _m.rel_of(cdir, f))
    return out


def _rel_idx(rel):
    m = sv.TURN_NAME_RE.match(os.path.basename(rel))
    return int(m.group("b") or m.group("a")) if m else None


def sync(acs_dir, apply=False, force=False):
    """討論端／solo 端收尾零模型成本接尾（h3 Stop 自動呼叫）：本輪新 plain、回報 plain、ai turn → 卷軸；寫 writer 檔者（已推播／已投遞）不收。
    AskLink：新接上的 item 標題點名等答單位（728/T2、{acs}/728/T2、{acs} | 728 | T2）→ 自動把答案接回原提問塊。"""
    with (contextlib.nullcontext() if force else _store.background()):   # ReplyOnly：sync＝背景（h3 收工／AI 補跑）；--force＝明說
        res = _sync_core(acs_dir, apply, force)
    tdir = _m.target_dir(Path(acs_dir))
    hub_t = not force and _fl.hub_cap(tdir) is not None
    if apply and res.get("added") and hub_t:   # WriteMoment：中心卷軸的答案接回與重排同一個 report 時機落地
        import scroll_moment
        if scroll_moment.defer_ask(tdir, acs_dir, res["added"]):
            res["ask_linked"] = "moment"
            with _store.background():
                scroll_moment.request(tdir, "ask_link")
    elif apply and res.get("added"):
        try:
            res["ask_linked"] = auto_answer(acs_dir, res["added"])
        except Exception as e:  # noqa: BLE001 — 接回失敗不擋接尾；提問塊照舊等答
            res["ask_linked"] = [{"result": "error", "note": str(e)[:200]}]
    if apply and hub_t:
        import scroll_moment
        fg = scroll_moment.settle_fg(tdir)
        if fg is not None:
            res["moment"] = {k: fg.get(k) for k in ("mode", "why", "new") if k in fg}
            if fg.get("ask_linked"):
                res["ask_linked"] = fg["ask_linked"]
    return res


ASK_REF_FULL_RE = re.compile(r"(?P<acs>\d{6}-(?:\d{6}-)?[a-z0-9-]+?)\s*(?:/|\s\\?\|\s)\s*(?P<turn>\d{3,})(?:\s*(?:/|\s\\?\|\s)\s*(?P<item>[A-Z]\d+)\b|(?![\d/]|\s\\?\|\s))")
ASK_REF_SHORT_RE = re.compile(r"(?<![\d/\w-])(?P<turn>\d{3,})/(?P<item>[A-Z]\d+)\b")


def ask_refs(head, own):
    """item 首行點名的單位 uid（完整 uid／scroll 指標／本 ACS 短寫 NNN/Q1）；turn 號正規化為至少 3 位。
    WholeTurnRef：整則 turn 一個單位（無 item）的提問塊也認 `{acs}/1013`／`{acs} | 1013`。"""
    out = []
    for m in ASK_REF_FULL_RE.finditer(head):
        t = "%s/%03d" % (m.group("acs"), int(m.group("turn")))
        out.append(t + ("/" + m.group("item") if m.group("item") else ""))
    rest = ASK_REF_FULL_RE.sub(" ", head)
    for m in ASK_REF_SHORT_RE.finditer(rest):
        out.append("%s/%03d/%s" % (own, int(m.group("turn")), m.group("item")))
    return list(dict.fromkeys(out))


def _ref_keys(u):
    """uid 比對鍵：turn 號去前導零（1013 與 01013、007 與 7 同一則）。"""
    p = u.split("/")
    if len(p) >= 2 and p[1].isdigit():
        p[1] = str(int(p[1]))
    return "/".join(p)


def _answer_text(text):
    """item 本文去首行標題；T1 單行格式（Q1 問 → 答）取「→」之後。"""
    ls = text.strip().split("\n")
    head, body = ls[0], "\n".join(ls[1:]).strip()
    if not body and "→" in head:
        body = head.split("→", 1)[1].strip()
    return body


def _ask_blocks(tdir, asked):
    """等答塊在卷軸上的原文 → {uid: (塊全文, [你的「?」行])}（alias 標頭對回正本 uid）。"""
    text = _store.read_md(tdir) or ""
    lines = text.split("\n")
    data = _store.load(tdir)
    amap = _m.alias_map(data.get("entries") or [], tdir)
    heads = [(i, amap.get(m.group("uid"), m.group("uid"))) for i in range(len(lines)) for m in [_m.match_head(lines, i)] if m]
    out = {}
    for k, (i, u) in enumerate(heads):
        if u not in asked:
            continue
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        blk = lines[i + 1:end]
        qs = [_pa._marks_off(l.strip()[1:].strip()) for l in blk if l.strip().startswith(ASK_LEAD)]
        out[u] = ("\n".join(blk), [q for q in qs if len(q) >= 6])
    return out


QUOTE_RE = re.compile(r"`([^`\n]{6,})`|「([^」\n]{6,})」")


def ask_target(head, text, own, blocks, amap=None):
    """AskLinkAny（261106 交辦 239）：
    新接上的 item 是不是在答某個等答塊 → uid 清單。
    AskLinkStrict：
    ① 首行點名（uid／指標／NNN/Q1／整則 {acs}/1013；子卡指標經 amap 對回正本）＝明確指定 → 只接被點名且在等答者，
       點名的不是等答塊（例「回 1011/Q1」只是一般回覆）→ 不接、照常成為自己的單位，不再往下猜；
    ② 首行未點名 → 本文逐字含你的「?」行，或本文引用（`…`／「…」）的句子出現在你的「?」行，且只命中一塊才接。
    撤：本文中段提到的指標（說明「答案在哪」的直答被誤接）、引用句只在機器原文出現（repo 名這類通用詞誤接）。"""
    amap = amap or {}
    keys = {_ref_keys(u): u for u in blocks}
    refs = ask_refs(head, own)
    if refs:
        hits = []
        for r in refs:
            u = keys.get(_ref_keys(amap.get(r, r))) or keys.get(_ref_keys(r))
            if u and u not in hits:
                hits.append(u)
        return hits
    flat = _pa._marks_off(text.replace("\n", " "))
    quotes = [_pa._marks_off(a or b) for a, b in QUOTE_RE.findall(text)]
    hits = []
    for u, (_blk, qs) in blocks.items():
        if any(q in flat for q in qs) or any(q and any(q in x for x in qs) for q in quotes):
            hits.append(u)
    return hits if len(hits) == 1 else []


def answer_owner(acs_dir, f):
    """CallbackAnswer：檔案可否當答案 → 短寫 NNN/Q1 的所屬 ACS；不可 → None。
    子卡答中心提問塊時，答案是以回報副本 `{n}-writer-callback-{子}.plain.md` 進中心卷軸——舊版把所有 -writer 檔一律當「你的回覆」略過，
    子卡的答案因此永遠接不回中心的提問塊。回報副本＝子卡的答案（短寫 351/D1 指子卡自己的 turn）；其餘 writer 檔（你的回覆／交辦）仍不是答案。"""
    m = _m.CB_PLAIN_RE.search(Path(f).name) or re.search(r"-writer-callback-(\d{6}-(?:\d{6}-)?[\w-]+?)\.md$", Path(f).name)
    if m:
        return m.group(1)
    return None if "-writer" in Path(f).name else Path(acs_dir).name


def auto_answer(acs_dir, added):
    """AskLink：新接上的檔（plain／ai turn）逐 item 判斷是否在答等答塊（ask_target）→ answer(turn=False) 接回原塊（答案已在來源檔，不另寫 turn）；
    AnswerInBlock（261106 交辦 239）：答案只在提問塊裡出現一次——被接回的來源 item 從閱讀面拿掉（正本照留 omit=dup，展開看得到）。"""
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    asked = _st.asked_map(_store.load(tdir))
    if not asked:
        return []
    blocks = _ask_blocks(tdir, asked)
    amap = _m.alias_map(_store.load(tdir).get("entries") or [], tdir)
    out, linked = [], []
    for rel in added:
        f = _m.abs_of(acs_dir, rel)
        own = answer_owner(acs_dir, f)
        if not own:   # 你的回覆／交辦檔不是答案
            continue
        try:
            body = f.read_text(encoding="utf-8")
        except OSError:
            continue
        for _k, text in _m.split_items(_m.strip_frontmatter(body)):
            head = (text.strip().split("\n") or [""])[0]
            for uid in ask_target(head, text, own, blocks, amap):
                ans = _answer_text(text) or text.strip()
                if ans:
                    r = _rp.answer(acs_dir, uid, ans, apply=True, turn=False)
                    out.append({"uid": uid, "from": rel, "result": r.get("result")})
                    if r.get("result") == "ok":
                        linked.append((rel, _k))
    if linked:
        _hide_linked(tdir, linked)
    return out


def answer_pointers(acs_dir, rel):
    """AnswerPointer（使用者「1018／1015／1017 在 scroll 都搜尋不到」）：剛寫的直答 turn 收尾接尾時會接回哪些等答塊
    → 那幾塊在卷軸上的標頭指標（`{acs} | 1012 | T1` 或子卡指標）；不接回 → []（照用 turn 自己的指標，它會成為自己的單位）。純讀、fail-silent。"""
    try:
        acs_dir = Path(acs_dir)
        tdir = _m.target_dir(acs_dir)
        data = _store.load(tdir)
        asked = _st.asked_map(data)
        if not asked:
            return []
        blocks = _ask_blocks(tdir, asked)
        amap = _m.alias_map(data.get("entries") or [], tdir)
        disp = {}
        lines = (_store.read_md(tdir) or "").split("\n")
        for i in range(len(lines)):
            m = _m.match_head(lines, i)
            if m:
                disp.setdefault(amap.get(m.group("uid"), m.group("uid")), m.group("uid"))
        f = _m.abs_of(acs_dir, rel)
        own = answer_owner(acs_dir, f)
        if not own:
            return []
        body = f.read_text(encoding="utf-8")
        out = []
        for _k, text in _m.split_items(_m.strip_frontmatter(body)):
            head = (text.strip().split("\n") or [""])[0]
            for u in ask_target(head, text, own, blocks, amap):
                ptr = sv.uid_pointer(disp.get(u, u))
                if ptr not in out:
                    out.append(ptr)
        return out
    except Exception:  # noqa: BLE001
        return []


def _hide_linked(tdir, linked):
    """已接回提問塊的來源 item → omit=dup（hub_dup＝接回提問），從閱讀面拿掉；你改過的不動。fail-silent。"""
    try:
        import scroll_hub
        with _store.scroll_lock(tdir, True):
            data = _store.load(tdir)
            want = {(_m.rel_of(tdir, _m.abs_of(tdir, r)) if not str(r).startswith(".ai-core") else r, k) for r, k in linked}
            hit = [e for e in data["entries"] if (e.get("path"), e.get("item")) in want and not e.get("hub")]
            if not hit:
                return
            for e in hit:
                _st.hide(e, "接回提問")
            cur = _store.read_md(tdir)
            if cur and cur.strip() and not scroll_hub.hide_in_place(tdir, data, cur, {e["uid"] for e in hit}):
                return
            _store.save(tdir, data)
    except Exception:  # noqa: BLE001
        pass


def _sync_core(acs_dir, apply=False, force=False):
    acs_dir = Path(acs_dir)
    tdir = _m.target_dir(acs_dir)
    with _store.scroll_lock(acs_dir, apply):
        src = _store.load(acs_dir)
        items, pend, st = sync_plan(acs_dir, src)
        known = {p.get("id") for p in src.get("pending_y") or []}
        newp = [p for p in pend if p["id"] not in known]
        res = {"result": "ok" if items or newp else "無新節", "scroll": _m.rel_of(tdir, _store.md_path(tdir)),
               "added": [i["path"] for i in items], "pending_added": [p["id"] for p in newp], "apply": bool(apply)}
        if not apply:
            pp = _rf.prune_plan(tdir, src, _store.read_md(tdir))   # 乾跑只算現有單位（本輪新檔接上後才會再比對）
            res.update(answered=pp["answered"], decided=pp["decided"], pending_decided=pp["pending_decided"],
                       preserved=pp["preserved"])
            return res
        same = tdir == acs_dir
        with (contextlib.nullcontext() if same else _store.scroll_lock(tdir, True)):
            tgt = src if same else _store.load(tdir)
            for it in items:
                it["sha"] = _m.file_sha(_m.abs_of(acs_dir, it["path"]))
            _add_entries(tgt, items, acs_dir.name, acs_dir)   # 待批首輪只記 pending_y（plain 內已有「要你決定」表），清空後才重列成節
            src["sync"] = st
            src["pending_y"] = (src.get("pending_y") or []) + [{"id": p["id"], "note": p["note"], "src": p["path"],
                                                                  "ts": _m.now_iso()} for p in newp]
            if newp:   # 新待批首輪若已裁（verdict／writer y 原話）不記
                done = set(sv.decided_ids(acs_dir, {p["id"] for p in newp}))
                src["pending_y"] = [p for p in src["pending_y"] if p["id"] not in done]
            why = None if force else _store.hold(tdir, tgt)
            if why:   # 擴充編輯中／QuietGuard 安靜期：移出延到下一次 sync（使用者正在存檔，不搶寫）
                res["prune"] = {"mode": "deferred", "why": why}
            else:
                pp = _rf.prune_plan(tdir, tgt, _store.read_md(tdir))
                res.update(answered=pp["answered"], decided=pp["decided"], pending_decided=pp["pending_decided"],
                           preserved=pp["preserved"])
                if pp["drops"] or pp["pending_decided"]:
                    pr = _rf.prune_apply(tdir, tgt, _store.read_md(tdir), pp, apply=True)
                    res["prune"] = {"mode": pr["mode"], "removed": pr["removed"]}
            _m.attach_alias(tgt["entries"], tdir)   # PinHead：同上（新單位進正本後、接尾／ReplyLand 前）
            res["flush"] = _fl.flush(tdir, tgt, force)
            if not same:
                _store.save(tdir, tgt)
            _store.save(acs_dir, src)
        return res


# ---------------------------------------------------------------- PasteReply
# 使用者在對話框行首貼 plain 路徑（沒下 /session-reply）＝/session-reply {該 ACS} {turn}：走同一套選擇器（不另做一套），
# 對話框其餘文字＝對點名單位的回覆（逐字）。只認行首路徑（去掉 > 引用的行不算，防轉貼 AI 原文誤中）；h7 偵測後指路 consume --paste。
PASTE_LINE_RE = re.compile(r"^[\[`\s]*(?P<q>[？?]\s*)?[\[`\s]*(?P<p>(?:[^\s`\[\]()]*/)?(?P<n>\d{3,})(?:-(?P<b>\d{3,}))?-(?:ai|writer-[\w.-]+?)\.plain\.md)[`\]]*(?:\([^)\s]*\))?\s*(?P<rest>.*)$")
# PasteId：整行只有裸編號 {acs}/{turn}[/{item}]（可帶反引號、前後「？」）＝點名該塊；句中編號不算
# ScrollPointer（261105）：`{acs} | {turn} | {item}`（有無空格、全形｜、\| 皆可）同效
_PSEP = r"(?:/|[ \t]*\\?[|｜][ \t]*)"
PASTE_ID_RE = re.compile(r"^\s*(?P<q>[？?]\s*)?`?(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)" + _PSEP + r"(?P<n>\d{1,5})(?:-(?P<b>\d{1,5}))?(?:" + _PSEP + r"(?P<item>[SDTQRNIW]\d*))?`?(?:[ \t]*[（(]來自[^）)\n]*[）)])?\s*(?P<q2>[？?])?\s*$")   # SrcFromLabel
_PASTE_T4_RE = re.compile(r"^\s*(?P<q>[？?]\s*)?`?\[?(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)"
                          + sv.SP_SEP + r"(?P<value>" + sv.CHAT_VALUE + r")\]?`?\s*(?P<q2>[？?])?\s*$")


PASTE_ACS_RE = re.compile(r"sessions/(\d{6}-(?:\d{6}-)?[\w-]+?)/turns/")
ASK_LEAD = ("？", "?")   # AskMark（D414.1）：行首「？」／「?」＝提問


def paste_parse(text, own, sessions_root=None):
    """→ (refs[(acs, a, b, 原路徑, 回覆, 提問, item)], 首個路徑前的文字)。路徑不帶 sessions/{acs}/ ＝本卷軸 ACS（own）；
    路徑同行後面與其下各行（到下一個路徑為止）＝對該 turn 的回覆；路徑前或緊接路徑後加「？」＝提問（AskMark，D414.1）。
    舊卷軸裸編號沿用原欄位；兩段式命中 TASKLIST 時加第八欄，帶項目定位資料。"""
    refs, lead = [], []
    for ln in (text or "").split("\n"):
        if refs and re.fullmatch(r"等 [0-9]+ 項", ln.strip()):
            continue
        quoted = ln.lstrip().startswith(">")
        m4 = None if quoted else _PASTE_T4_RE.fullmatch(ln)
        if m4:
            acs, value = m4["acs"], m4["value"]
            if sessions_root is not None:
                a, path, item = sv.resolve_chat_value(sessions_root, acs, value)
            else:
                explicit = sv.CHAT_ROUND_RE.fullmatch(value)
                a, path, item = (int(explicit[1] if explicit else value) if explicit or value.isdecimal() else None), None, None
            row = [acs, a, a, ln.strip().strip("`？? "), [], bool(m4["q"] or m4["q2"]), None]
            if item is not None:
                row.append({"acs": acs, "id": str(item["id"]), "tasklist": str(path), "src": item.get("src")})
            refs.append(row)
            continue
        mi = None if quoted else PASTE_ID_RE.match(ln)
        if mi:
            a = int(mi.group("n"))
            refs.append([mi.group("acs"), a, int(mi.group("b") or a), ln.strip().strip("`？? "), [],
                         bool(mi.group("q") or mi.group("q2")), mi.group("item")])
            continue
        m = None if ln.lstrip().startswith(">") else PASTE_LINE_RE.match(ln)
        p = m.group("p") if m else ""
        am = PASTE_ACS_RE.search(p)
        if not m or ("/" in p and not am and "turns/" not in p):
            (refs[-1][4] if refs else lead).append(ln)
            continue
        a = int(m.group("n"))
        rest, ask = m.group("rest"), bool(m.group("q"))
        if rest.lstrip().startswith(ASK_LEAD):
            rest, ask = rest.lstrip()[1:], True
        refs.append([am.group(1) if am else own, a, int(m.group("b") or a), p, [rest] if rest.strip() else [], ask, None])
    return [(*r[:4], "\n".join(r[4]).strip(), *r[5:]) for r in refs], "\n".join(lead).strip()


SEL_PATH_RE = re.compile(r"^(?P<q>\?)?(?P<p>(?:[^\s\[\]()]*/)?\d{3,}(?:-\d{3,})?-(?:ai|writer-[\w.-]+?)\.plain\.md"
                         r"|\d{6}-(?:\d{6}-)?[\w-]+?/\d{1,5}(?:-\d{1,5})?(?:/[SDTQRNIW]\d*)?)(?P<q2>\?)?$")


def sel_paste(sel):
    """SelAsk：/session-reply 參數裡的 plain 路徑／裸編號 → PasteReply 文字，
    與其相鄰的「?」（前或後，可黏著）＝該 turn 提問；`? {path}`≡`{path} ?`≡貼路徑標「？」。→ (paste|None, 其餘選擇器)。"""
    toks = [t for t in unicodedata.normalize("NFKC", " ".join(x or "" for x in sel or [])).replace("`", " ").split() if t]
    lines, rest, ask_next = [], [], False
    for t in toks:
        if t == "?":
            if lines and not lines[-1][1] and not ask_next:   # 緊接路徑後的「?」→ 標前一條
                lines[-1][1] = True
            else:
                ask_next = True
            continue
        m = SEL_PATH_RE.match(t)
        if not m:
            rest.append(t)
            continue
        lines.append([m.group("p"), bool(ask_next or m.group("q") or m.group("q2"))])
        ask_next = False
    if not lines:
        return None, list(sel or [])
    return "\n".join(("? " if a else "") + p for p, a in lines) + "\n", rest


def paste_selectors(refs):
    """refs → 選擇器 token（每筆前置 ACS token，resolve_ids 以 ACS 段切換；中心卷軸的子卡同理）。"""
    out = []
    for r in refs:
        acs, a, b = r[0], r[1], r[2]
        item = r[6] if len(r) > 6 else None
        if a is None:
            continue
        out += [acs, ("%d/%s" % (a, item) if item else str(a)) if a == b else "%d-%d" % (a, b)]
    return out
