#!/usr/bin/env python3
"""graph-query export 子命令群（視覺化匯出：nodes/edges → 自包含 HTML）。
由 query.py 拆出（I45 SizeLaw）；共用 helper 於呼叫時才 import query，避免循環。"""
import json
import sqlite3
from pathlib import Path

import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

EXIT_OK = 0
EXIT_EMPTY = 4


def _q():
    import query
    return query


# ── 子命令：export（視覺化：子圖/全圖 → 自包含 HTML） ─────────
_VIZ_PALETTE = {  # label → 色（vis-network），未列 label 走 hash 後備色
    "note": "#4e79a7", "task": "#f28e2b", "memory": "#e15759", "schedule": "#76b7b2",
    "project": "#59a14f", "repo": "#edc948", "session": "#b07aa1", "event": "#ff9da7",
    "self": "#9c755f", "video": "#86bcb6", "session_formula": "#c7a0d0",
}
_VIZ_FALLBACK_COLORS = ["#bab0ac", "#8cd17d", "#f1ce63", "#d37295", "#a0cbe8"]


def _viz_color(label: str) -> str:
    return _VIZ_PALETTE.get(label, _VIZ_FALLBACK_COLORS[hash(label) % len(_VIZ_FALLBACK_COLORS)])


def _viz_star_color(label: str, deg: int) -> str:
    """銀河風節點色：label 色向白混合，degree 越高越熱越白（恆星光譜隱喻，
    參照 codebase-memory-mcp graph-ui 的 O→M 星型分級 + NodeCloud 亮度 boost）。"""
    base = _viz_color(label).lstrip("#")
    r, g, b = int(base[0:2], 16), int(base[2:4], 16), int(base[4:6], 16)
    t = min(deg, 30) / 30 * 0.6  # deg 0 → 原色；deg≥30 → 六成混白（hub＝亮星）
    r, g, b = (round(c + (255 - c) * t) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def _viz_select(conn, args):
    """回傳 (node_rows, edge_rows)。--center：BFS 鄰域 depth N；否則全圖 degree top max-nodes。"""
    if args.center:
        row, ambiguous = _q().resolve_node(conn, args.center)
        if row is None:
            return None, _q()._not_found_out(args.center, ambiguous)
        keep = {row["id"]}
        frontier = [row["id"]]
        for _ in range(args.depth):
            nxt = []
            for nid in frontier:
                for e in conn.execute(
                    "SELECT source_id, target_id FROM edges WHERE (source_id = ? OR target_id = ?) AND target_id IS NOT NULL",
                    (nid, nid),
                ).fetchall():
                    for other in (e["source_id"], e["target_id"]):
                        if other not in keep:
                            keep.add(other)
                            nxt.append(other)
            frontier = nxt
            if len(keep) >= args.max_nodes:
                break
        keep.discard(row["id"])
        ids = [row["id"], *sorted(keep)][: args.max_nodes]  # 中心節點恆保留
    else:
        sql = (
            "SELECT n.id AS id, COUNT(e.id) AS deg FROM nodes n "
            "LEFT JOIN edges e ON (e.source_id = n.id OR e.target_id = n.id) "
        )
        params = []
        if args.label:
            sql += "WHERE n.label = ? "
            params.append(args.label)
        sql += "GROUP BY n.id ORDER BY deg DESC, n.id LIMIT ?"
        params.append(args.max_nodes)
        ids = [r["id"] for r in conn.execute(sql, params).fetchall()]

    if not ids:
        return None, {"found": False, "reason": "no_list_results", "detail": "選集為空"}
    placeholders = ",".join("?" for _ in ids)
    node_rows = conn.execute(f"SELECT * FROM nodes WHERE id IN ({placeholders})", ids).fetchall()
    edge_rows = conn.execute(
        f"SELECT source_id, target_id, type FROM edges "
        f"WHERE unresolved = 0 AND source_id IN ({placeholders}) AND target_id IN ({placeholders})",
        ids + ids,
    ).fetchall()
    return (node_rows, edge_rows), None


def _js(data):
    """嵌進 <script> 的 JSON：跳脫 <，標題含 </script> 也不會截斷腳本。"""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


_VIS_VENDOR = Path(__file__).resolve().parent / "vendor" / "vis-network.min.js"
_VIS_CDN_TAG = '<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>'

_VIZ_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>AI Core Graph</title>
__VIS_JS__
<style>
 body{margin:0;font:13px/1.4 system-ui,sans-serif;display:flex;flex-direction:column;height:100vh;
      background:#06090f;color:#8fa0b8}
 #bar{padding:6px 10px;border-bottom:1px solid #1c2230;display:flex;gap:10px;align-items:center;flex-wrap:wrap;
      background:#0b1018}
 #q{background:#0e1420;border:1px solid #232b3d;color:#cdd7e5;border-radius:4px;padding:3px 8px;outline:none}
 #q::placeholder{color:#4a586e}
 /* min-height:0 必要：flex item 預設 min-height:auto，vis autoResize 會與 canvas 100% 高互相撐大成回饋迴圈 */
 /* 星塵底：兩層 radial-gradient 假星點 + 深空底色（銀河風，移植自 codebase-memory-mcp #06090f） */
 #net{flex:1;min-height:0;overflow:hidden;background:
      radial-gradient(1px 1px at 23% 31%, rgba(255,255,255,.28) 50%, transparent 51%),
      radial-gradient(1px 1px at 67% 12%, rgba(200,215,255,.22) 50%, transparent 51%),
      radial-gradient(1px 1px at 41% 78%, rgba(255,255,255,.16) 50%, transparent 51%),
      radial-gradient(1.5px 1.5px at 86% 56%, rgba(180,200,255,.25) 50%, transparent 51%),
      radial-gradient(1px 1px at 9% 64%, rgba(255,240,220,.18) 50%, transparent 51%),
      radial-gradient(1px 1px at 54% 43%, rgba(255,255,255,.12) 50%, transparent 51%),
      radial-gradient(ellipse 80% 60% at 50% 45%, rgba(40,55,110,.14), transparent 70%),
      #06090f}
 .lg{display:inline-flex;align-items:center;gap:4px;margin-right:6px}
 .dot{width:10px;height:10px;border-radius:50%;display:inline-block;box-shadow:0 0 6px 1px currentColor}
 #info{color:#57687f;max-width:40em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 #results{background:#0b1018;color:#cdd7e5;border-bottom:1px solid #1c2230;display:none;
          max-height:9em;overflow-y:auto;font-size:12px}
 #results div{padding:3px 10px;cursor:pointer}
 #results div:hover{background:#1c2438;color:#eaf0fb}
 #results .hint{color:#57687f;cursor:default}
 #results .hint:hover{background:transparent;color:#57687f}
</style></head><body>
<div id="bar">
 <input id="q" placeholder="搜尋（name/title·rank 同構排序）" size="28">
 <span id="legend"></span><span id="info">__META__</span>
 <span id="scopenote" style="color:#3d4a61">搜尋涵蓋全庫 name/title；body 全文檢索請用 CLI graph-query fts</span>
</div>
<div id="results"></div>
<div id="net"></div>
<script>
const NODES = __NODES__;
const EDGES = __EDGES__;
// embed-all-render-some（I08）：EXTRA_NODES/ALL_EDGES = 選集外全庫節點/全量邊，
// 只供搜尋比對與「畫面外命中後動態補繪」，不進初始 DataSet（file:// 擋 fetch，
// 沒有事後補抓管道，只能在 export 時全量內嵌）。
const EXTRA_NODES = __EXTRA_NODES__;
const ALL_EDGES = __ALL_EDGES__;
if (typeof vis === "undefined") {
  document.getElementById("net").innerHTML =
    "<p style='padding:2em'>vis-network 未載入。此檔以 CDN 降級模式產生（vendor 檔缺失），" +
    "而 file:// 開啟會被瀏覽器擋外部 script——請補回 .claude/skills/graph-query/scripts/vendor/vis-network.min.js 後重跑 export。</p>";
} else {
  const nodes = new vis.DataSet(NODES);
  const edges = new vis.DataSet(EDGES);
  // 全庫節點索引（NODES∪EXTRA_NODES）+ 目前已載入 id 集合，供搜尋全集比對與動態補繪判斷
  const ALLMAP = new Map(NODES.concat(EXTRA_NODES).map(n => [n.id, n]));
  const loadedIds = new Set(NODES.map(n => n.id));
  const labels = {};
  NODES.forEach(n => { labels[n.group] = n.base || n.color; });
  document.getElementById("legend").innerHTML = Object.entries(labels)
    .map(([l, c]) => `<span class="lg"><span class="dot" style="background:${c};color:${c}"></span>${l}</span>`).join("");
  const info = document.getElementById("info");
  const infoText = info.textContent;
  const net = new vis.Network(document.getElementById("net"), {nodes, edges}, {
    // improvedLayout（Kamada-Kawai 預佈局）在數百節點以上算不出初始座標 → 畫布全空，
    // vis 官方警告即建議關閉；隨機初始 + barnesHut 穩定即可
    layout: {improvedLayout: false},
    physics: {solver: "barnesHut", barnesHut: {gravitationalConstant: -8000, springLength: 120},
              stabilization: {iterations: NODES.length > 400 ? 150 : 300, updateInterval: 25}},
    // 銀河風（I05，移植 codebase-memory-mcp graph-ui）：邊=from-to 節點色漸層＋低透明度
    // （AdditiveBlending 的 canvas 等價近似）；節點光暈見 NODES 的 shadow 欄位（2D bloom 等價）
    edges: {arrows: {to: {enabled: true, scaleFactor: 0.35}},
            color: {inherit: "both", opacity: 0.22, highlight: "#9db8ff"},
            font: {size: 9, color: "#3d4a61", strokeWidth: 0}, smooth: false},
    nodes: {shape: "dot", font: {size: 11, color: "#c7d3e4", strokeWidth: 3, strokeColor: "#06090f"},
            borderWidth: 0},
    interaction: {hover: true, tooltipDelay: 120},
  });
  window.__net = net;  // 除錯/自動化驗證用
  net.on("stabilizationProgress", p =>
    info.textContent = `佈局中 ${Math.round(100 * p.iterations / p.total)}%｜` + infoText);
  net.once("stabilizationIterationsDone", () => {
    net.setOptions({physics: false});
    net.fit({animation: false});
    info.textContent = infoText;
  });
  // 畫面外命中補繪：加入該節點＋1-hop 尚未載入的鄰居＋相連未存在的邊（ALL_EDGES 去重靠邊 id）
  function loadOffscreenIfNeeded(id) {
    if (loadedIds.has(id)) return;
    const n = ALLMAP.get(id);
    if (!n) return;
    const nbrEdges = ALL_EDGES.filter(e => e.from === id || e.to === id);
    const toAdd = [id];
    nbrEdges.forEach(e => {
      const other = e.from === id ? e.to : e.from;
      if (!loadedIds.has(other) && !toAdd.includes(other)) toAdd.push(other);
    });
    // 有已載入鄰居時，取其座標附近偏移做初始位置，避免新節點從原點飛入
    let pos = null;
    const anchorEdge = nbrEdges.find(e => loadedIds.has(e.from === id ? e.to : e.from));
    if (anchorEdge) {
      const anchorId = anchorEdge.from === id ? anchorEdge.to : anchorEdge.from;
      const p = net.getPositions([anchorId])[anchorId];
      if (p) pos = {x: p.x + (Math.random() * 80 - 40), y: p.y + (Math.random() * 80 - 40)};
    }
    toAdd.forEach(nid => {
      if (loadedIds.has(nid)) return;
      const obj = ALLMAP.get(nid);
      if (!obj) return;
      nodes.add((pos && nid === id) ? Object.assign({}, obj, pos) : obj);
      loadedIds.add(nid);
    });
    nbrEdges.forEach(e => {
      if (loadedIds.has(e.from) && loadedIds.has(e.to) && !edges.get(e.id)) edges.add(e);
    });
    info.textContent = "此節點原不在全景視圖內，已為你載入";
    setTimeout(() => { info.textContent = infoText; }, 4000);
  }

  const resultsBox = document.getElementById("results");
  document.getElementById("q").addEventListener("input", ev => {
    const raw = ev.target.value.trim();
    const terms = raw.toLowerCase().split(/\\s+/).filter(Boolean);
    if (!terms.length) {
      nodes.update(Array.from(loadedIds).map(id => ({id, hidden: false})));
      resultsBox.style.display = "none";
      resultsBox.innerHTML = "";
      return;
    }
    // 與 --rank 同構：cov=詞項命中比例、score=0.5*cov+0.3*sal+0.2*dep
    // 搜尋範圍＝已渲染＋EXTRA 全集（ALLMAP），非僅畫面內子圖
    const scored = [];
    ALLMAP.forEach(n => {
      const hay = ((n.nm || "") + " " + (n.label || "") + " " + (n.title || "")).toLowerCase();
      let hits = 0;
      terms.forEach(t => { if (hay.includes(t)) hits++; });
      if (hits > 0) {
        const cov = hits / terms.length;
        const score = 0.5 * cov + 0.3 * (n.sal || 0) + 0.2 * (n.dep || 0);
        scored.push({id: n.id, label: n.label, score, offscreen: !loadedIds.has(n.id)});
      }
    });
    scored.sort((a, b) => b.score - a.score);
    const top = scored.slice(0, 5);
    const hitIds = new Set(scored.map(s => s.id));
    // 隱藏/顯示切換只對「目前已載入」的節點生效（畫面外命中不進 DataSet，無需切換）
    nodes.update(Array.from(loadedIds).map(id => ({id, hidden: !hitIds.has(id)})));
    resultsBox.style.display = "block";
    if (!top.length) {
      resultsBox.innerHTML = '<div class="hint">全庫 name/title 無命中——內文檢索請用 graph-query fts --rank</div>';
    } else {
      resultsBox.innerHTML = top.map((s, i) =>
        `<div data-id="${s.id.replace(/"/g, '&quot;')}">${i + 1}. ${s.label}（${s.score.toFixed(3)}）${s.offscreen ? "（畫面外）" : ""}</div>`).join("");
      resultsBox.querySelectorAll("div[data-id]").forEach(el => {
        el.addEventListener("click", () => {
          const id = el.getAttribute("data-id");
          loadOffscreenIfNeeded(id);
          net.focus(id, {scale: 1.2, animation: true});
          net.selectNodes([id]);
        });
      });
    }
  });
}
</script></body></html>
"""


def cmd_export(conn, args, root):
    selected, err = _viz_select(conn, args)
    if err is not None:
        return err, EXIT_EMPTY
    node_rows, edge_rows = selected

    deg = {}
    for e in edge_rows:
        deg[e["source_id"]] = deg.get(e["source_id"], 0) + 1
        deg[e["target_id"]] = deg.get(e["target_id"], 0) + 1

    # 搜尋框召回一致化（I06 P4，260705）：sal/dep 取自 index.json/DEPTH.json（以 path 對映），
    # 供前端 JS 與 --rank 同構重排；容錯 try/except 已在 _load_salience_depth 內處理，未命中=0.0
    sal_by_path, depth_by_path = _q()._load_salience_depth(root)

    viz_nodes = []
    for r in node_rows:
        title = r["title"] or r["name"]
        d = deg.get(r["id"], 0)
        star = _viz_star_color(r["label"], d)
        viz_nodes.append({
            "id": r["id"],
            "label": (title[:28] + "…") if len(title) > 29 else title,
            "group": r["label"],
            "base": _viz_color(r["label"]),  # legend 用 label 原色（節點色已按 degree 混白）
            "color": {"background": star, "border": star,
                      "highlight": {"background": "#ffffff", "border": "#9db8ff"}},
            # canvas shadow = 2D 光暈：色=label 色、暈半徑隨 degree 增長（hub＝亮星大暈）
            "shadow": {"enabled": True, "color": _viz_color(r["label"]),
                       "size": 10 + min(d, 40), "x": 0, "y": 0},
            "value": 1 + d,
            "title": f"{r['label']}: {title}\n{r['path']}",
            "nm": r["name"] or "",
            "sal": sal_by_path.get(r["path"], 0.0) or 0.0,
            "dep": depth_by_path.get(r["path"], 0.0) or 0.0,
        })
    # embed-all-render-some（I08）：搜尋要涵蓋全庫，但初始只渲染選集 top-N，
    # file:// 開啟會被瀏覽器擋 fetch，無法事後補抓——故 export 時把「選集外」節點/邊
    # 全量內嵌為 EXTRA，搜尋命中畫面外節點時由前端 JS 動態 nodes.add() 補繪。
    ids_set = {r["id"] for r in node_rows}
    all_node_rows = conn.execute("SELECT * FROM nodes").fetchall()
    all_edge_rows = conn.execute(
        "SELECT source_id, target_id, type FROM edges WHERE unresolved = 0"
    ).fetchall()

    # EXTRA 節點的度數／光暈用全圖邊集計算（非選集局部度數），與選集節點的視覺基準一致
    full_deg = {}
    for e in all_edge_rows:
        full_deg[e["source_id"]] = full_deg.get(e["source_id"], 0) + 1
        full_deg[e["target_id"]] = full_deg.get(e["target_id"], 0) + 1

    extra_nodes = []
    for r in all_node_rows:
        if r["id"] in ids_set:
            continue
        title = r["title"] or r["name"]
        d = full_deg.get(r["id"], 0)
        star = _viz_star_color(r["label"], d)
        extra_nodes.append({
            "id": r["id"],
            "label": (title[:28] + "…") if len(title) > 29 else title,
            "group": r["label"],
            "base": _viz_color(r["label"]),
            "color": {"background": star, "border": star,
                      "highlight": {"background": "#ffffff", "border": "#9db8ff"}},
            "shadow": {"enabled": True, "color": _viz_color(r["label"]),
                       "size": 10 + min(d, 40), "x": 0, "y": 0},
            "value": 1 + d,
            "title": f"{r['label']}: {title}\n{r['path']}",
            "nm": r["name"] or "",
            "sal": sal_by_path.get(r["path"], 0.0) or 0.0,
            "dep": depth_by_path.get(r["path"], 0.0) or 0.0,
        })

    # 邊 id（from-to-type）供前端動態補繪時去重；同 pair+type 若重複以 #序號 區分
    edge_id_seen = {}

    def _eid(src, tgt, typ):
        base = f"{src}->{tgt}:{typ}"
        n = edge_id_seen.get(base, 0)
        edge_id_seen[base] = n + 1
        return base if n == 0 else f"{base}#{n}"

    all_edges_out = [
        {"id": _eid(e["source_id"], e["target_id"], e["type"]),
         "from": e["source_id"], "to": e["target_id"], "label": e["type"]}
        for e in all_edge_rows
    ]
    # 初始渲染邊＝選集內兩端皆在選集的子集（沿用既有語意，改由統一 id 化的全量邊過濾而來）
    viz_edges = [ed for ed in all_edges_out if ed["from"] in ids_set and ed["to"] in ids_set]

    # vis-network 內嵌（file:// 會擋外部 CDN script 且不觸發 onerror——必須自包含）；
    # vendor 檔缺失才降級 CDN tag 並標記 warning
    vendor_missing = not _VIS_VENDOR.exists()
    vis_js = (_VIS_CDN_TAG if vendor_missing
              else "<script>\n" + _VIS_VENDOR.read_text(encoding="utf-8") + "\n</script>")

    try:
        built_at = dict(conn.execute("SELECT key, value FROM meta").fetchall()).get("built_at", "?")
    except sqlite3.Error:
        built_at = "?"
    meta = (f"nodes {len(viz_nodes)} / edges {len(viz_edges)}"
            + (f"｜center={args.center} depth={args.depth}" if args.center else "")
            + (f"｜label={args.label}" if args.label else "")
            + f"｜graph built_at {built_at}（快照非即時，重跑 export 更新）"
            + ("｜⚠ vendor 缺失，CDN 降級（file:// 下無法顯示）" if vendor_missing else ""))
    meta_html = meta.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = (_VIZ_HTML
            .replace("__VIS_JS__", vis_js)
            .replace("__NODES__", _js(viz_nodes))
            .replace("__EDGES__", _js(viz_edges))
            .replace("__EXTRA_NODES__", _js(extra_nodes))
            .replace("__ALL_EDGES__", _js(all_edges_out))
            .replace("__META__", meta_html))

    out_path = Path(args.output) if args.output else (PP.index_path(root / ".ai-core", "graph-viz.html"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")

    out = {
        "found": True, "reason": "ok",
        "output": str(out_path), "nodes": len(viz_nodes), "edges": len(viz_edges),
        "extra_nodes": len(extra_nodes), "all_edges": len(all_edges_out),
        "center": args.center, "depth": args.depth if args.center else None,
        "label_filter": args.label, "built_at": built_at,
    }
    if vendor_missing:
        out["vendor_missing"] = True  # CDN 降級：file:// 開啟將無法顯示
    return out, EXIT_OK


def _human_export(out):
    if not out.get("found"):
        print(f"[export] 選集為空/查無節點：{out}")
        return
    print(f"[export] {out['output']}  nodes={out['nodes']}  edges={out['edges']}"
          f"  extra={out.get('extra_nodes', 0)}  all_edges={out.get('all_edges', 0)}")
