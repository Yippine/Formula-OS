#!/usr/bin/env python3
"""nc_ledger.py — note-complete 機械層（零 LLM，Law 22）。

SSOT：notes-contract/references/note-completion.formula.md §3（G4 上限、G5 ledger）、§4（流程律）。
概念切分與補槽內容屬模型判斷，不在本腳本。

子命令：
  plan   [PATH ...] [--from-audit REPORT] [--out DIR ...] [--level L]   續跑清單／dry-run 計畫（零寫入）
  record --out DIR --source PATH --source-hash H --note PATH --state S [--round N] [--depth N]
         每拆出／補完一篇即記一筆；G4 超限 → 記 needs-human 並 exit 4
  split-done --out DIR --source PATH --source-hash H --count N        R1 分化完成標記
  verify --out DIR --source-hash H --by ID --scope full|fix --claims N --wrong N --unknown N --missing N
         記一次獨立抽驗結果（抽驗者不得是施工者）；nc_check.py 據此判有沒有抽驗過
  check  --out DIR [--source-hash H]                                  G4 上限檢查（唯讀）
  hash   NOTE                                                         complete_hash（去除 level／complete_hash／dirty 三欄）
  ask    --question Q                                                 --ask 問題落收集箱 _inbox/ask/

ledger＝{out}/.complete-ledger.jsonl，只追加；每行一筆
  {"event":"note","source","source_hash","note","state","round","depth","ts"[,"reason"]}
  {"event":"split_done","source","source_hash","import_hash","count","ts"}
  {"event":"verify","source","source_hash","by","scope","claims","wrong","unknown","missing","ts"}
路徑：note 存相對 out 的路徑；source 存相對 ai-core 根（根外存絕對）。
ai-core 根：--aicore-root ≻ 環境變數 AICORE_ROOT ≻ ~/.ai-core（P3）。
退出碼：0 成功｜2 參數｜4 G4 超限（needs-human）｜5 來源不存在（P2）。
"""
import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

OK, USAGE, BLOCKED, NOT_FOUND = 0, 2, 4, 5
LEDGER = ".complete-ledger.jsonl"
RANK = {"split": 1, "whole": 2, "sharp": 3, "plain": 4}
STATES = tuple(RANK) + ("needs-human",)
LIMITS = {"max_files": 30, "max_depth": 3, "max_rounds": 2}
OUTPUT_NAMES = {"candidate-questions.md", LEDGER}
VOLATILE_FM = re.compile(r"^(level|complete_hash|dirty)\s*:.*$\n?", re.M)


# ---------- 基本工具 ----------

def aicore_root(arg=None):
    return Path(arg or os.environ.get("AICORE_ROOT") or "~/.ai-core").expanduser().resolve()


def now():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")
LOCAL_LINK = re.compile(r"(\]\()<?(?![a-zA-Z][a-zA-Z0-9+.-]*:|#)(?:[^)>\n]*/)?([^)>/\n]+)>?\)")
SPLIT_TAIL = re.compile(r"\n## 已分化[ \t]*\n(?:(?!#).*\n?)*\Z")


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()[:16]


