---
name: entity-mark-iterate
description: "把任一實體標成迭代式（先斬後奏：找最佳實踐直接做，事後回報再調）：task／item／project／skill／任何 md。觸發：迭代式、先斬後奏、不用先審。"
argument-hint: "TARGET（md 路徑｜實體目錄｜task:SLUG[#ITEM]｜project:SLUG｜skill:NAME｜session:ID） [--clear]"
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [entity-mark-review, entity-mark-observe, task-run, session-develop]
type: tool
layer: 4
context-cost: light
scope: core
---

# Entity Mark Iterate（與 entity-mark-review 成對；SSOT＝`ai-core-contract/references/work-mode.formula.md` WorkModeLaw）
## 定義
$$\text{EntityMarkIterate}(T) = \texttt{work\_mode.py set } T\;iterate \to \texttt{get } T \to \text{回報「有效值＋來源」}$$
## 規則
$$R_1:\;\text{迭代式＝先調研評估（深度照 DepthLaw：跨 skill、核心規則或判不準走完整版＝自調研、業界最佳實踐、方案比較；單一檔案可還原的局部小改走簡易版＝本地前例、候選至少兩案）→ 實作（執行器＝`/task-run -w iterate`：根因、回溯既有、未來生效）→ 回報做了什麼與架構設計（中心白話以 📣 通知請你人審，不轉待裁；TypeFlowLaw v2，261123 中心轉交 006）→ 使用者事後調整；「不先審」只是評估結果不先交使用者看，評估本身不省略，也不因迭代式再降一級（DepthLaw）；不開 `⊢ 待裁`，只有不可逆（刪資料、對外發布、花錢）或原話互斥才問。下層未標者繼承本層（item → task → 父任務 → 專案 → 預設 iterate）。}$$
$$R_2:\;\text{❌ 與 `iteration: eternal|converge|static`（會迭代多久）混用或互相改寫}$$
$$R_3:\;\text{❌ 手改 frontmatter／TASKLIST 代替腳本（易破壞既有欄位）}$$
## 架構
`ai-core-contract/scripts/work_mode.py`（唯一寫入口）＋`ai-core-contract/references/work-mode.formula.md`（SSOT）；對偶 skill＝entity-mark-review／entity-mark-observe；消費端＝task-run／session-develop。
## 流程
1. **Target**：使用者點名的實體或檔案 → TARGET。實體名先依 Entity-First 確認存在（task-sort／project-read 等）；TASKLIST item 用 `task:SLUG#iNN`。
2. **Mark**：`python3 ${CLAUDE_SKILL_DIR}/../ai-core-contract/scripts/work_mode.py set {TARGET} iterate`（`--clear` → 改跑 `clear {TARGET}`，回到繼承）。冪等；只改 `work_mode` 一行，其餘 frontmatter／TASKLIST 欄位不動。
3. **Verify**：`… work_mode.py get {TARGET}` → 一行回報 `get` 回的有效值與來源（`--clear` 後是繼承值）；多個目標一次跑完再一起回報。
