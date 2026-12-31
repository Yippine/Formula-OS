#!/usr/bin/env python3
"""ledger_index — 帳本衍生索引（r4 §4.2 S2；ledgers-contract L12 DerivedIndexLaw：gitignored、可刪可重建）。

$$\\text{Index}=\\text{SQLite}(\\{root\\}/.cache/ledger\\text{-}index.db)=\\{files,\\;ledgers,\\;docs\\_fts(\\text{CJK 雙字詞＋英數詞，unicode61})\\}；\\;
\\text{增量}=\\text{ndjson 只讀新位元組（inode 變／變短＝整檔重讀）}\\;\\vee\\;\\text{yaml／json／md 整檔（mtime·size 變才重讀）}$$

- 來源：personas/*/ledgers/ 的實例（事件 NDJSON 含輪替段；現值 YAML；快照 JSON；搬家前的 md 帳本塊也收，條目同 YAML）
  ∪ sessions/ 與 repo `.claude/state/` 中「有型別的實例」（檔名對得上 instance_of＝session｜repo 型別的 naming；repo＝.ai-core 指向本 root 的 CLAUDE_PROJECT_DIR ∪ LEDGER_INDEX_REPOS）。
- owner 鍵（docs.persona 欄）：人格＝slug；session＝`acs:{acs}`（卡外的 sessions/*.yaml＝`sessions`）；repo＝`repo:{目錄名}`；ledgers 表另帶 scope∈{persona,session,repo}＋kind。
- 一列＝一筆記錄（event）或一個條目（state）或一個鍵（config）；欄位 persona／ledger／rid／ts／kind／ref／w／text／bg。
- 只讀帳本、只寫索引；索引壞或缺 → 呼叫端退化（LedgerRecall），不影響真相。
用法：ledger_index.py {update|rebuild|query Q|stats} [--root R] [--persona P] [--ledger T] [--limit N] [--json]
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_core as C  # noqa: E402

CJK = re.compile(r"[㐀-鿿豈-﫿぀-ヿ가-힯]+")
WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*")
SCHEMA = """
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, inode INTEGER, size INTEGER, mtime REAL, offset INTEGER);
CREATE TABLE IF NOT EXISTS ledgers(persona TEXT, ledger TEXT, shape TEXT, path TEXT, mtime REAL, scope TEXT, kind TEXT, PRIMARY KEY(persona, ledger));
CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(path UNINDEXED, persona UNINDEXED, ledger UNINDEXED, rid UNINDEXED,
  ts UNINDEXED, kind UNINDEXED, ref UNINDEXED, w UNINDEXED, text UNINDEXED, bg, tokenize='unicode61');
