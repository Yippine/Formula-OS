#!/usr/bin/env python3
"""
graph-query: 圖索引（graph.db）統一唯讀查詢介面。零 LLM，純標準庫。
（settle 路徑經 subprocess 傳遞依賴 rebuild.py 的 PyYAML）

Usage:
    python3 query.py node <name|path> [--human]
    python3 query.py neighbors <node> [--type T] [--direction in|out|both] [--depth 1|2] [--human]
    python3 query.py path <a> <b> [--human]
    python3 query.py impact <node> [--human]
    python3 query.py fts <query> [--label L] [--limit N] [--rank] [--human]
        --rank: recall 導向二階段（I08）——query 依空白切詞項，每詞項廣召回 top-20，
                以 0.5·詞項覆蓋率 + 0.3·salience + 0.2·depth 重排取 top-5（--limit 可調）
    python3 query.py list --label {task|note|memory|schedule|...} [--status S] [--limit N] [--human]
        （I04 additive：按 label 枚舉節點，供 *-sort 消費端「按 label 全量列舉」；
          label=task 時只取實體本體節點 path 以 /TASK.md 結尾，
          過濾掉同 label 之附件/引用節點，避免污染 sort 枚舉粒度）
    python3 query.py export [--center NODE --depth N] [--label L] [--max-nodes N] [-o PATH] [--human]
        （視覺化匯出：nodes/edges → 自包含 HTML（vis-network CDN）；--center 取鄰域子圖，
          否則全圖按 degree 取 top max-nodes（預設 800）；預設輸出 .ai-core/graph-viz.html）
    python3 query.py stats [--human]

Exit codes（v2 契約）:
    0 = 正常，有結果
    1 = 內部/查詢錯誤（FTS 語法錯、DB 鎖死未解等；消費端應 fallback 全掃）
    2 = 參數誤用（argparse 保留，不承載查詢語意）
    3 = 無圖 / 圖不完整（∄ graph.db、meta 缺失、schema 版本不符 → 消費端必須退回全掃）
    4 = 查無結果（合法空，非錯誤）

每種輸出皆帶 machine-readable `reason` 欄位（ok / node_not_found / no_neighbors /
no_path / no_impact / no_fts_results / no_list_results / fts_syntax_error / internal_error /
no_graph / graph_incomplete / schema_version_mismatch）。

前置結算律（settle 防擊穿版）：
  先驗 graph.db 完整性（meta.build_complete）→ 不完整則直接 exit 3，**不觸發 rebuild**；
  db 完整且 dirty-list 非空 → subprocess rebuild.py --incremental --dirty-only（靜默）；
  結算失敗不阻查詢，輸出 JSON 標記 stale_risk: true。
"""
import argparse
import json
import subprocess
import sqlite3
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

SCHEMA_VERSION_REQUIRED = "6"  # v3=I09 description 入 FTS；v4=label fallback 動態化 + VIDEO.md canonical；v5=nodes_fts 加 name 欄（R5 檔名可搜）；v6=info triple 成邊

sys.path.insert(0, str(Path(__file__).resolve().parent)) if str(Path(__file__).resolve().parent) not in sys.path else None
from query_fts import (  # noqa: E402  fts 子命令（拆出）
    EXIT_EMPTY, EXIT_ERROR, EXIT_OK, RANK_RECALL_LIMIT, _cmd_fts_rank, _fts_single_term, _human_fts,
    _like_escape, _load_salience_depth, _make_snippet, cmd_fts,
)

EXIT_FALLBACK = 3


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)


def emit(obj, human=False, human_fn=None):
    if human and human_fn:
        human_fn(obj)
    else:
        print(dumps(obj))


def _like_escape(s: str) -> str:
    """跳脫 LIKE 萬用字元（% _ \\），配合 ESCAPE '\\' 使用。"""
    return s.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


