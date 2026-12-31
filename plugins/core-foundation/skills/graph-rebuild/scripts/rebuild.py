#!/usr/bin/env python3
"""
graph-rebuild: markdown SSOT (.ai-core/**.md) -> SQLite graph index cache.
Deterministic, zero-LLM extraction.

Modes:
    full（預設）      : 寫入 graph.db.tmp -> 完成後 os.replace() 原子換檔（重建期間舊 db 可查）
    --incremental    : dirty-list ∪ 全樹 mtime+size 快篩 -> sha256 確認 -> 子圖寫回
    --incremental --dirty-only : 只處理 dirty-list 路徑（秒級日常路徑）

Usage:
    python3 rebuild.py [--root <KC-root>] [--incremental [--dirty-only]] [--stats] [--json]

Exit codes:
    0 = 成功
    1 = 內部錯誤 / 依賴缺失（PyYAML）
    2 = 參數誤用（argparse 保留）

Concurrency（I07 hardening）:
    - graph.db: PRAGMA journal_mode=WAL + busy_timeout=10000
    - dirty-list 讀寫: fcntl.flock（鎖檔 .ai-core/graph-dirty.lock，與 h11 hook 共用）
    - meta 表: schema_version / build_complete / built_at（query 端以此判定圖完整性）

Output: {root}/.ai-core/graph.db
"""
import argparse
import datetime as _dt
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import info_parse as IP  # noqa: E402
from graph_resolve import (  # noqa: E402,F401  解析層；舊呼叫端仍可經 rebuild 取用
    CANONICAL_FILES, Indexes, _variants, resolve_info, resolve_target, strip_wikilink_syntax,
)


def _json_default(o):
    """YAML frontmatter 可能含 date/datetime 物件，JSON 不原生支援，一律轉字串。"""
    if isinstance(o, (_dt.date, _dt.datetime)):
        return o.isoformat()
    return str(o)


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, default=_json_default)

try:
    import yaml
except ImportError:
    print("需要 PyYAML：pip install pyyaml", file=sys.stderr)
    sys.exit(1)

# ── 掃描邊界 ──────────────────────────────────────────────
# .scroll-snapshots＝卷軸寫入前的自動備份，內容與卷軸正本重複，入圖只會灌大索引（261225 實測占 86% 的邊）
SKIP_DIR_NAMES = {".cache", ".obsidian", "resources", "node_modules", ".git", ".scroll-snapshots"}


def _skip_dir(parent: str, name: str) -> bool:
    """目錄是否不下探。.ai-core/tmp 是 7 天自清的暫存區（261225 實測占清掉卷軸備份後 45% 的節點）；
    只擋 .ai-core 正下方那一層，其他位置叫 tmp 的目錄照收。"""
    return name in SKIP_DIR_NAMES or (name == "tmp" and os.path.basename(parent) == ".ai-core")


def _in_skipped_dir(rel: str) -> bool:
    dirs = Path(rel).parts[:-1]
    return any(_skip_dir(parent, name) for parent, name in zip(("",) + dirs, dirs))


# 路徑 → 實體型別（label）推斷表，依 .ai-core/{X}/ 第一段目錄名。
# 未列目錄走 _dir_to_label fallback（去尾複數 s 單數化），新增實體型別免改程式碼；
# 此表只保留 fallback 推不出／需明示的映射（label 不影響是否入圖，僅影響分類名）。
DIR_TO_LABEL = {
    "notes": "note",
    "tasks": "task",
    "memory": "memory",
    "projects": "project",
    "events": "event",
    "sessions": "session",
    "repos": "repo",
    "schedule": "schedule",
    "self": "self",
    "videos": "video",
}


