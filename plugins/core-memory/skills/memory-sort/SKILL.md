---
name: memory-sort
description: memory-sort
desc-omitted: grammar
argument-hint: [filter: date|topic|tag|quadrant]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [memory-link, memory-contract]
related: [graph-query]
type: crud
context-cost: light
scope: core
---
# Memory Sort
## 定義
$$D=\text{排序並列出 memory：}\text{Scan}\to\text{TimelineIndex}\to\text{Group}(date|topic|tag|quadrant)\to\text{Display}\to\texttt{index.json}$$
## 規則
$$R_1:\;\text{Importance}\ \text{直接讀 frontmatter 欄位（SSOT），不推算}；\;∵\;\text{消除幻覺}；\;\text{執行者＝自律}$$
$$R_2:\;\text{預設只顯示 active；}\texttt{--all}\ \text{才含 archived（標 🗄）；index.json 全量含 archived}；\;∵\;\text{web UI 依 archived 欄篩選}；\;\text{執行者＝自律}$$
$$R_3:\;\text{memory-sort 為純生成操作，不修改任何來源檔}；\;∵\;\text{index.json 是 T3 derived}；\;\text{執行者＝自律}$$
$$R_4:\;\text{圖優先（exit 0∨4 用 nodes[]；exit 1∨3 退回 Scan）}；\;∵\;\text{I04 additive，不動 Scan 邏輯}；\;\text{執行者＝graph-query}$$
## 架構
$$A=\{\texttt{graph-query list --label memory},\ \texttt{.ai-core/memory/\{yyMMdd\}/*.md},\ \texttt{archived/},\ \texttt{index.json}\ (T3),\ \texttt{scripts/build-index.py},\ \texttt{memory-contract}\ \text{SortUpdateLaw}\}；\;\text{scripts/ 自帶}$$
## 流程
$$\text{MemorySort} = \text{GraphPriority}(\text{list --label memory}\;\xrightarrow{exit\;1\vee3}\;\text{Fallback}) \to \text{Scan} \to \text{TimelineIndex} \to \text{Group}(\text{mode}) \to \text{Display} \to \text{GenerateIndex}$$
### Step 0: GraphPriority（I04 additive・圖優先，未動 Scan/TimelineIndex 邏輯）(R_4)
$$\text{Bash}(\texttt{graph-query list --label memory}) \to \begin{cases} exit\;0 \vee 4 & \to \text{以回傳 nodes[]（tags/importance/description/created via properties）取代 Step 1 Scan 之逐檔讀} \\ exit\;1 \vee 3 & \to \text{Fallback：直接進入 Step 1 現行 Scan（glob+逐檔讀）} \end{cases}$$
### Step 1: Scan
$$\text{Files} = \text{Glob}(\texttt{.ai-core/memory/\{yyMMdd\}/*.md}) \;\cup\; \text{Glob}(\texttt{.ai-core/memory/archived/\{yyMMdd\}/*.md})$$
$$\forall f \in \text{Files}: \text{ReadFrontmatter}(f) \to \{tags,\; importance,\; description,\; persona(缺欄=fos),\; created,\; \text{is\_archived}(f)\}$$
### Step 2: TimelineIndex
$$\text{每個 entry 提取}: \text{date} + \text{topic}(\text{from filename}) + \text{tags} + \text{importance}(\text{from frontmatter，SSOT})$$
### Step 3: Group（依 mode）
$$
\text{Mode} = \begin{cases}
\text{date} & \text{時間線（預設，newest first）} \\
\text{topic} & \text{按主題關鍵字分組} \\
\text{tag} & \text{按 tags 分組} \\
\text{quadrant} & \text{按重要} \times \text{緊急四象限分類}
\end{cases}
$$

**quadrant 模式**：

$$\text{Importance}(m) = \text{frontmatter.importance}(\text{直接讀欄位，消除幻覺，SSOT})\;(R_1)$$
$$\text{Urgency}(m, ctx) = \text{TagOverlap}(m.tags,\; ctx.keywords) + \text{Recency}(m.date)(\text{動態計算})$$
$$\text{EffectiveRank}(m, ctx) = 0.5 \cdot \text{Importance} + 0.3 \cdot \text{TagOverlap} + 0.2 \cdot \text{Recency}$$
$$
\text{Quadrant} = \begin{cases}
\text{Q1: 重要且緊急} & \to \text{立即載入} \\
\text{Q2: 重要不緊急} & \to \text{深度參考} \\
\text{Q3: 緊急不重要} & \to \text{快速瀏覽} \\
\text{Q4: 不重要不緊急} & \to \text{略過或 archive}
\end{cases}
$$
### Step 4: Display
> **顯示律**：預設只顯示 active 記憶；`--all` flag 時一併顯示 archived（標記 🗄）。

```
🧠 Memory Timeline  [{mode}]

2026-03-06  ({N} entries)
  090506-ai-core-next-wave-planning.md  ★5  [AI-Core, workflow]
             → AI Core 下一波規劃：四大 Contracts、五大 Groups

2026-03-05  ({N} entries)
  ...

Summary: {N_active} active  │  {N_archived} archived

→ memory-read 搜尋特定記憶
→ memory-archive 封存不再需要的記憶
```

**Q4 提示律**（四象限模式，見 memory-contract SortUpdateLaw）：發現 Q4 條目時主動輸出：

```
Q4（不重要不緊急）共 {N} 條
  → memory-update {file} 重新評分（ImportanceUpdate 模式）
  → memory-archive {file} 封存
```
### Step 5: GenerateIndex
掃描完成後生成 `.ai-core/memory/index.json`（T3 derived，**全量包含 archived**）：

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": {N},
  "total_archived": {M},
  "entries": [
    {
      "file": "{yyMMdd}/{hhmmss}-{topic}.md",
      "date": "{YYYY-MM-DD}",
      "tags": [{from frontmatter}],
      "importance": {from frontmatter, SSOT},
      "description": "{from frontmatter}",
      "persona": "{from frontmatter；缺欄＝fos}",
      "archived": false
    }
  ]
}
```

> entries 按 date 降序排列（newest first）。archived entries 的 `"archived": true`，web UI 依此欄位篩選。memory-sort 為純生成操作，不修改任何來源檔案。

$$\delta(\text{memory-sort}) = \underbrace{\text{GraphPriority}(\texttt{graph-query list --label memory} \xrightarrow{exit\,1\vee3} \text{Fallback})}_{\text{I04 additive}} \to \text{Scan}(\text{Glob all} + \text{FrontmatterRead}) \to \text{Group}(date \mid topic \mid tag \mid \text{QuadrantMatrix}(\text{importance} \times \text{urgency})) \to \text{Display}(--all) \to \text{GenerateIndex}(\texttt{.ai-core/memory/index.json},\; \text{全量})$$