# ── DB 連線 / 完整性 Gate（FallbackLaw v2）────────────────────
def connect_ready(root: Path):
    """回傳 (conn, None) 或 (None, fallback_out)。
    ∄ graph.db 或 meta 不完整/版本不符 → fallback（exit 3），呼叫端不得觸發 rebuild。"""
    db_path = PP.index_path(root / ".ai-core", "graph.db")
    if not db_path.exists():
        return None, {
            "fallback": True, "reason": "no_graph",
            "detail": f"graph.db 不存在（{db_path}），請退回全掃/現行流程",
        }
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
        conn.execute("PRAGMA busy_timeout=5000")
        conn.row_factory = sqlite3.Row
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.Error as ex:
        try:
            conn.close()
        except Exception:
            pass
        return None, {
            "fallback": True, "reason": "graph_incomplete",
            "detail": f"graph.db meta 不可讀（{ex}），視同圖不完整，請退回全掃",
        }
    if meta.get("build_complete") != "1":
        conn.close()
        return None, {
            "fallback": True, "reason": "graph_incomplete",
            "detail": "meta.build_complete 缺失/非 1（半成品 db），請退回全掃",
        }
    if meta.get("schema_version") != SCHEMA_VERSION_REQUIRED:
        conn.close()
        return None, {
            "fallback": True, "reason": "schema_version_mismatch",
            "detail": f"schema_version={meta.get('schema_version')}，需要 {SCHEMA_VERSION_REQUIRED}；請跑全量 rebuild",
        }
    return conn, None