def origin_text(path):
    """比對收件原檔與歸檔本：抹掉歸檔才有的差異（本機連結路徑、文末「## 已分化」）。"""
    text = Path(path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    return LOCAL_LINK.sub(r"\1\2)", SPLIT_TAIL.sub("", text)).rstrip()


def split_fm(text):
    """回傳 (frontmatter 文字或 '', 正文)。"""
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            nl = text.find("\n", end + 4)
            return text[4:end + 1], text[nl + 1:] if nl != -1 else ""
    return "", text


def fm_value(fm, key):
    m = re.search(r"^%s\s*:\s*(.*)$" % re.escape(key), fm, re.M)
    return m.group(1).strip().strip("'\"") if m else None


def note_hash(path):
    """complete_hash：內容 hash，排除 level／complete_hash／dirty 三欄（寫回這三欄不改變 hash）。"""
    text = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")
    fm, body = split_fm(text)
    norm = VOLATILE_FM.sub("", fm) + "\n---\n" + body
    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def rel_source(path, root):
    p = Path(path).expanduser().resolve()
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return p.as_posix()


def emit(args, payload, code=OK):
    if args.json:
        print(json.dumps({"ok": code == OK, "code": code, **payload}, ensure_ascii=False))
    else:
        for k, v in payload.items():
            print("%s: %s" % (k, json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v))
    return code


def fail(args, code, msg, **extra):
    print(msg, file=sys.stderr)
    if args.json:
        print(json.dumps({"ok": False, "code": code, "error": msg, **extra}, ensure_ascii=False))
    return code


# ---------- ledger ----------

def read_ledger(out):
    path = Path(out) / LEDGER
    rows = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue      # 中斷殘行不阻斷續跑
    return rows


def append_ledger(out, row):
    """只追加；O_APPEND 單次 write，多窗並行時行不交錯（Law 13）。"""
    Path(out).mkdir(parents=True, exist_ok=True)
    data = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(Path(out) / LEDGER), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def latest_notes(rows, source_hash):
    """同一 source_hash 下每篇 note 的最新一筆（後寫覆蓋先寫）。"""
    out = {}
    for r in rows:
        if r.get("event") == "note" and r.get("source_hash") == source_hash:
            out[r["note"]] = r
    return out


def source_rows(rows, source_hash):
    return [r for r in rows if r.get("source_hash") == source_hash]


def verify_problem(rows, key):
    """抽驗紀錄是否有效：做過全驗、最後一次沒有未改的錯或漏、之後沒再改內容。"""
    seen_full, last, touched = False, None, set()
    for r in source_rows(rows, key):
        if r.get("event") == "verify":
            if r.get("scope") == "fix" and r.get("claims") == 0 and last and (last["wrong"] or last["missing"]):
                continue
            seen_full = seen_full or r.get("scope") == "full"
            last, touched = r, set()
        elif r.get("event") == "note" and r.get("state") in RANK:
            touched.add(r["note"])
    if last is None:
        return "沒有獨立抽驗紀錄"
    if not seen_full:
        return "只有局部複驗，沒做過全驗"
    if last["wrong"] or last["missing"]:
        return "最後一次抽驗還有錯 %d、漏主概念 %d，未複驗" % (last["wrong"], last["missing"])
    if touched:
        return "抽驗後又改過 %d 篇，未複驗：%s" % (len(touched), "、".join(sorted(touched)[:3]))
    return None


# ---------- 來源列舉 ----------

def is_asset_file(p):
    """收集箱內與 md 同主幹的附件目錄（{stem}/…）中的檔不是來源。"""
    for parent in p.parents:
        if (parent.parent / (parent.name + ".md")).is_file():
            return True
        if parent.name == "_inbox":
            break
    return False


def list_dir(d, product_notes, path_filter=None):
    found = []
    for p in sorted(Path(d).rglob("*")):
        if not p.is_file() or any(part.startswith(".") for part in p.relative_to(d).parts):
            continue
        if path_filter is not None and not path_filter(p):
            continue
        if p.name in OUTPUT_NAMES or p.name.endswith(".digest.md") or p.resolve() in product_notes:
            continue
        if is_asset_file(p):
            continue
        found.append(p.resolve())
    return found


def audit_paths(report, root):
    """notes-audit 報告中帶 NG 字樣的行 → 其中的 .md 路徑（NG=0 行略過）。"""
    paths = []
    for line in Path(report).read_text(encoding="utf-8").splitlines():
        if "NG" not in line or re.search(r"NG\s*[=:：]\s*0(\.0+)?(?![.\d])", line):
            continue
        for m in re.findall(r"[`\s(\[]?([^\s`()\[\]|]+\.md)", line):
            for base in (Path.cwd(), root, root.parent):
                cand = (base / m).expanduser() if not m.startswith("/") else Path(m)
                if cand.is_file():
                    paths.append(cand.resolve())
                    break
    return list(dict.fromkeys(paths))


def ledger_dirs(root, outs):
    if outs:
        return [Path(o).resolve() for o in outs]
    dirs = []
    for kind in ("notes", "tasks", "projects", "schedule"):
        dirs += [p.parent.resolve() for p in sorted(root.glob("%s/*/references/%s" % (kind, LEDGER)))]
    return dirs


# ---------- plan ----------

def archived_key(src, out, rows, root):
    """附件連結在歸檔時改寫過 → hash 對不上；同檔名且抹差異後內文相同者＝同一份原文。"""
    for r in rows:
        twin = root / str(r.get("source") or "")
        if twin.name == src.name and twin.is_file() and twin.resolve() != src.resolve() \
                and origin_text(twin) == origin_text(src):
            return r.get("source_hash")
    return None


def classify(src, h, ledgers, target, rel, root):
    """回傳單一來源的計畫項；ledgers＝[(out, rows)]。"""
    for out, rows in ledgers:
        mine = [r for r in rows if h in (r.get("source_hash"), r.get("import_hash"))]
        if not mine:
            continue
        key = mine[0].get("source_hash")
        return plan_known(src, h, out, rows, key, target)
    for out, rows in ledgers:
        key = archived_key(src, out, rows, root)
        if key:
            return plan_known(src, h, out, rows, key, target)
    for out, rows in ledgers:
        if any(r.get("source") == rel for r in rows):
            return {"source": str(src), "source_hash": h, "status": "reopen", "out": str(out),
                    "why": "來源內容已變（hash 不同）→ 舊產物標 dirty 後重跑"}
    return {"source": str(src), "source_hash": h, "status": "new"}


def plan_known(src, h, out, rows, key, target):
    notes = latest_notes(rows, key)
    history = source_rows(rows, key)
    split_done = any(r.get("event") == "split_done" for r in history)
    reached_target = {r["note"] for r in history
                      if r.get("event") == "note" and RANK.get(r.get("state"), 0) >= RANK[target]}
    pending, blocked, done = [], [], []
    for note, r in notes.items():
        path = Path(out) / note
        state = r.get("state")
        if state == "needs-human":
            blocked.append({"note": note, "reason": r.get("reason", "")})
            continue
        reason = note_pending_reason(path, state, target, note in reached_target)
        (pending if reason else done).append({"note": note, "state": state, **({"why": reason} if reason else {})})
    item = {"source": str(src), "source_hash": key, "out": str(out), "split_done": split_done,
            "pending": pending, "blocked": blocked, "done": [d["note"] for d in done]}
    if blocked and not pending and split_done:
        item["status"] = "blocked"
    elif not split_done:
        item["status"], item["phase"] = "resume", "split"
    elif pending:
        item["status"], item["phase"] = "resume", "fill"
    elif why := verify_problem(rows, key):
        item.update(status="resume", phase="verify", why=why)
    else:
        item["status"] = "skip"
    return item


def note_pending_reason(path, state, target, reached_target=False):
    if not path.is_file():
        return "missing"
    split_parent = state == "split" and reached_target
    if RANK.get(state, 0) < RANK[target] and not split_parent:
        return "below-target"
    fm, _ = split_fm(path.read_text(encoding="utf-8"))
    if (fm_value(fm, "dirty") or "").lower() == "true":
        return "dirty"
    ch = fm_value(fm, "complete_hash")
    if ch and ch != note_hash(path):
        return "edited-after-complete"
    return None


def cmd_plan(args):
    root = aicore_root(args.aicore_root)
    ledgers = [(d, read_ledger(d)) for d in ledger_dirs(root, args.out)]
    products = {(d / r["note"]).resolve() for d, rows in ledgers for r in rows if r.get("event") == "note"}
    srcs, missing, mode = [], [], "paths"
    if args.from_audit:
        if not Path(args.from_audit).is_file():
            return fail(args, NOT_FOUND, "找不到 audit 報告：%s" % args.from_audit)
        srcs, mode = audit_paths(args.from_audit, root), "from-audit"
    elif args.paths:
        for p in args.paths:
            q = Path(p).expanduser()
            if q.is_dir():
                srcs += list_dir(q, products)
            elif q.is_file():
                srcs.append(q.resolve())
            else:
                missing.append(p)
    else:
        inbox = root / "notes" / "_inbox"
        srcs, mode = (list_dir(inbox, products) if inbox.is_dir() else []), "inbox"
    if missing and not srcs:
        return fail(args, NOT_FOUND, "來源不存在：%s" % ", ".join(missing), missing=missing)
    items = [classify(s, file_hash(s), ledgers, args.level, rel_source(s, root), root) for s in dict.fromkeys(srcs)]
    counts = {}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    return emit(args, {"mode": mode, "level": args.level, "aicore_root": str(root),
                       "ledgers": [str(d) for d, _ in ledgers], "counts": counts,
                       "missing": missing, "items": items})


# ---------- record / split-done / check ----------

def g4_violation(rows, key, note, rnd, depth, lim):
    notes = latest_notes(rows, key)
    if note not in notes and len(notes) >= lim["max_files"]:
        return "每份原文產出 > %d 檔" % lim["max_files"]
    if depth is not None and depth > lim["max_depth"]:
        return "拆檔樹深 %d > %d" % (depth, lim["max_depth"])
    if rnd is not None and rnd > lim["max_rounds"]:
        return "補完輪數 %d > %d" % (rnd, lim["max_rounds"])
    return None


def limits_of(args):
    return {"max_files": args.max_files, "max_depth": args.max_depth, "max_rounds": args.max_rounds}


def cmd_record(args):
    root = aicore_root(args.aicore_root)
    out = Path(args.out).resolve()
    note_rel = os.path.relpath(Path(args.note).resolve(), out)
    row = {"event": "note", "source": rel_source(args.source, root), "source_hash": args.source_hash,
           "note": Path(note_rel).as_posix(), "state": args.state, "round": args.round,
           "depth": args.depth, "ts": now()}
    if args.reason:
        row["reason"] = args.reason
    rows = read_ledger(out)
    why = None if args.state == "needs-human" else g4_violation(
        rows, args.source_hash, row["note"], args.round, args.depth, limits_of(args))
    if why:
        row.update(state="needs-human", reason=why)
        append_ledger(out, row)
        return fail(args, BLOCKED, "G4 超限：%s → needs-human" % why, row=row)
    append_ledger(out, row)
    return emit(args, {"recorded": row})


def cmd_split_done(args):
    root = aicore_root(args.aicore_root)
    src = Path(args.source).expanduser()
    if not src.is_file():
        return fail(args, NOT_FOUND, "來源不存在：%s" % args.source)
    row = {"event": "split_done", "source": rel_source(src, root), "source_hash": args.source_hash,
           "import_hash": file_hash(src), "count": args.count, "ts": now()}
    append_ledger(Path(args.out).resolve(), row)
    return emit(args, {"recorded": row})


def cmd_verify(args):
    out = Path(args.out).resolve()
    known = [r for r in source_rows(read_ledger(out), args.source_hash) if r.get("event") == "note"]
    if not known:
        return fail(args, NOT_FOUND, "帳上沒有這份原文的產物：%s" % args.source_hash)
    if min(args.claims, args.wrong, args.unknown, args.missing) < 0 or args.wrong + args.unknown > args.claims:
        return fail(args, USAGE, "條數不合：錯＋無法判定不可多於抽驗條數，且不可為負")
    if args.scope == "full" and args.claims == 0:
        return fail(args, USAGE, "全驗的抽驗條數不可為 0")
    row = {"event": "verify", "source": known[0]["source"], "source_hash": args.source_hash, "by": args.by,
           "scope": args.scope, "claims": args.claims, "wrong": args.wrong, "unknown": args.unknown,
           "missing": args.missing, "ts": now()}
    append_ledger(out, row)
    return emit(args, {"recorded": row})


def cmd_check(args):
    rows = read_ledger(Path(args.out).resolve())
    lim = limits_of(args)
    keys = [args.source_hash] if args.source_hash else list(dict.fromkeys(
        r["source_hash"] for r in rows if r.get("source_hash")))
    report, over = [], False
    for k in keys:
        notes = latest_notes(rows, k)
        depth = max([r.get("depth") or 0 for r in notes.values()] or [0])
        rnd = max([r.get("round") or 0 for r in notes.values()] or [0])
        nh = [n for n, r in notes.items() if r.get("state") == "needs-human"]
        flags = []
        if len(notes) > lim["max_files"]:
            flags.append("files")
        if depth > lim["max_depth"]:
            flags.append("depth")
        if rnd > lim["max_rounds"]:
            flags.append("rounds")
        over = over or bool(flags or nh)
        report.append({"source_hash": k, "files": len(notes), "max_depth": depth, "max_round": rnd,
                       "over": flags, "needs_human": nh})
    payload = {"limits": lim, "sources": report}
    return emit(args, payload, BLOCKED if over else OK)


# ---------- hash / ask ----------

def cmd_hash(args):
    if not Path(args.note).is_file():
        return fail(args, NOT_FOUND, "note 不存在：%s" % args.note)
    return emit(args, {"note": args.note, "complete_hash": note_hash(args.note)})


def ask_slug(q):
    words = re.findall(r"[A-Za-z0-9]+", q.lower())
    return "-".join(words[:6]) or "question"


def cmd_ask(args):
    root = aicore_root(args.aicore_root)
    ts = _dt.datetime.now()
    path = root / "notes" / "_inbox" / "ask" / ("%s-%s.md" % (ts.strftime("%y%m%d-%H%M%S"), ask_slug(args.question)))
    if args.dry_run:
        return emit(args, {"path": str(path), "written": False})
    path.parent.mkdir(parents=True, exist_ok=True)
    body = ("---\ntitle: %s\nsource: ask\ncreated: %s\n---\n\n## 問題\n\n%s\n"
            % (json.dumps(args.question, ensure_ascii=False), ts.strftime("%Y-%m-%d"), args.question))
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
        os.link(tmp, path)          # P6 原子落檔；同名已存在 → FileExistsError，不覆寫
    finally:
        os.unlink(tmp)
    return emit(args, {"path": str(path), "written": True})


# ---------- CLI ----------

def build_parser():
    ap = argparse.ArgumentParser(prog="nc_ledger.py", description="note-complete 機械層（ledger／續跑／G4）")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--aicore-root", help="ai-core 根（≻ AICORE_ROOT ≻ ~/.ai-core）")
    common.add_argument("--json", action="store_true", help="stdout 恰一行 JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)
    _add = sub.add_parser
    sub.add_parser = lambda *a, **k: _add(*a, parents=[common], **k)

    p = sub.add_parser("plan", help="續跑清單／dry-run 計畫（零寫入）")
    p.add_argument("paths", nargs="*")
    p.add_argument("--from-audit")
    p.add_argument("--out", action="append", help="ledger 所在目錄，可重複；省略＝掃 ai-core 各容器 references/")
    p.add_argument("--level", choices=("whole", "sharp", "plain"), default="whole")

    def lim(q):
        q.add_argument("--max-files", type=int, default=LIMITS["max_files"])
        q.add_argument("--max-depth", type=int, default=LIMITS["max_depth"])
        q.add_argument("--max-rounds", type=int, default=LIMITS["max_rounds"])

    r = sub.add_parser("record", help="記一筆 note 狀態（G4 閘）")
    for a in ("--out", "--source", "--source-hash", "--note"):
        r.add_argument(a, required=True)
    r.add_argument("--state", required=True, choices=STATES)
    r.add_argument("--round", type=int)
    r.add_argument("--depth", type=int)
    r.add_argument("--reason")
    lim(r)

    s = sub.add_parser("split-done", help="R1 分化完成標記")
    for a in ("--out", "--source", "--source-hash"):
        s.add_argument(a, required=True)
    s.add_argument("--count", type=int, required=True)

    v = sub.add_parser("verify", help="記一次獨立抽驗結果")
    for a in ("--out", "--source-hash", "--by"):
        v.add_argument(a, required=True)
    v.add_argument("--scope", required=True, choices=("full", "fix"), help="full＝整份抽驗；fix＝只複驗改正處")
    for a, h in (("--claims", "抽驗幾條主張"), ("--wrong", "錯幾條"), ("--unknown", "無法判定幾條"), ("--missing", "漏幾個主概念（含一篇混多主題）")):
        v.add_argument(a, type=int, required=True, help=h)

    c = sub.add_parser("check", help="G4 上限檢查（唯讀）")
    c.add_argument("--out", required=True)
    c.add_argument("--source-hash")
    lim(c)

    h = sub.add_parser("hash", help="complete_hash")
    h.add_argument("note")

    k = sub.add_parser("ask", help="--ask 問題落收集箱")
    k.add_argument("--question", required=True)
    k.add_argument("--dry-run", action="store_true")
    return ap


def main(argv=None):
    ap = build_parser()
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return USAGE if e.code else OK
    handler = {"plan": cmd_plan, "record": cmd_record, "split-done": cmd_split_done,
               "verify": cmd_verify, "check": cmd_check, "hash": cmd_hash, "ask": cmd_ask}[args.cmd]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
