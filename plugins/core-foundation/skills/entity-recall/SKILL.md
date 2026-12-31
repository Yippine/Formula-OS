---
name: entity-recall
description: "跨實體深度召回：salience×depth 加權（越熟越先想起）+ 1 跳延伸 + 封存復活。觸發：想起/回想/找回/之前那個。"
argument-hint: "'<query>' [-k N] [--type note|memory|task|...] [--archived]"
user-invocable: true
blocked-by: []
blocks: []
references: [memory-contract, emotion-contract]
related: [entity-recommend, memory-read, note-read, graph-query]
type: tool
layer: 4
context-cost: light
scope: core
---
# Entity Recall（與 entity-recommend 對稱：recommend=系統推、recall=按需拉）
## 定義
$$\text{EntityRecall} = \text{Bash}(\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/recall\_engine.py '<query>' [-k N] [--type T] [--archived]}) \to \text{研判} \to \text{深讀命中本體}$$
## 規則
$$R_1:\;\text{NL 問句}\to\text{內容詞項（2-4 個）才可入召回}；\text{主榜恆單源（graph fts --rank ≻ recall\_engine 兜底），}\neg\text{雙榜合併}；\text{命中須深讀本體（depth 計入；封存→revive）}；∵\;\text{原句直入 hit@5 全滅、兩榜分數不可比、salience×depth 靠讀取回饋}；\text{自律（Step 1–5）＋hooks recall\_engine／summary\_cache}$$
## 架構
`hooks/recall_engine.py`（全掃兜底）＋`graph-query/scripts/query.py`（fts --rank 主榜）＋`hooks/summary_cache.py`（lazy 摘要）；對稱 skill＝entity-recommend；契約＝memory-contract／emotion-contract。
## 流程
1. **Query（詞項化 Gate，R_1）**：使用者語意 → 2-4 個內容詞項。NL 問句必先剝殼——疑問詞（啥時/哪裡/什麼/怎麼樣/誰）、人稱（我/你/我的）、時間虛詞（之前/最近）全部剝除，僅留名詞性內容詞，並補推斷同義詞項（「上班」→「工作 經歷」）。
2. **圖二階段召回（主路徑）**：`python3 ${CLAUDE_SKILL_DIR}/../graph-query/scripts/query.py fts '<詞項1 詞項2 ...>' --rank [--label T]`——單次呼叫：每詞項廣召回 top-20 → 語意重排（0.5·詞項覆蓋 + 0.3·salience + 0.2·depth，與引擎 Score 同構）取 top-5。短詞/泛用詞毋須迴避（重排會壓掉單詞雜訊）。需關聯脈絡時再 neighbors/impact。exit 0 → 採信為主榜。
3. **引擎兜底（單源律）**：**exit 1/3 → `recall_engine.py` 全掃為主源**；exit 4（真查無）或 top-5 研判皆不相關（詞彙不匹配：目標以代稱/英文行文、關鍵詞僅在 frontmatter description）→ 引擎補一次。主榜恆單源（R_1；圖／引擎分數不可比，合併排序未定義）。
4. **研判**：top-k + 1 跳延伸 + **◇ 內容命中（index 外）區塊**中選相關者——notes 不入 Ω 索引（omega_index 掃描範疇設計），人物/個資/生活類正解常在此區塊而非主榜；找舊事/塵封記憶 → 加 `--archived`。
5. **深讀**：Read 命中本體（讀取即計入 depth；封存命中讀取即觸發 revive 復活）。
6. **Lazy 摘要回填（M04' 協議）**：深讀本體後，若該實體無摘要（輸出無 ☰ 行）→ 一句話摘要寫回快取：`python3 ${CLAUDE_SKILL_DIR}/../../hooks/summary_cache.py put '<id>' '<一句話摘要>'`——被消費才生成，sha 變更天然失效。
7. **邊界**：單一實體已知名稱 → 直接 `{entity}-read`；要「現在該做什麼」→ entity-recommend。
$$\delta(\text{entity-recall}) = \text{query 詞項化} \to \underbrace{\text{graph-query}(\texttt{fts --rank}\text{：廣召回} \to \text{coverage+salience+depth 重排})}_{\text{主榜；exit 1/3/4 或研判不相關} \to \text{fallback}} \succ \text{recall\_engine}(\text{filter} \to \text{加權} \to 1\text{跳} \to \text{封存})_{\text{單源兜底}} \to \text{深讀本體}(\text{depth 計入} \mid \text{archived} \to \text{revive}) \to \text{lazy 摘要回填}(\text{summary\_cache put，sha 天然 invalidate})$$