def _dir_to_label(dirname: str) -> str:
    """schema v4：未知目錄自動推導 label——AI Core 實體目錄慣例為英文複數，
    去尾 s 單數化（videos→video）；非複數形（chat/config）原樣即 label，不再落 other。"""
    if dirname in DIR_TO_LABEL:
        return DIR_TO_LABEL[dirname]
    if len(dirname) > 3 and dirname.endswith("s") and not dirname.endswith("ss"):
        return dirname[:-1]
    return dirname

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n?", re.DOTALL)
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]")
# I02 誤報過濾：純數字/時間戳（01:06:37, 12/31, 2026-07-03）、含 $（數學記號如 [[1, 0]]、LaTeX）、含換行
WIKILINK_NOISE_RE = re.compile(
    r"^[\d\s,.\-:/]+$"       # 純數字/標點（矩陣、時間戳、日期）
)
# markdown 相對路徑連結 [text](path.md) — 排除 http(s) 外部連結與 wikilink 語法
MDLINK_RE = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+\.md)(?:#[^)]*)?\)")

# session formula 層命名律（B2：{scope}.l{n}.formula.md，單層 token）
FORMULA_LAYER_RE = re.compile(r"\.l\d+\.formula\.md$")

# frontmatter 關聯欄位 → edge type（各自成 type）
RELATION_FIELDS = ["related", "references", "blocked_by", "blocks", "parent", "follows_from"]

# 目錄型實體的正規檔名：node name = 父目錄名（非檔名 stem "TASK"）

# schema v2（I07）：meta 表 + edges.unresolved 專欄 + 圖走訪索引 + FTS5 trigram（繁中可用）
# schema v3（I09）：frontmatter description 併入 nodes_fts.body（DDL 不變，索引覆蓋語意變 → 升版強制全量重建）
# schema v4：label fallback 動態化（other → 目錄名單數化）+ VIDEO.md 入 CANONICAL_FILES
# schema v5（R5 P2）：nodes_fts 加 name 欄（檔名 stem，無 frontmatter title 的檔案如
# 「Groq API Key.md」body 只含金鑰值、無 title → 全不可搜；name 欄補這個缺口）；
# 欄位置附加於尾（id, title, body, name）以保留既有 snippet(nodes_fts, 2, ...) 的欄位索引（body=2）
# schema v6：.info.md 的 triple 抽成關係邊（type＝關係詞、reason='triple'、properties 帶 subject／object／unconfirmed），
# info 節點 name 去掉 .info；meta 加 info_shape_sha（形狀檔變更 → 全部 info 重抽）
SCHEMA_VERSION = "6"

SCHEMA = """
CREATE TABLE nodes (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    name TEXT NOT NULL,
    title TEXT,
    status TEXT,
    path TEXT NOT NULL,
    properties TEXT
);

CREATE TABLE edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    target_id TEXT,
    type TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 1.0,
    reason TEXT NOT NULL DEFAULT 'extracted',
    unresolved INTEGER NOT NULL DEFAULT 0,
    properties TEXT
);

CREATE TABLE file_hashes (
    path TEXT PRIMARY KEY,
    mtime_ns INTEGER NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL
);

CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX idx_edges_source ON edges(source_id);
CREATE INDEX idx_edges_target ON edges(target_id);
CREATE INDEX idx_edges_unresolved ON edges(unresolved) WHERE unresolved = 1;
CREATE INDEX idx_nodes_name ON nodes(name);

CREATE VIRTUAL TABLE nodes_fts USING fts5(
    id UNINDEXED,
    title,
    body,
    name,
    tokenize='trigram'
);
"""

NODE_INSERT_SQL = "INSERT INTO nodes (id, label, name, title, status, path, properties) VALUES (?,?,?,?,?,?,?)"
HASH_INSERT_SQL = "INSERT INTO file_hashes (path, mtime_ns, size, sha256) VALUES (?,?,?,?)"
FTS_INSERT_SQL = "INSERT INTO nodes_fts (id, title, body, name) VALUES (?,?,?,?)"
EDGE_INSERT_SQL = (
    "INSERT INTO edges (source_id, target_id, type, confidence, reason, unresolved, properties)"
    " VALUES (?,?,?,?,?,?,?)"
)


# ── DB / meta helpers ─────────────────────────────────────
def connect_rw(db_path: Path) -> sqlite3.Connection:
    """寫端連線：WAL + busy_timeout（多讀者+偶發寫者，Law 13 併發防護）。"""
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def info_shape_sha(root: Path) -> str:
    path = root / ".ai-core" / "info" / IP.SHAPE_NAME
    return sha256_of(path) if path.is_file() else ""


def write_meta(conn: sqlite3.Connection, complete: bool, shape_sha: str = ""):
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    conn.executemany(
        "INSERT INTO meta (key, value) VALUES (?,?)"
        " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        [
            ("schema_version", SCHEMA_VERSION),
            ("build_complete", "1" if complete else "0"),
            ("built_at", now),
            ("info_shape_sha", shape_sha),
        ],
    )


def meta_status(conn: sqlite3.Connection) -> str:
    """ok | no_meta | schema_version_mismatch | incomplete"""
    try:
        rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.OperationalError:
        return "no_meta"
    if rows.get("schema_version") != SCHEMA_VERSION:
        return "schema_version_mismatch"
    if rows.get("build_complete") != "1":
        return "incomplete"
    return "ok"


def insert_rows(conn, node_rows, hash_rows, fts_rows, edge_rows):
    """四表批次寫入（full / incremental 共用）。"""
    if node_rows:
        conn.executemany(NODE_INSERT_SQL, node_rows)
    if hash_rows:
        conn.executemany(HASH_INSERT_SQL, hash_rows)
    if fts_rows:
        conn.executemany(FTS_INSERT_SQL, fts_rows)
    if edge_rows:
        conn.executemany(EDGE_INSERT_SQL, edge_rows)


# ── dirty-list 協議（SSOT 見 graph-rebuild/SKILL.md）───────
# 行格式：相對 KC root 路徑、正斜線、一行一路徑、UTF-8。
# 讀寫互斥：fcntl.flock 鎖檔 .ai-core/graph-dirty.lock（h11 append 端同鎖）。
@contextmanager
def dirty_lock(root: Path):
    lock_path = PP.index_path(root / ".ai-core", "graph-dirty.lock")
    f = open(lock_path, "a+", encoding="utf-8")
    try:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(f, fcntl.LOCK_UN)
        finally:
            f.close()


