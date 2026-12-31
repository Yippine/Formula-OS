"""sv_pointer.py — session_views 拆分模組：PointerLaw／ScrollPointerLaw／HubDigestLaw（逐字搬自 session_views.py 原第 5512–6099 行）。

內部模組：請一律經 `import session_views as sv` 使用（facade re-export 全部名稱並轉送 monkeypatch）；
兄弟 sv_* 模組名稱於檔尾匯入（置底以容許循環相依）。
"""
import contextlib
import json
import os
import re, scroll_sel as _ssel  # noqa: E401  SrcFromLabel（423）：指標可帶「（來自 …）」
from pathlib import Path


# ---------------------------------------------------------------- PointerLaw＋CarryoverGuard
# 待裁只寫在原 turn、沿用原編號 D{turn}.{k}；後續 T1 不再「⊢ 待裁延續」重列，彙整處只列對照「D264.1 → 看 turn 264」。
POINTER_RE = re.compile(r"(D(\d+)\.\d+)\s*→\s*看\s*turn\s*(\d+)(?!\d)(?!\s*（`)")
PENDING_ANY_RE = re.compile(r"^\s*⊢\s*待裁(?!延續)\s*\[?D(\d+)\.\d+")


def carryover_guard(acs_dir, content):
    """CarryoverGuard：⊢ 待裁 D{n}.{k} 之 n 已有 develop T1 檔（{n}-ai.md）＝舊題重列 → 回傳 [(id, turn)]。
    新題一律寫 D{turn}（落檔代換）；舊題只在 ⊢ 你 列對照。PairLaw 配對號尚未落檔，不會誤擋。"""
    tdir = _tw_dir(acs_dir, "develop", "ai")
    out = []
    for l in (content or "").split("\n"):
        m = PENDING_ANY_RE.match(l)
        if m and (tdir / ("%03d-ai.md" % int(m.group(1)))).exists():
            out.append((re.search(r"D\d+\.\d+", l).group(0), int(m.group(1))))
    return out


def annotate_pointers(acs_dir, content, *, prefer_t1=False):
    """PointerLaw＋ScrollPointerLaw（261105）：對照行「D263.1 → 看 turn 263」改寫成 scroll 指標
    「D263.1 → [{acs} | 263 | D1](/….plain.md#L行)」（連結由 link_pointers 補）。
    中心 T1 引用子卡原題 Q 短號時，優先連到子卡 T1 原題行。"""
    acs = Path(acs_dir).name

    def rep(m):
        k = m.group(1).split(".", 1)[1]
        return "%s → %s" % (m.group(1), fmt_pointer(acs, "%03d" % int(m.group(3)), "D%s" % k))
    return link_pointers(acs_dir, POINTER_RE.sub(rep, content or ""), prefer_t1=prefer_t1, hub_asks=prefer_t1)


# ---------------------------------------------------------------- ScrollPointerLaw
# 指標＝`{acs} | {turn} | {item}`（顆粒度可只到 `{acs}`、`{acs} | {turn}`）；沿用卷軸 uid `{acs}/{turn}/{item}` 的三段
# （turn＝檔名 turn 號 011／011-012；item＝ItemIdLaw S／D{k}／T{k}／Q{i}，D{turn}.{k} 的 item＝D{k}）。
# 寫法：[指標](/{repo 根相對 plain 路徑}#L行)（工作區根連結，任何檔案位置都點得開）；對話直接輸出只寫指標本身。
# 實測（Cursor markdown-it 12.3.2、GitHub GFM）：空格不斷連結；「|」在表格列內不論有無空格都被切成欄 → 表格列一律寫 `\|`。
SP_SEP = r"[ \t]*\\?[|｜][ \t]*"
SP_RE = re.compile(r"(?<![\w/.-])(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)" + SP_SEP + r"(?P<turn>\d{1,5}(?:-\d{1,5})?)"
                   r"(?:" + SP_SEP + r"(?P<item>[SDTQRNIW]\d*))?(?![\w.])")
CHAT_VALUE = r"(?:第[ \t]*[0-9]{1,5}[ \t]*輪|[A-Za-z]*[0-9]+)"
CHAT_ROUND_RE = re.compile(r"第[ \t]*([0-9]{1,5})[ \t]*輪")

# 回報檔頭「⟨callback|卡|cb003⟩」是回呼編號不是指標；帶連字號的 id 不可只連前半段
_LINK_REF_RE = re.compile(r"(?<!⟨callback\|)(?P<bracket>\[)?" + SP_RE.pattern.replace(
    r"\d{1,5}(?:-\d{1,5})?", r"(?:[0-9]{1,5}-[0-9]{1,5}|" + CHAT_VALUE + r")(?!-[A-Za-z0-9])", 1) + r"(?(bracket)\])")
_LINK_BT_RE = re.compile(r"`" + _LINK_REF_RE.pattern + r"`")
SP_LINKED_RE = re.compile(r"\[(?P<ptr>\d{6}-(?:\d{6}-)?[\w-]+?" + SP_SEP + r"[^\]\n]*)\]\((?P<link>[^)\s]*)\)")
SP_BT_RE = re.compile(r"`" + SP_RE.pattern + r"`")