# ── 前置結算律（僅在 db 完整存在時呼叫）──────────────────────
def settle_if_dirty(root: Path) -> bool:
    """存在且非空 dirty-list → 靜默呼叫 rebuild.py --incremental --dirty-only。
    回傳 stale_risk（結算失敗或無法確認結算 → True）。"""
    dirty_list = PP.index_path(root / ".ai-core", "graph-dirty.list")
    if not dirty_list.exists():
        return False
    try:
        content = dirty_list.read_text(encoding="utf-8").strip()
    except OSError:
        return True  # dirty-list 存在但讀不到 → 無法確認新鮮度 → stale_risk
    if not content:
        return False

    rebuild_script = root / ".claude" / "skills" / "graph-rebuild" / "scripts" / "rebuild.py"
    if not rebuild_script.exists():
        return True  # 找不到 rebuild.py，無法結算 → stale_risk

    try:
        result = subprocess.run(
            [sys.executable, str(rebuild_script), "--root", str(root), "--incremental", "--dirty-only"],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            return True
        return False
    except (subprocess.SubprocessError, OSError):
        return True


def node_to_dict(row):
    try:
        properties = json.loads(row["properties"]) if row["properties"] else {}
    except (json.JSONDecodeError, TypeError):
        properties = {}
    return {
        "id": row["id"],
        "label": row["label"],
        "name": row["name"],
        "title": row["title"],
        "status": row["status"],
        "path": row["path"],
        "properties": properties,
    }


# ── 節點解析（stem / 路徑 / title 模糊三級） ─────────────────
def resolve_node(conn, query: str):
    """回傳 (row, ambiguous_matches|None)。
    1) id/path 精確  2) name(stem) 精確  3) title/name 模糊 LIKE（萬用字元已跳脫）。
    """
    row = conn.execute("SELECT * FROM nodes WHERE id = ? OR path = ?", (query, query)).fetchone()
    if row:
        return row, None

    rows = conn.execute("SELECT * FROM nodes WHERE name = ?", (query,)).fetchall()
    if len(rows) == 1:
        return rows[0], None
    if len(rows) > 1:
        return None, rows

    like = f"%{_like_escape(query)}%"
    rows = conn.execute(
        "SELECT * FROM nodes WHERE name LIKE ? ESCAPE '\\' OR title LIKE ? ESCAPE '\\'",
        (like, like),
    ).fetchall()
    if len(rows) == 1:
        return rows[0], None
    if len(rows) > 1:
        return None, rows

    return None, None


def _not_found_out(query, ambiguous):
    out = {"found": False, "reason": "node_not_found", "query": query}
    if ambiguous:
        out["ambiguous_matches"] = [node_to_dict(r) for r in ambiguous]
    return out


# ── 子命令：node ──────────────────────────────────────────────
def cmd_node(conn, args, root):
    row, ambiguous = resolve_node(conn, args.query)
    if row is None:
        return _not_found_out(args.query, ambiguous), EXIT_EMPTY
    return {"found": True, "reason": "ok", "node": node_to_dict(row)}, EXIT_OK


def _human_node(out):
    if not out.get("found"):
        print(f"[node] 查無節點：{out.get('query')}")
        if out.get("ambiguous_matches"):
            print("疑似匹配（請縮小條件）：")
            for m in out["ambiguous_matches"]:
                print(f"  - {m['id']} ({m['label']})")
        return
    n = out["node"]
    print(f"[node] {n['id']}")
    print(f"  label={n['label']}  name={n['name']}  title={n['title']}  status={n['status']}")
    print(f"  path={n['path']}")


# ── 子命令：neighbors ────────────────────────────────────────
def _edge_dict(depth, direction, e):
    edge = {
        "depth": depth,
        "direction": direction,
        "type": e["type"],
        "from": e["source_id"],
        "to": e["target_id"],
    }
    if e["reason"] == "triple":     # info 關係邊：帶原主語（可能是中介節點）與未確認標記
        edge.update(json.loads(e["properties"] or "{}"))
    return edge


def cmd_neighbors(conn, args, root):
    row, ambiguous = resolve_node(conn, args.query)
    if row is None:
        return _not_found_out(args.query, ambiguous), EXIT_EMPTY

    node_id = row["id"]
    depth = args.depth
    direction = args.direction
    etype = args.type

    visited = {node_id}
    frontier = [node_id]
    seen_edge_ids = set()  # depth-2 同一條邊自兩端各記一次的去重
    results = []  # list of {depth, edge}

    for d in range(1, depth + 1):
        next_frontier = []
        for nid in frontier:
            edges = []
            if direction in ("out", "both"):
                q = "SELECT * FROM edges WHERE source_id = ?"
                params = [nid]
                if etype:
                    q += " AND type = ?"
                    params.append(etype)
                edges.extend(("out", e) for e in conn.execute(q, params).fetchall())
            if direction in ("in", "both"):
                q = "SELECT * FROM edges WHERE target_id = ?"
                params = [nid]
                if etype:
                    q += " AND type = ?"
                    params.append(etype)
                edges.extend(("in", e) for e in conn.execute(q, params).fetchall())

            for dir_label, e in edges:
                other = e["target_id"] if dir_label == "out" else e["source_id"]
                if other is None:
                    continue
                if e["id"] not in seen_edge_ids:
                    seen_edge_ids.add(e["id"])
                    results.append(_edge_dict(d, dir_label, e))
                if other not in visited:
                    visited.add(other)
                    next_frontier.append(other)
        frontier = next_frontier
        if not frontier:
            break

    node_ids = sorted(visited - {node_id})
    nodes = []
    if node_ids:
        placeholders = ",".join("?" for _ in node_ids)
        nodes = [node_to_dict(r) for r in conn.execute(
            f"SELECT * FROM nodes WHERE id IN ({placeholders})", node_ids
        ).fetchall()]

    out = {
        "found": bool(nodes),
        "reason": "ok" if nodes else "no_neighbors",
        "center": node_to_dict(row),
        "edges": results,
        "nodes": nodes,
        "count": len(nodes),
    }
    return out, (EXIT_OK if nodes else EXIT_EMPTY)


def _human_neighbors(out):
    if out.get("reason") == "node_not_found":
        print(f"[neighbors] 查無節點：{out.get('query')}")
        return
    print(f"[neighbors] center={out['center']['id']}  找到 {out['count']} 個鄰居")
    for e in out["edges"]:
        arrow = "->" if e["direction"] == "out" else "<-"
        print(f"  depth{e['depth']} {arrow} [{e['type']}] {e['from']} -> {e['to']}")


# ── 子命令：path（BFS ≤4 hop） ────────────────────────────────
def cmd_path(conn, args, root):
    row_a, amb_a = resolve_node(conn, args.a)
    row_b, amb_b = resolve_node(conn, args.b)
    if row_a is None or row_b is None:
        out = {"found": False, "reason": "node_not_found"}
        if row_a is None:
            out["a_not_found"] = args.a
            if amb_a:
                out["a_ambiguous"] = [node_to_dict(r) for r in amb_a]
        if row_b is None:
            out["b_not_found"] = args.b
            if amb_b:
                out["b_ambiguous"] = [node_to_dict(r) for r in amb_b]
        return out, EXIT_EMPTY

    start, goal = row_a["id"], row_b["id"]
    MAX_HOP = 4
    if start == goal:
        return {"found": True, "reason": "ok", "path": [start], "hops": 0}, EXIT_OK

    visited = {start}
    queue = deque([(start, [start])])
    found_path = None

    while queue:
        cur, path_so_far = queue.popleft()
        if len(path_so_far) - 1 >= MAX_HOP:
            continue
        neighbors = set()
        for e in conn.execute("SELECT target_id FROM edges WHERE source_id = ?", (cur,)).fetchall():
            if e["target_id"]:
                neighbors.add(e["target_id"])
        for e in conn.execute("SELECT source_id FROM edges WHERE target_id = ?", (cur,)).fetchall():
            neighbors.add(e["source_id"])

        for nxt in neighbors:
            if nxt == goal:
                found_path = path_so_far + [nxt]
                queue.clear()
                break
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, path_so_far + [nxt]))
        if found_path:
            break

    if found_path:
        return {"found": True, "reason": "ok", "path": found_path, "hops": len(found_path) - 1}, EXIT_OK
    return {
        "found": False, "reason": "no_path",
        "detail": f"無 ≤{MAX_HOP} hop 路徑", "a": start, "b": goal,
    }, EXIT_EMPTY