def read_dirty_snapshot(root: Path) -> set:
    dirty_list_path = PP.index_path(root / ".ai-core", "graph-dirty.list")
    try:
        with dirty_lock(root):
            if not dirty_list_path.exists():
                return set()
            return {
                l.strip()
                for l in dirty_list_path.read_text(encoding="utf-8").splitlines()
                if l.strip()
            }
    except OSError:
        return set()


def consume_dirty(root: Path, consumed: set):
    """懶惰結算：重讀後只移除本輪已消費項（並行 session 新標髒的路徑保留）。"""
    if not consumed:
        return
    dirty_list_path = PP.index_path(root / ".ai-core", "graph-dirty.list")
    try:
        with dirty_lock(root):
            if not dirty_list_path.exists():
                return
            current = [
                l.strip()
                for l in dirty_list_path.read_text(encoding="utf-8").splitlines()
                if l.strip()
            ]
            remainder = [l for l in current if l not in consumed]
            if remainder:
                dirty_list_path.write_text("\n".join(remainder) + "\n", encoding="utf-8")
            else:
                dirty_list_path.unlink()
    except OSError:
        pass


# ── 掃描 / 解析 ───────────────────────────────────────────
def _should_index(path: Path) -> bool:
    """TurnLaw（D4）：sessions/{...}/turns/ 下的 NL 原文排除入圖（高噪）；
    formula 層 sibling（*.l{n}.formula.md）仍收錄。絕對/相對路徑皆可。"""
    parts = path.parts
    if path.name == IP.SHAPE_NAME:
        return False    # 形狀檔是規則不是實體
    if "sessions" in parts and "turns" in parts:
        return bool(FORMULA_LAYER_RE.search(path.name))
    return True


def infer_label(rel_path: Path) -> str:
    parts = rel_path.parts
    # r04-C：.claude/skills/**/SKILL.md 部分入圖，label 恆 skill
    if parts and parts[0] == ".claude":
        return "skill"
    # rel_path starts with ".ai-core/..."
    if len(parts) >= 2 and parts[0] == ".ai-core":
        base = _dir_to_label(parts[1])
        if base == "session" and FORMULA_LAYER_RE.search(rel_path.name):
            return "session_formula"  # D4：formula 層獨立 label，非 SESSION.md 本體
        return base
    return "other"


def parse_frontmatter(text: str):
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    raw = m.group(1)
    body = text[m.end():]
    try:
        fm = yaml.safe_load(raw)
        if not isinstance(fm, dict):
            fm = {}
    except yaml.YAMLError:
        fm = {}
    return fm, body


def normalize_relation_value(v):
    """frontmatter 關聯欄位值可能是 str / list / list-of-dict-wikilink."""
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        out = []
        for item in v:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                # e.g. {name: ...} 罕見形式，取第一個字串值
                for vv in item.values():
                    if isinstance(vv, str):
                        out.append(vv)
                        break
        return out
    return []


def is_noise_wikilink(raw_ref: str) -> bool:
    """I02：過濾數學記號/時間戳等被 [[...]] 正則誤抓的內容，非真實 wikilink。"""
    if "$" in raw_ref or "\n" in raw_ref:
        return True
    if WIKILINK_NOISE_RE.match(raw_ref.strip()):
        return True
    return False


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_files(root: Path):
    """pruned os.walk：SKIP_DIR_NAMES 不下探（rglob 會枚舉 repos/.cache 下萬級檔案，9P I/O 純浪費）。"""
    ai_core = root / ".ai-core"
    files = []
    for dirpath, dirnames, filenames in os.walk(str(ai_core)):
        dirnames[:] = [d for d in dirnames if not _skip_dir(dirpath, d)]
        for fn in filenames:
            if fn.endswith(".md") and _should_index(Path(dirpath) / fn):
                files.append(Path(dirpath) / fn)
    # r04-C：.claude/skills 部分入圖（只 SKILL.md，排除 archived）
    claude_skills = root / ".claude" / "skills"
    if claude_skills.is_dir():
        for dirpath, dirnames, filenames in os.walk(str(claude_skills)):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES and d != "archived"]
            if "SKILL.md" in filenames:
                files.append(Path(dirpath) / "SKILL.md")
    return sorted(files)


def scan_files_with_stat(root: Path):
    """pruned scandir 遞迴，同時回傳 stat（單次目錄迭代取得 entry.stat()，減少 9P round-trip）。
    回傳 dict: rel_path -> (Path, stat_result)。"""
    ai_core = root / ".ai-core"
    out = {}
    # (start_dir, skill_mode)：skill_mode=True 時只收 SKILL.md 且剪掉 archived（r04-C）
    stack = [(str(ai_core), False)]
    claude_skills = root / ".claude" / "skills"
    if claude_skills.is_dir():
        stack.append((str(claude_skills), True))
    root_str = str(root)
    while stack:
        d, skill_mode = stack.pop()
        try:
            with os.scandir(d) as it:
                for entry in it:
                    if entry.is_dir(follow_symlinks=False):
                        if _skip_dir(d, entry.name):
                            continue
                        if skill_mode and entry.name == "archived":
                            continue
                        stack.append((entry.path, skill_mode))
                    elif entry.name.endswith(".md"):
                        if skill_mode and entry.name != "SKILL.md":
                            continue
                        if not _should_index(Path(entry.path)):
                            continue
                        st = entry.stat(follow_symlinks=False)
                        rel = os.path.relpath(entry.path, root_str).replace("\\", "/")
                        out[rel] = (Path(entry.path), st)
        except OSError:
            continue
    return out


