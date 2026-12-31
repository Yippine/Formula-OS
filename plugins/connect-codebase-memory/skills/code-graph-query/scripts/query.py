#!/usr/bin/env python3
"""
code-graph-query: codebase-memory-mcp CLI 模式的 subprocess 封裝，手感仿 graph-query。
零第三方依賴，純標準庫。查詢任一已索引 repo/project 之程式碼圖（Function/Class/...
CALLS/IMPORTS/... 邊），非 AI Core 實體圖（後者見 graph-query）。

I07 通用化：不再侷限 .ai-core/repos/{repo} 三個既有短名，可用短名（repos/ 或 projects/
下 .cache/code 子目錄名）或任一存在的目錄路徑指向任何已/未索引之 repo。

Usage:
    python3 query.py fts <repo> <詞...> [--limit N] [--tests] [--text] [--human]
    python3 query.py node <repo> <name> [--human]
    python3 query.py neighbors <repo> <name> [--direction in|out|both] [--human]
    python3 query.py path <repo> <name> [--human]
        （trace_path 固定 direction=both——實測 out/forward/callees 等值 cbm 靜默回空，非本 wrapper 缺陷）
    python3 query.py list [--all] [--human]
    python3 query.py stats <repo> [--schema] [--human]
    python3 query.py reindex <repo> [--force] [--human]
    python3 query.py remove <repo> [--human]

<repo> 短名解析（三層 + 直指，見 resolve_target）：
    ① .ai-core/repos/*/.cache/code 子目錄名（symlink 亦 realpath 解析）
    ② .ai-core/projects/*/.cache/code 子目錄名（多為 symlink 指向活專案）
    ③ 皆未命中且參數本身是現存目錄路徑 → 直接視為 target（realpath 正規化）
    ④ 直指但無 anchor 對應 → basename(realpath) 小寫化作為顯示短名（fallback，非映射鍵）
    是否「已索引」一律以 realpath 對 list_projects 的 root_path 比對判定，非短名字串比對。

Exit codes（沿用 graph-query v2 契約，避開 argparse 保留的 2）:
    0 = 正常，有結果
    1 = 內部/查詢錯誤（cli 呼叫失敗、JSON 解析失敗等）
    3 = repo 短名未映射 / 未索引 / 巢狀 .git 守門 ABORT（消費端應退回其他手段，如 grep）
    4 = 查無結果（合法空，非錯誤）

每種輸出恆含 machine-readable `reason`；`found: true` ⟺ exit 0。

StalenessGate（除 list/reindex/remove 外，每個查詢子命令前置）：
    stamp = ~/.cache/codebase-memory-mcp/stamps/{slug}.stamp（slug=cbm 回傳之 project 名；
    內容=索引當下 git HEAD，全域化，不侷限 KC 內）。
    查詢時 git -C {realpath} rev-parse HEAD 與 stamp 比對：不符 → 輸出 stale_warning，但照樣執行查詢
    （永不自動 reindex）；stamp 缺失 → 以現行 HEAD 寫入為假定基準，輸出 stamp_initialized；
    non-git 目標（自身無 .git，或 git rev-parse 失敗）→ 優雅降級，不比對、不警示。

去重律（reindex 前置）：目標一律先 realpath 正規化再傳 cbm，同一實體 repo 經 symlink 或
實路徑存取恆得單一 slug，不重複索引。

巢狀 .git 守門 v2（reindex 前置，自動排除律）：窮盡掃描目標樹內嵌套 .git（排除根自身，
命中即剪枝不下鑽，成本≈外層樹；同構 cbm 不追 symlink）→ 巢狀根瞬時寫入目標 .gitignore
標記區塊（cbm 尊重 .gitignore 實證；不認 .git/info/exclude）→ 索引其餘 → byte 級還原
（崩潰殘留區塊自識別，下次注入冪等清除）。--force=不掃描、連巢狀內容一併索引。
non-git 目標含巢狀 → ABORT（無 .gitignore 排除通道保證）。

已知 cbm 缺陷 workaround（內藏，勿在消費端重複處理）：
    ① BM25 忽略 file_pattern → 客端固定 limit=25 廣召回 + 路徑 regex 濾 tests（--tests 保留）
    ② trace_path 參數名是 function_name（非其 schema 描述的 entry_point）
    ③ search_code 參數名是 pattern（非 query）
    ④ query_graph 參數名是 query（非 cypher）
    ⑤ index_repository 無 exclude 參數（上游 gap，見 SKILL.md「已知限制」）；build/target/
       .next/vendor 等頂層目錄不會被 cbm 自動排除——reindex 回應附「上游 gap」提示，不阻塞
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

BINARY = os.path.expanduser("~/.local/bin/codebase-memory-mcp")
STAMP_DIR = Path.home() / ".cache" / "codebase-memory-mcp" / "stamps"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_FALLBACK = 3
EXIT_EMPTY = 4

TEST_PATH_RE = re.compile(r"tests?/|__tests__/|\.test\.|\.spec\.|_test\.")
FTS_BROAD_LIMIT = 25  # workaround①：BM25 忽略 file_pattern，固定廣召回後客端濾

NESTED_GIT_PRUNE_DIRS = {".git", "node_modules", ".venv", "dist"}
NESTED_GIT_MAX_EXAMPLES = 5  # 首中 N 例即短路回報（非窮盡計數）
UPSTREAM_LEAK_DIRS = {"build", "target", ".next", "vendor"}

_LEGACY_STAMP_SHORTS = ("openclaw", "hermes-agent", "graphify")  # 一次性遷移對象


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)


def emit(obj, human=False, human_fn=None):
    if human and human_fn:
        if obj.get("stale_warning"):
            print(f"[!] {obj.get('detail')}")
        elif obj.get("stamp_initialized"):
            print(f"[i] {obj.get('detail')}")
        human_fn(obj)
    else:
        print(dumps(obj))


# ── cbm CLI subprocess 封裝 ───────────────────────────────────
def cli(tool: str, params: dict, timeout: float = 150):
    """回傳 (json_obj, error_str|None)。stderr 恆吐一行 mem.init log，只 parse stdout。"""
    try:
        result = subprocess.run(
            [BINARY, "cli", tool, json.dumps(params, ensure_ascii=False)],
            capture_output=True, text=True, timeout=timeout,
        )
    except (subprocess.SubprocessError, OSError, FileNotFoundError) as ex:
        return None, f"cli subprocess 失敗：{ex}"
    stdout = result.stdout.strip()
    if not stdout:
        return None, f"cli 無 stdout 輸出（exit={result.returncode}）；stderr={result.stderr.strip()[:300]}"
    try:
        obj = json.loads(stdout)
    except json.JSONDecodeError as ex:
        return None, f"cli stdout 非合法 JSON（{ex}）：{stdout[:300]}"
    if isinstance(obj, dict) and "error" in obj and len(obj) <= 3:
        return None, obj["error"]
    return obj, None


# ── 短名解析（I07：雙 anchor 掃描 + realpath 去重 + 直指 fallback） ──
def build_anchor_maps(root: Path):
    """掃 .ai-core/{repos,projects}/*/.cache/code，回傳 (short_to_real, real_to_short)。
    short_to_real[短名] = {"real": realpath, "kind": "repos"|"projects", "symlink": bool}
    real_to_short[realpath] = 同結構 + "short" 鍵（供反查已索引項目的顯示短名）。
    """
    short_to_real = {}
    real_to_short = {}
    for kind in ("repos", "projects"):
        anchor = root / ".ai-core" / kind
        if not anchor.exists():
            continue
        for child in sorted(anchor.iterdir()):
            if not child.is_dir():
                continue
            code_dir = child / ".cache" / "code"
            if not code_dir.exists():
                continue
            is_symlink = code_dir.is_symlink()
            try:
                real = str(code_dir.resolve())
            except OSError:
                continue
            info = {"real": real, "kind": kind, "symlink": is_symlink}
            short_to_real[child.name] = info
            real_to_short.setdefault(real, {**info, "short": child.name})
    return short_to_real, real_to_short


def resolve_target(repo_arg: str, root: Path):
    """四層解析，回傳 {"real","short","source"} 或 None。
    ①②短名映射優先（repos/projects） → ③現存目錄路徑直指 → ④basename fallback 顯示短名。
    """
    short_to_real, real_to_short = build_anchor_maps(root)
    if repo_arg in short_to_real:
        info = short_to_real[repo_arg]
        return {"real": info["real"], "short": repo_arg, "source": info["kind"]}
    p = Path(repo_arg)
    if p.exists() and p.is_dir():
        real = str(p.resolve())
        info = real_to_short.get(real)
        short = info["short"] if info else Path(real).name.lower()
        return {"real": real, "short": short, "source": info["kind"] if info else "direct_path"}
    return None


def resolve_repo(root: Path, repo_arg: str):
    """回傳 (long_name/slug, realpath, None) 或 (None, None, err_out_dict)。
    「已索引」判定 = realpath 對 list_projects 之 root_path 比對，非短名字串比對。
    """
    tgt = resolve_target(repo_arg, root)
    if tgt is None:
        return None, None, {
            "found": False, "reason": "repo_not_found", "repo": repo_arg,
            "detail": "非已知短名（repos/projects）亦非現存目錄路徑；用 list --all 查候選",
        }
    obj, err = cli("list_projects", {})
    if err is not None:
        return None, None, {"found": False, "reason": "cli_error", "detail": err}
    for p in obj.get("projects", []):
        try:
            proot = str(Path(p["root_path"]).resolve())
        except OSError:
            proot = p["root_path"]
        if proot == tgt["real"]:
            return p["name"], tgt["real"], None
    return None, None, {
        "found": False, "reason": "repo_not_indexed", "repo": repo_arg,
        "real_path": tgt["real"], "detail": "已解析路徑但尚未索引，先執行 reindex",
    }


# ── stamp 全域化（~/.cache/codebase-memory-mcp/stamps/{slug}.stamp） ──
def stamp_path_for(slug: str) -> Path:
    return STAMP_DIR / f"{slug}.stamp"


def migrate_legacy_stamps(root: Path):
    """一次性遷移舊 .ai-core/repos/{repo}/.cache/graph-index.stamp → 全域路徑。冪等：新檔已存在即跳過。"""
    try:
        STAMP_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    for short in _LEGACY_STAMP_SHORTS:
        old = root / ".ai-core" / "repos" / short / ".cache" / "graph-index.stamp"
        code_dir = root / ".ai-core" / "repos" / short / ".cache" / "code"
        if not old.exists() or not code_dir.exists():
            continue
        try:
            real = str(code_dir.resolve())
        except OSError:
            continue
        slug = real.replace("/", "-").lstrip("-")
        new = stamp_path_for(slug)
        if new.exists():
            continue
        try:
            content = old.read_text(encoding="utf-8").strip()
            if content:
                new.write_text(content, encoding="utf-8")
        except OSError:
            pass


# ── StalenessGate ─────────────────────────────────────────────
def _git_head_of(real_path: str):
    """目標**自身**為 repo 根才回 HEAD，否則 None。前置 .git 存在檢查：擋 git -C 向上
    走找到外層 repo 的誤繼承（例：KC 內 non-git 子目錄會錯拿 KC 的 HEAD 當基準）。"""
    if not (Path(real_path) / ".git").exists():
        return None
    try:
        r = subprocess.run(
            ["git", "-C", real_path, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    head = r.stdout.strip()
    return head if r.returncode == 0 and head else None


def staleness_check(real_path: str, slug: str):
    """回傳 dict 附加欄位（stale_warning|stamp_initialized）或 {}（一致/non-git，無需附註）。"""
    head = _git_head_of(real_path)
    if head is None:
        return {}  # non-git 目標：優雅降級，不比對不警示
    sp = stamp_path_for(slug)
    if not sp.exists():
        try:
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(head, encoding="utf-8")
        except OSError:
            pass
        return {"stamp_initialized": True, "detail": f"stamp 缺失，以現行 HEAD（{head[:12]}）寫入為假定基準"}
    stamp = sp.read_text(encoding="utf-8").strip()
    if stamp != head:
        return {
            "stale_warning": True,
            "detail": f"索引落後（工作樹 HEAD {head[:12]} ≠ 索引 stamp {stamp[:12]}），建議 reindex",
        }
    return {}


def write_stamp(real_path: str, slug: str):
    """寫全域 stamp；non-git 回傳 None（呼叫端另行附「無 git 基準」註記）。"""
    head = _git_head_of(real_path)
    if head is None:
        return None
    try:
        STAMP_DIR.mkdir(parents=True, exist_ok=True)
        stamp_path_for(slug).write_text(head, encoding="utf-8")
    except OSError:
        pass
    return head


# ── 巢狀 .git 守門 v2（自動排除律：偵測→瞬時 .gitignore 排除→索引其餘） ────
# 前提實證：cbm 直接解析 .gitignore（ignored 目錄進其 excluded 清單），但不認 .git/info/exclude；
# 故排除管道=目標 .gitignore 瞬時標記區塊（索引後 byte 級還原）。--force=連巢狀內容一併索引。
def scan_nested_git_roots(target_real: str):
    """窮盡列出巢狀 git repo 根（相對路徑）。os.walk(followlinks=False) 同構 cbm 不追 symlink；
    命中即剪枝不下鑽（巢狀樹本身免掃，成本≈外層樹）；prune 四大排除目錄；排除根自身 .git。"""
    found = []
    target_real_norm = os.path.realpath(target_real)
    for dirpath, dirnames, _filenames in os.walk(target_real, followlinks=False, topdown=True):
        is_root = os.path.realpath(dirpath) == target_real_norm
        if ".git" in dirnames and not is_root:
            found.append(os.path.relpath(dirpath, target_real))
            dirnames[:] = []  # 巢狀根整棵剪枝
            continue
        dirnames[:] = [d for d in dirnames if d not in NESTED_GIT_PRUNE_DIRS]
    return found


GITIGNORE_MARK_BEGIN = "# >>> code-graph-query nested-guard (transient) >>>"
GITIGNORE_MARK_END = "# <<< code-graph-query nested-guard <<<"


def _gitignore_strip_block(text: str) -> str:
    """移除既有標記區塊（含上次崩潰殘留，冪等）。"""
    if GITIGNORE_MARK_BEGIN not in text:
        return text
    out, skip = [], False
    for line in text.splitlines(keepends=True):
        if line.rstrip("\n") == GITIGNORE_MARK_BEGIN:
            skip = True
            continue
        if line.rstrip("\n") == GITIGNORE_MARK_END:
            skip = False
            continue
        if not skip:
            out.append(line)
    return "".join(out)


def gitignore_inject(target_real: str, rel_roots):
    """瞬時注入排除區塊。回傳 original_bytes（原檔位元組；原不存在=None），供 finally 還原。"""
    gi = Path(target_real) / ".gitignore"
    original = gi.read_bytes() if gi.exists() else None
    if original and GITIGNORE_MARK_BEGIN.encode() in original:      # 上次崩潰殘留：還原目標＝清掉殘留後的內容
        original = _gitignore_strip_block(original.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape") or None
    base = _gitignore_strip_block(original.decode("utf-8", errors="replace")) if original else ""
    if base and not base.endswith("\n"):
        base += "\n"
    entries = "".join(f"/{r.replace(os.sep, '/')}/\n" for r in rel_roots)
    gi.write_text(base + GITIGNORE_MARK_BEGIN + "\n" + entries + GITIGNORE_MARK_END + "\n",
                  encoding="utf-8")
    return original


def gitignore_restore(target_real: str, original_bytes):
    """byte 級還原：原不存在 → 刪檔；否則寫回原位元組。"""
    gi = Path(target_real) / ".gitignore"
    try:
        if original_bytes is None:
            gi.unlink(missing_ok=True)
        else:
            gi.write_bytes(original_bytes)
    except OSError:
        pass  # 還原失敗不阻塞結果；殘留區塊自識別，下次注入時冪等清除


def scan_upstream_leak_hint(real_path: str):
    """B 決策被動鉤：掃頂層目錄，命中 build/target/.next/vendor 等 → 上游 gap 提示（不阻塞）。"""
    found = []
    try:
        for entry in os.scandir(real_path):
            if entry.is_dir() and entry.name in UPSTREAM_LEAK_DIRS:
                found.append(entry.name)
    except OSError:
        pass
    if not found:
        return None
    return (
        f"上游 gap：偵測到頂層 {', '.join(sorted(found))}，"
        "index_repository 無 exclude 參數、cbm 未內建排除此類目錄，索引結果可能膨脹"
        "（見 SKILL.md 已知限制；升級 codebase-memory-mcp 後應重驗）"
    )


# ── 子命令：fts ──────────────────────────────────────────────
def cmd_fts(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK
    extra = staleness_check(real, long_name)

    query = " ".join(args.terms)
    tool = "search_code" if args.text else "search_graph"
    param_key = "pattern" if args.text else "query"
    obj, cli_err = cli(tool, {"project": long_name, param_key: query, "limit": FTS_BROAD_LIMIT})
    if cli_err is not None:
        return {**extra, "found": False, "reason": "internal_error", "error": cli_err, "query": query}, EXIT_ERROR

    raw_results = obj.get("results", [])
    filtered = []
    for r in raw_results:
        path = r.get("file_path") or r.get("file") or ""
        if not args.tests and TEST_PATH_RE.search(path):
            continue
        filtered.append(r)

    limit = args.limit if args.limit is not None else 5
    results = filtered[:limit]
    out = {
        **extra,
        "found": bool(results),
        "reason": "ok" if results else "no_fts_results",
        "repo": args.repo, "query": query, "mode": "search_code" if args.text else "search_graph",
        "tests_filtered": (len(raw_results) - len(filtered)) if not args.tests else 0,
        "count": len(results),
        "results": [
            {"name": r.get("name") or r.get("node"), "qualified_name": r.get("qualified_name"),
             "label": r.get("label"), "path": r.get("file_path") or r.get("file"),
             "start_line": r.get("start_line"), "end_line": r.get("end_line")}
            for r in results
        ],
    }
    return out, (EXIT_OK if results else EXIT_EMPTY)


def _human_fts(out):
    print(f"[fts] repo={out.get('repo')}  query={out.get('query')}  mode={out.get('mode')}  count={out.get('count', 0)}"
          f"（濾除 tests {out.get('tests_filtered', 0)}）")
    for r in out.get("results", []):
        print(f"  - {r['path']}:{r.get('start_line')}  {r.get('label')} {r.get('name')}")


# ── 節點解析（search_graph 精確 name 命中；供 node/neighbors/path 共用） ─
def _resolve_node(long_name, name):
    """回傳 (result_dict, None) 或 (None, out_dict)。優先精確 name 命中；多筆給 ambiguous。"""
    obj, err = cli("search_graph", {"project": long_name, "query": name, "limit": FTS_BROAD_LIMIT})
    if err is not None:
        return None, {"found": False, "reason": "internal_error", "error": err, "query": name}
    results = obj.get("results", [])
    exact = [r for r in results if r.get("name") == name]
    if len(exact) == 1:
        return exact[0], None
    if len(exact) > 1:
        return None, {"found": False, "reason": "ambiguous", "query": name,
                       "ambiguous_matches": [
                           {"name": r.get("name"), "qualified_name": r.get("qualified_name"),
                            "path": r.get("file_path"), "label": r.get("label")} for r in exact
                       ]}
    if results:
        # 無精確命中 → 退回第一筆模糊匹配（bm25 排序 top-1）
        return results[0], None
    return None, {"found": False, "reason": "node_not_found", "query": name}


# ── 子命令：node ──────────────────────────────────────────────
def cmd_node(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK
    extra = staleness_check(real, long_name)

    row, err_out = _resolve_node(long_name, args.name)
    if row is None:
        code = EXIT_ERROR if err_out.get("reason") == "internal_error" else EXIT_EMPTY
        return {**extra, **err_out}, code

    snippet_obj, snip_err = cli("get_code_snippet", {"project": long_name, "qualified_name": row["qualified_name"]})
    if snip_err is not None:
        return {**extra, "found": False, "reason": "internal_error", "error": snip_err}, EXIT_ERROR

    out = {
        **extra, "found": True, "reason": "ok", "repo": args.repo,
        "node": {
            "name": snippet_obj.get("name"), "qualified_name": snippet_obj.get("qualified_name"),
            "label": snippet_obj.get("label"), "path": snippet_obj.get("file_path"),
            "start_line": snippet_obj.get("start_line"), "end_line": snippet_obj.get("end_line"),
            "signature": snippet_obj.get("signature"), "source": snippet_obj.get("source"),
        },
    }
    return out, EXIT_OK


def _human_node(out):
    if not out.get("found"):
        print(f"[node] 查無節點：{out}")
        return
    n = out["node"]
    print(f"[node] {n['path']}:{n['start_line']}-{n['end_line']}  {n['label']} {n['name']}")
    if n.get("signature"):
        print(f"  signature={n['signature']}")
    if n.get("source"):
        print("  ---")
        print("\n".join(f"  {l}" for l in n["source"].splitlines()[:20]))


# ── 子命令：neighbors（query_graph CALLS 1-hop） ────────────────
def _escape_cypher(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def cmd_neighbors(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK
    extra = staleness_check(real, long_name)

    row, err_out = _resolve_node(long_name, args.name)
    if row is None:
        code = EXIT_ERROR if err_out.get("reason") == "internal_error" else EXIT_EMPTY
        return {**extra, **err_out}, code
    qn = _escape_cypher(row["qualified_name"])

    edges = []
    if args.direction in ("out", "both"):
        q = (f"MATCH (a)-[r:CALLS]->(b) WHERE a.qualified_name = '{qn}' "
             f"RETURN b.name, b.qualified_name, b.file_path, b.label LIMIT 50")
        obj, cerr = cli("query_graph", {"project": long_name, "query": q})
        if cerr is not None:
            return {**extra, "found": False, "reason": "internal_error", "error": cerr}, EXIT_ERROR
        for r in obj.get("rows", []):
            edges.append({"direction": "out", "name": r[0], "qualified_name": r[1], "path": r[2], "label": r[3]})
    if args.direction in ("in", "both"):
        q = (f"MATCH (a)-[r:CALLS]->(b) WHERE b.qualified_name = '{qn}' "
             f"RETURN a.name, a.qualified_name, a.file_path, a.label LIMIT 50")
        obj, cerr = cli("query_graph", {"project": long_name, "query": q})
        if cerr is not None:
            return {**extra, "found": False, "reason": "internal_error", "error": cerr}, EXIT_ERROR
        for r in obj.get("rows", []):
            edges.append({"direction": "in", "name": r[0], "qualified_name": r[1], "path": r[2], "label": r[3]})

    out = {
        **extra, "found": bool(edges), "reason": "ok" if edges else "no_neighbors",
        "repo": args.repo, "center": {"name": row.get("name"), "qualified_name": row.get("qualified_name")},
        "direction": args.direction, "count": len(edges), "edges": edges,
    }
    return out, (EXIT_OK if edges else EXIT_EMPTY)


def _human_neighbors(out):
    if not out.get("found") and out.get("reason") in ("node_not_found", "ambiguous"):
        print(f"[neighbors] {out}")
        return
    print(f"[neighbors] center={out.get('center', {}).get('name')}  direction={out.get('direction')}  count={out.get('count', 0)}")
    for e in out.get("edges", []):
        arrow = "->" if e["direction"] == "out" else "<-"
        print(f"  {arrow} [{e['label']}] {e['path']}  {e['name']}")


# ── 子命令：path（trace_path，function_name workaround②） ───────
def cmd_path(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK
    extra = staleness_check(real, long_name)

    # workaround：trace_path 的 direction 僅 "both" 已驗證有效；其餘值（out/forward/callees/...）
    # cbm 靜默回空（無 error），故本命令固定傳 both，不對外暴露壞掉的旗標
    obj, cerr = cli("trace_path", {"project": long_name, "function_name": args.name, "direction": "both"})
    if cerr is not None:
        reason = "node_not_found" if "not found" in cerr.lower() else "internal_error"
        code = EXIT_EMPTY if reason == "node_not_found" else EXIT_ERROR
        return {**extra, "found": False, "reason": reason, "error": cerr, "name": args.name}, code

    callers = obj.get("callers", [])
    callees = obj.get("callees", [])
    found = bool(callers or callees)
    out = {
        **extra, "found": found, "reason": "ok" if found else "no_path",
        "repo": args.repo, "function": obj.get("function", args.name), "direction": obj.get("direction"),
        "callers": callers, "callees": callees,
    }
    return out, (EXIT_OK if found else EXIT_EMPTY)


def _human_path(out):
    print(f"[path] function={out.get('function')}  direction={out.get('direction')}")
    for c in out.get("callers", []):
        print(f"  <- hop{c.get('hop')} {c.get('qualified_name')}")
    for c in out.get("callees", []):
        print(f"  -> hop{c.get('hop')} {c.get('qualified_name')}")


# ── 子命令：list（兩態：已索引 + 候選；I07 通用化） ───────────────
def _summarize_candidates(candidates):
    by_kind = {}
    for c in candidates:
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
    return {"by_kind": by_kind, "hint": "使用 --all 展開完整清單"}


def cmd_list(args, root):
    obj, err = cli("list_projects", {})
    if err is not None:
        return {"found": False, "reason": "internal_error", "error": err}, EXIT_ERROR
    projects_raw = obj.get("projects", [])
    short_to_real, real_to_short = build_anchor_maps(root)

    indexed = []
    indexed_reals = set()
    for p in projects_raw:
        try:
            proot = str(Path(p["root_path"]).resolve())
        except OSError:
            proot = p["root_path"]
        info = real_to_short.get(proot)
        short = info["short"] if info else Path(proot).name.lower()
        stale = staleness_check(proot, p["name"])
        indexed.append({
            "short": short, "slug": p["name"], "nodes": p.get("nodes"), "edges": p.get("edges"),
            "size_bytes": p.get("size_bytes"), "real_path": proot,
            "symlink": bool(info and info["symlink"]),
            "stale": bool(stale.get("stale_warning")),
        })
        indexed_reals.add(proot)

    candidates = []
    for short, info in short_to_real.items():
        if info["real"] in indexed_reals:
            continue
        candidates.append({"short": short, "kind": info["kind"], "real_path": info["real"], "symlink": info["symlink"]})
    candidates.sort(key=lambda c: (c["kind"], c["short"]))

    out = {
        "found": bool(indexed or candidates),
        "reason": "ok" if (indexed or candidates) else "no_list_results",
        "indexed_count": len(indexed), "candidate_count": len(candidates),
        "indexed": indexed,
        "candidates": candidates if args.all else _summarize_candidates(candidates),
    }
    return out, (EXIT_OK if (indexed or candidates) else EXIT_EMPTY)


def _human_list(out):
    print(f"[list] 已索引 {out.get('indexed_count', 0)} / 候選 {out.get('candidate_count', 0)}")
    for r in out.get("indexed", []):
        mark = " (symlink)" if r.get("symlink") else ""
        stale_mark = " [STALE]" if r.get("stale") else ""
        print(f"  [已索引] {r['short']}{mark}  nodes={r['nodes']}  edges={r['edges']}"
              f"  size={(r.get('size_bytes') or 0) // 1024}KB{stale_mark}")
    cands = out.get("candidates")
    if isinstance(cands, dict):
        print(f"  [候選彙總] {cands.get('by_kind')}  ({cands.get('hint')})")
    else:
        for c in cands or []:
            mark = f" (symlink -> {c['real_path']})" if c.get("symlink") else ""
            print(f"  [候選/{c['kind']}] {c['short']}{mark}")


# ── 子命令：stats ─────────────────────────────────────────────
def cmd_stats(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK
    extra = staleness_check(real, long_name)

    obj, cerr = cli("index_status", {"project": long_name})
    if cerr is not None:
        return {**extra, "found": False, "reason": "internal_error", "error": cerr}, EXIT_ERROR

    out = {**extra, "found": True, "reason": "ok", "repo": args.repo, **obj}
    if args.schema:
        schema_obj, serr = cli("get_graph_schema", {"project": long_name})
        if serr is None:
            out["schema"] = schema_obj
        else:
            out["schema_error"] = serr
    return out, EXIT_OK


def _human_stats(out):
    print(f"[stats] repo={out.get('repo')}  nodes={out.get('nodes')}  edges={out.get('edges')}  status={out.get('status')}")
    if "schema" in out:
        labels = out["schema"].get("node_labels", [])
        print("  node_labels: " + ", ".join(f"{l['label']}({l['count']})" for l in labels))


# ── 子命令：reindex（index_repository，去重律+巢狀守門+全域 stamp） ──
_REINDEX_ETA = {"graphify": "~4s", "hermes-agent": "~41s", "openclaw": "~2m"}


def cmd_reindex(args, root):
    tgt = resolve_target(args.repo, root)
    if tgt is None:
        return {
            "found": False, "reason": "repo_not_found", "repo": args.repo,
            "detail": "非已知短名（repos/projects）亦非現存目錄路徑",
        }, EXIT_FALLBACK
    real = tgt["real"]  # 去重律：已 realpath 正規化（build_anchor_maps/resolve_target 內建 .resolve()）
    if not Path(real).is_dir():
        return {"found": False, "reason": "repo_not_found", "repo": args.repo,
                "detail": f"{real} 不存在"}, EXIT_FALLBACK

    nested = [] if args.force else scan_nested_git_roots(real)
    if nested and not (Path(real) / ".git").exists():  # .exists()：worktree 之 .git 為檔案，與 _git_head_of 同判準
        # non-git 目標無法以 .gitignore 排除通道保證（cbm 對 non-git 之 .gitignore 行為未驗證）→ 保守 ABORT
        return {
            "found": False, "reason": "nested_git_guard", "repo": args.repo, "real_path": real,
            "count": len(nested), "examples": nested[:NESTED_GIT_MAX_EXAMPLES],
            "detail": f"non-git 目標含 {len(nested)} 個巢狀 git repo，無 .gitignore 排除通道；"
                      "使用 --force 連巢狀內容一併索引（風險自負）",
        }, EXIT_FALLBACK

    eta = _REINDEX_ETA.get(tgt["short"], "未知（未實測，可能較久）")
    banner = f"[reindex] {args.repo}（{real}）預估耗時 {eta}，執行中…"
    if not args.human:
        # JSON 模式仍先印稅警示至 stderr，避免污染 stdout JSON 契約
        print(banner, file=sys.stderr)
    else:
        print(banner)

    # 自動排除律：巢狀根瞬時寫入 .gitignore（cbm 尊重 .gitignore 實證）→ 索引 → byte 級還原
    gi_original, gi_injected = None, False
    if nested:
        gi_original = gitignore_inject(real, nested)
        gi_injected = True
    try:
        obj, cerr = cli("index_repository", {"repo_path": real}, timeout=300)
    finally:
        if gi_injected:
            gitignore_restore(real, gi_original)
    if cerr is not None:
        return {"found": False, "reason": "internal_error", "error": cerr, "repo": args.repo}, EXIT_ERROR

    slug = obj.get("project") or real.replace("/", "-").lstrip("-")
    head = write_stamp(real, slug)
    git_note = None if head else "無 git 基準（non-git 目標或無 commit，StalenessGate 對此 repo 停用）"
    leak_hint = scan_upstream_leak_hint(real)

    out = {
        "found": True, "reason": "ok", "repo": args.repo, "real_path": real, "slug": slug,
        "status": obj.get("status"), "nodes": obj.get("nodes"), "edges": obj.get("edges"),
        "excluded": obj.get("excluded"),
        "stamp_written": head, "git_note": git_note,
        "upstream_gap_hint": leak_hint,
    }
    if nested:
        out["nested_excluded"] = {
            "count": len(nested), "roots": nested[:NESTED_GIT_MAX_EXAMPLES],
            "note": "巢狀 git repo 已自動排除（瞬時寫入 .gitignore，索引後已還原）；--force 可連巢狀一併索引",
        }
    elif args.force:
        out["nested_forced"] = "守門已越權（--force）：未掃描巢狀 .git，若存在則其內容一併索引"
    return out, EXIT_OK


def _human_reindex(out):
    if not out.get("found"):
        print(f"[reindex] 失敗：{out}")
        return
    stamp_disp = out.get("stamp_written")[:12] if out.get("stamp_written") else out.get("git_note", "?")
    print(f"[reindex] {out['repo']}（slug={out['slug']}）  status={out['status']}  nodes={out['nodes']}  edges={out['edges']}"
          f"  stamp={stamp_disp}")
    if out.get("excluded"):
        print(f"  excluded={out['excluded']}")
    if out.get("nested_excluded"):
        ne = out["nested_excluded"]
        print(f"  [巢狀排除] {ne['count']} 個巢狀 repo 已自動排除（{ne['note']}）：{ne['roots']}")
    if out.get("nested_forced"):
        print(f"  [!] {out['nested_forced']}")
    if out.get("upstream_gap_hint"):
        print(f"  [!] {out['upstream_gap_hint']}")


# ── 子命令：remove（delete_project + 刪全域 stamp；C 決議：非升格實體） ──
def cmd_remove(args, root):
    long_name, real, err = resolve_repo(root, args.repo)
    if err is not None:
        return err, EXIT_FALLBACK

    obj, cerr = cli("delete_project", {"project": long_name})
    if cerr is not None:
        return {"found": False, "reason": "internal_error", "error": cerr, "repo": args.repo}, EXIT_ERROR

    sp = stamp_path_for(long_name)
    stamp_removed = False
    if sp.exists():
        try:
            sp.unlink()
            stamp_removed = True
        except OSError:
            pass

    out = {
        "found": True, "reason": "ok", "repo": args.repo, "slug": long_name,
        "project_status": obj.get("status", "deleted"), "stamp_removed": stamp_removed,
    }
    return out, EXIT_OK


def _human_remove(out):
    if not out.get("found"):
        print(f"[remove] 失敗：{out}")
        return
    print(f"[remove] {out['repo']}（slug={out['slug']}）已移除  stamp_removed={out['stamp_removed']}")


HANDLERS = {
    "fts": (cmd_fts, _human_fts),
    "node": (cmd_node, _human_node),
    "neighbors": (cmd_neighbors, _human_neighbors),
    "path": (cmd_path, _human_path),
    "list": (cmd_list, _human_list),
    "stats": (cmd_stats, _human_stats),
    "reindex": (cmd_reindex, _human_reindex),
    "remove": (cmd_remove, _human_remove),
}


def main():
    ap = argparse.ArgumentParser(description="code-graph-query: codebase-memory-mcp CLI 唯讀查詢介面")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[4]),
                     help="KC 根目錄（預設錨定 script 位置，與 cwd 無關）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_fts = sub.add_parser("fts")
    p_fts.add_argument("repo")
    p_fts.add_argument("terms", nargs="+")
    p_fts.add_argument("--limit", type=int, default=None, help="預設 5（廣召回固定 25 後客端濾 tests 再截）")
    p_fts.add_argument("--tests", action="store_true", help="保留 tests 路徑（預設濾除）")
    p_fts.add_argument("--text", action="store_true", help="改走 search_code 全文正則掃描（非 bm25 語意）")
    p_fts.add_argument("--human", action="store_true")

    p_node = sub.add_parser("node")
    p_node.add_argument("repo")
    p_node.add_argument("name")
    p_node.add_argument("--human", action="store_true")

    p_nb = sub.add_parser("neighbors")
    p_nb.add_argument("repo")
    p_nb.add_argument("name")
    p_nb.add_argument("--direction", choices=["in", "out", "both"], default="both")
    p_nb.add_argument("--human", action="store_true")

    p_path = sub.add_parser("path")
    p_path.add_argument("repo")
    p_path.add_argument("name")
    p_path.add_argument("--human", action="store_true")

    p_list = sub.add_parser("list")
    p_list.add_argument("--all", action="store_true", help="展開完整候選清單（預設彙總計數）")
    p_list.add_argument("--human", action="store_true")

    p_stats = sub.add_parser("stats")
    p_stats.add_argument("repo")
    p_stats.add_argument("--schema", action="store_true", help="附 get_graph_schema（node_labels/edge_types）")
    p_stats.add_argument("--human", action="store_true")

    p_reindex = sub.add_parser("reindex")
    p_reindex.add_argument("repo")
    p_reindex.add_argument("--force", action="store_true",
                           help="不做巢狀排除，連巢狀 git repo 內容一併索引（風險自負）")
    p_reindex.add_argument("--human", action="store_true")

    p_remove = sub.add_parser("remove")
    p_remove.add_argument("repo")
    p_remove.add_argument("--human", action="store_true")

    args = ap.parse_args()
    root = Path(args.root).resolve()

    if not os.path.exists(BINARY):
        emit({"found": False, "reason": "no_graph", "detail": f"codebase-memory-mcp binary 不存在（{BINARY}）"})
        sys.exit(EXIT_FALLBACK)

    migrate_legacy_stamps(root)  # 一次性、冪等，成本可忽略

    handler, human_fn = HANDLERS[args.cmd]
    out, code = handler(args, root)
    emit(out, args.human, human_fn)
    sys.exit(code)


if __name__ == "__main__":
    main()
