---
name: entity-mark-observe
description: "把任一實體標成觀察中（先不動，每遇見記一次，第 3 次自動改成迭代式或審核式）：task／item／project／skill／任何 md。觸發：觀察中、先觀察、再看看。"
argument-hint: "TARGET（md 路徑｜實體目錄｜task:SLUG[#ITEM]｜project:SLUG｜skill:NAME｜session:ID） [--then iterate|review] [--clear]"
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract, ledgers-contract]
related: [entity-mark-iterate, entity-mark-review, task-run, session-develop, hub-scroll-ledger]
type: tool
layer: 4
context-cost: light
scope: core
---

# Entity Mark Observe（與 entity-mark-iterate／entity-mark-review 成組；SSOT＝`ai-core-contract/references/work-mode.formula.md` WorkModeLaw＋ObserveLaw）
## 定義
$$\text{EntityMarkObserve}(T,\,then{=}review) = \texttt{work\_mode.py set } T\;observe\;\texttt{--then}\;then \to \texttt{get } T \to \text{回報「有效值＋來源＋升級目標」}$$
## 規則
$$R_1:\;\text{觀察中＝先不實作、不開待裁；task-run／session-develop 每次碰到它跑 `work_mode.py observe {TARGET} --uid {遇見處}` 記一次（同一處不重複計），第 3 次自動把標記那層改成 `then`，之後照迭代式或審核式走；升級後的評估深度照 DepthLaw 依改動範圍分級，不因曾在觀察而省略或再降一級。次數帳＝FOS 全域觀察帳 `work-mode-observe`（`personas/fos/ledgers/work-mode-observe.ndjson`，跨 repo 一本），查詢 `work_mode.py observed [TARGET]`。不依附任何檔案的觀察（你說「要／不要怎樣」）用自由鍵：`work_mode.py note obs:{slug} --uid {acs}/{turn} --quote 原話`（ObserveLedgerLaw）。卷軸上的「👀 觀察」由 hub-scroll 帳另計（同門檻 3）。}$$
$$R_2:\;\text{❌ 觀察未滿 3 次就實作（使用者明說要做 → 先改標 iterate／review）}$$
$$R_3:\;\text{❌ 與 `iteration: eternal|converge|static`（會迭代多久）混用或互相改寫}$$
$$R_4:\;\text{❌ 手改 frontmatter／帳本代替腳本}$$
## 架構
`ai-core-contract/scripts/work_mode.py`（唯一寫入口）＋`ai-core-contract/references/work-mode.formula.md`（SSOT）＋`ledgers-contract`；帳本＝`work-mode-observe`；對偶 skill＝entity-mark-iterate／entity-mark-review；消費端＝task-run／session-develop／hub-scroll-ledger。
## 流程
1. **Target**：使用者點名的實體或檔案 → TARGET。實體名先依 Entity-First 確認存在（task-sort／project-read 等）；TASKLIST item 用 `task:SLUG#iNN`。
2. **Then**：使用者說「觀察到第三次就直接做」→ `--then iterate`；說「到時候再問我」或沒說 → `review`（預設）。
3. **Mark**：`python3 ${CLAUDE_SKILL_DIR}/../ai-core-contract/scripts/work_mode.py set {TARGET} observe [--then iterate|review]`（`--clear` → 改跑 `clear {TARGET}`，回到繼承）。冪等；只改 `work_mode` 一行；重新標記＝次數重新起算。
4. **Verify**：`… work_mode.py get {TARGET}` → 一行回報 `get` 回的有效值與來源（`--clear` 後是繼承值），observe 加「第 3 次改為 {then}」；多個目標一次跑完再一起回報。