def resolve_chat_value(sessions_root, acs, value, *, turn_first=False):
    """兩段式 → (輪號, TASKLIST, 項目)。第 N 輪與補零數字恆為輪次；其餘純數字在對話裡先查同號項目，
    turn_first＝已寫進檔的內容（舊寫法都是輪次）先查輪次。"""
    if m := CHAT_ROUND_RE.fullmatch(value):
        return int(m[1]), None, None
    if turn_first and re.fullmatch(r"[0-9]{1,5}", value):
        d = _pointer_acs_dir(sessions_root, acs)
        if d and _turn_files(d, int(value)):
            return int(value), None, None
    try:
        if d := _pointer_acs_dir(sessions_root, acs):
            path, item = __import__("item_pointer").find(d, value)
            if item is not None:
                return None, path, item
    except Exception:  # noqa: BLE001 — 查不了項目時沿用舊輪次
        pass
    return (int(value) if re.fullmatch(r"[0-9]{1,5}", value) else None), None, None


SP_ITEM_HEAD = r"^##[ \t]+(?:⚠️[ \t]*|📌[ \t]*)?%s(?:\d{3,}\.)?%s[ \t]*[｜|]"


def fmt_pointer(acs, turn=None, item=None, table=False):
    """scroll 指標顯示字串；table=True 用於 markdown 表格列（`\\|` 跳脫，否則被切成欄）。"""
    return (" \\| " if table else " | ").join(str(x) for x in (acs, turn, item) if x not in (None, ""))


def uid_pointer(uid, table=False):
    """卷軸 uid `{acs}/{turn}/{item}` → 指標；非 uid（舊整檔單位、路徑）原樣。"""
    s = str(uid or "")
    return fmt_pointer(*s.split("/", 2), table=table) if re.match(r"^\d{6}-(?:\d{6}-)?[\w-]+/", s) else s


def pointer_uid(s):
    """指標（含 `|`／`｜`／`\\|`、有無空格）或 uid → 正規 uid `{acs}/{turn}[/{item}]`；不是指標原樣（去頭尾空白）。"""
    t = _ssel.unfrom(s or "").strip().strip("`")
    explicit = re.fullmatch(r"(\d{6}-(?:\d{6}-)?[\w-]+?)" + SP_SEP + CHAT_ROUND_RE.pattern, t)
    if explicit:
        return "/".join(explicit.groups())
    m = re.fullmatch(SP_RE.pattern, t)
    if m:
        return "/".join(x for x in (m.group("acs"), m.group("turn"), m.group("item")) if x)
    if re.match(r"^\d{6}-(?:\d{6}-)?[\w-]+?" + SP_SEP, t):   # 非 turn 檔單位（turn 段＝檔名，如 1_r03_reply.short、r9-design）
        parts = [x for x in re.split(SP_SEP, t) if x]
        if 2 <= len(parts) <= 3 and all(re.fullmatch(r"[^\s/|｜\\\]\[]+", x) for x in parts):
            return "/".join(parts)
    return t


def _pointer_acs_dir(sessions_root, acs):
    """指標的 ACS 目錄：本 repo sessions ≻ 他層／他 repo（acs_root）≻ 本 repo archived；查無 → None。"""
    cands = []
    if sessions_root is not None:
        cands.append(Path(sessions_root) / acs)
    try:
        cands.append(acs_root(acs) / "sessions" / acs)
    except Exception:  # noqa: BLE001
        pass
    if sessions_root is not None:
        cands += __import__("archive_index").find(Path(sessions_root) / "archived", acs) + [Path(sessions_root) / "archived" / acs]
    return next((d for d in cands if (d / "SESSION.md").is_file()), None)


_TURN_LS = {}


def _mtime(p):
    try:
        return os.stat(p).st_mtime_ns
    except OSError:
        return None


def _turn_listing(t):
    """TurnListMemo（261122 HashMemo 交辦）：turns/*.md＋turns/*/*.md 中檔名合 TURN_NAME_RE 者（同 glob）→ [(起, 迄, 路徑, 比對)]；以 turns/ 與各子目錄 mtime_ns 為鍵重用
    （新增／刪除／改名檔都會改所在目錄 mtime → 重掃；檔案內容不快取）。中心重排 TombHash 一次對 3000+ 檔的 turns/ 掃數百次。"""
    k = str(t)
    hit = _TURN_LS.get(k)
    if hit and all(_mtime(d) == m for d, m in hit[0]):
        return hit[1]
    stamp, files = [(k, _mtime(k))], []
    if stamp[0][1] is None or not t.is_dir():
        return []
    for e in sorted(os.scandir(k), key=lambda x: x.name):
        if e.name.endswith(".md"):
            files.append(e.path)
        if e.is_dir():
            stamp.append((e.path, _mtime(e.path)))
            files += [x.path for x in sorted(os.scandir(e.path), key=lambda x: x.name) if x.name.endswith(".md")]
    rows = []
    for f in files:   # 只留檔名合 TURN_NAME_RE 的：(起, 迄, 路徑, 名稱比對)
        m = TURN_NAME_RE.match(os.path.basename(f))
        if m:
            rows.append((int(m.group("a")), int(m.group("b") or m.group("a")), Path(f), m))
    _TURN_LS[k] = (stamp, rows)
    return rows


