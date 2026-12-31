"""graph-query：fts 子命令（MATCH／phrase／LIKE 三路徑＋ --rank 二階段重排）。

由 query.py 拆出（SizeLaw）；本檔不 import query，回傳碼與 LIKE 跳脫以此為準，query.py 由此匯入。"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_EMPTY = 4


def _like_escape(s: str) -> str:
    """跳脫 LIKE 萬用字元（% _ \\），配合 ESCAPE '\\' 使用。"""
    return s.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


# ── DB 連線 / 完整性 Gate（FallbackLaw v2）────────────────────


# ── 子命令：fts ──────────────────────────────────────────────
RANK_RECALL_LIMIT = 20  # --rank 廣召回階段：每詞項取 bm25 top-N


def _fts_single_term(conn, term: str, label, limit: int):
    """單詞項檢索（複用 MATCH+bm25 / phrase-retry / <3字 LIKE 三路徑）。
    回傳 (rows[(id,title,snippet)], mode) 或 raise sqlite3.OperationalError（phrase 重試仍失敗）。"""
    if len(term) >= 3:
        sql = (
            "SELECT nodes_fts.id AS id, nodes_fts.title AS title, "
            "snippet(nodes_fts, 2, '[', ']', '...', 8) AS snip "
            "FROM nodes_fts "
        )
        params = [term]
        if label:
            sql += "JOIN nodes ON nodes.id = nodes_fts.id WHERE nodes_fts MATCH ? AND nodes.label = ?"
            params.append(label)
        else:
            sql += "WHERE nodes_fts MATCH ?"
        sql += " ORDER BY bm25(nodes_fts) LIMIT ?"
        params.append(limit)
        try:
            rows = conn.execute(sql, params).fetchall()
            mode = "match"
        except sqlite3.OperationalError:
            params[0] = '"' + term.replace('"', '""') + '"'
            rows = conn.execute(sql, params).fetchall()  # 再失敗 → 由呼叫端接
            mode = "match-phrase"
        return [(r["id"], r["title"], r["snip"]) for r in rows], mode

    like = f"%{_like_escape(term)}%"
    sql = "SELECT f.id AS id, f.title AS title, f.body AS body FROM nodes_fts f "
    params = [like, like]
    if label:
        sql += (
            "JOIN nodes n ON n.id = f.id "
            "WHERE (f.title LIKE ? ESCAPE '\\' OR f.body LIKE ? ESCAPE '\\') AND n.label = ?"
        )
        params.append(label)
    else:
        sql += "WHERE f.title LIKE ? ESCAPE '\\' OR f.body LIKE ? ESCAPE '\\'"
    sql += " LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [(r["id"], r["title"], _make_snippet(r["body"], term)) for r in rows], "like"


def _load_salience_depth(root: Path):
    """index.json（path→salience,id）＋ DEPTH.json（id→depth）；讀失敗 → 空（降級為 coverage+bm25 排序）。"""
    sal_by_path, depth_by_path = {}, {}
    try:
        entries = json.loads((PP.index_path(root / ".ai-core", "index.json")).read_text(encoding="utf-8")).get("entries", [])
        try:
            depth_raw = json.loads((PP.self_path(root / ".ai-core", "DEPTH.json")).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            depth_raw = {}
        for e in entries:
            p = e.get("path", "")
            if not p:
                continue
            sal_by_path[p] = e.get("salience", 0.0) or 0.0
            depth_by_path[p] = depth_raw.get(e.get("id", ""), {}).get("depth", 0.0) or 0.0
    except (OSError, json.JSONDecodeError):
        pass
    return sal_by_path, depth_by_path


def _cmd_fts_rank(conn, args, root):
    """recall 導向二階段（I08 勝出設計 C）：
    Stage 1 廣召回——query 依空白切詞項，每詞項走既有三路徑取 top-20（bm25 序）聯集；
    Stage 2 語意重排——Score = 0.5·詞項覆蓋率 + 0.3·salience + 0.2·depth（引擎同構），
    tiebreak = 最佳 bm25 名次；取 --limit（rank 模式預設 5）。"""
    terms = [t for t in args.query.split() if t]
    if not terms:
        return {"found": False, "reason": "no_fts_results", "query": args.query,
                "mode": "rank", "count": 0, "results": []}, EXIT_EMPTY

    best_rank, hit_terms, titles, snippets = {}, {}, {}, {}
    syntax_errors = 0
    for t in terms:
        try:
            rows, _ = _fts_single_term(conn, t, args.label, RANK_RECALL_LIMIT)
        except sqlite3.OperationalError as ex:
            syntax_errors += 1
            last_err = str(ex)
            continue
        for i, (nid, title, snip) in enumerate(rows):
            r = i + 1
            if nid not in best_rank or r < best_rank[nid]:
                best_rank[nid] = r
            hit_terms.setdefault(nid, set()).add(t)
            titles.setdefault(nid, title)
            snippets.setdefault(nid, snip)

    if syntax_errors == len(terms):
        return {"found": False, "reason": "fts_syntax_error",
                "error": last_err, "query": args.query, "mode": "rank"}, EXIT_ERROR

    # B1′ 保底（I06 P4，2026-07-05）：name/title AND 完整命中全部詞項 → 保底進候選
    # 償位 RANK_RECALL_LIMIT+1+j：不搶 bm25 tiebreak；模擬實證 OR 版會造成相關檔位移潮（held-out -2 對），AND 版全綠
    conds, params = [], []
    for t in terms:
        like = f"%{_like_escape(t)}%"
        conds.append("(name LIKE ? ESCAPE '\\' OR title LIKE ? ESCAPE '\\')")
        params.extend([like, like])
    if args.label:
        conds.append("label = ?")
        params.append(args.label)
    rows = conn.execute(f"SELECT id, title FROM nodes WHERE {' AND '.join(conds)} ORDER BY length(name) LIMIT 10", params).fetchall()
    for j, row in enumerate(rows):
        nid = row["id"]
        r = RANK_RECALL_LIMIT + 1 + j
        if nid not in best_rank or r < best_rank[nid]:
            best_rank[nid] = r
        hit_terms[nid] = set(terms)  # AND 保底=全詞覆蓋
        titles.setdefault(nid, row["title"] or "")
        snippets.setdefault(nid, "")

    if not best_rank:
        return {"found": False, "reason": "no_fts_results", "query": args.query,
                "mode": "rank", "count": 0, "results": []}, EXIT_EMPTY

    sal_by_path, depth_by_path = _load_salience_depth(root)
    n_terms = len(terms)
    scored = []
    for nid in best_rank:
        cov = len(hit_terms[nid]) / n_terms
        sal = sal_by_path.get(nid, 0.0)
        dep = depth_by_path.get(nid, 0.0)
        score = 0.5 * cov + 0.3 * sal + 0.2 * dep
        scored.append((-score, best_rank[nid], nid, cov, sal, dep))
    scored.sort()

    limit = args.limit if args.limit is not None else 5  # rank 模式預設 top-5
    results = [
        {"id": nid, "title": titles[nid], "snippet": snippets[nid],
         "score": round(-neg, 4), "coverage": round(cov, 4),
         "salience": round(sal, 4), "depth": round(dep, 4)}
        for neg, _, nid, cov, sal, dep in scored[:limit]
    ]
    return {"found": True, "reason": "ok", "query": args.query, "terms": terms,
            "mode": "rank", "count": len(results), "results": results}, EXIT_OK


def _make_snippet(body: str, q: str, width: int = 40) -> str:
    """LIKE 路徑無 snippet()，手動切上下文。"""
    if not body:
        return ""
    pos = body.lower().find(q.lower())
    if pos < 0:
        return body[: width * 2].replace("\n", " ")
    start = max(0, pos - width)
    end = min(len(body), pos + len(q) + width)
    frag = body[start:pos] + "[" + body[pos:pos + len(q)] + "]" + body[pos + len(q):end]
    return (("..." if start > 0 else "") + frag + ("..." if end < len(body) else "")).replace("\n", " ")


def cmd_fts(conn, args, root):
    """FTS 檢索（schema v3 trigram tokenizer；body 含 frontmatter description 前綴）：
    - len(query) >= 3：FTS5 MATCH（trigram substring 語意，繁中可用）+ ORDER BY bm25
    - len(query) < 3：trigram MATCH 不支援（<3 字元無完整 trigram）→ 降級 LIKE 掃 fts 表
    - --rank：recall 導向二階段（切詞廣召回 → coverage+salience+depth 重排），見 _cmd_fts_rank
    """
    if getattr(args, "rank", False):
        return _cmd_fts_rank(conn, args, root)

    q = args.query

    if len(q) >= 3:
        sql = (
            "SELECT nodes_fts.id AS id, nodes_fts.title AS title, "
            "snippet(nodes_fts, 2, '[', ']', '...', 8) AS snip "
            "FROM nodes_fts "
        )
        params = [q]
        if args.label:
            sql += "JOIN nodes ON nodes.id = nodes_fts.id WHERE nodes_fts MATCH ? AND nodes.label = ?"
            params.append(args.label)
        else:
            sql += "WHERE nodes_fts MATCH ?"
        sql += " ORDER BY bm25(nodes_fts) LIMIT ?"
        params.append(args.limit if args.limit is not None else 20)
        mode = "match"
        try:
            rows = conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError:
            # 原字串非合法 FTS5 語法（如含 - 的 slug）→ 整串加引號降級為 phrase 檢索重試
            params[0] = '"' + q.replace('"', '""') + '"'
            mode = "match-phrase"
            try:
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError as ex:
                return {
                    "found": False, "reason": "fts_syntax_error",
                    "error": str(ex), "query": q,
                }, EXIT_ERROR
        results = [{"id": r["id"], "title": r["title"], "snippet": r["snip"]} for r in rows]
    else:
        like = f"%{_like_escape(q)}%"
        sql = "SELECT f.id AS id, f.title AS title, f.body AS body FROM nodes_fts f "
        params = [like, like]
        if args.label:
            sql += (
                "JOIN nodes n ON n.id = f.id "
                "WHERE (f.title LIKE ? ESCAPE '\\' OR f.body LIKE ? ESCAPE '\\') AND n.label = ?"
            )
            params.append(args.label)
        else:
            sql += "WHERE f.title LIKE ? ESCAPE '\\' OR f.body LIKE ? ESCAPE '\\'"
        sql += " LIMIT ?"
        params.append(args.limit if args.limit is not None else 20)
        mode = "like"
        rows = conn.execute(sql, params).fetchall()
        results = [
            {"id": r["id"], "title": r["title"], "snippet": _make_snippet(r["body"], q)}
            for r in rows
        ]

    out = {
        "found": bool(results),
        "reason": "ok" if results else "no_fts_results",
        "query": q,
        "mode": mode,
        "count": len(results),
        "results": results,
    }
    return out, (EXIT_OK if results else EXIT_EMPTY)


def _human_fts(out):
    print(f"[fts] query={out.get('query')}  mode={out.get('mode')}  count={out.get('count', 0)}")
    for r in out.get("results", []):
        print(f"  - {r['id']} ({r['title']}): {r['snippet']}")