def _reason_only(msg: str) -> str:
    """警告只留原因，不把壞行原文印進重建日誌。"""
    return msg.split("：", 1)[0]


def build_node_row(item):
    fm = item["fm"]
    rel = item["rel"]
    title = fm.get("title") or fm.get("name") or None
    status = fm.get("status") or None
    properties = {k: v for k, v in fm.items() if k not in ("title", "status")}
    node_row = (rel, item["label"], item["name"], title, status, rel, dumps(properties))
    hash_row = (rel, item["mtime_ns"], item["size"], item["sha256"])
    # I09（schema v3）：description 只存在 frontmatter（人名/實體名常僅出現於此），
    # 併入 FTS body 前綴使 MATCH 與 <3 字 LIKE 兩路徑同時覆蓋
    desc = fm.get("description")
    fts_body = (f"{desc}\n\n" if isinstance(desc, str) and desc.strip() else "") + item["body"]
    # schema v5：name（檔名 stem／目錄型實體之父目錄名）併入 FTS 獨立欄，
    # 覆蓋 body 無實質內容、frontmatter 亦無 title 的檔案（如純金鑰值筆記）
    fts_row = (rel, title or "", fts_body, item["name"])
    return node_row, hash_row, fts_row


_SHAPES = {}


def info_shape(root: Path):
    """形狀檔宣告（以內容 sha 快取，同一行程內改檔也會重讀）。"""
    key = (str(root), info_shape_sha(root))
    if key not in _SHAPES:
        shape, errors = IP.load_shape(root / ".ai-core" / "info")
        for line, msg in errors:
            print(f"[warn] .ai-core/info/{IP.SHAPE_NAME}:{line}: {_reason_only(msg)}", file=sys.stderr)
        _SHAPES.clear()
        _SHAPES[key] = shape
    return _SHAPES[key]


def extract_edges_for_item(item, root, idx):
    """回傳 (edge_rows, edge_type_counts_delta, unresolved_count_delta)。
    edge_rows 元素 = (source_id, target_id|None, type, confidence, reason, unresolved, properties_json)。
    """
    rel = item["rel"]
    fm = item["fm"]
    source_dir = item["path"].parent
    edge_rows = []
    type_counts = {}
    unresolved = 0

    def _add(target_id, resolved, etype, raw_ref, reason="extracted", extra=None):
        nonlocal unresolved
        props = dict(extra or {}) if resolved else {**(extra or {}), "unresolved": True, "raw_ref": raw_ref}
        edge_rows.append((
            rel, target_id if resolved else None, etype, 1.0, reason,
            0 if resolved else 1, dumps(props),
        ))
        type_counts[etype] = type_counts.get(etype, 0) + 1
        if not resolved:
            unresolved += 1

    if IP.in_info_dir(rel):
        slug = IP.slug_of_path(rel)
        shape = info_shape(root)
        triples, errors = IP.parse(item["text"])
        for line, msg in errors:
            print(f"[warn] {rel}:{line}: {_reason_only(msg)}", file=sys.stderr)
        for t in triples:
            target = IP.ref_target(t, lambda x: any(map(IP.is_active, idx.names.get(f"{x}.info", []))), shape)
            if not target or target == slug:
                continue    # 字面值、同檔中介節點不成邊
            raw_ref = target + IP.SUFFIX    # 帶副檔名：日後建檔由 shadow 接上，且不誤連同名筆記
            target_id, resolved = resolve_info(target, idx)
            _add(target_id, resolved, t.predicate, raw_ref, "triple", {
                "subject": t.subject, "object": t.object,
                **({"unconfirmed": True} if IP.split_object(t.object)[1] else {}),
            })

    for field in RELATION_FIELDS:
        if field not in fm:
            continue
        for raw_ref in normalize_relation_value(fm[field]):
            target_id, resolved = resolve_target(raw_ref, root, idx, source_dir)
            if target_id is None:
                continue
            _add(target_id, resolved, field, raw_ref)

    for m in WIKILINK_RE.finditer(item["body"]):
        raw_ref = m.group(1)
        if is_noise_wikilink(raw_ref):
            continue
        target_id, resolved = resolve_target(raw_ref, root, idx, source_dir)
        if target_id is None:
            continue
        _add(target_id, resolved, "wikilink", raw_ref)

    for m in MDLINK_RE.finditer(item["body"]):
        raw_ref = m.group(1)
        if raw_ref.startswith(("http://", "https://")):
            continue
        target_id, resolved = resolve_target(raw_ref, root, idx, source_dir)
        if target_id is None:
            continue
        _add(target_id, resolved, "link", raw_ref)

    return edge_rows, type_counts, unresolved


