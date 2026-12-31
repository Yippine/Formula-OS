---
name: graph-query
description: "graph.db 唯讀查詢八子命令（含 list/export）；前置 dirty-only 結算；exit 0/1/3/4 契約"
argument-hint: "<node|neighbors|path|impact|fts|list|stats> [args...] [--human]"
user-invocable: true
layer: 4
blocked-by: [graph-rebuild]
blocks: []
references: []
related: [graph-rebuild, entity-recall, note-link]
type: tool
context-cost: medium
scope: core
---

# Graph Query

## 定義
$$\text{GraphQuery} = \text{ReadyGate}(\text{meta 完整性}) \xrightarrow{\text{未過}} \text{Fallback}(exit\;3) \xrightarrow{\text{過}} \text{Settle}(\text{dirty-only}) \to \text{Dispatch}\{node, neighbors, path, impact, fts, list, export, stats\} \to \text{JSON}(\text{default}) \mid \texttt{--human}$$

## 規則
$$\text{ReadyGate 前置律}: \text{∄ graph.db} \vee \text{meta.build\_complete 缺失} \vee \text{schema\_version 不符} \Rightarrow exit\;3\;\text{，\textbf{禁止}在此觸發 rebuild}$$
∵ 半成品 db 起點 → incremental fallback 全量 → settle timeout 殺行程，擊穿鏈由此封死。

$$\text{前置結算律}: \text{db 完整} \wedge \text{graph-dirty.list} \neq \varnothing \Rightarrow \text{subprocess}(\texttt{rebuild.py --root \{KC\} --incremental --dirty-only})\;\text{（靜默，逾時120s）}$$
結算失敗（腳本缺失/dirty-list 不可讀/非零 exit/subprocess 例外）**不阻塞查詢**，輸出 JSON 加註 `"stale_risk": true`，供消費端自行決定是否信任結果。

本 skill 是圖索引（`.claude/skills/graph-rebuild` 建置）的**唯讀**消費端本體。讀寫分離：graph-rebuild 寫入（heavy），graph-query 讀取（light）。零 LLM。本體純 Python 標準庫；**settle 路徑經 subprocess 傳遞依賴 rebuild.py 的 PyYAML**（缺失 → rebuild exit 1 → 每次查詢 stale_risk）。

$$\text{ConcurrencyLaw}: \text{連線} = \texttt{file:...?mode=ro}（\text{唯讀}） + \texttt{busy\_timeout}(5s) \quad \text{（與 WAL 寫端並行不裸炸 database is locked）}$$

## 架構
scripts：`query.py`、`query_fts.py`、`query_viz.py`、`vendor`｜連線：graph-rebuild、entity-recall、note-link

## 子命令
| 子命令 | 用途 | 關鍵參數 |
|---|---|---|
| `node <name\|path>` | 節點查找：id/path 精確 → name(stem) 精確 → name/title 模糊 LIKE（萬用字元已跳脫）三級 | — |
| `neighbors <node>` | 關聯走訪（depth-2 邊已去重） | `--type T`（edge type 過濾）`--direction in\|out\|both`（預設 both）`--depth 1\|2`（預設 1） |
| `path <a> <b>` | 兩節點間最短路（BFS，無向，≤4 hop 上限） | — |
| `impact <node>` | 反向依賴走訪：入邊遞迴 depth≤2，按 label 分組（回答「改/刪這個節點會影響哪些 task/note/memory」） | — |
| `fts <query>` | 全文檢索（name+title+description+body，trigram；schema 版本由 ReadyGate 核對）：query ≥3 字元 → FTS5 MATCH + bm25 排序（語法錯自動降級 phrase 引號重試）；<3 字元 → LIKE 降級（trigram 無完整三元組），只掃 title＋body，不含 name（`--rank` 另補：每個詞項都出現在 name 或 title 者進候選，至多 10 筆） | `--label L` `--limit N`（預設 20；rank 模式預設 5） `--rank`（recall 導向二階段：空白切詞項各廣召回 top-20 → 0.5·詞項覆蓋+0.3·salience+0.2·depth 重排，權重鎖版，entity-recall 主路徑） |
| `list` | 按 label 枚舉全部節點，供 `*-sort` 消費端取代 glob+逐檔讀 | `--label L`（必填） `--status S`（過濾） `--limit N` |
| `export` | 視覺化匯出：nodes/edges → **完全自包含**互動 HTML（vis-network 內嵌自 `scripts/vendor/`，file://／離線皆可開；label 配色+degree 節點大小+搜尋框+built_at 時戳）；快照非即時，前置結算保證匯出當下最新，要看新圖重跑一次即可 | `--center NODE --depth N`（鄰域子圖，預設 depth 2）；無 center → 全圖 degree top `--max-nodes`（預設 800）；`--label L` 過濾；`-o PATH`（預設 `.ai-core/graph-viz.html`，gitignored）；vendor 缺失才降級 CDN tag 並輸出 `vendor_missing: true` + 頁面警示；rebuild 不自動連帶 export |
| `stats` | nodes/edges/unresolved 統計 + schema_version/built_at + 圖新鮮度 | — |