def _turn_files(d, n):
    """turn n 的實檔（範圍檔名含 n）依連結優先序：develop plain ≻ 其他 plain（含 writer-callback plain）≻ ai turn ≻ 其他（writer／user）。"""
    t = Path(d) / "turns"
    out = []
    for a, b, f, m in _turn_listing(t):
        if not a <= n <= b:
            continue
        head = f.read_text(encoding="utf-8", errors="replace")[:200].strip() if m.group("plain") else ""
        if head.startswith("<!--") and ("plain-claim" in head or "plain-needless" in head) and "\n" not in head:
            continue   # 認領佔位（plain-claim／callback-plain-claim）尚未寫完
        rank = (0 if m.group("plain") and f.parent.name == "develop" else 1 if m.group("plain")
                else 2 if (m.group("kind") or "") == "ai" else 3)
        out.append((rank, f.as_posix(), f))
    return [f for _r, _n, f in sorted(out)]


def _item_frag(f, item):
    if not item:
        return ""
    kind, k = item[0].upper(), item[1:]
    pat = r"^##[ \t]+一句話" if kind == "S" else (SP_ITEM_HEAD % (kind, k) if k else None)
    if not pat:
        return ""
    try:
        lines = Path(f).read_text(encoding="utf-8").split("\n")
    except OSError:
        return None
    for i, ln in enumerate(lines):
        if re.match(pat, ln):
            return "#L%d" % (i + 1)
    return None


def pointer_target(sessions_root, acs, turn, item=None, *, prefer_t1=False):
    """指標 → 連結目標（ScrollPointerLaw＋AiCoreRelLink 261106）：同 repo＝`/.ai-core/sessions/{acs}/turns/…`、跨 repo＝`.ai-core/sessions/{acs}/turns/…`（不寫 file://）；
    有 item 補 `#L行`（先找含該 item 標題的檔）；查無該 ACS 或該 turn 任何實檔 → None。"""
    d = _pointer_acs_dir(sessions_root, acs)
    if d is None:
        return None
    value = str(turn)
    if item is None and re.fullmatch(CHAT_VALUE, value):
        n, tasklist, _ = resolve_chat_value(sessions_root, acs, value, turn_first=True)
        if tasklist is not None:
            rel = _repo_rel(tasklist)
            if sessions_root is not None and tasklist.resolve().is_relative_to(Path(sessions_root).resolve().parent):
                return "/" + rel
            return rel
        if n is None:
            return None
        turn = n
    if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?", str(turn)):
        return None
    files = _turn_files(d, int(str(turn).split("-")[0]))
    if not files:
        return None
    f, frag = files[0], ""
    if item:
        for g in files:
            fr = _item_frag(g, item)
            if fr:
                f, frag = g, fr
                break
    if prefer_t1 and re.fullmatch(r"Q\d+", item or ""):
        import hub_kinds as hk
        number = "Q%d" % int(item[1:])
        for g in files:
            if not re.fullmatch(r"\d+-ai\.md", g.name):
                continue
            line = next((n for key, _, n in hk.t1_questions(g.read_text(encoding="utf-8")) if key == number), None)
            if line is not None:
                f, frag = g, "#L%d" % line
                break
    same = False
    if sessions_root is not None:
        try:
            same = Path(sessions_root).resolve() == d.resolve().parent or Path(sessions_root).resolve() == d.resolve().parent.parent.parent
        except OSError:
            same = False
    if same:
        return "/" + _repo_rel(f) + frag
    s = Path(f).resolve().as_posix()
    i = s.find("/.ai-core/")
    return (s[i + 1:] if i >= 0 else s) + frag


PATH_POINTER_RE = re.compile(r"(?:^|/)\.ai-core/sessions/(?:archived/[^/]+/)?(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/turns/(?:[^/]+/)?(?P<name>[^/]+\.md)$")


def path_pointer(path, acs_dir=None):
    """T4 PointerChatLaw：turn 檔路徑 → 指標 `{acs} | {turn}`（turn＝檔名前綴號，範圍檔取 a-b；
    writer／writer-callback／plain／ai 一律依檔名號，如 `…/turns/discuss/397-writer-callback-X.md` → `{acs} | 397`）；非 turn 檔 → None。"""
    m = PATH_POINTER_RE.search(str(path or "").strip().strip("`"))
    if not m:
        return None
    tm = TURN_NAME_RE.match(m.group("name"))
    if not tm:
        return None
    src = (_relay_src_pointer(str(path).strip().strip("`"), m.group("acs"), acs_dir) or _callback_src_pointer(path, m.group("acs"), acs_dir)
           or _reply_src_pointer(path, m.group("acs"), acs_dir)
           or "\n".join(hub_plain_pointers(path, m.group("acs"), acs_dir)))
    return src or fmt_pointer(m.group("acs"), tm.group("a") + ("-" + tm.group("b") if tm.group("b") else "")) + __import__("scroll_src").turn_tag(path, m.group("acs"), acs_dir)   # SrcFromLabel（423）


def hub_plain_pointers(path, acs, acs_dir=None):
    """PlainWriteSrcLaw：中心 hub plain → 卷軸標頭同值的逐塊指標清單（scroll_src.hub_plain_srcs）；
    多來源時 path_pointer 以換行串接，T4 照抄即逐行；無外部來源／推不出 → []。"""
    try:
        import scroll_src as _ss
        p = Path(os.path.expanduser(str(path).strip().strip("`")))
        ap = p if p.is_absolute() else Path.cwd() / p
        d = Path(acs_dir) if acs_dir else next((q for q in ap.parents if q.name == acs), None)
        srcs = _ss.hub_plain_srcs(str(p), d) if d is not None else []
    except Exception:  # noqa: BLE001 — 顯示層，推不出就用中心指標
        return []
    return [fmt_pointer(a, "%03d" % t, i) for a, t, i in srcs]


