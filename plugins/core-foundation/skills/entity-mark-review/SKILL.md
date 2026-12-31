---
name: entity-mark-review
description: "把任一實體標成審核式（先審後做：先交設計給使用者審，核可才實作）：task／item／project／skill／任何 md。觸發：審核式、先審再做、要先給我看。"
argument-hint: "TARGET（md 路徑｜實體目錄｜task:SLUG[#ITEM]｜project:SLUG｜skill:NAME｜session:ID） [--clear]"
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [entity-mark-iterate, entity-mark-observe, task-run, session-develop]
type: tool
layer: 4
context-cost: light
scope: core
---

# Entity Mark Review（與 entity-mark-iterate 成對；SSOT＝`ai-core-contract/references/work-mode.formula.md` WorkModeLaw）
## 定義
$$\text{EntityMarkReview}(T) = \texttt{work\_mode.py set } T\;review \to \texttt{get } T \to \text{回報「有效值＋來源」}$$
## 規則
$$R_1:\;\text{審核式＝先做調研評估（深度分級同迭代式，DepthLaw）再產設計／方案（T1 `⊢ 待批` 或 def 草稿）交使用者審 → 停在該 item／實體 → 使用者回覆核可（回覆中未反對亦算）才實作，未回＝禁自行啟動；執行完不需你動作發 📣 通知、需你動作發 📌 待辦（TypeFlowLaw）；與它無依賴的其他 item 照常進行。下層未標者繼承本層（item → task → 父任務 → 專案 → 預設 iterate）。}$$
$$R_2:\;\text{❌ 使用者尚未回覆該設計就實作（回覆後未反對＝核可，照沉默即同意）}$$
$$R_3:\;\text{❌ 與 `iteration: eternal|converge|static`（會迭代多久）混用或互相改寫}$$
$$R_4:\;\text{❌ 手改 frontmatter／TASKLIST 代替腳本（易破壞既有欄位）}$$
## 架構
`ai-core-contract/scripts/work_mode.py`（唯一寫入口）＋`ai-core-contract/references/work-mode.formula.md`（SSOT）；對偶 skill＝entity-mark-iterate／entity-mark-observe；消費端＝task-run／session-develop。
## 流程
1. **Target**：使用者點名的實體或檔案 → TARGET。實體名先依 Entity-First 確認存在（task-sort／project-read 等）；TASKLIST item 用 `task:SLUG#iNN`。
2. **Mark**：`python3 ${CLAUDE_SKILL_DIR}/../ai-core-contract/scripts/work_mode.py set {TARGET} review`（`--clear` → 改跑 `clear {TARGET}`，回到繼承）。冪等；只改 `work_mode` 一行，其餘 frontmatter／TASKLIST 欄位不動。
3. **Verify**：`… work_mode.py get {TARGET}` → 一行回報 `get` 回的有效值與來源（`--clear` 後是繼承值）；多個目標一次跑完再一起回報。