def parse_item(p: Path, root: Path):
    rel = str(p.relative_to(root)).replace("\\", "/")
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    fm, body = parse_frontmatter(text)
    label = infer_label(Path(rel))
    name = p.parent.name if p.name in CANONICAL_FILES else p.stem
    if IP.is_info(rel):
        name = IP.slug_of_path(rel)
    st = p.stat()
    digest = sha256_of(p)
    return {
        "path": p, "rel": rel, "label": label, "name": name,
        "fm": fm, "body": body, "text": text,
        "mtime_ns": st.st_mtime_ns, "size": st.st_size, "sha256": digest,
    }


# ── 全量重建（原子換檔）───────────────────────────────────
def _cleanup_sidecars(db_path: Path):
    """換檔前收尾舊 db 的 WAL sidecar：checkpoint 後 unlink 殘留 -wal/-shm。
    os.replace 後這些檔案對新 inode 而言是他庫殘骸，混用有損毀風險，必須先清。"""
    if db_path.exists():
        try:
            conn = sqlite3.connect(str(db_path), timeout=10)
            conn.execute("PRAGMA busy_timeout=10000")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
        except sqlite3.Error:
            pass
    for ext in ("-wal", "-shm"):
        try:
            os.remove(str(db_path) + ext)
        except OSError:
            pass


def run_full(root: Path):
    """全量重建：寫入 graph.db.tmp → os.replace 原子換檔。重建期間舊 graph.db 持續可查。"""
    db_path = PP.index_path(root / ".ai-core", "graph.db")
    tmp_path = PP.index_path(root / ".ai-core", f"graph.db.tmp.{os.getpid()}")  # w15：帶 PID 防併發互覆（雙保險，主防線=main() 重入鎖）

    t0 = time.time()
    files = scan_files(root)

    # ── Pass 1: 解析每個檔案，建立 node 記錄 + 索引 ──
    parsed = []
    idx = Indexes()
    parse_skipped = 0

    for p in files:
        try:
            item = parse_item(p, root)
        except OSError as ex:
            # per-file 容錯：掃描與解析之間檔案消失/不可讀，跳過不炸整輪
            print(f"[warn] 解析跳過 {p}: {ex}", file=sys.stderr)
            parse_skipped += 1
            continue
        parsed.append(item)
        idx.add(item["rel"])

    # ── DB init：寫 tmp（含前次 crash 殘留清理）──
    for ext in ("", "-wal", "-shm"):
        try:
            os.remove(str(tmp_path) + ext)
        except OSError:
            pass
    conn = connect_rw(tmp_path)
    conn.executescript(SCHEMA)

    node_rows, hash_rows, fts_rows, edge_rows = [], [], [], []
    unresolved_count = 0
    edge_type_counts = {}
    label_counts = {}

    for item in parsed:
        label_counts[item["label"]] = label_counts.get(item["label"], 0) + 1

        node_row, hash_row, fts_row = build_node_row(item)
        node_rows.append(node_row)
        hash_rows.append(hash_row)
        fts_rows.append(fts_row)

        e_rows, type_delta, unresolved_delta = extract_edges_for_item(item, root, idx)
        edge_rows.extend(e_rows)
        for k, v in type_delta.items():
            edge_type_counts[k] = edge_type_counts.get(k, 0) + v
        unresolved_count += unresolved_delta

    insert_rows(conn, node_rows, hash_rows, fts_rows, edge_rows)
    write_meta(conn, complete=True, shape_sha=info_shape_sha(root))  # build_complete 與資料同一 transaction，crash 不留半成品標記
    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()

    # ── 原子換檔 ──
    _cleanup_sidecars(db_path)
    os.replace(str(tmp_path), str(db_path))

    elapsed = time.time() - t0

    return {
        "db": str(db_path),
        "mode": "full",
        "schema_version": SCHEMA_VERSION,
        "elapsed_seconds": round(elapsed, 2),
        "nodes_total": len(node_rows),
        "label_counts": label_counts,
        "edges_total": len(edge_rows),
        "edge_type_counts": edge_type_counts,
        "unresolved_edges": unresolved_count,
        "parse_skipped": parse_skipped,
    }