def plain_pointer_fields(rel, acs_dir, turn):
    """plain-write 回傳的指標欄（PlainWriteSrcLaw）：pointer＝T4 照抄值（hub plain＝卷軸標頭同值的原始子卡指標，
    多來源換行逐列）；換成來源時另給 pointers 清單＋pointer_own（中心輪號，僅供除錯，禁進 T4）。"""
    ptr = path_pointer(rel, acs_dir)
    out = {"pointer": ptr}
    if ptr and not ptr.startswith(Path(acs_dir).name + " "):
        out.update(pointers=ptr.split("\n"), pointer_own=fmt_pointer(Path(acs_dir).name, "%03d" % turn))
    return out


def _reply_src_pointer(path, acs, acs_dir=None):
    """ReplySrcLaw：中心討論端直答輪 → 與卷軸標頭同值的原始子卡指標 `{acs} | {turn} | {item}`
    （scroll_src.reply_srcs 第一筆，同 item_alias）；不是直答輪／回的是中心自己的單位 → None。"""
    try:
        import scroll_src as _ss
        p = Path(os.path.expanduser(str(path).strip().strip("`")))
        ap = p if p.is_absolute() else Path.cwd() / p
        d = Path(acs_dir) if acs_dir else next((q for q in ap.parents if q.name == acs), None)
        s = next(iter(_ss.reply_srcs(str(p), d)), None) if d is not None else None
    except Exception:  # noqa: BLE001 — 顯示層，推不出就用中心指標
        return None
    return fmt_pointer(s[0], "%03d" % s[1], s[2]) if s else None


CB_NAME_RE = re.compile(r"-writer-callback-(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)\.md$")
CB_ORIGIN_RE = re.compile(r"sessions/(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)/turns/(?:[\w-]+/)?0*(?P<n>\d+)-ai\.md")


def _callback_src_pointer(path, acs, acs_dir=None):
    """ReplySrcLaw 補：
    子卡送進中心的回報檔 `NNN-writer-callback-{子卡}.md`（未轉 plain）→ 檔頭前 3 行引用的子卡原始 turn `{子卡} | {turn}`；
    檔頭沒有子卡 turn 路徑 → None（退回中心輪號）。"""
    p = str(path or "").strip().strip("`")
    m = CB_NAME_RE.search(p)
    if not m or m.group("acs") == acs:
        return None
    try:
        fp = Path(os.path.expanduser(p))
        if not fp.is_absolute():
            fp = (Path(acs_dir).parents[2] / p) if acs_dir and p.startswith(".ai-core/") else Path.cwd() / p
        head = "\n".join(fp.read_text(encoding="utf-8").split("\n")[:3])
    except (OSError, IndexError):
        return None
    o = next((x for x in CB_ORIGIN_RE.finditer(head) if x.group("acs") == m.group("acs")), None)
    return fmt_pointer(o.group("acs"), "%03d" % int(o.group("n"))) if o else None


def _relay_src_pointer(path, acs, acs_dir=None):
    """SrcPointerLaw：中心轉寫自子卡回報／他卡送來的白話檔，
    卷軸標頭顯示的是來源卡 uid（SrcUid）→ 對話指標同步改成 `{來源 acs} | {來源 turn}`，免得照中心輪號搜不到；推不出來源 → None。"""
    if not path.endswith(".plain" + ".md") or "-writer-" not in path:
        return None
    try:
        import scroll as _sc
        if not (_sc.CB_PLAIN_RE.search(path) or _sc.RELAY_PLAIN_RE.search("/" + path.lstrip("/"))):
            return None
        d = Path(acs_dir) if acs_dir else None
        if d is None:
            ap = Path(os.path.expanduser(path))
            ap = ap if ap.is_absolute() else Path.cwd() / ap
            d = next((q for q in ap.parents if q.name == acs), None)
        if d is None or not d.is_dir():
            return None
        rel = path[path.index(".ai-core/"):] if ".ai-core/" in path else path
        uid = _sc.alias_of({"path": rel, "acs": acs, "item": None}, d)
        return uid_pointer(uid) if uid else None
    except Exception:  # noqa: BLE001 — 指標是顯示層，推不出就退回中心輪號
        return None


def _md_segments(content):
    """逐行 → (行, 可改寫?)：fence 內、引文（> 開頭，原話逐字）不改。"""
    fence = False
    for ln in (content or "").split("\n"):
        if re.match(r"^\s*(```|~~~)", ln):
            fence = not fence
            yield ln, False
            continue
        yield ln, not fence and not ln.lstrip().startswith(">")


def _items_readable(sessions_root, acs):
    """項目清單讀得到才判得出項目不存在；讀不到（沒綁 task、檔案寫到一半）不擋寫。"""
    d = _pointer_acs_dir(sessions_root, acs) if sessions_root else None
    return d is None or __import__("item_pointer").task_items(d)[0] is not None