`node`/`neighbors`/`path`/`impact` 查無節點時，若命中多筆模糊匹配 → 回傳 `ambiguous_matches` 供上層縮小條件。

## 流程
ReadyGate 前置律 → 前置結算律 → Dispatch：依子命令執行查詢 → 預設輸出 JSON（`json.dumps(..., ensure_ascii=False, indent=2)`）；`--human` 給人讀摘要版。

## Exit Code 契約（v2）

| Code | 語意 | 消費端行為建議 |
|---|---|---|
| 0 | 正常，有結果 | 直接使用 JSON |
| 1 | 內部/查詢錯誤（FTS 語法錯、DB 鎖死未解） | 應 fallback 全掃（結果不可信） |
| 2 | 參數誤用（argparse 保留，不承載查詢語意） | 修正呼叫方式 |
| 3 | 無圖 / 圖不完整（∄ db、meta 缺失、schema 版本不符） | **必須**退回現行全掃流程，不得靜默吞掉；輸出 `{fallback:true, reason, detail}` |
| 4 | 查無結果（合法空，非錯誤） | 視為「圖無此資訊」，可退回全掃補一次確認 |

$$\text{ReasonLaw}: \forall\;\text{輸出} \ni \texttt{reason} \in \{ok, node\_not\_found, no\_neighbors, no\_path, no\_impact, no\_fts\_results, no\_list\_results, fts\_syntax\_error, internal\_error, no\_graph, graph\_incomplete, schema\_version\_mismatch\}$$

$$\text{FoundLaw}: \texttt{found} = (exit\;0) \quad \text{（JSON 消費者與 exit-code 消費者判定恆一致；零鄰居/零影響} \Rightarrow \texttt{found:false} + exit\;4\text{）}$$

## JSON 輸出契約（重點欄位）

- 所有子命令：恆含 `reason`（machine-readable）；`found: true` ⟺ exit 0
- 任一輸出若前置結算失敗 → 額外含 `stale_risk: true`
- `node`：`{found, reason, node:{id,label,name,title,status,path,properties}}`
- `neighbors`：`{found, reason, center, edges:[{depth,direction,type,from,to}], nodes, count}`
- `path`：`{found, reason, path:[id,...], hops}` 或 `{found:false, reason:"no_path", detail}`
- `impact`：`{found, reason, node, affected_by_label:{label:[node,...]}, total_affected}`
- `fts`：`{found, reason, query, mode:"match"|"match-phrase"|"like", count, results:[{id,title,snippet}]}`
- `list`：`{found, reason, label, status_filter, count, total, nodes:[{id,label,name,title,status,path,properties}]}`（`label=task` 時只回本體節點，path 以 `/TASK.md` 結尾過濾，濾除附件/引用同 label 節點）
- `stats`：`{nodes_total, edges_total, unresolved_edges, label_counts, edge_type_counts, schema_version, built_at, freshness_seconds_since_latest_change, dirty_list_remaining}`

## Usage

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} node "260101-demo-76f52c"
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} neighbors "260101-demo-76f52c" --depth 2 --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} impact "some-memory-note" --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} fts "知識圖譜" --limit 5
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} fts "LLM wiki 調研" --rank
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} stats --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} list --label task --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} list --label note --status draft
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} export --human                       # 全圖 top-800
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py --root {KC} export --center some-task --depth 2  # 鄰域子圖
```

## 消費者

`entity-recall`（fts --rank，已鎖版不動）+ `task-sort`/`note-sort`/`memory-sort`（`list --label {task|note|memory}`）+ `task-run`（node/impact/neighbors 輔助脈絡理解）：呼叫本 skill → exit 0/4 走圖路徑（快）；exit 1/3 → 退回現行全掃/逐檔 Read（慢但保底）。本 skill 不假設任何特定消費者，僅提供穩定 CLI + exit code 契約。DirtyList 協議 SSOT 見 `graph-rebuild/SKILL.md`。

沿革：`resources/ledgers/cases.ndjson`。

$$\delta(\text{graph-query}) = \text{ReadyGate}(\text{∄ db} \vee \text{meta 未過} \to exit\;3\text{，不觸發 rebuild}) \to \text{Settle}(\text{dirty-list} \neq \varnothing \to \texttt{rebuild --dirty-only}\text{，失敗標 stale\_risk}) \to \text{Connect}(\text{ro} + \text{busy\_timeout}) \to \text{Dispatch}\{node \mid neighbors \mid path \mid impact \mid fts(\text{trigram MATCH+bm25} \mid {<}3\text{字元 LIKE}) \mid \underbrace{list(\text{--label 枚舉} + \text{task path 錨點過濾})}_{\text{I04 additive}} \mid export(\text{自包含 HTML 快照}) \mid stats\} \to \text{JSON}(\texttt{reason} + \texttt{found}{\iff}exit\,0) \to exit\{0{=}ok, 1{=}error, 3{=}fallback, 4{=}empty\}$$
