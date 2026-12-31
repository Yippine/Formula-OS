#!/usr/bin/env python3
"""scroll_src.py — SrcFromLabel。
擁有者：卡 260101-demo-0e386e。

使用者回饋。

中心卷軸上「中心自己的單位」內容源自某子卡、標頭卻只顯示 `{中心} | 1146 | T1` → 標頭補標來源：
  `[{中心} | 1146 | T1（來自 wsl-compact-vhdx-script）](…)`；T4 對話指標（path_pointer）是中心 turn 時同式補標。
來源判定（只用現有欄位；判不出不標）：
  ① 路徑：writer-callback-{子卡}／writer-{他 ACS}（SrcUid 換不到來源 uid 時才需要標；換得到＝標頭已是子卡 uid，不另標）
  ② 白話 frontmatter：`src_uid:` ≻ `source:` 等欄位出現的他 ACS 路徑（恰一個）
  ③（只限 T／D 單位：帶入子卡的要你做／待裁）該段本文點名的他 ACS id、`.ai-core/tasks/{task}/` 路徑對到的 ACS（恰一個）
標註只是顯示層：剝除與解析一律經 scroll_sel.unfrom（選擇器、指標、卷軸標頭 regex 新舊兩式都收）。"""
import os
import re
from pathlib import Path

ACS_RE = re.compile(r"(?<![\w/-])(\d{6}-(?:\d{6}-)?[a-z0-9]+(?:-[a-z0-9]+)*)")
SESS_RE = re.compile(r"sessions/(\d{6}-(?:\d{6}-)?[\w-]+?)/")
TASK_RE = re.compile(r"\.ai-core/tasks/([\w.-]+)/")
SRC_UID_RE = re.compile(r'^src_uid:\s*"?(\d{6}-(?:\d{6}-)?[\w-]+?)/', re.M)
WRITER_RE = re.compile(r"-writer-(?:callback-)?(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)(?:\.plain)?\.md$")
TD_RE = re.compile(r"^[TD]\d+$")
_TEXT, _TASKS = {}, {}


def short(acs):
    """ACS id → slug 簡稱（去日期時間前綴）。"""
    return re.sub(r"^\d{6}-(?:\d{6}-)?", "", acs or "")


def label(acs):
    return "（來自 %s）" % short(acs) if acs else ""


def _is_hub(d):
    try:
        import scroll_flush
        return scroll_flush.hub_cap(d) is not None
    except Exception:  # noqa: BLE001 — 判不出＝不標
        return False


