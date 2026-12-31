---
name: hub-turn-template
description: "中心開發端 ai turn 骨架：子卡回報切段、標類（自由格式以外的六類：提醒／通知／待辦／待裁／優化／觀察，照 TypeFlowLaw 流轉）＋補欄，讓 hub-plain 由腳本搬。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract, turn-template]
related: [text-to-template, hub-plain-template, send-template, entity-mark-observe]
type: template
context-cost: light
iteration: eternal
scope: core
---
# hub-turn-template（中心開發端 turn）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 中心 ACS（`SESSION.md` 的 `hub:` 為真）`turns/develop/{n}-ai.md` |
| 讀者 | 中心討論端：`hub_render.py`（腳本）＋低階模型 |
| 定位 | 子卡回報的「分類＋補欄」紀錄 |
| 目標 | hub-plain 幾乎全由腳本從子卡 plain 搬；高階模型只補缺的欄位 |
| 寫入 | `session_views.py turn-write`（t1_lint；與 turn-template 同首行、同 ⊢ 行） |
## 規則
$$R_1: \text{子卡 plain 已有的欄寫 }\texttt{＝原文}\text{ 由腳本搬，只補缺欄；每行標 }\{acs\}\,|\,\{turn\}\,|\,\{item\}；\;\because\;\text{能用腳本的不讓 AI 重寫}；\;\texttt{session\_views.py turn-write}\text{（SrcLineGate）}$$
$$R_2: \text{六類由開發端判，討論端只轉格式；待裁／待辦／優化的背景須讓該塊單獨可裁決}；\;\because\;\text{AtomBlockLaw 與 DivisionLaw}；\;\texttt{hub\_render.py}\text{＋t1\_lint}$$
$$R_3: \text{中心只寫自己的 hub-turn，}\neg\text{改子卡資料；不需開 hub-turn 的情形見寫法規則 6}；\;\because\;\text{中心只調研／委派／決定}；\;\text{自律}$$
### 寫法規則
1. **`＝原文`**：該欄子卡 plain 已寫好 → 寫 `＝原文`，由腳本搬，不重寫。只有缺的欄才由開發端補。
0. **補欄（AtomBlockLaw，hub-plain-template〈開頭律〉）**：每行補欄都讓該塊單獨可裁決；待裁／待辦／優化的 `背景：` 寫來龍去脈（從哪來、你的原話或需求、牽涉規則的白話說明），不寫摘要句、不只丟編號；子卡原文太薄就在這裡補，不要留 `＝原文`。子卡 `❓ 問題` 草稿預設 `⊢ 觀察 … 升級：優化`（`hub_intake.py`；中心 turn 的優化有兩個來源：觀察帳第 3 次升級，或 `-w review` 判為可自主迭代的修正案），舊行型 `⊢ 問題` 已退場；你直接交辦的迭代開發不寫優化。
2. **`N` 行＝通知**（已結束、你該知道的結果）；必含 `背景：`／`之前：`／`結果：`。**通知承接待裁與優化**（TypeFlowLaw v2，SSOT＝`hub_kinds.FLOW`）：子卡回報「已通過的待裁」或「🔧 優化 item（`-w iterate`）」執行完、不需你動作 → 寫 `N`（迭代式的最終人審就是這則通知，不轉待裁）；需你動作 → `⊢ 你`（待辦）。`[FOS]`＝涉及 FOS 包內 skill／hook **規則或流程**改動的通知，一定顯示；版號、commit、推送仍屬不顯示細節。
3. **六類由開發端判**（DivisionLaw：討論端只轉格式）：`⊢ 你`／`⊢ 待辦`＝只有使用者能親手做的事；`⊢ 待裁`＝要使用者先審才做（審核式；帶 D 編號＝子卡 D 塊原樣，帶來源指標＋三欄＝中心自判）；`⊢ 優化`＝還沒解決、不用使用者先選（迭代式）；`⊢ 觀察`＝還在累積次數，必填 `鍵：`（同一情境同一鍵，跨卡共用）與 `升級：`（第 3 次升成哪類：優化｜待裁，缺＝待裁；舊字「裁決」照收）；`⊢ 提醒`＝要使用者注意（必含 `背景：`／`現況：`／`建議：`）。
3a. **切段補缺**：以子卡 item 為單位；一段混了多件事時，開發端可對同一指標寫多行不同類（腳本各搬一份），每行只補缺的欄。素材沒有的 `之前`／`現況` → 查子卡前幾輪或實檔，查不到就寫「沒有紀錄」，不編造；`建議` 由中心開發端自己判斷。
4. **`⊢ 待裁`／`⊢ 你`**：照 turn-template；子卡 D 編號原樣沿用（SrcUid），不產新號、不重問。子卡 `⊢ 待批` 同樣寫 `⊢ 待裁`；例外＝子卡要求加開接續次數，由中心開發端自己決定（goal-ledger GrantLaw）→ 只寫 `✂`。
   - 每條要你動作的提問須附子卡 TASKLIST 的 `[ACS | 項目ID](連結)`（連結可省），或寫 `中心自己的（具體理由）`。三段式輪次來源指標照原規則另寫，例如 `⊢ 你 換門把 [260101-000001-demo | 17 | T1] [260101-000001-demo | i583]`。
   - 中心自己的提問若和接管子卡的未結項標題相近，先確認差異再寫 `中心自己的（不同於 260101-000001-demo | i583：這次要換倉庫的門把）`。指標全指向等你動作的子卡項時只留子卡項。要你看、審或回的內容寫法見 [hub-plain-template 的待審物與回覆](../hub-plain-template/SKILL.md#待審物與回覆)。
5. **`✂` 行＝分類紀錄**：只留檔、不上卷軸，讓「為什麼沒顯示」可追。類別見骨架最後一行。子卡 item 整則只是 commit／推送／外掛更新（例「提交：已提交到 dev」）→ **只寫 `✂`，不再另寫 `N`**（同一則混有實質結果才兩行並寫）；漏判時 plain-write 也會把結果剝空的通知整塊拿掉。
6. **不是每份回報都開 hub-turn**：整份回報只有 ✂ 類、或只有「與你無關的通知」（不是回應你的需求、也不涉 FOS）→ 只記 hub-digest，不寫 hub-turn、不產 hub-plain（中心無待裁輪次不回 T1／plain，只放寬「回應你需求的結果」）。
7. 中心自己的輪（非子卡回報）照 turn-template 寫，用中心自己的 Q／D／T 編號。
7a. **每行標原始來源（SrcLineGate）**：不論用上面六類行型或 turn-template 的 `Q{i} …`／`⊢ 你 …` 寫，每一行（`Q{i}`、`⊢ 你／待辦／提醒／優化／待裁／觀察`、`N`）都要帶 `{acs} | {turn} | {item}`——內容出自哪張子卡的哪一則就寫那則；子卡沒有編號的行，`{item}` 寫 `S`（整輪）；中心自己調研、自己判斷的寫 `［中心］`。`⊢ 你: 不用動作` 免標。缺標 turn-write 拒寫；plain-write 據此把 hub plain 每則標回子卡，卷軸標頭才顯示「（來自 …）」。
### 反例
- ✗ `N {acs} | 165 | Q1 二期做完了`（缺三標籤；「做完了」也沒說之前怎樣）
- ✗ 把子卡 plain 的「背景」整段重寫一遍（應寫 `＝原文`）
- ✗ `✂` 掉一則 FOS skill 規則改動通知（FOS 例外一定顯示）
## 架構
`template.yaml`（`line_fields`、`need_any_re`、`forbid_re`、`when: {hub: true}`）→ `session_views.py turn-write`（t1_lint）→ `hub_render.py`（腳本搬進 hub plain）；與 `turn-template` 同 glob、條件互斥（UniquenessLaw）。
### 骨架
```skeleton
⟨develop|{model}|{ccs8}⟩ ← {子卡回報 writer 路徑或 turn 號}
⊢ 提醒 {來源指標} 背景：…｜現況：…｜建議：…                    ← 三欄必填
N {來源指標 acs | turn | item} [FOS] 背景：＝原文｜之前：{補}｜結果：＝原文
⊢ 你: {來源指標} ＝原文（同 turn-template，TodoContentGate；待辦類；也可寫 ⊢ 待辦 {來源指標} ＝原文）
⊢ 待裁 D{turn}.{k} {來源指標}: ＝原文                          ← 子卡的 D 沿用原編號，不重問（待裁類）
⊢ 待裁 {來源指標} 背景：…｜現況：…｜建議：…                    ← 審核式：沒得到你回覆前不啟動（舊行型 ⊢ 裁決 照收）
⊢ 優化 {來源指標} 背景：…｜現況：＝原文｜建議：{補}            ← 只寫觀察帳已滿 3 次的事（通常由 ⊢ 觀察 自動升級）或 `-w review` 判為可自主迭代的修正案；你沒回＝直接做，做完寫 N 通知（要你動作才寫 ⊢ 你），不轉 ⊢ 待裁
⊢ 觀察 {來源指標} 鍵：{情境鍵}｜升級：優化|待裁｜背景：…｜現況：…｜建議：…
✂ {來源指標} {不顯示類別：總結｜重述需求｜派送去向｜commit｜外掛更新｜卡在誰｜無結果進度}
```
### 機械規則（＝`template.yaml`）
- 首行、禁 `#` 同 turn-template；`when: {hub: true}`；`need_any_re` 另收 `^N\s`、`^✂\s`。
- `line_fields`：`N`（背景／之前／結果）、`⊢ 提醒`／`⊢ 優化`／`⊢ 待裁 {來源指標}`／舊 `⊢ 裁決`（背景／現況／建議）、`⊢ 觀察`（鍵／背景／現況／建議）；`forbid_re` 擋舊行型 `⊢ 問題`。
- 相容：t1_lint 接受只有 N／✂ 行的 hub-turn；消費端（`scroll_hub.py`、`card_rank.py`、`hub_layout.py`）不解析 T1 行型，遇 N／✂ 行不受影響。
## 流程
### 自檢
腳本只看這份 turn，能不能不靠模型就把每一塊搬進 hub plain？缺的格子是否都補了？
$$\delta(\text{hub-turn-template})=\text{turn 骨架}+\{⊢\,提醒,\;N,\;⊢\,你|待辦,\;⊢\,待裁,\;⊢\,優化,\;⊢\,觀察,\;✂\}\;\text{行型}\times\text{＝原文 由腳本搬}$$