def link_pointers(acs_dir, content, unresolved=None, *, prefer_t1=False, hub_asks=False):
    """ScrollPointerLaw：行內指標（裸寫或反引號包）→ `[指標](/plain#L行)`；已是連結者不動；解析不到 plain 者留指標文字（格式正規化）。
    表格列（| 開頭）：裸寫的「acs | 365」分不出是指標還是兩欄 → 不動；只處理反引號包的與既有連結，「|」一律寫成 `\\|`。"""
    root = Path(acs_dir).parent if acs_dir else None
    ask_spans = __import__("hub_ask_gate").ask_pointer_spans(content or "") if hub_asks else {}

    def wrap(m, table):
        acs, turn, item = m.group("acs"), m.group("turn"), m.group("item")
        text = fmt_pointer(acs, turn, item, table=table)
        from_child = prefer_t1 and acs_dir is not None and acs != Path(acs_dir).name
        tgt = pointer_target(root, acs, turn, item, prefer_t1=from_child) if root else None
        if not tgt and unresolved is not None and (item or not turn[:1].isalpha() or _items_readable(root, acs)):
            unresolved.append(fmt_pointer(acs, turn, item))
        if tgt:
            return "[%s](%s)" % (text, tgt)
        return m.group(0) if m["bracket"] else ("`%s`" % text if table else text)

    def table_link(m):
        ptr = m["ptr"]
        parts = re.split(SP_SEP, _ssel.unfrom(ptr), maxsplit=1)
        if len(parts) == 2 and CHAT_ROUND_RE.fullmatch(parts[1]):
            label = fmt_pointer(*parts, table=True)
        else:
            label = uid_pointer(pointer_uid(ptr), table=True)
        return "[%s%s](%s)" % (label, _ssel.from_of(ptr), m["link"])

    out = []
    for ln, ok in _md_segments(content):
        if not ok or not _LINK_REF_RE.search(ln):
            out.append(ln)
            continue
        table = ln.lstrip().startswith("|")
        ln = _LINK_BT_RE.sub(lambda m: wrap(m, table), ln)
        if table:
            ln = SP_LINKED_RE.sub(table_link, ln)
        else:
            spans = [(x.start(), x.end()) for x in SP_LINKED_RE.finditer(ln)]
            spans.extend(ask_spans.get(ln, ()))
            ln = _LINK_REF_RE.sub(lambda m: m.group(0) if any(x <= m.start() < y for x, y in spans) else wrap(m, False), ln)
        out.append(ln)
    return "\n".join(out)


def pointer_link_check(acs_dir, content, *, hub_asks=False):
    """PointerLinkGate：item block 內引用的指標一律成 [name](path)；
    裸寫／反引號指標自動補連結；解析不到實檔（ACS 或 turn 不存在）→ 拒寫並列出。SESSION_ALLOW_UNLINKED=1 放行（留文字）。"""
    miss = []
    out = link_pointers(acs_dir, content, miss, hub_asks=hub_asks)
    if miss and os.environ.get("SESSION_ALLOW_UNLINKED") != "1":
        raise RuntimeError("指標對不到實檔，無法補成 [name](path) 連結（PointerLinkGate）：%s；"
                           "確認 ACS id／turn 號（turn 須已有檔），或改寫成正確指標" % "、".join(dict.fromkeys(miss)))
    return out


# TurnRefLinkGate：
# 白話裡裸寫的「turn N」「第 NNN 輪」（三位數補零＝turn 號寫法；「第 1 輪」多半是迭代次數，不認）→ scroll 指標連結 [{acs} | {NNN}](/plain#L)。
# 指向哪張卡：回報／轉寫檔（-writer-callback-{acs}／-writer-{acs}）先認來源卡，查無該 turn 才退回本卡。已是連結、反引號內、引文不動。
BARE_TURN_RE = re.compile(r"(?<![\w\[`/|.-])(?:[Tt]urn[ \t]*(?P<a>\d{1,5})|第[ \t]*(?P<b>\d{3,5})[ \t]*輪)(?![\d.])")
_CODE_OR_LINK_RE = re.compile(r"`[^`\n]*`|\[[^\]\n]*\]\([^)\n]*\)")


def link_bare_turns(content, ctx_acs, sessions_root=None, unresolved=None):
    """ctx_acs＝候選 ACS（依序試，第一個有該 turn 實檔者勝）→ 轉換後本文；全都查無 → 原文保留並記入 unresolved。"""
    cands = [a for a in dict.fromkeys(ctx_acs or []) if a]
    if not cands:
        return content

    def wrap(m, table):
        n = int(m.group("a") or m.group("b"))
        for acs in cands:
            tgt = pointer_target(sessions_root, acs, "第 %d 輪" % n)
            if tgt:
                return "[%s](%s)" % (fmt_pointer(acs, "%03d" % n, table=table), tgt)
        if unresolved is not None:
            unresolved.append(m.group(0).strip())
        return m.group(0)
    out = []
    for ln, ok in _md_segments(content):
        if not ok or not BARE_TURN_RE.search(ln):
            out.append(ln)
            continue
        table = ln.lstrip().startswith("|")
        spans = [(x.start(), x.end()) for x in _CODE_OR_LINK_RE.finditer(ln)]
        out.append(BARE_TURN_RE.sub(lambda m: m.group(0) if any(x <= m.start() < y for x, y in spans) else wrap(m, table), ln))
    return "\n".join(out)