def _read(p):
    try:
        key = (str(p), Path(p).stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _TEXT:
        if len(_TEXT) > 256:
            _TEXT.clear()
        try:
            _TEXT[key] = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError:
            _TEXT[key] = None
    return _TEXT[key]


def _one(ids, own):
    ids = {a for a in ids if a and a != own}
    return next(iter(ids)) if len(ids) == 1 else None


def _path_src(path, own):
    m = WRITER_RE.search(str(path or ""))
    return m.group("acs") if m and m.group("acs") != own else None


def _fm_src(text, own):
    """frontmatter：src_uid ≻ 他 ACS 路徑（恰一個）。"""
    if not (text or "").startswith("---"):
        return None
    fm = text.split("\n---", 1)[0]
    m = SRC_UID_RE.search(fm)
    if m and m.group(1) != own:
        return m.group(1)
    return _one(SESS_RE.findall(fm), own)


def _task_index(root):
    """sessions 根 → {task: acs}（SESSION.md `task:` 欄；同 task 多卡＝歧義不收）。每程序每根建一次。"""
    key = str(root)
    if key not in _TASKS:
        got = {}
        for d in Path(root).iterdir() if Path(root).is_dir() else ():
            try:
                head = (d / "SESSION.md").read_text(encoding="utf-8", errors="replace")[:1500]
            except OSError:
                continue
            m = re.search(r'^task:\s*"?([\w.-]+)"?\s*$', head, re.M)
            if m:
                got.setdefault(m.group(1), set()).add(d.name)
        _TASKS[key] = {t: next(iter(a)) for t, a in got.items() if len(a) == 1}
    return _TASKS[key]


def _body_src(text, item, own, ledger_dir):
    """T／D 單位本文點名的他 ACS（id 或 task 路徑）恰一個 → 該 ACS。"""
    import scroll_model as _m
    sec = next((t for k, t in _m.split_items(_m.strip_frontmatter(text)) if k == item), None)
    if not sec:
        return None
    ids = set(ACS_RE.findall(sec)) | set(SESS_RE.findall(sec))
    tasks = TASK_RE.findall(sec)
    if tasks:
        idx = _task_index(Path(ledger_dir).parent)
        ids |= {idx[t] for t in tasks if t in idx}
    return _one(ids, own)


def src_acs(entry, ledger_dir):
    """中心卷軸上中心自己的單位 → 內容來源 ACS；子卡副本、已換來源 uid（alias）、待批、非中心卷軸、判不出 → None。"""
    path = entry.get("path") or ""
    if entry.get("hub") or entry.get("alias") or entry.get("group") == "待批" or not entry.get("uid") or not path:
        return None
    d = Path(ledger_dir)
    own = entry.get("acs") or d.name
    if own != d.name or not _is_hub(d):
        return None
    a = _path_src(path, own)
    if a:
        return a
    import scroll_model as _m
    text = _read(_m.abs_of(_m._entry_dir(entry, d), path))
    if not text:
        return None
    a = _fm_src(text, own)
    if a or not TD_RE.match(str(entry.get("item") or "")):
        return a
    return _body_src(text, entry["item"], own, d)


ITEM_SRC_RE = re.compile(r"^\s*<!--\s*src:\s*(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\s*\|\s*0*(?P<turn>\d+)\s*\|\s*(?P<item>[^\s|>]+)\s*-->", re.M)


# SrcHideLaw（261113 work 中心急件）：上面這行標記只給機器讀（item_src 直接讀 plain 原檔、不讀卷軸），
# 卷軸內文一律剝除（scroll_model._render_file_src 呼叫）；純文字與 plain-write 補成連結的 `[acs | turn | item](path)` 兩種寫法都剝。
SRC_NOTE_RE = re.compile(r"^[ \t]*<!--[ \t]*src:[^\n]*?-->[ \t]*(?:\n|\Z)(?:[ \t]*\n(?=[ \t]*(?:\n|\Z)))?", re.M)


def strip_notes(text):
    return SRC_NOTE_RE.sub("", text) if text and "src:" in text else text


DISCUSS_AI_RE = re.compile(r"(?:^|/)turns/discuss/0*(?P<n>\d+)-ai\.md$")
TURN_NO_RE = re.compile(r"^0*(?P<n>\d+)-(?P<kind>ai|writer-main)\.md$")
REPLY_HEAD_RE = re.compile(r"^>\s*\[(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\s*\|\s*0*(?P<turn>\d+)\s*\|\s*(?P<item>[^\]\s|]+)\s*\]\(", re.M)


@__import__("pass_memo").memo
def _reply_dir(tdir):
    """討論端目錄 → 排序後的 [(輪, 種類, 檔名)]；讀不到 → None。"""
    try:
        return sorted((int(t.group("n")), t.group("kind"), f) for f in os.listdir(tdir) for t in [TURN_NO_RE.match(f)] if t)
    except OSError:
        return None


@__import__("pass_memo").memo
def reply_srcs(path, center_dir):
    """ReplySrcLaw：
    中心討論端直答輪 `turns/discuss/NNN-ai.md` 回的是上一則討論端 ai 輪之後、/session-reply 搬運的使用者回覆（`NNN-writer-main.md`，
    `--verbatim` 標頭下第一個 `> [acs | turn | item](…)`）→ 依序去重的 [(acs, turn, item)]；中心自己的單位、非中心、非直答輪 → []。"""
    m = DISCUSS_AI_RE.search(str(path or ""))
    d = Path(center_dir)
    if not m or not _is_hub(d):
        return []
    n, tdir = int(m.group("n")), d / "turns" / "discuss"
    names = _reply_dir(tdir)
    if names is None:
        return []
    prev = max([k for k, kind, _ in names if kind == "ai" and k < n] or [-1])
    out = []
    for k, kind, f in names:
        if kind != "writer-main" or not prev < k < n:
            continue
        head = (_read(tdir / f) or "")[:1500]
        h = REPLY_HEAD_RE.search(head) if "--verbatim" in head.split("\n", 1)[0] else None
        s = (h.group("acs"), int(h.group("turn")), h.group("item")) if h else None
        if s and s[0] != d.name and s not in out:
            out.append(s)
    return out


def item_src(entry, ledger_dir):
    """SrcPointerLaw（261113 work 中心移交）：中心 hub plain 的 item 標題下 `<!-- src: {acs} | {turn} | {item} -->`
    → (acs, turn, item)；中心自己的（src: 中心）、沒標、非中心單位 → None。
    ReplySrcLaw（261113）：中心討論端直答整輪單位（無 item）→ 它回覆的第一個子卡單位（reply_srcs）。"""
    path = entry.get("path") or ""
    d = Path(ledger_dir)
    if not entry.get("item") and not entry.get("hub") and not entry.get("alias") and entry.get("acs") in (None, d.name):
        return next(iter(reply_srcs(path, d)), None)
    if entry.get("hub") or entry.get("alias") or not entry.get("item") or not path:
        return None
    own = entry.get("acs") or d.name
    if own != d.name:
        return None
    k = (str(d), path)   # 走到這裡 own＝本卷軸 ACS → _entry_dir 恆為 ledger_dir，實體路徑只取決於 (卷軸目錄, path)
    if k not in _ABS:
        import scroll_model as _m
        _ABS[k] = str(_m.abs_of(_m._entry_dir(entry, d), path))
    s = _file_srcs(_ABS[k]).get(entry["item"])
    return s if s and s[0] != own else None


_SRCS, _ABS = {}, {}


def _file_srcs(p):
    """ItemSrcMemo（261122 中心重排交辦）：檔內各 item（同 key 取第一節）的 src 標 → {item: (acs, turn, item)｜None}；
    以 path＋mtime_ns＋大小為鍵（來源改寫即重算）。中心重排一次 attach_alias 約 5.8 萬次、同檔反覆切節是最大熱點。"""
    try:
        st = os.stat(p)
    except OSError:
        return {}
    key = (p, st.st_mtime_ns, st.st_size)
    hit = _SRCS.get(key)
    if hit is None:
        import file_memo
        try:
            hit = {k: tuple(v) if v else None for k, v in file_memo.get("srcs", p, lambda: list(_parse_srcs(p).items()))}
        except OSError:   # 讀不到：當沒有標記，不留用
            return {}
        if len(_SRCS) > 2048:
            _SRCS.clear()
        _SRCS[key] = hit
    return hit


def _parse_srcs(p):
    import scroll_model as _m
    hit, text = {}, Path(p).read_text(encoding="utf-8", errors="replace")   # 直接讀檔、不經 _TEXT：結果會跨次留用，不可拿本次稍早的內容
    for k, sec in _m.split_items(_m.strip_frontmatter(text)):
        if k in hit:
            continue
        m = ITEM_SRC_RE.search(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", sec or ""))   # plain-write 會把標記內指標補成連結，先還原
        hit[k] = (m.group("acs"), int(m.group("turn")), m.group("item")) if m else None
    return hit


HUB_DEV_RE = re.compile(r"(?:^|/)turns/(?P<sub>develop/)?0*(?P<n>\d+)-ai(?:\.plain)?\.md$")   # 個人中心 turn 不分 develop 子目錄


def hub_plain_srcs(path, center_dir):
    """PlainWriteSrcLaw：
    中心 hub plain（`turns/develop/NNN-ai.plain.md`，傳 ai.md 亦讀同號 plain）→ 依 item 順序去重的 [(acs, turn, item)]，
    標了 `<!-- src: … -->` 者取原始子卡、中心自有 item 取 (中心, NNN, item)，與卷軸標頭逐塊同值；
    沒有任何外部來源／非中心／讀不到 → []（呼叫端退回中心輪指標）。"""
    m = HUB_DEV_RE.search(str(path or ""))
    d = Path(center_dir)
    if not m or not _is_hub(d):
        return []
    n = int(m.group("n"))
    tdir = d / "turns" / "develop" if m.group("sub") else d / "turns"
    text = _read(tdir / ("%03d-ai.plain.md" % n)) or ""
    if "<!--" not in text:
        return []
    import scroll_model as _m
    out, ext = [], False
    for k, sec in _m.split_items(_m.strip_frontmatter(text)):
        if not k or k == "S":
            continue
        h = ITEM_SRC_RE.search(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", sec or ""))   # plain-write 會把標記內指標補成連結，先還原
        s = (h.group("acs"), int(h.group("turn")), h.group("item")) if h and h.group("acs") != d.name else (d.name, n, k)
        ext = ext or s[0] != d.name
        if s not in out:
            out.append(s)
    return out if ext else []


def item_alias(entry, ledger_dir):
    """hub plain item 標的原始來源 → 標頭顯示 uid `{acs}/{turn}/{item}`；中心自己的／沒標／讀不到 → None。"""
    try:
        s = item_src(dict(entry, alias=None), ledger_dir)
    except Exception:  # noqa: BLE001
        return None
    return "%s/%03d/%s" % s if s else None


def tag(entry, ledger_dir):
    """NoFromLabel（i17 A）：卷軸標頭不再加「（來自 …）」——標頭一律合規指標
    `{acs} | {turn} | {item}`：解得出原始卡就畫原始卡指標（SrcDisp／alias，連結仍指 hub plain），解不出就是中心指標、不加後綴。"""
    return ""


def turn_tag(path, acs, acs_dir=None):
    """NoFromLabel（i17 A）：T4 對話指標同樣不加「（來自 …）」。"""
    return ""


@__import__("pass_memo").scoped
def attach_alias(entries, ledger_dir, alias_of, disp_uid, _turn_of):
    """entries 就地補 alias（SrcUid）；與他單位正本 uid 撞號者不設 alias；多份轉寫撞同一來源 uid → 最新一份（中心 turn 最大）掛 alias。
    SrcDisp（中心把子卡一個 item 拆成 R1＋T1，alias 撞號 → T1 標頭退回中心指標）：沒掛到 alias 的單位
    標頭仍顯示原始卡 `{來源 acs}/{來源 turn}/{中心 item}`（src_disp，只是顯示值；內部 uid／alias 不動，alias_map 認得、/session-reply 可點名）。
    仍退回中心指標的唯一情形：src_disp 與正本另一單位 uid 或另一塊的顯示值完全相同（同來源同 item 編號的重複轉寫）——顯示會歧義，留中心指標。"""
    live = {e.get("uid") for e in entries}
    got = {}
    for e in entries:
        e.pop("alias", None)
        e.pop("src_disp", None)
        a = alias_of(e, ledger_dir)
        if a:
            got.setdefault(a, []).append(e)
    used = set()
    for a, es in got.items():
        if a not in live:
            w = max(es, key=lambda x: (_turn_of(x.get("path") or ""), x.get("seq") or 0))
            w["alias"] = a
            used.add(disp_uid(w))
    for a, es in got.items():
        for e in es:
            if e.get("alias") or not e.get("item"):
                continue
            d = "/".join(a.split("/")[:2] + [e["item"]])
            if len(a.split("/")) >= 2 and d not in live and d not in used:
                e["src_disp"] = d
                used.add(d)
    return entries