"""


def bigrams(text):
    """CJK 連續段 → 重疊雙字詞（單字段保留單字）；英數 → 小寫詞。"""
    out = []
    for seg in CJK.findall(text or ""):
        out += [seg] if len(seg) == 1 else [seg[i:i + 2] for i in range(len(seg) - 1)]
    out += [w.lower() for w in WORD.findall(text or "")]
    return out


def db_path(root):
    return Path(root) / ".cache" / "ledger-index.db"


def connect(root):
    p = db_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p), timeout=5)
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(ledgers)")}
    for c in ("scope", "kind"):   # 舊索引（P4 前）補欄；衍生物，不需搬資料
        if c not in cols:
            con.execute("ALTER TABLE ledgers ADD COLUMN %s TEXT" % c)
    return con


def text_of(x):
    if isinstance(x, dict):
        for k in ("text", "label", "title", "summary", "kind"):
            if x.get(k):
                return str(x[k])
        return json.dumps(x, ensure_ascii=False)[:500]
    return str(x)


def flat(x):
    return " ".join(C.strings_of(x)) if isinstance(x, (dict, list)) else str(x or "")


def rows_event(lines, persona, ledger):
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or not (r.get("id") or r.get("ts")):
            continue
        v = r.get("v") if "v" in r or r.get("id") else {k: x for k, x in r.items() if k != "ts"}   # 無信封的 repo 日誌：整列當內容
        yield (r.get("id") or str(r["ts"]), r.get("ts"), r.get("op"), r.get("ref"), r.get("w"), text_of(v) if v else r.get("op"),
               flat(v) + " " + str(r.get("quote") or ""))


def rows_state(doc):
    for it in (doc or {}).get("items") or []:
        if isinstance(it, dict) and not it.get("valid_to"):
            yield (it.get("id"), it.get("updated") or it.get("since"), "item", it.get("ref"), it.get("w"), it.get("text") or text_of(it),
                   "%s %s %s" % (it.get("text") or flat(it), it.get("quote") or "", it.get("section") or ""))
    for k, v in ((doc or {}).get("values") or {}).items():
        yield (k, (doc or {}).get("updated"), "value", None, None, "%s: %s" % (k, json.dumps(v, ensure_ascii=False)), "%s %s" % (k, flat(v)))


def rows_md(text):
    pv = C.PV()
    head, body = pv.split_block(text)
    sec = None
    for ln in body.splitlines():
        m = pv.SECTION_RE.match(ln)
        if m:
            sec = m.group(1)
            continue
        it = pv.parse_item(ln)
        if it and not it["meta"].get("valid_to"):
            yield (it["id"], pv.iso_t(it["meta"].get("since"), "since"), "item", it["meta"].get("ref"), None, it["text"],
                   "%s %s %s" % (it["text"], it["meta"].get("quote") or "", sec or ""))


SUFFIX = (".ndjson", ".jsonl", ".yaml", ".json", ".md")
SHAPE = {".ndjson": "event", ".jsonl": "event", ".yaml": "state", ".md": "state", ".json": "snapshot"}


def repo_roots(root):
    """已登記 repo＝{CLAUDE_PROJECT_DIR 且其 .ai-core 指向本 root} ∪ LEDGER_INDEX_REPOS（os.pathsep 分隔）；無 .claude/state 者略過。"""
    out, me = [], Path(root).resolve()
    pd = os.environ.get("CLAUDE_PROJECT_DIR")
    raw = ([pd] if pd and (Path(pd) / ".ai-core").exists() and (Path(pd) / ".ai-core").resolve() == me else [])
    for r in raw + [x for x in (os.environ.get("LEDGER_INDEX_REPOS") or "").split(os.pathsep) if x]:
        p = Path(r).expanduser().resolve()
        if (p / ".claude" / "state").is_dir() and p not in out:
            out.append(p)
    return out


def typed_patterns(root, inst):
    """instance_of＝inst 的型別 naming → [(regex, type id, kind)]；{acs}/{hub}/{persona} 等佔位→單段萬用。"""
    out = []
    for tid, v in C.list_types(root).items():
        t = v[0] or {}
        if (t.get("instance_of") or "persona") != inst:
            continue
        n = t.get("naming") or ("sessions/{acs}/{id}.{ext}" if inst == "session" else "{repo}/.claude/state/{id}.{ext}")
        n = n.replace("{id}", str(tid)).replace("{ext}", str(t.get("format") or "ndjson"))
        if inst == "repo":
            n = n[len("{repo}/"):] if n.startswith("{repo}/") else n
        elif not n.startswith("sessions/"):
            continue
        rx = re.escape(n)
        for ph in re.findall(r"\\\{(\w+)\\\}", rx):
            rx = rx.replace("\\{%s\\}" % ph, "(?P<%s>[^/]+)" % ph if ph == "acs" and "(?P<acs>" not in rx else "[^/]+")
        out.append((re.compile("^%s$" % rx), tid, t.get("kind")))
    return out


def _match(pats, rel):
    for rx, tid, kind in pats:
        m = rx.match(rel)
        if m:
            return tid, kind, m.groupdict().get("acs")
    return None


def sources(root, persona=None, repos=None):
    """→ (owner, ledger, path, scope, kind)；persona 給定＝只掃該人格。"""
    pd = C.PP.personas_dir(root)
    kinds = {k: (v[0] or {}).get("kind") for k, v in C.list_types(root).items()}
    for d in sorted(pd.glob("*/ledgers")) if pd.is_dir() else []:
        slug = d.parent.name
        if slug in ("archived", "ledgers", "templates") or (persona and slug != persona):
            continue
        for f in sorted(d.iterdir()):
            if f.is_file() and f.suffix in (".ndjson", ".yaml", ".json", ".md") and not f.name.startswith("."):
                ledger = f.name.split(".")[0]
                yield slug, ledger, f, "persona", kinds.get(ledger)
    if persona:
        return
    sd, pats = Path(root) / "sessions", typed_patterns(root, "session")
    for f in sorted(list(sd.glob("*")) + list(sd.glob("*/*"))) if sd.is_dir() and pats else []:
        hit = f.is_file() and f.suffix in SUFFIX and _match(pats, f.relative_to(root).as_posix())
        if hit:
            yield ("acs:%s" % hit[2]) if hit[2] else "sessions", hit[0], f, "session", hit[1]
    pats = typed_patterns(root, "repo")
    for r in (repo_roots(root) if repos is None else [Path(x) for x in repos]) if pats else []:
        st = r / ".claude" / "state"
        for f in sorted(st.iterdir()) if st.is_dir() else []:
            hit = f.is_file() and f.suffix in SUFFIX and _match(pats, f.relative_to(r).as_posix())
            if hit:
                yield "repo:%s" % r.name, hit[0], f, "repo", hit[1]


def _insert(con, f, slug, ledger, rows):
    con.executemany("INSERT INTO docs(path,persona,ledger,rid,ts,kind,ref,w,text,bg) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    [(str(f), slug, ledger, r[0], r[1], r[2], r[3], r[4], (r[5] or "")[:2000], " ".join(bigrams(r[6])))
                     for r in rows])


def index_file(con, slug, ledger, f, st, scope="persona", kind=None):
    prev = con.execute("SELECT inode, size, mtime, offset FROM files WHERE path=?", (str(f),)).fetchone()
    if SHAPE[f.suffix] == "event":
        start = prev[3] if prev and prev[0] == st.st_ino and st.st_size >= prev[3] else 0
        if prev and start == prev[3] and st.st_size == prev[1]:
            return 0
        if start == 0:
            con.execute("DELETE FROM docs WHERE path=?", (str(f),))
        with open(f, "rb") as fh:
            fh.seek(start)
            data = fh.read()
        cut = data.rfind(b"\n") + 1                     # 只收完整行（寫到一半的行下次再讀）
        lines = data[:cut].decode("utf-8", "replace").splitlines()
        rows = list(rows_event(lines, slug, ledger))
        offset = start + cut
    else:
        if prev and prev[1] == st.st_size and prev[2] == st.st_mtime:
            return 0
        con.execute("DELETE FROM docs WHERE path=?", (str(f),))
        text = f.read_text(encoding="utf-8", errors="replace")
        if f.suffix == ".md":
            rows = list(rows_md(text))
        elif f.suffix == ".yaml":
            rows = list(rows_state(C.yaml_load(text) or {}))
        else:
            try:
                d = json.loads(text)
            except ValueError:
                d = {}
            d = d if isinstance(d, dict) else {"data": d}
            rows = [(ledger, d.get("generated_at"), "snapshot", None, None, ledger, flat(d.get("data", d))[:50000])]
        offset = st.st_size
    _insert(con, f, slug, ledger, rows)
    con.execute("INSERT OR REPLACE INTO files(path,inode,size,mtime,offset) VALUES (?,?,?,?,?)",
                (str(f), st.st_ino, st.st_size, st.st_mtime, offset))
    con.execute("INSERT OR REPLACE INTO ledgers(persona,ledger,shape,path,mtime,scope,kind) VALUES (?,?,?,?,?,?,?)",
                (slug, ledger, SHAPE[f.suffix], str(f), st.st_mtime, scope, kind))
    return len(rows)


def update(root, persona=None, repos=None):
    """增量更新；回傳 {files, rows, ms}。檔案消失 → 刪其列。"""
    t0 = time.time()
    con = connect(root)
    n = files = 0
    seen = set()
    with con:
        for slug, ledger, f, scope, kind in sources(root, persona, repos):
            seen.add(str(f))
            st = f.stat()
            k = index_file(con, slug, ledger, f, st, scope, kind)
            n += k
            files += 1
        for (p,) in con.execute("SELECT path FROM files").fetchall():
            if p not in seen and (not persona or "/personas/%s/" % persona in p):
                con.execute("DELETE FROM docs WHERE path=?", (p,))
                con.execute("DELETE FROM files WHERE path=?", (p,))
                con.execute("DELETE FROM ledgers WHERE path=?", (p,))
    con.close()
    return {"files": files, "rows": n, "ms": round((time.time() - t0) * 1000, 1)}


def rebuild(root):
    p = db_path(root)
    for x in (p, Path(str(p) + "-wal"), Path(str(p) + "-shm")):
        if x.exists():
            os.unlink(x)
    return update(root)


def query(root, q, personas=None, ledger=None, limit=20):
    """BM25（FTS5 rank，愈小愈相關）＋結構條件（人格、帳本）先收斂；→ [dict]。"""
    toks = [t.replace('"', "") for t in bigrams(q)]
    if not toks or not db_path(root).exists():
        return []
    con = connect(root)
    where, args = ["docs MATCH ?"], [" OR ".join('"%s"' % t for t in dict.fromkeys(toks))]
    if personas:
        where.append("persona IN (%s)" % ",".join("?" * len(personas)))
        args += list(personas)
    if ledger:
        where.append("ledger=?")
        args.append(ledger)
    sql = ("SELECT persona, ledger, rid, ts, kind, ref, w, text, bm25(docs) AS r FROM docs WHERE %s ORDER BY r LIMIT ?"
           % " AND ".join(where))
    rows = con.execute(sql, args + [limit]).fetchall()
    con.close()
    keys = ("persona", "ledger", "rid", "ts", "kind", "ref", "w", "text", "bm25")
    return [dict(zip(keys, r)) for r in rows]


def stats(root):
    if not db_path(root).exists():
        return {"exists": False}
    con = connect(root)
    out = {"exists": True, "files": con.execute("SELECT count(*) FROM files").fetchone()[0],
           "rows": con.execute("SELECT count(*) FROM docs").fetchone()[0],
           "ledgers": con.execute("SELECT count(*) FROM ledgers").fetchone()[0], "path": str(db_path(root))}
    con.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="帳本衍生索引（SQLite FTS5；可刪可重建）")
    ap.add_argument("cmd", choices=["update", "rebuild", "query", "stats"])
    ap.add_argument("q", nargs="?")
    for f in ("--root", "--persona", "--ledger"):
        ap.add_argument(f)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    if a.cmd == "update":
        out = update(root, a.persona)
    elif a.cmd == "rebuild":
        out = rebuild(root)
    elif a.cmd == "stats":
        out = stats(root)
    else:
        if not a.q:
            ap.error("query 需要查詢字串")
        out = query(root, a.q, [a.persona] if a.persona else None, a.ledger, a.limit)
    if a.json or a.cmd != "query":
        print(json.dumps(out, ensure_ascii=False, indent=1 if a.json else None))
    else:
        for r in out:
            print("%.2f %s:%s#%s %s〔ref: %s〕" % (r["bm25"], r["persona"], r["ledger"], r["rid"], r["text"][:80], r["ref"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