def turn_ref_ctx(src, acs=None):
    """裸 turn 引用的候選卡：來源檔名帶 -writer-callback-{acs}／-writer-{acs} → 先該卡，再本卡。"""
    m = re.search(r"-writer-(?:callback-)?(?P<acs>\d{6}-(?:\d{6}-)?[\w-]+?)(?:\.plain)?\.md$", Path(str(src or "")).name)
    return [x for x in ((m.group("acs") if m else None), acs) if x]


def turn_ref_link_check(content, ctx_acs, sessions_root=None):
    """寫入端：裸 turn 引用補連結；對不到實檔 → 拒寫（SESSION_ALLOW_UNLINKED=1 放行，留原文）。"""
    miss = []
    out = __import__("turn_ref_card").link(content, ctx_acs, sessions_root, miss)   # CardNameFirst：同行卡名 → 先認該卡；「該卡／他卡」不退回本卡
    if miss and os.environ.get("SESSION_ALLOW_UNLINKED") != "1":
        raise RuntimeError("提到別的 turn 卻對不到實檔，無法補成 [{acs} | {turn}](路徑) 指標連結（TurnRefLinkGate）：%s；"
                           "改寫成正確的 scroll 指標 `{acs} | {turn}`（他卡的 turn 要寫明是哪張卡），或刪掉這個引用" % "、".join(dict.fromkeys(miss)))
    return out


# NamedWaitGate：
# ai turn／plain 內「等你指示／下一步／決定」類句子，同一行須帶 scroll 指標或 D{n}.{k}，否則拒寫。
IDLE_WAIT_RE = re.compile(r"(?:等|待|等候|等待)你[^。\n]{0,40}?(?:下一步|指示|決定|裁決|回覆|確認|拍板)"
                          r"|等(?:候|待)?(?:你的?)?(?:下一步)?指示")


def idle_wait_unnamed(content):
    """→ 未點名 item block 的等待句（行，前 60 字）清單。"""
    bad = []
    for ln, ok in _md_segments(content):
        if ok and IDLE_WAIT_RE.search(ln) and not (SP_RE.search(ln) or re.search(r"D\d+\.\d+", ln)):
            bad.append(ln.strip()[:60])
    return bad


def idle_wait_check(content):
    bad = idle_wait_unnamed(content)
    if bad:
        raise RuntimeError("「等你下一步指示／等你決定」沒點名是哪個 item block（NamedWaitGate）：%s；"
                           "同一行補 scroll 指標 `{acs} | {turn} | {item}`（或 D{n}.{k}），或刪掉這句" % "；".join(bad))


# ---------------------------------------------------------------- HubDigestLaw
# 中心 ACS 開發端該輪無可動作項（⊢ 待裁／⊢ 待批／⊢ 推翻／⊢ 你 有實際動作；⊢ 接續＝換窗自動接續，恆寫檔響鈴讓討論端 text-to-template plain）→ 不寫 turn、不響鈴、不產 plain，
# 草稿累積到 {acs}/HUB-DIGEST.ndjson；不論累積幾筆都不寫 turn、不響鈴（HubDigestLaw 入帳不看筆數 261106）。下一則真有動作項的 T1（或 session-next 終輪）
# 只附一行「另有 N 件已處理、不用回（明細：…）」，帳內各筆搬進 HUB-DIGEST-archive.ndjson 留存（不丟資料、不展開）。
HUB_DIGEST_NAME = "HUB-DIGEST.ndjson"
HUB_DIGEST_ARCHIVE_NAME = "HUB-DIGEST-archive.ndjson"
HUB_DIGEST_LOCK = ".hub-digest.lock"
ACTION_LINE_RE = re.compile(r"^\s*⊢\s*(待裁|待批|推翻|接續|你)\s*[:：]?\s*(.*)$")
NO_ACTION_FILLER_RE = re.compile(r"[\s、，,；;｜|。.：:（）()「」`→]|不用動作|無需動作|無動作|仍待回|待回|請回|未回|回覆|回|看|對照")


# 對照行（不算新動作）：「D{n}.{k} → 看 turn {n}（`plain`）」或「D{n}.{k} 在 {某中心} 回」（r05 D4：認兩位數＋在某中心回指引）
# ScrollPointerLaw（261105）：「D{n}.{k} → [{acs} | {turn} | D{k}](…)」與裸指標同屬對照行
POINTER_STRIP_RE = re.compile(r"D\d+\.\d+\s*(?:→\s*看\s*turn\s*\d+(?:（`[^`]*`）)?|在\s*[^；;。，,\n]{1,20}?回)"
                              r"|(?:D\d+\.\d+\s*→\s*)?(?:\[\d{6}-(?:\d{6}-)?[^\]\n]*\]\([^)\s]*\)|\d{6}-(?:\d{6}-)?[\w-]+?(?:[ \t]*\\?[|｜][ \t]*[\w-]+){1,2})")


