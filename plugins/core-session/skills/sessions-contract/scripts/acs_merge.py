#!/usr/bin/env python3
"""acs_merge.py — 安全合併兩個 ACS（OneCardOneACS）

Merge(主 ACS ← 被併 ACS) = Guard → Snapshot(留痕＝全部將改檔的合併前全文) → CopyTurns → SessionList → SessionFm
  → Inbox → Callbacks → Scroll → Cards → Archive(被併 ACS)；任一步前皆只算不寫（預設 dry-run），--apply 才寫。

為何「拷入主 ACS 接續編號」而不是「主 ACS 加 merge_from 指標」：
  - session-read／session-check／scroll sync／notify 全部只看「本 ACS 的 turns/＋SESSIONLIST.json」；merge_from 在
    session-schemas 定義為純審計欄（不做自動合併演算法），沒有任何讀取端會跟著指標走 → 指標法＝被併 turns 對讀取端消失。
  - 拷入＝讀取端零改動即讀得到；原檔不動、隨被併 ACS 整包封存到 sessions/archived/{acs}/（Archive≠Delete），
    兩份並存＝資料不遺失；主 ACS 另寫 MERGED-{被併}.json（舊路徑 → 新路徑對照）＋SESSION.md merge_from 記血緣。
  - 可還原：--revert 依留痕刪掉拷入檔（僅限內容未再被改者）、還原所有改過的檔、把被併 ACS 移回 sessions/。
編號：SingleCounterLaw——主 ACS 全域最大號（SESSIONLIST ∪ turns 實檔）之後，依被併 ACS 原號序接續（001→max+1…，
  範圍檔 a-b 兩端同映射；同號 user／ai／plain 同映射）；目錄對應 develop→主 develop、discuss→主 discuss（writer 收件夾）、
  其他子目錄（discuss-*／solo）同名；不覆蓋（目的檔已存在 → 拒絕）。檔案內容逐位元組拷貝（不改字）。
不遺失清單：
  turns（含 develop／discuss*／solo 子目錄、plain、writer）→ 拷入；非 turn 名檔留在封存處並列 untouched
  SESSIONLIST.json → 被併 entries 依新號接上（orig_index／merged_from 註記）；turn_count＝新最大號
  SESSION.md → claude_session_ids／references／related／tags 聯集；merge_from += 被併；children 去被併、併入被併的 children
    （該子 ACS 的 parent 改指主 ACS）；被併 task ≠ 主 task → 被併 task 加進 references（task:{名}）並輸出提示
  INBOX.marker → 被併未消費交辦（含尚未完成的認領）依新路徑接到主 INBOX（主 offset 不動 → 仍是未消費）
  CALLBACKS.json → 被併 pending 回報轉登主 ACS（新 id、writer_turn 改新路徑）；他 ACS 登記「回報給被併 ACS」的 pending
    → from_acs 改指主 ACS（否則會回報到已封存 ACS）
  SCROLL → 被併卷軸仍在的單位（未送）依新路徑轉成主 ACS 單位、待批 pending_y 聯集，接尾渲染（AppendLaw，主卷軸既有位元組不動）；
    主卷軸 sync.seen 登記全部拷入檔（已送過的舊單位不會被 sync 當新檔重新接上）；被併卷軸若有使用者改過未送的單位 → 列 scroll_edited
    （原文隨封存保留，請人工對照）
  卡片 → 同時掛兩 ACS 的卡：ACS 只留主、Scroll 只留主；只掛被併 ACS 的卡：主 ACS 不在任何卡 → 改綁主，否則拒絕（先 card_merge 合卡）
被併 ACS 最後整包移至 {root}/sessions/archived/{acs}/，SESSION.md status: archived＋merged_into（不刪任何檔；task 不封存）。
Guard（恆拒）：同一 ACS、任一方查無／已封存、被併為中心 ACS、封存目的地已存在、拷入目的檔已存在。
開著的窗：兩 ACS develop_ccs／discuss_ccs 在線（claude agents --json）→ 照做，輸出 reopen[]（被併窗須改開主 ACS）。

子命令（單一 JSON stdout；預設 dry-run）：
  acs_merge.py --into {主 ACS} --from {被併 ACS} [--apply] [--cards F] [--no-cards]
  acs_merge.py --revert [--id ID] [--force]
留痕：~/.claude/state/card-rank/acs-merge/{id}.json（合併前／後全文、拷入檔清單＋sha、搬移）；撤銷後改名 .reverted。
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fsio  # noqa: E402
import session_views as sv  # noqa: E402
import card_rank as cr  # noqa: E402
import card_merge as cm  # noqa: E402
import scroll as sc  # noqa: E402

FM_RE = re.compile(r"^---\n(.*?)\n---", re.S)
LIST_KEYS = ("claude_session_ids", "references", "related", "tags")


class MergeError(Exception):
    pass


# ---------------------------------------------------------------- 基礎

def now_iso():
    return sv._tw_now()


def fsha(p):
    return hashlib.sha1(Path(p).read_bytes()).hexdigest()[:16]


def read(p):
    try:
        return Path(p).read_text(encoding="utf-8")
    except OSError:
        return None


def record_dir():
    return cr.state_dir() / "acs-merge"


def resolve(acs):
    d, _repo, name, _root = sv.acs_dir_of(acs)
    if not (d / "SESSION.md").is_file():
        arch = d.parent / "archived" / name
        raise MergeError("查無 ACS：%s%s" % (acs, "（已封存於 %s）" % arch if (arch / "SESSION.md").is_file() else ""))
    return d, name


def fm_of(acs_dir):
    return sv.read_session_fm(acs_dir)


def fm_set(text, key, value):
    """SESSION.md 前言單行改寫（保留其他行與格式）；無此鍵 → 插在結尾 --- 之前。value 已是 YAML 字面。"""
    m = FM_RE.match(text)
    if not m:
        raise MergeError("SESSION.md 無前言")
    fm = m.group(0)
    line = "%s: %s" % (key, value)
    if re.search(r"(?m)^%s:.*$" % re.escape(key), fm):
        fm = re.sub(r"(?m)^%s:.*$" % re.escape(key), lambda _: line, fm, count=1)
    else:
        fm = fm[:-3] + line + "\n---"
    return fm + text[m.end():]


def jlist(vals):
    return json.dumps(list(vals), ensure_ascii=False)


def as_list(v):
    if v is None:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def union(a, b, drop=()):
    out = []
    for x in as_list(a) + as_list(b):
        if x and x not in out and x not in drop:
            out.append(x)
    return out


@contextlib.contextmanager
def flock(path, apply=True):
    if not apply:
        yield
        return
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


# ---------------------------------------------------------------- turns

def turn_files(acs_dir):
    """→ [(子目錄名|"", 檔名, match)]：turns/ 與其子目錄內合 TURN_NAME_RE 的檔；其餘 → untouched。"""
    base = Path(acs_dir) / "turns"
    hits, other = [], []
    if not base.is_dir():
        return hits, other
    for f in sorted(base.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(base)
        m = sv.TURN_NAME_RE.match(f.name)
        if m and len(rel.parts) <= 2:
            hits.append(("" if len(rel.parts) == 1 else rel.parts[0], f.name, m))
        else:
            other.append(("turns/" + rel.as_posix()))
    return hits, other


def dest_dir(main_dir, sub, kind):
    """被併檔所在子目錄 → 主 ACS 對應目錄（相對 ACS 根）。"""
    split = sv._is_split(main_dir)
    writer = (kind or "").startswith("writer")
    if sub in ("", "develop"):
        if sub == "" and writer:
            return "turns/discuss" if split else "turns"
        return "turns/develop" if split else "turns"
    if sub == "discuss":
        return "turns/discuss" if split else ("turns" if writer else "turns/discuss")
    return "turns/" + sub


def plan_turns(main_dir, src_dir, main_sl):
    hits, other = turn_files(src_dir)
    idxs = set()
    for _sub, _n, m in hits:
        idxs.add(int(m.group("a")))
        if m.group("b"):
            idxs.add(int(m.group("b")))
    base = sv._tw_global_max(main_dir, main_sl.get("turns") or [])
    imap = {i: base + k + 1 for k, i in enumerate(sorted(idxs))}
    copies = []
    for sub, name, m in hits:
        a = imap[int(m.group("a"))]
        tail = name[m.end("a"):]
        if m.group("b"):
            tail = "-%03d" % imap[int(m.group("b"))] + name[m.end("b"):]
        new = "%s/%03d%s" % (dest_dir(main_dir, sub, m.group("kind")), a, tail)
        old = ("turns/%s/%s" % (sub, name)) if sub else ("turns/%s" % name)
        if (Path(main_dir) / new).exists():
            raise MergeError("拷入目的檔已存在：%s" % new)
        copies.append({"old": old, "new": new})
    return imap, copies, other, base


def remap_rel(rel, pmap):
    """ACS 根相對路徑（turns/...）→ 新路徑；不在對照 → None。"""
    return pmap.get(str(rel).lstrip("./"))


def remap_repo_rel(path, src, main, pmap):
    """repo 根相對／絕對路徑中 sessions/{src}/turns/... → sessions/{main}/{新}；不是被併 turn → 原樣。"""
    s = str(path)
    key = "sessions/%s/" % src
    if key not in s:
        return s
    head, tail = s.split(key, 1)
    new = pmap.get(tail)
    return (head + "sessions/%s/%s" % (main, new)) if new else s


# ---------------------------------------------------------------- 計畫

def _plan_turn_list(main_dir, src_dir, src, snap):
    """turns＋SESSIONLIST（I45 自 plan 拆出，本體逐字搬移）"""
    msl_p = main_dir / "SESSIONLIST.json"
    msl = json.loads(snap(msl_p) or '{"turns": []}')
    msl.setdefault("turns", [])
    ssl = json.loads(snap(src_dir / "SESSIONLIST.json") or '{"turns": []}')
    imap, copies, other, base = plan_turns(main_dir, src_dir, msl)
    pmap = {c["old"]: c["new"] for c in copies}
    new_turns = []
    for t in ssl.get("turns") or []:
        e = dict(t)
        try:
            e["index"] = imap.get(int(t.get("index")), t.get("index"))
        except (TypeError, ValueError):
            pass
        if e.get("supersedes"):   # 指同一張子卡的輪號，跟著改；不改會誤藏主卡同號的輪
            e["supersedes"] = [imap.get(int(n), n) if str(n).isdigit() else n for n in as_list(e["supersedes"])]
        for k in ("user", "ai", "path"):
            if isinstance(e.get(k), str) and e[k]:
                e[k] = remap_rel(e[k], pmap) or e[k]
        e["orig_index"], e["merged_from"] = t.get("index"), src
        new_turns.append(e)
    msl["turns"] += sorted(new_turns, key=lambda x: int(x.get("index") or 0))
    tc = max([base] + list(imap.values()))
    msl["turn_count"] = tc
    msl["generated_at"] = now_iso()
    post = {str(msl_p): json.dumps(msl, ensure_ascii=False, indent=2) + "\n"}
    return post, imap, copies, other, base, pmap, tc


def _plan_session_md(main, src, main_dir, src_dir, mfm, sfm, tc, snap, post, notes):
    """SESSION.md（主／被併／子）（I45 自 plan 拆出）"""
    mtext = snap(main_dir / "SESSION.md")
    for k in LIST_KEYS:
        drop = (main, src) if k == "related" else ()
        mtext = fm_set(mtext, k, jlist(union(mfm.get(k), sfm.get(k), drop)))
    mtask, stask = str(mfm.get("task") or ""), str(sfm.get("task") or "")
    if stask and stask != mtask:
        refs = union(fm_of_text(mtext).get("references"), ["task:%s" % stask])
        mtext = fm_set(mtext, "references", jlist(refs))
        notes.append("兩 ACS 綁不同 task：主 %s 保留；被併 task %s 已列入主 ACS references（task 本身不動、不封存）" % (mtask or "（無）", stask))
    mtext = fm_set(mtext, "merge_from", jlist(union(mfm.get("merge_from"), [src])))
    s_children = as_list(sfm.get("children"))
    mtext = fm_set(mtext, "children", jlist(union([c for c in as_list(mfm.get("children")) if c != src], s_children, (main, src))))
    mtext = fm_set(mtext, "turn_count", str(tc))
    mtext = fm_set(mtext, "modified", now_iso())
    post[str(main_dir / "SESSION.md")] = mtext
    stext = snap(src_dir / "SESSION.md")
    stext = fm_set(fm_set(fm_set(stext, "status", "archived"), "merged_into", json.dumps(main)), "modified", now_iso())
    post[str(src_dir / "SESSION.md")] = stext   # 寫完再整包搬到 archived/
    for ch in s_children:
        if ch == main:
            continue
        try:
            cdir, _ = resolve(ch)
        except MergeError:
            notes.append("被併 ACS 的子 ACS %s 查無，parent 未改" % ch)
            continue
        post[str(cdir / "SESSION.md")] = fm_set(snap(cdir / "SESSION.md"), "parent", json.dumps(main))
    if sfm.get("parent") and sfm.get("parent") != main:
        notes.append("被併 ACS 的 parent %s ≠ 主 ACS；該父 ACS children 仍列被併 id（封存處可追）" % sfm.get("parent"))
    return s_children


def _plan_inbox(main_dir, src_dir, pmap, snap, post):
    """INBOX（I45 自 plan 拆出）"""
    import inbox_claims
    with flock(src_dir / sv.TURN_LOCK_NAME):
        for name in ("INBOX.marker", ".session-check-offset", ".session-go-offset", inbox_claims.NAME):
            snap(src_dir / name)
        _, off = sv.inbox_state(src_dir, "develop")
        doc = inbox_claims.load(src_dir, off)
        if doc is None:
            raise MergeError("被併卡認領檔損壞，請先進場修復")
        pending = set(inbox_claims.unread(src_dir, off, None, doc, merging=True))
    inbox_add = []
    for ln in (snap(src_dir / "INBOX.marker") or "").splitlines():
        parts = ln.split("\t")
        if not parts or not parts[-1]:
            continue
        if parts[-1] in pending:
            pending.remove(parts[-1])
            new = remap_rel(parts[-1], pmap)
            if new:
                inbox_add.append("\t".join(parts[:-1] + [new]))
    if inbox_add:
        cur = snap(main_dir / "INBOX.marker") or ""
        post[str(main_dir / "INBOX.marker")] = cur + ("" if not cur or cur.endswith("\n") else "\n") + "\n".join(inbox_add) + "\n"
    return inbox_add


def _plan_callbacks(main, src, main_dir, src_dir, pmap, snap, post):
    """CALLBACKS（被併收到的 pending → 主；他 ACS 等著回報給被併 → 改回報主）（I45 自 plan 拆出）"""
    cb_moved, cb_redirect = [], []
    sreg = json.loads(read(src_dir / "CALLBACKS.json") or '{"callbacks": []}')
    pend = [c for c in sreg.get("callbacks") or [] if c.get("status") == "pending"]
    if pend:
        mreg = json.loads(snap(main_dir / "CALLBACKS.json") or '{"callbacks": []}')
        mreg.setdefault("callbacks", [])
        for c in pend:
            n = dict(c, id=_next_cb(mreg), orig_id=c.get("id"), merged_from=src,
                     writer_turn=remap_repo_rel(c.get("writer_turn") or "", src, main, pmap))
            mreg["callbacks"].append(n)
            cb_moved.append({"from": c.get("id"), "to": n["id"]})
        post[str(main_dir / "CALLBACKS.json")] = json.dumps(mreg, ensure_ascii=False, indent=2) + "\n"
    for root in sv.ai_core_roots(include_repos=True):
        sd = Path(root) / "sessions"
        if not sd.is_dir():
            continue
        for reg_p in sorted(sd.glob("*/CALLBACKS.json")):
            if reg_p.parent in (src_dir, main_dir) or str(reg_p) in post:
                continue
            try:
                reg = json.loads(reg_p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            hit = False
            for c in reg.get("callbacks") or []:
                if c.get("status") == "pending" and sv.split_target(str(c.get("from_acs") or ""))[1] == src:
                    c["from_acs_orig"], c["from_acs"] = c["from_acs"], main
                    hit = True
                    cb_redirect.append({"acs": reg_p.parent.name, "id": c.get("id")})
            if hit:
                snap(reg_p)
                post[str(reg_p)] = json.dumps(reg, ensure_ascii=False, indent=2) + "\n"
    return cb_moved, cb_redirect


def _plan_scroll(main, src, main_dir, src_dir, pmap, copies, snap, notes):
    """SCROLL（I45 自 plan 拆出）"""
    sdata = sc.load(src_dir)
    mdata = sc.load(main_dir)
    snap(main_dir / sc.JSON_NAME)
    snap(main_dir / sc.MD_NAME)
    floor0 = sc._bootstrap_floor(main_dir)
    s_md = read(src_dir / sc.MD_NAME)
    edited = []
    if (s_md or "").strip():
        try:
            _p, units = sc.edited_units(src_dir, sdata, s_md)
            edited = [u for u, v in units.items() if v[2]] + (["%s/_preface" % src] if _p.strip() else [])
        except Exception as e:  # noqa: BLE001 — 解析失敗只提示
            notes.append("被併卷軸閱讀面解析失敗（%s），原檔隨封存保留" % e)
    scroll_units = []
    uids = {e.get("uid") for e in mdata["entries"]}
    for e in sdata["entries"]:
        ne = {k: v for k, v in e.items() if k not in ("seq", "uid", "body_sha", "rendered")}
        p = sc.abs_of(src_dir, e.get("path") or "")
        try:
            rel_in = p.relative_to(src_dir).as_posix()
        except ValueError:
            rel_in = None
        if rel_in and rel_in in pmap:
            ne["path"] = sc.rel_of(main_dir, main_dir / pmap[rel_in])
            ne["sha"] = e.get("sha")
        ne["acs"], ne["merged_from"], ne["orig_uid"] = main, src, e.get("uid")
        ne["body_sha"], ne["rendered"] = None, False
        uid = sc._uid_of(main, ne.get("path") or "", e.get("item"), ne)
        if uid in uids:
            raise MergeError("卷軸單位 uid 撞名：%s" % uid)
        uids.add(uid)
        mdata["seq"] = int(mdata.get("seq") or 0) + 1
        ne["seq"], ne["uid"] = mdata["seq"], uid
        mdata["entries"].append(ne)
        scroll_units.append({"from": e.get("uid"), "to": uid})
    have = {p.get("id") for p in mdata.get("pending_y") or []}
    for p in sdata.get("pending_y") or []:
        if p.get("id") not in have:
            q = dict(p, merged_from=src)
            if q.get("src"):
                q["src"] = remap_repo_rel(q["src"], src, main, pmap)
            mdata.setdefault("pending_y", []).append(q)
    st = mdata.get("sync") or {"floor": floor0, "seen": [], "refs": []}
    seen = list(st.get("seen") or [])
    for c in copies:
        r = sc.rel_of(main_dir, main_dir / c["new"])
        if r not in seen:
            seen.append(r)
    refs = list(st.get("refs") or [])
    for r in (sdata.get("sync") or {}).get("refs") or []:
        if r not in refs:
            refs.append(r)
    mdata["sync"] = dict(st, seen=seen, refs=refs[-200:])
    if sdata.get("taken_by") and not mdata.get("taken_by"):
        mdata["taken_by"], mdata["taken_at"] = sdata["taken_by"], sdata.get("taken_at")
        notes.append("主 ACS 卷軸承接被併的接管中心 taken_by=%s" % sdata["taken_by"])
    return mdata, edited, scroll_units


def plan(args):
    main_dir, main = resolve(args.into)
    src_dir, src = resolve(args.src)
    if main == src:
        raise MergeError("主 ACS 與被併 ACS 相同")
    files = {str(d / "SESSION.md"): read(d / "SESSION.md") for d in (main_dir, src_dir)}
    mfm, sfm = (fm_of_text(files[str(d / "SESSION.md")]) for d in (main_dir, src_dir))
    for name, f in ((main, mfm), (src, sfm)):
        if str(f.get("status") or "") == "archived":
            raise MergeError("%s 已封存" % name)
    for name, d in ((main, main_dir), (src, src_dir)):
        if sc._store._home.frozen(d):
            raise MergeError("%s 的卷軸帳本已交接中心：先 scroll_ledger.py handover --from-hub %s --apply 再合併" % (name, name))
    if sv.hub_kind(sfm):
        raise MergeError("被併 ACS %s 是中心 ACS（中心永不封存）" % src)
    arch = src_dir.parent / "archived" / src
    if arch.exists():
        raise MergeError("封存目的地已存在：%s" % arch)


    def snap(p):
        p = str(p)
        if p not in files:
            files[p] = read(p)
        return files[p]

    # turns＋SESSIONLIST
    post, imap, copies, other, base, pmap, tc = _plan_turn_list(main_dir, src_dir, src, snap)

    # SESSION.md（主／被併／子）
    notes = []
    s_children = _plan_session_md(main, src, main_dir, src_dir, mfm, sfm, tc, snap, post, notes)

    # INBOX
    inbox_add = _plan_inbox(main_dir, src_dir, pmap, snap, post)

    # CALLBACKS
    cb_moved, cb_redirect = _plan_callbacks(main, src, main_dir, src_dir, pmap, snap, post)

    # SCROLL
    mdata, edited, scroll_units = _plan_scroll(main, src, main_dir, src_dir, pmap, copies, snap, notes)

    # 卡片
    cards = {"changed": [], "files": {}}
    if not args.no_cards:
        cards = plan_cards(args, main, src)
        for p, (pre, new) in cards["files"].items():
            files.setdefault(p, pre)
            post[p] = new

    snap(main_dir / ("MERGED-%s.json" % src))
    # 開著的窗
    reopen, live_main = live_windows(src, sfm), live_windows(main, mfm)
    return {"main": main, "src": src, "main_dir": main_dir, "src_dir": src_dir, "archive_to": arch,
            "copies": copies, "untouched": other, "imap": imap, "base": base, "turn_count": tc,
            "files": files, "post": post, "mdata": mdata, "scroll_units": scroll_units, "scroll_edited": edited,
            "inbox_add": inbox_add, "cb_moved": cb_moved, "cb_redirect": cb_redirect, "cards": cards["changed"],
            "notes": notes, "reopen": reopen, "live_main": live_main,
            "turns_before": {"main": len(turn_files(main_dir)[0]), "src": len(turn_files(src_dir)[0])}}


def fm_of_text(text):
    m = FM_RE.match(text)
    return (sv.yaml.safe_load(m.group(1)) or {}) if m else {}


def _next_cb(reg):
    n = 0
    for c in reg.get("callbacks") or []:
        m = re.fullmatch(r"cb(\d+)", str(c.get("id", "")))
        if m:
            n = max(n, int(m.group(1)))
    return "cb%03d" % (n + 1)


def card_files(args):
    if args.cards or os.environ.get("SESSION_CARDS"):
        return [str(sv.cards_path(args))]
    return [str(p) for p in sv.hub_cards_paths().values()]


def plan_cards(args, main, src):
    out = {"changed": [], "files": {}}
    holders = []   # (path, repo, card, body)
    for p in card_files(args):
        text = read(p)
        if text is None:
            continue
        data = sv.yaml.safe_load(text) or {}
        for r, cards in data.items():
            if str(r).startswith("_") or not isinstance(cards, dict):
                continue
            for c, body in cards.items():
                if str(c).startswith("_") or not isinstance(body, dict):
                    continue
                vals = cr.card_acs(body)
                if main in vals or src in vals:
                    holders.append((p, str(r), str(c), body))
    main_cards = [(p, r, c) for p, r, c, b in holders if main in cr.card_acs(b)]
    for p, r, c, body in holders:
        vals = cr.card_acs(body)
        if src not in vals:
            continue
        if main not in vals and main_cards:
            raise MergeError("被併 ACS 掛在卡 %s/%s，主 ACS 在卡 %s；請先 card_merge.py --into %s --from %s/%s 合卡"
                             % (r, c, "、".join("%s/%s" % (a, b) for _, a, b in main_cards), "%s/%s" % main_cards[0][1:], r, c))
        text = out["files"].get(p, (None, read(p)))[1]
        items = sv.existing_to_items(body.get("ACS"))
        keep = [(l, v) for l, v in items if sv.split_status(str(v))[0] == main] or [(None, main)]
        text = sv.set_field(text, r, c, "ACS", keep[:1])
        sitems = [(l, v) for l, v in sv.existing_to_items(body.get("Scroll")) if "/%s/" % src not in str(v)]
        if body.get("Scroll") is not None or sitems:
            text = sv.set_field(text, r, c, "Scroll", sitems[:1] or [(None, ".ai-core/sessions/%s/SCROLL.md" % main)])
        pre = out["files"].get(p, (read(p), None))[0]
        out["files"][p] = (pre, text)
        out["changed"].append({"cards": p, "card": "%s/%s" % (r, c), "ACS": [v for _, v in items], "→": main})
    return out


def live_windows(acs, fm):
    ids = []
    if fm.get("develop_ccs"):
        ids.append(("develop", str(fm["develop_ccs"])))
    for x in as_list(fm.get("discuss_ccs")):
        ids.append(("discuss", x))
    if not ids:
        return []
    try:
        jobs = sv.agents_json() or []
    except Exception:  # noqa: BLE001 — 無法查在線 → 全列（保守）
        return [{"acs": acs, "role": r, "ccs": c, "live": None} for r, c in ids]
    out = []
    for r, c in ids:   # 在 agent views 清單上（working／blocked＝開著；done＝可 resume）都列，附 state 與窗名
        j = next((j for j in jobs if isinstance(j, dict) and sv.ccs_match(c, str(j.get("sessionId") or ""))), None)
        if j:
            out.append({"acs": acs, "role": r, "ccs": c, "state": j.get("state"), "name": j.get("name")})
    return out


# ---------------------------------------------------------------- 套用

def apply(res, args):
    rd = record_dir()
    rd.mkdir(parents=True, exist_ok=True)
    with flock(rd / ".merge.lock"):
        return _apply_locked(res, rd)


def _apply_locked(res, rd):
    main_dir, src_dir = res["main_dir"], res["src_dir"]
    rid = time.strftime("%y%m%d-%H%M%S")
    rp = rd / ("%s.json" % rid)
    n = 0
    while rp.exists():
        n += 1
        rp = rd / ("%s.%02d.json" % (rid, n))
    rec = {"id": rp.stem, "ts": now_iso(), "main": res["main"], "src": res["src"], "main_dir": str(main_dir),
           "src_dir": str(src_dir), "archive_to": str(res["archive_to"]), "pre": res["files"], "post": {}, "copies": [],
           "cards_files": sorted({c["cards"] for c in res["cards"]}),
           "state": "started"}

    def save_record():
        sv._atomic_write(str(rp), json.dumps(rec, ensure_ascii=False, indent=1), 0o644)
    save_record()   # 先留痕（合併前全文）再動檔；之後每完成一步就更新，中途斷掉也撤得回來
    try:
        return rp, _apply_steps(res, rec, rp, save_record)
    except Exception as e:
        if rec["state"] == "started":
            rp.unlink()   # 還沒動任何檔
            raise
        raise MergeError("合併做到一半失敗（%s）；先撤銷再重跑：acs_merge.py --revert --id %s" % (e, rp.stem)) from e


@contextlib.contextmanager
def _merge_locks(main, source, original, paths):
    dirs = {main, source} | {Path(p).parent for p in paths if Path(p).name == "SESSION.md" and Path(p).parent != original
                             and Path(p).parent.is_dir()}   # 子卡已搬走 → 不鎖，留給後面的內容比對回報 conflict
    with contextlib.ExitStack() as stack:
        for name in (sv.DEVELOP_CLAIM_LOCK, sv.TURN_LOCK_NAME):
            for directory in sorted(dirs):
                stack.enter_context(flock(directory / name))
        yield


def _apply_steps(res, rec, rp, save_record):
    """state：started（未動檔）→ copying → writing → moving → done；rec 記到哪、revert 就撤到哪。"""
    main_dir, src_dir = res["main_dir"], res["src_dir"]
    with _merge_locks(main_dir, src_dir, src_dir, res["files"]), \
            sc.scroll_lock(main_dir), sc.scroll_lock(src_dir):
        for p, pre in res["files"].items():   # 共編律：計畫後被改 → 中止（尚未動任何檔）
            if read(p) != pre:   # 含卷軸：拿舊卷軸算出的 pending_y／sync 寫回會蓋掉別窗剛加的
                raise MergeError("%s 於計算後被改動，請重跑" % p)
        rec["state"] = "copying"
        for c in res["copies"]:
            dst = main_dir / c["new"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(dst), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            os.close(fd)
            rec["copies"].append({"old": c["old"], "new": c["new"], "sha": fsha(src_dir / c["old"])})
            save_record()
            shutil.copy2(src_dir / c["old"], dst)
        marker = str(main_dir / ("MERGED-%s.json" % res["src"]))
        rec["state"], rec["post"] = "writing", dict(res["post"])
        rec["post"][marker] = json.dumps(
            {"merged_from": res["src"], "ts": rec["ts"], "record": str(rp), "turns": {c["old"]: c["new"] for c in res["copies"]},
             "scroll_units": res["scroll_units"], "callbacks": res["cb_moved"]}, ensure_ascii=False, indent=1) + "\n"
        save_record()
        for p, t in res["post"].items():
            if t != res["files"].get(p):
                sv._atomic_write(p, t, os.stat(p).st_mode if os.path.exists(p) else None)

        def remember(path, text):
            rec["post"][path] = text
            save_record()

        with fsio.journal_writes([main_dir / sc.JSON_NAME, main_dir / sc.MD_NAME], remember):
            flush = _write_scroll(res, main_dir)
        sv._atomic_write(marker, rec["post"][marker])

        rec["state"] = "moving"
        save_record()
        res["archive_to"].parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src_dir), str(res["archive_to"]))
    rec["state"] = "done"
    save_record()
    return flush


def _write_scroll(res, main_dir):
    # 卷軸：重讀主卷軸（鎖內）＋套入新單位後接尾渲染
    mdata = sc.load(main_dir)
    newu = [e for e in res["mdata"]["entries"] if e.get("merged_from") == res["src"] and not e.get("rendered")]
    for e in newu:
        mdata["seq"] = int(mdata.get("seq") or 0) + 1
        e["seq"] = mdata["seq"]
        mdata["entries"].append(e)
    mdata["pending_y"], mdata["sync"] = res["mdata"].get("pending_y") or [], res["mdata"]["sync"]
    if res["mdata"].get("taken_by") and not mdata.get("taken_by"):
        mdata["taken_by"], mdata["taken_at"] = res["mdata"]["taken_by"], res["mdata"].get("taken_at")
    flush = sc.flush(main_dir, mdata) if newu else {"mode": "noop"}
    sc.save(main_dir, mdata)
    return flush


# ---------------------------------------------------------------- 撤銷

def pick(rid):
    d = record_dir()
    if rid:
        p = d / ("%s.json" % rid)
        return p if p.is_file() else None
    recs = sorted(d.glob("*.json"), key=lambda x: (x.stat().st_mtime_ns, x.name)) if d.is_dir() else []
    return recs[-1] if recs else None


def revert(args):
    rd = record_dir()
    if not rd.is_dir():
        return {"result": "error", "error": "查無合併紀錄"}
    with flock(rd / ".merge.lock"):
        return _revert_locked(args)


def _revert_locked(args):
    rp = pick(args.id)
    if not rp:
        return {"result": "error", "error": "查無合併紀錄"}
    rec = json.loads(rp.read_text(encoding="utf-8"))
    main_dir, src_dir, arch = Path(rec["main_dir"]), Path(rec["src_dir"]), Path(rec["archive_to"])
    source = arch if arch.is_dir() else src_dir
    if not main_dir.is_dir() or not source.is_dir():
        return {"result": "conflict", "id": rec["id"], "conflicts": ["主 ACS 或被併 ACS 目錄不見了"]}
    with _merge_locks(main_dir, source, src_dir, rec["pre"]), \
            sc.scroll_lock(main_dir), sc.scroll_lock(source):
        return _restore(args, rp, rec, main_dir, src_dir, arch)


def _restore_files(rec, src_dir, arch, force, conflicts):
    restore = {}
    if rec["state"] in ("started", "copying"):
        return restore
    # 舊紀錄可能缺 post，無法證明是合併寫入的內容就列衝突。
    for p in sorted(rec["pre"].keys() | rec["post"].keys()):
        path = Path(p)
        if arch.is_dir() and src_dir in path.parents:
            path = arch / path.relative_to(src_dir)
        cur, pre = read(path), rec["pre"].get(p)
        if cur == pre:
            continue
        if p in rec["post"] and cur == rec["post"][p]:
            restore[p] = pre
        elif rec["state"] == "done" and p in rec.get("cards_files", []) and cur is not None:
            restore[p], issues = cm.revert_text(pre, rec["post"][p], cur, force)
            conflicts.extend(issues)
        else:
            conflicts.append("合併後又被改過：%s" % p)
            if force:
                restore[p] = pre
    return restore


def _restore(args, rp, rec, main_dir, src_dir, arch):
    conflicts = []
    done, moved = rec.get("state") == "done", arch.is_dir()
    if src_dir.exists() and (done or moved):
        conflicts.append("被併 ACS 目錄已存在：%s" % src_dir)
    if not done and not moved and not src_dir.exists():
        conflicts.append("被併 ACS 原處與封存處都不見了：%s" % src_dir)
    if done and not moved:
        conflicts.append("封存處不見了：%s" % arch)
    for c in rec["copies"]:
        p = main_dir / c["new"]
        if not p.exists() or fsha(p) == c["sha"]:
            continue
        partial = rec["state"] == "copying" and c is rec["copies"][-1]
        if not partial or not (src_dir / c["old"]).read_bytes().startswith(p.read_bytes()):
            conflicts.append("拷入檔合併後被改過：%s" % c["new"])
    restore = _restore_files(rec, src_dir, arch, args.force, conflicts)
    if conflicts and not args.force:
        return {"result": "conflict", "id": rec["id"], "conflicts": conflicts, "hint": "--force 仍以合併前內容覆蓋"}
    if moved and rec["state"] not in ("started", "copying") and not src_dir.exists():
        shutil.move(str(arch), str(src_dir))
    for p, pre in restore.items():
        if pre is None:
            Path(p).unlink(missing_ok=True)
        else:
            sv._atomic_write(p, pre, os.stat(p).st_mode if os.path.exists(p) else None)
    removed = 0
    for c in rec["copies"]:
        p = main_dir / c["new"]
        if p.exists():
            p.unlink()
            removed += 1
    rp.rename(rp.with_suffix(".reverted"))
    return {"result": "reverted", "id": rec["id"], "main": rec["main"], "src": rec["src"], "restored_to": str(src_dir),
            "removed_copies": removed, "conflicts_forced": conflicts}


# ---------------------------------------------------------------- CLI

def summary(res, applied=None, flush=None):
    out = {"result": "applied" if applied else "dry-run", "main": res["main"], "src": res["src"],
           "archive_to": str(res["archive_to"]),
           "turns": {"main_before": res["turns_before"]["main"], "src": res["turns_before"]["src"],
                     "copied": len(res["copies"]), "main_after": res["turns_before"]["main"] + len(res["copies"]),
                     "index_map": {"%03d" % k: "%03d" % v for k, v in sorted(res["imap"].items())},
                     "turn_count": res["turn_count"]},
           "untouched": res["untouched"], "scroll_units": len(res["scroll_units"]), "scroll_edited": res["scroll_edited"],
           "inbox_unconsumed": len(res["inbox_add"]), "callbacks_moved": res["cb_moved"],
           "callbacks_redirected": res["cb_redirect"], "cards": res["cards"], "notes": res["notes"],
           "reopen": res["reopen"], "live_main": res["live_main"],
           "files": sorted(p for p, t in res["post"].items() if t != res["files"].get(p))}
    if applied:
        out.update(record=str(applied), revert="acs_merge.py --revert --id %s" % Path(applied).stem, scroll_flush=flush)
    else:
        out["hint"] = "確認後加 --apply"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--into", help="主 ACS（保留）")
    ap.add_argument("--from", dest="src", help="被併 ACS（併入後封存）")
    ap.add_argument("--cards", help="只處理此卡檔（預設全部中心卡檔）")
    ap.add_argument("--hub"); ap.add_argument("--cards-hub", dest="cards_hub")
    ap.add_argument("--no-cards", action="store_true", help="不動卡片檔")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true")
    g.add_argument("--revert", action="store_true")
    ap.add_argument("--id"); ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.revert:
            out = revert(args)
        else:
            if not args.into or not args.src:
                ap.error("需 --into {主 ACS} 與 --from {被併 ACS}")
            res = plan(args)
            if args.apply:
                rp, flush = apply(res, args)
                out = summary(res, rp, flush)
            else:
                out = summary(res)
    except (MergeError, sv.CardsError, RuntimeError) as e:
        out = {"result": "error", "error": str(e)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("result") not in ("error", "conflict") else 2


if __name__ == "__main__":
    sys.exit(main())