def _human_path(out):
    if not out.get("found"):
        print(f"[path] 未找到路徑：{out}")
        return
    print(f"[path] hops={out['hops']}")
    print("  " + " -> ".join(out["path"]))


# ── 子命令：impact（反向依賴，入邊遞迴 depth≤2，按 label 分組） ─
def cmd_impact(conn, args, root):
    row, ambiguous = resolve_node(conn, args.query)
    if row is None:
        return _not_found_out(args.query, ambiguous), EXIT_EMPTY

    node_id = row["id"]
    MAX_DEPTH = 2
    visited = {node_id}
    frontier = [node_id]
    affected_ids = set()

    for d in range(1, MAX_DEPTH + 1):
        next_frontier = []
        for nid in frontier:
            for e in conn.execute("SELECT source_id FROM edges WHERE target_id = ?", (nid,)).fetchall():
                src = e["source_id"]
                if src not in visited:
                    visited.add(src)
                    affected_ids.add(src)
                    next_frontier.append(src)
        frontier = next_frontier
        if not frontier:
            break

    grouped = {}
    if affected_ids:
        placeholders = ",".join("?" for _ in affected_ids)
        for r in conn.execute(f"SELECT * FROM nodes WHERE id IN ({placeholders})", list(affected_ids)).fetchall():
            grouped.setdefault(r["label"], []).append(node_to_dict(r))

    out = {
        "found": bool(affected_ids),
        "reason": "ok" if affected_ids else "no_impact",
        "node": node_to_dict(row),
        "affected_by_label": grouped,
        "total_affected": len(affected_ids),
    }
    return out, (EXIT_OK if affected_ids else EXIT_EMPTY)


def _human_impact(out):
    if out.get("reason") == "node_not_found":
        print(f"[impact] 查無節點：{out.get('query')}")
        return
    print(f"[impact] node={out['node']['id']}  total_affected={out['total_affected']}")
    for label, items in sorted(out["affected_by_label"].items()):
        print(f"  {label} ({len(items)}):")
        for it in items:
            print(f"    - {it['id']}")


# ── 子命令：list（I04 additive：按 label 枚舉節點） ─────────────
_ENTITY_ANCHOR = {
    "task": "/TASK.md",
}  # label 有「本體檔 vs 附件/引用檔同 label」情形時的 path 錨點過濾（僅 task 需要）