# HubRelayOut：中心 T1 的 ⊢ 你 只是轉述「他卡已在卷軸、使用者還沒回」的待裁
# （回排程卡兩題／等你回 D241.1／他卡待裁），或把交接包 next 欄的「等你回」抄成動作 → 不是新動作：turn-write 整行拿掉、
# 不算可動作項（不因此寫 turn／響鈴）；同行還有真動作只拿掉轉述段。中心 plain 的 T／D 標題寫成這樣也拒寫；原塊仍在卷軸，等使用者自己回。
HUB_RELAY_LEAD_RE = re.compile(r"^[\s>*\-]*(?:[①-⑩]|\d+[.、)）])?\s*(?:📌\s*)?(?:要你做的事|要你做|你要做)?\s*[:：]?\s*")
HUB_RELAY_RE = re.compile(
    r"^(?:請|再)?回(?:覆)?\s*(?!報)[^，,。；;：:（(]{1,16}?卡"                                       # 段首「回排程卡兩題」
    r"|(?:等|待)\s*(?:你|使用者)\s*(?:回覆?|答覆?|裁(?:決|定)?)"                                  # 等你回 D241.1／仍待你回／也還等你回
    r"|他卡(?:的)?(?:待裁|待批|題)"
    r"|[^\s，,。；;：:（(]{1,16}?卡(?:的)?\s*(?:\d+|兩|三|四|幾|各)\s*(?:題|項待裁|個待裁)")      # 排程卡兩題
HUB_RELAY_TAIL_RE = re.compile(r"^\s*(?:理由|rec\b|alt\b|現行已先採)|[|｜]\s*alt\b")
HUB_RELAY_MULTI_RE = re.compile(r"(?:\d+|兩|三|四|幾|各)\s*(?:題|項)[^：:]{0,6}[：:]")   # 「回排程卡兩題：A；B」→ B 也屬轉述   # 轉述段的 rec／alt／理由續段


def _hub_relay_split(rest):
    """頂層（括號／引號外）依「；;｜」與 ②–⑩ 切段。"""
    segs, buf, depth = [], "", 0
    for ch in rest or "":
        if ch in "（(「『[":
            depth += 1
        elif ch in "）)」』]":
            depth = max(0, depth - 1)
        if depth == 0 and (ch in "；;｜" or ch in "②③④⑤⑥⑦⑧⑨⑩"):
            if buf.strip():
                segs.append(buf)
            buf = "" if ch in "；;｜" else ch
            continue
        buf += ch
    if buf.strip():
        segs.append(buf)
    return segs


def hub_relay_line(rest):
    """一段 ⊢ 你 內文（或 T 標題）是否只是轉述他卡待裁／抄交接包「等你回」（HubRelayOut）。"""
    return bool(HUB_RELAY_RE.search(HUB_RELAY_LEAD_RE.sub("", rest or "", count=1)))


def hub_relay_rest(rest):
    """⊢ 你 內文頂層切段，拿掉轉述段（連同緊接的 rec／alt／理由續段）→ (留下的內文, [拿掉的段])；全是轉述 → 留下 ""。"""
    keep, drop, prev, multi = [], [], False, False
    for x in _hub_relay_split(rest):
        if multi and re.match(r"^\s*[①-⑩]", x):
            multi = False
        if hub_relay_line(x) or multi or (prev and HUB_RELAY_TAIL_RE.search(x)):
            drop.append(x.strip())
            multi = multi or (hub_relay_line(x) and bool(HUB_RELAY_MULTI_RE.search(x)))
            prev = True
        else:
            keep.append(x.strip())
            prev = False
    if not drop:
        return rest, []
    return "；".join(keep), drop


def hub_relay_strip(content):
    """中心 T1：⊢ 你 的轉述段拿掉（整行都是轉述 → 整行拿掉）→ (新本文, [拿掉的段])；沒有就原樣（一字不動）。
    ⊢ 待裁 不動：新待裁必用本輪 D{turn}，舊待裁重列已由 CarryoverGuard 擋。"""
    keep, drop = [], []
    for l in (content or "").split("\n"):
        m = ACTION_LINE_RE.match(l)
        if m and m.group(1) == "你":
            left, d = hub_relay_rest(m.group(2))
            if d:
                drop += d
                if left.strip():
                    keep.append(l[:m.start(2)] + left)
                continue
        keep.append(l)
    return ("\n".join(keep), drop) if drop else (content, [])


def t1_actionable(content):
    """草稿是否含使用者可動作項：⊢ 待裁（含舊式延續）／⊢ 待批／⊢ 推翻 → True；
    ⊢ 你 去掉「不用動作」與對照行「D… → 看 turn …」後仍有字 → True；其餘（純 Q 行資訊）→ False。
    HubRelayOut（261108）：⊢ 你 的轉述段（他卡待裁、「等你回」）不算。"""
    for l in (content or "").split("\n"):
        m = ACTION_LINE_RE.match(l)
        if not m:
            continue
        if m.group(1) != "你":
            return True
        rest = POINTER_STRIP_RE.sub("", hub_relay_rest(m.group(2))[0])
        if NO_ACTION_FILLER_RE.sub("", rest).strip() not in ("", "無", "沒有"):
            return True
    return False


# r05 D1 DissentRule：答覆是「不對／有保留」＝使用者前提有誤 → 一定寫（否定才值得讀；肯定不值得讀）。
# 只認行首（去掉清單／粗體記號）或「→」後的結論字，避免把轉述使用者裁決（如「D2 → 不，先看 md」）誤判為反對。
DISSENT_RE = re.compile(r"^(?:[\s>*#\-\d.、）)]|\*\*|Q\d+[^→]*→)*\s*(?:\*\*)?"
                        r"(?:不對|不完全對|不完全是|不太對|有保留|保留意見|前提有誤|不正確|說錯了|不建議|不可行)")