def print_full_stats(s):
    print(f"graph.db: {s['db']}")
    print("模式: full（tmp + 原子換檔）")
    print(f"schema_version: {s['schema_version']}")
    print(f"耗時: {s['elapsed_seconds']:.2f}s")
    print(f"Nodes total: {s['nodes_total']}")
    for k, v in sorted(s["label_counts"].items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print(f"Edges total: {s['edges_total']}")
    for k, v in sorted(s["edge_type_counts"].items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print(f"Unresolved edges: {s['unresolved_edges']}")
    if s.get("parse_skipped"):
        print(f"解析跳過（讀取失敗）: {s['parse_skipped']}")


# ── I02: 增量更新 ─────────────────────────────────────────
def _purge_affected(conn, affected, deleted):
    """Phase 2 helper: drop stale nodes/edges/FTS/hashes of affected files; mark edges into deleted nodes unresolved."""
    if affected:
        placeholders = ",".join("?" for _ in affected)
        affected_list = list(affected)
        conn.execute(f"DELETE FROM nodes WHERE id IN ({placeholders})", affected_list)
        conn.execute(f"DELETE FROM edges WHERE source_id IN ({placeholders})", affected_list)
        conn.execute(f"DELETE FROM nodes_fts WHERE id IN ({placeholders})", affected_list)
        conn.execute(f"DELETE FROM file_hashes WHERE path IN ({placeholders})", affected_list)

        # 指向被刪節點（含改名前舊路徑）的邊 → 標為 unresolved，供 shadow-candidate 重解析
        # 僅限 deleted：變更檔 node id 不變，入邊仍有效
        for old_path in deleted:
            rows = conn.execute(
                "SELECT id, source_id, reason, properties FROM edges WHERE target_id = ?", (old_path,)
            ).fetchall()
            for r in rows:
                conn.execute(
                    "UPDATE edges SET target_id = NULL, unresolved = 1, properties = ? WHERE id = ?",
                    (dumps({**json.loads(r["properties"] or "{}"), "unresolved": True,
                            "raw_ref": Path(old_path).name if r["reason"] == "triple" else old_path}), r["id"]),
                )


def _reparse_changed(changed_or_new, disk_paths, root, idx):
    """Phase 3 helper: re-parse changed/new files -> row batches (+ edge counters, parse failures)."""
    node_rows, hash_rows, fts_rows, edge_rows = [], [], [], []
    edge_type_counts = {}
    unresolved_new = 0
    parse_failed = set()

    for rel in changed_or_new:
        try:
            item = parse_item(disk_paths[rel], root)
        except OSError as ex:
            # per-file 容錯：留在 dirty-list（不消費），下輪重試
            print(f"[warn] 解析跳過 {rel}: {ex}", file=sys.stderr)
            parse_failed.add(rel)
            continue
        node_row, hash_row, fts_row = build_node_row(item)
        node_rows.append(node_row)
        hash_rows.append(hash_row)
        fts_rows.append(fts_row)
        e_rows, type_delta, unresolved_delta = extract_edges_for_item(item, root, idx)
        edge_rows.extend(e_rows)
        for k, v in type_delta.items():
            edge_type_counts[k] = edge_type_counts.get(k, 0) + v
        unresolved_new += unresolved_delta
    return node_rows, hash_rows, fts_rows, edge_rows, edge_type_counts, unresolved_new, parse_failed


def _resolve_shadow(conn, root, idx, changed_or_new, deleted):
    """Phase 4 helper: re-resolve existing unresolved edges; returns the number resolved."""
    shadow_resolved = 0
    if changed_or_new or deleted:
        rows = conn.execute(
            "SELECT id, source_id, reason, properties FROM edges WHERE unresolved = 1"
        ).fetchall()
        for r in rows:
            try:
                props = json.loads(r["properties"])
            except Exception:
                continue
            raw_ref = props.get("raw_ref")
            if not raw_ref:
                continue
            if r["reason"] == "triple":
                target_id, resolved = resolve_info(IP.slug_of_path(raw_ref), idx)
            else:
                target_id, resolved = resolve_target(raw_ref, root, idx, root / Path(r["source_id"]).parent)
            if resolved:
                conn.execute(
                    "UPDATE edges SET target_id = ?, unresolved = 0, properties = ? WHERE id = ?",
                    (target_id, dumps({k: v for k, v in props.items() if k not in ("unresolved", "raw_ref")}), r["id"]),
                )
                shadow_resolved += 1
    return shadow_resolved


def _stat_dirty(root, dirty_paths):
    """dirty-only 快路徑：只 stat 髒檔；磁碟上不存在者不列，由呼叫端走刪除分支。"""
    scanned = {}
    for rel in dirty_paths:
        p = root / rel
        # 掃描邊界同全樹掃描，否則髒清單會把被排除的檔加回來；形狀檔的變更另由 meta.info_shape_sha 偵測
        if _in_skipped_dir(rel) or not _should_index(p):
            continue
        try:
            scanned[rel] = (p, p.stat())
        except OSError:
            pass
    return scanned


def _detect_changes(scanned, db_hashes, dirty_paths):
    """Phase 1 helper：回傳 (candidates, changed_or_new, unchanged_refresh)。"""
    candidates = set(p for p in dirty_paths if p in scanned)
    for rel, (p, st) in scanned.items():
        if rel not in db_hashes:
            candidates.add(rel)
            continue
        if st.st_mtime_ns != db_hashes[rel][0] or st.st_size != db_hashes[rel][1]:
            candidates.add(rel)

    changed_or_new = []
    unchanged_refresh = []  # (mtime_ns, size, path) — 快篩命中但 sha256 相同，僅更新 file_hashes
    for rel in candidates:
        p, st = scanned[rel]
        if rel not in db_hashes:
            changed_or_new.append(rel)
            continue
        digest = sha256_of(p)
        if digest == db_hashes[rel][2]:
            unchanged_refresh.append((st.st_mtime_ns, st.st_size, rel))
        else:
            changed_or_new.append(rel)
    return candidates, changed_or_new, unchanged_refresh


def _requeue_info(conn, root, shape_sha, db_hashes, deleted, disk_paths, changed_or_new):
    """受詞算不算引用，取決於「有哪些 info 檔」與形狀檔；兩者一變，沒改內容的 info 檔也要重抽。
    就地補進 disk_paths／changed_or_new，回傳形狀檔是否變更。"""
    old = conn.execute("SELECT value FROM meta WHERE key='info_shape_sha'").fetchone()
    shape_changed = (old["value"] if old else "") != shape_sha
    known = deleted | set(changed_or_new)
    if shape_changed or any(IP.is_info(rel) and (rel in deleted or rel not in db_hashes) for rel in known):
        for rel in set(db_hashes) - known:
            if IP.is_info(rel) and (root / rel).is_file():
                disk_paths[rel] = root / rel
                changed_or_new.append(rel)
    return shape_changed


def run_incremental(root: Path, dirty_only: bool = False):
    db_path = PP.index_path(root / ".ai-core", "graph.db")

    if not db_path.exists():
        print("graph.db 不存在，改跑全量 rebuild", file=sys.stderr)
        return run_full(root)

    t0 = time.time()

    conn = connect_rw(db_path)
    conn.row_factory = sqlite3.Row

    # ── meta 完整性檢查：無 meta / 版本不符 / 半成品 → 全量重建 ──
    status = meta_status(conn)
    if status != "ok":
        conn.close()
        print(f"graph.db meta 檢查未過（{status}），改跑全量 rebuild", file=sys.stderr)
        return run_full(root)

    dirty_paths = read_dirty_snapshot(root)

    db_hashes = {
        row["path"]: (row["mtime_ns"], row["size"], row["sha256"])
        for row in conn.execute("SELECT path, mtime_ns, size, sha256 FROM file_hashes")
    }

    # ── Phase 0: 掃描來源 —— dirty-only 快路徑（跳過全樹 stat，O(|dirty|)）vs 全樹兜底 ──
    if dirty_only:
        if not dirty_paths:
            conn.close()
            return {
                "db": str(db_path), "mode": "incremental --dirty-only",
                "schema_version": SCHEMA_VERSION,
                "elapsed_seconds": round(time.time() - t0, 2),
                "no_op": True,
                "note": "dirty-list 空/不存在，無事可做（全樹兜底請跑不帶 --dirty-only 的 --incremental）",
            }
        scanned = _stat_dirty(root, dirty_paths)
        deleted = {rel for rel in dirty_paths if rel not in scanned and rel in db_hashes}
    else:
        scanned = scan_files_with_stat(root)  # rel -> (Path, stat)
        deleted = set(db_hashes.keys()) - set(scanned.keys())

    disk_paths = {rel: p for rel, (p, _st) in scanned.items()}

    # ── Phase 1: 兩階段偵測（mtime+size 快篩 ∪ dirty-list → sha256 精確確認）──
    candidates, changed_or_new, unchanged_refresh = _detect_changes(scanned, db_hashes, dirty_paths)
    shape_sha = info_shape_sha(root)
    shape_changed = _requeue_info(conn, root, shape_sha, db_hashes, deleted, disk_paths, changed_or_new)
    requeued = set(changed_or_new)
    unchanged_refresh = [u for u in unchanged_refresh if u[2] not in requeued]

    affected = set(changed_or_new) | deleted

    unresolved_before = conn.execute(
        "SELECT COUNT(*) FROM edges WHERE unresolved = 1"
    ).fetchone()[0]

    if not affected and not unchanged_refresh and not shape_changed:
        conn.close()
        consume_dirty(root, dirty_paths)
        return {
            "db": str(db_path),
            "mode": f"incremental{' --dirty-only' if dirty_only else ''}",
            "schema_version": SCHEMA_VERSION,
            "elapsed_seconds": round(time.time() - t0, 2),
            "no_op": True,
            "note": "無變更檔案（mtime/size/dirty-list 均無異動）",
        }

    # ── Phase 2: 子圖寫回 —— 先清除受影響檔案的舊 nodes/edges/FTS/hashes ──
    _purge_affected(conn, affected, deleted)

    for mtime_ns, size, rel in unchanged_refresh:
        conn.execute(
            "UPDATE file_hashes SET mtime_ns=?, size=? WHERE path=?", (mtime_ns, size, rel)
        )

    # ── Phase 3: 重新解析變更/新增檔案 ──
    # 解析索引 = DB 已知路徑（去除刪除）∪ 本輪磁碟所見（dirty-only 模式下 disk_paths 只含髒檔，
    # 必須併入 DB 全集，否則跨檔引用解析失真）
    idx = Indexes()
    for rel in (set(db_hashes) - deleted) | set(disk_paths):
        idx.add(rel)

    node_rows, hash_rows, fts_rows, edge_rows, edge_type_counts, unresolved_new, parse_failed = \
        _reparse_changed(changed_or_new, disk_paths, root, idx)

    insert_rows(conn, node_rows, hash_rows, fts_rows, edge_rows)

    # ── Phase 4: shadow-candidate —— 檔案新增/消失後，重跑既有 unresolved 邊的解析 ──
    shadow_resolved = _resolve_shadow(conn, root, idx, changed_or_new, deleted)

    write_meta(conn, complete=True, shape_sha=shape_sha)  # 刷新 built_at
    conn.commit()

    unresolved_after = conn.execute(
        "SELECT COUNT(*) FROM edges WHERE unresolved = 1"
    ).fetchone()[0]
    node_total = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    edge_total = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
    conn.close()

    # 懶惰結算：commit 後才消費 dirty-list（crash 重跑冪等）；解析失敗項保留下輪重試
    consume_dirty(root, dirty_paths - parse_failed)

    elapsed = time.time() - t0

    return {
        "db": str(db_path),
        "mode": f"incremental{' --dirty-only' if dirty_only else ''}",
        "schema_version": SCHEMA_VERSION,
        "elapsed_seconds": round(elapsed, 2),
        "candidates": len(candidates),
        "reparsed": len(changed_or_new) - len(parse_failed),
        "deleted": len(deleted),
        "unchanged_refresh": len(unchanged_refresh),
        "shadow_resolved": shadow_resolved,
        "unresolved_before": unresolved_before,
        "unresolved_after": unresolved_after,
        "nodes_total": node_total,
        "edges_total": edge_total,
        "new_edge_type_counts": edge_type_counts,
        "parse_skipped": len(parse_failed),
        "dirty_consumed": len(dirty_paths - parse_failed),
    }


def print_incremental_stats(s):
    print(f"graph.db: {s['db']}")
    print(f"模式: {s['mode']}")
    print(f"耗時: {s['elapsed_seconds']:.2f}s")
    if s.get("no_op"):
        print(s.get("note", "無事可做"))
        return
    print(f"候選檔: {s['candidates']}")
    print(f"實際重解析（sha256 確認變更/新增）: {s['reparsed']}")
    print(f"刪除（DB 有、磁碟無）: {s['deleted']}")
    print(f"快篩命中但內容未變（僅刷新 mtime）: {s['unchanged_refresh']}")
    print(f"shadow-candidate 重解析成功: {s['shadow_resolved']}")
    print(f"Unresolved edges: {s['unresolved_before']} → {s['unresolved_after']}")
    print(f"Nodes total: {s['nodes_total']}  Edges total: {s['edges_total']}")
    if s.get("parse_skipped"):
        print(f"解析跳過（留在 dirty-list 下輪重試）: {s['parse_skipped']}")
    if s.get("new_edge_type_counts"):
        print("新增邊 by type:")
        for k, v in sorted(s["new_edge_type_counts"].items(), key=lambda x: -x[1]):
            print(f"  {k}: {v}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[4]),
                    help="KC 根目錄（預設錨定 script 位置，與 cwd 無關）")
    ap.add_argument("--stats", action="store_true", help="印出統計資訊（人讀）")
    ap.add_argument("--json", action="store_true", help="印出統計資訊（machine-readable JSON，供 settle 端解析）")
    ap.add_argument("--incremental", action="store_true", help="增量更新模式（mtime+size 快篩 → sha256 確認 → 子圖寫回；優先消費 dirty-list）")
    ap.add_argument("--dirty-only", action="store_true", help="只處理 dirty-list 中的路徑，跳過全樹掃描（WSL2 /mnt/c 9P 環境日常路徑；定期跑不帶此旗標的 --incremental 兜底）")
    args = ap.parse_args()

    if args.dirty_only and not args.incremental:
        ap.error("--dirty-only 需搭配 --incremental")

    root = Path(args.root).resolve()

    # 重入防護（w15 審計）：整個 rebuild 行程持 LOCK_NB 排他鎖，已有人在跑則直接讓路
    # （多 CCS 併發 SessionStart 同時觸發時，後到者跳過即可——rebuild 冪等，先跑者會收斂）
    rebuild_lock_path = PP.index_path(root / ".ai-core", "graph-rebuild.pidlock")
    rebuild_lock_f = open(rebuild_lock_path, "a+", encoding="utf-8")
    try:
        fcntl.flock(rebuild_lock_f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        msg = {"mode": "skipped", "note": "另一 rebuild 行程執行中（graph-rebuild.pidlock 被持有），本次讓路"}
        print(dumps(msg) if args.json else msg["note"], file=sys.stderr)
        sys.exit(0)

    try:
        if args.incremental:
            stats = run_incremental(root, dirty_only=args.dirty_only)
        else:
            stats = run_full(root)
    except sqlite3.Error as ex:
        msg = {"error": "sqlite_error", "detail": str(ex)}
        print(dumps(msg) if args.json else f"SQLite 錯誤：{ex}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(dumps(stats))
    elif args.stats:
        if stats["mode"] == "full":
            print_full_stats(stats)
        else:
            print_incremental_stats(stats)
    sys.exit(0)


if __name__ == "__main__":
    main()