def cmd_list(conn, args, root):
    label = args.label
    sql = "SELECT * FROM nodes WHERE label = ?"
    params = [label]
    if args.status:
        sql += " AND status = ?"
        params.append(args.status)
    sql += " ORDER BY path"
    rows = conn.execute(sql, params).fetchall()

    anchor = _ENTITY_ANCHOR.get(label)
    if anchor:
        rows = [r for r in rows if r["path"].endswith(anchor)]

    total_before_limit = len(rows)
    if args.limit is not None:
        rows = rows[: args.limit]

    nodes = [node_to_dict(r) for r in rows]
    out = {
        "found": bool(nodes),
        "reason": "ok" if nodes else "no_list_results",
        "label": label,
        "status_filter": args.status,
        "count": len(nodes),
        "total": total_before_limit,
        "nodes": nodes,
    }
    return out, (EXIT_OK if nodes else EXIT_EMPTY)


def _human_list(out):
    print(f"[list] label={out.get('label')}  status_filter={out.get('status_filter')}  count={out.get('count', 0)}/{out.get('total', 0)}")
    for n in out.get("nodes", []):
        print(f"  - {n['id']}  status={n['status']}  title={n['title']}")


from query_viz import (  # noqa: E402  export 子命令群（I45 拆出）
    _VIS_CDN_TAG, _VIS_VENDOR, _VIZ_FALLBACK_COLORS, _VIZ_HTML, _VIZ_PALETTE,
    _human_export, _viz_color, _viz_select, _viz_star_color, cmd_export,
)



# ── 子命令：stats ─────────────────────────────────────────────
def cmd_stats(conn, args, root):
    label_counts = {
        r["label"]: r["c"]
        for r in conn.execute("SELECT label, COUNT(*) AS c FROM nodes GROUP BY label").fetchall()
    }
    edge_type_counts = {
        r["type"]: r["c"]
        for r in conn.execute("SELECT type, COUNT(*) AS c FROM edges GROUP BY type").fetchall()
    }
    node_total = conn.execute("SELECT COUNT(*) AS c FROM nodes").fetchone()["c"]
    edge_total = conn.execute("SELECT COUNT(*) AS c FROM edges").fetchone()["c"]
    unresolved_total = conn.execute(
        "SELECT COUNT(*) AS c FROM edges WHERE unresolved = 1"
    ).fetchone()["c"]
    meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())

    max_mtime_ns_row = conn.execute("SELECT MAX(mtime_ns) AS m FROM file_hashes").fetchone()
    max_mtime_ns = max_mtime_ns_row["m"] if max_mtime_ns_row else None
    freshness_seconds = None
    if max_mtime_ns is not None:
        freshness_seconds = time.time() - (max_mtime_ns / 1e9)

    dirty_list = PP.index_path(root / ".ai-core", "graph-dirty.list")
    dirty_count = 0
    if dirty_list.exists():
        try:
            dirty_count = len([l for l in dirty_list.read_text(encoding="utf-8").splitlines() if l.strip()])
        except OSError:
            pass

    out = {
        "found": True,
        "reason": "ok",
        "nodes_total": node_total,
        "edges_total": edge_total,
        "unresolved_edges": unresolved_total,
        "label_counts": label_counts,
        "edge_type_counts": edge_type_counts,
        "schema_version": meta.get("schema_version"),
        "built_at": meta.get("built_at"),
        "freshness_seconds_since_latest_change": freshness_seconds,
        "dirty_list_remaining": dirty_count,
    }
    return out, EXIT_OK


def _human_stats(out):
    print(f"[stats] nodes={out['nodes_total']}  edges={out['edges_total']}  unresolved={out['unresolved_edges']}")
    print(f"  schema_version={out['schema_version']}  built_at={out['built_at']}")
    print("  labels:")
    for k, v in sorted(out["label_counts"].items(), key=lambda x: -x[1]):
        print(f"    {k}: {v}")
    print("  edge types:")
    for k, v in sorted(out["edge_type_counts"].items(), key=lambda x: -x[1]):
        print(f"    {k}: {v}")
    fresh = out.get("freshness_seconds_since_latest_change")
    if fresh is not None:
        print(f"  freshness: {fresh:.1f}s since latest indexed change")
    print(f"  dirty_list_remaining: {out['dirty_list_remaining']}")