def reply_dissent(content):
    """DissentRule：非引用行以反對／保留結論開頭（或 Q 行「→」後即是）→ True。"""
    return any(DISSENT_RE.match(l) for l in (content or "").split("\n") if l.strip() and not l.lstrip().startswith(">"))


def reply_actionable(content):
    """HubReplyGate（r05 D1，兩端共用）：t1_actionable ∨ DissentRule。只有待裁／待批／推翻／你可動作項或反對意見才寫檔叫醒；
    純肯定、重述原話、單純轉送、已派出通知、對照行（含「D19.1 在 work 中心回」）一律入摘要帳。"""
    return t1_actionable(content) or reply_dissent(content)


def hub_digest_path(acs_dir):
    return Path(acs_dir) / HUB_DIGEST_NAME


@contextlib.contextmanager
def _hub_digest_lock(acs_dir):
    import fcntl
    fd = os.open(str(Path(acs_dir) / HUB_DIGEST_LOCK), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def hub_digest_load(acs_dir):
    """摘要帳 → [{ts, src, text, …}]；缺檔／壞行略過。"""
    try:
        lines = hub_digest_path(acs_dir).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for l in lines:
        try:
            out.append(json.loads(l))
        except ValueError:
            continue
    return out


def hub_digest_add(acs_dir, text, src, now=None, **meta):
    """追加一筆（持 .hub-digest.lock）→ 追加後筆數。"""
    rec = {"ts": _tw_now(now), "src": src, **{k: v for k, v in meta.items() if v is not None}, "text": text}
    with _hub_digest_lock(acs_dir):
        with open(hub_digest_path(acs_dir), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return len(hub_digest_load(acs_dir))


def hub_digest_drop(acs_dir, n):
    """前 n 筆搬進 HUB-DIGEST-archive.ndjson（HubDigestLaw 入帳不看筆數：明細留存不丟；期間他窗新追加者保留）→ 剩餘筆數。"""
    p = hub_digest_path(acs_dir)
    with _hub_digest_lock(acs_dir):
        es = hub_digest_load(acs_dir)
        moved, rest = es[:n], es[n:]
        if moved:
            with open(Path(acs_dir) / HUB_DIGEST_ARCHIVE_NAME, "a", encoding="utf-8") as f:
                f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in moved))
        if rest:
            _atomic_write(p, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rest))
        else:
            p.unlink(missing_ok=True)
        return len(rest)


def hub_digest_archive_rel(acs_dir):
    """明細檔的 repo 根相對路徑（.ai-core/sessions/{acs}/HUB-DIGEST-archive.ndjson）；不在 .ai-core 下 → 檔名。"""
    parts = Path(acs_dir).resolve().parts
    tail = list(parts[parts.index(".ai-core"):]) if ".ai-core" in parts else []
    return "/".join(tail + [HUB_DIGEST_ARCHIVE_NAME])


def hub_digest_line(acs_dir, n):
    """HubDigestLaw 入帳不看筆數（261106）：T1／直答尾端只附一行，不展開累積內容。"""
    return "另有 %d 件已處理、不用回（明細：%s 末 %d 筆）" % (n, hub_digest_archive_rel(acs_dir), n)


def hub_digest_merge(content, entries, acs_dir=None):
    """NoDigestLine（推翻摘要帳的尾端一行）：
    累積項只搬進 HUB-DIGEST-archive.ndjson 留存，turn 不附任何字；hub_digest_line 只留給 hub-digest 查詢用。"""
    return content


def cmd_hub_digest(args):
    acs_dir, _, acs, _ = acs_dir_of(args.acs)
    if not (acs_dir / "SESSION.md").is_file():
        return _emit({"acs": acs, "result": "錯誤：查無 ACS %s" % acs_dir})
    es = hub_digest_load(acs_dir)
    return _emit({"acs": acs, "hub": hub_kind(read_session_fm(acs_dir)), "count": len(es),
                  "path": str(hub_digest_path(acs_dir)),
                  "entries": [{"ts": e.get("ts"), "src": e.get("src"), "head": next(
                      (l for l in str(e.get("text") or "").split("\n") if T1_LINE_RE.match(l.strip())), "")[:120]}
                      for e in es]})


def cmd_progress(args):
    acs_dir, _, _, _ = acs_dir_of(args.acs)
    return _emit(task_progress(acs_dir) or {"result": "查無 task 或 TASKLIST"})


TURN_PLACEHOLDER = "D{turn}"


# ---------------------------------------------------------------- 兄弟模組名稱（置底匯入：容許循環相依）
# 原檔同名重複定義（build_parser、main）：原檔以後出現者為準 → 由後者模組匯入覆蓋本檔前述定義，行為不變。
from sv_config import (  # noqa: E402
    hub_config,
)
from sv_cards_write import (  # noqa: E402
    _atomic_write,
)
from sv_modes import (  # noqa: E402
    hub_kind,
)
from sv_identity import (  # noqa: E402
    hub_name,
)
from sv_notify_state import (  # noqa: E402
    TURN_NAME_RE, acs_dir_of, acs_root, read_session_fm, turn_key,
)
from sv_busy import (  # noqa: E402
    _emit,
)
from sv_relay import (  # noqa: E402
    T1_HEAD_RE, T1_LINE_RE, _tw_dir, _tw_now, task_progress,
)
from sv_plain import (  # noqa: E402
    _repo_rel,
)