HANDLERS = {
    "node": (cmd_node, _human_node),
    "neighbors": (cmd_neighbors, _human_neighbors),
    "path": (cmd_path, _human_path),
    "impact": (cmd_impact, _human_impact),
    "fts": (cmd_fts, _human_fts),
    "list": (cmd_list, _human_list),
    "export": (cmd_export, _human_export),
    "stats": (cmd_stats, _human_stats),
}


# ── main ─────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description="graph-query: 圖索引唯讀查詢介面")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[4]),
                    help="KC 根目錄（預設錨定 script 位置，與 cwd 無關）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_node = sub.add_parser("node")
    p_node.add_argument("query")
    p_node.add_argument("--human", action="store_true")

    p_nb = sub.add_parser("neighbors")
    p_nb.add_argument("query")
    p_nb.add_argument("--type", default=None)
    p_nb.add_argument("--direction", choices=["in", "out", "both"], default="both")
    p_nb.add_argument("--depth", type=int, choices=[1, 2], default=1)
    p_nb.add_argument("--human", action="store_true")

    p_path = sub.add_parser("path")
    p_path.add_argument("a")
    p_path.add_argument("b")
    p_path.add_argument("--human", action="store_true")

    p_impact = sub.add_parser("impact")
    p_impact.add_argument("query")
    p_impact.add_argument("--human", action="store_true")

    p_fts = sub.add_parser("fts")
    p_fts.add_argument("query")
    p_fts.add_argument("--label", default=None)
    p_fts.add_argument("--limit", type=int, default=None,
                       help="預設：一般模式 20；--rank 模式 5")
    p_fts.add_argument("--rank", action="store_true",
                       help="recall 導向二階段：空白切詞項廣召回(每詞 top-20) → 0.5·coverage+0.3·salience+0.2·depth 重排")
    p_fts.add_argument("--human", action="store_true")

    p_list = sub.add_parser("list")
    p_list.add_argument("--label", required=True)
    p_list.add_argument("--status", default=None)
    p_list.add_argument("--limit", type=int, default=None)
    p_list.add_argument("--human", action="store_true")

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--center", default=None, help="鄰域模式：以此節點 BFS 取子圖")
    p_exp.add_argument("--depth", type=int, default=2, help="--center 鄰域跳數（預設 2）")
    p_exp.add_argument("--label", default=None, help="全圖模式：僅含此 label")
    p_exp.add_argument("--max-nodes", type=int, default=800,
                       help="節點上限（全圖模式取 degree top-N；預設 800）")
    p_exp.add_argument("-o", "--output", default=None,
                       help="輸出 HTML 路徑（預設 .ai-core/graph-viz.html）")
    p_exp.add_argument("--human", action="store_true")

    p_stats = sub.add_parser("stats")
    p_stats.add_argument("--human", action="store_true")

    args = ap.parse_args()
    root = Path(args.root).resolve()

    # Gate 1: 圖完整性（∄ db / meta 缺失 / 版本不符 → exit 3，不觸發 rebuild —— settle 防擊穿）
    conn, fallback_out = connect_ready(root)
    if fallback_out is not None:
        emit(fallback_out)
        sys.exit(EXIT_FALLBACK)

    # Gate 2: 前置結算（僅在 db 完整時跑 dirty-only）
    stale_risk = settle_if_dirty(root)

    handler, human_fn = HANDLERS[args.cmd]
    try:
        out, code = handler(conn, args, root)
    except sqlite3.Error as ex:
        out, code = {"found": False, "reason": "internal_error", "error": str(ex)}, EXIT_ERROR
    finally:
        conn.close()

    if stale_risk:
        out["stale_risk"] = True
    emit(out, args.human, human_fn)
    sys.exit(code)


if __name__ == "__main__":
    main()
