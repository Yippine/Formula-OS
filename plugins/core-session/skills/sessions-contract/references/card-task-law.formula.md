---
persona: fos
---

# CardTaskLaw（卡要不要有 Task、建了怎麼掛）

> 消費者：`session-create`（DelegateMode／CardOpen）、`hub-cards-ledger`、`hub-ledger lint`。案例＝`resources/ledgers/cases.ndjson`（law＝CardTaskLaw）。

## 定義

$$\text{CardTask}(c)=\big(\text{Need}(c)\in\{task,\,waiver\}\big)\times\text{Link}(c)：\;\text{建卡時判定要不要 Task}\to\text{建了則卡 Task 欄}\leftrightarrow\texttt{SESSION.md task}\;\text{雙向一致}$$

## 規則

$$\phi_0\;\text{Route（分流唯一正本）}:\;\text{建什麼}(x)=\begin{cases}\text{完整卡（task＋ACS）}&x\;\text{可執行}\wedge\text{屬接管範圍（PersonaPorts 接管判定：全接管｜半接管之已接管卡）}\\\text{完整卡}&x\;\text{需獨立對話｜委派｜中心接管}\\\text{僅 task}&x\;\text{跨輪｜多 item｜要交付｜要驗收校對｜存調研資料｜排優先序或期限}\\\text{不建}&\text{其餘（純問答、單輪做完且不需追蹤）}\end{cases}\;（\text{由上而下取第一個符合，故接管}\succ\text{單輪、waiver}）；\;\text{建之前恆先}\;\texttt{card\_open.py find}\to\text{沿用｜補缺｜新建（要派送}\to\texttt{delegate.py}\text{ 自己補建；只建不派}\to\texttt{card\_open.py open}\text{；同一交辦只走其一）}；\;\text{標題、slug、repo、待辦由 AI 自取，唯歸屬判不出}\to\text{列候選問一次}；\;\because\;\text{使用者只講需求，不該記得要建什麼}；\;\text{執行者＝自律（分流）＋}\texttt{card\_open.py}\;\text{（查與建）}$$

$$\phi_1\;\text{Need}:\;\text{完整卡必有 task}；\;\texttt{task\_waiver}\;\text{只限中心卡自身與一次性問答}；\;\text{其他理由視同未建，進場}\;\texttt{card\_gap}\;\text{給補建指令}；\;\text{僅 task 的}\;\texttt{card\_waiver}\;\text{只免孤兒掃卡，不豁免接管交辦}$$

$$\phi_2\;\text{Decide}:\;\text{代建 ACS 必擇一}\;\texttt{--task T}（T\text{ 已存在}）\;\vee\;\texttt{--no-task 理由}（\to\texttt{SESSION.md task\_waiver}）；\;\text{未判定}\to\text{拒建}；\;\because\;\text{選填即會漏}；\;\text{執行者＝}\texttt{acs\_create.py}\;\text{CardTaskGate}$$

$$\phi_3\;\text{Order}:\;task\;\text{先建、ACS 後建並帶}\;\texttt{--task}；\;\text{ACS 先存在者事後建 task}\to\text{同輪}\;\texttt{link-fix --acs}；\;\because\;\text{事後無步驟回掛即斷鏈}；\;\text{執行者＝自律＋}\phi_5$$

$$\phi_4\;\text{Link}:\;c.acs\ne\emptyset\Rightarrow\big(c.task\ne\emptyset\Rightarrow\texttt{SESSION.task}=\text{主 task}(c)\big)\wedge\big(\texttt{SESSION.task}=t\ne\emptyset\Rightarrow t\in c.task\big)；\;\text{主 task 依 CardNameLaw}；\;\because\;\text{卡與 ACS 是同一張卡的兩個入口}；\;\text{執行者＝}\texttt{hub\_ledger.py lint}\;\text{error}$$

$$\phi_5\;\text{Repair}:\;\neg\phi_4\to\texttt{hub\_ledger.py link-fix --apply}\;（\text{卡 Task 欄 append｜SESSION.md task 寫值，冪等}）；\;t\;\text{已掛他卡（ACS 借用他卡 task）或 task 查無}\to\text{不自修、列人工}；\;\text{只有 ACS 且無 waiver}\to\text{warning 未判定}；\;\text{執行者＝}\texttt{link-fix}$$

## 架構

| 元件 | 角色 |
|---|---|
| `scripts/acs_create.py` | φ₂ CardTaskGate；輸出 `card_fields`（開卡要帶的 Task＋ACS）、`task_waiver` |
| `scripts/card_open.py` | φ₀ 查卡、補缺、建卡；使用者層鎖內重查，代建不綁本窗，不改 Takeover |
| `scripts/delegate.py` | φ₀ 中心委派：補建、掛接、派送一次做完；認領 `card_open.py` 先建好的同名待辦 |
| `hub-ledger/scripts/hub_ledger.py` | `lint`＝φ₄ 檢查（error）＋φ₅ 未判定（warning）；`link-fix`＝φ₅ 修復 |
| `hub-cards.formula.md` CardShapeLaw | 卡形狀 `task:0..N, acs:0..1` 不變；本律只加「建時判定＋兩入口一致」 |

## 流程

入口＝`sessions-contract/scripts/card_open.py`（跨包依 XpkgLocateLaw 定位）。

1. `card_open.py find --text "需求"`，有線索加 `--repo`、`--acs`、`--task`、`--hub`、`--card`。依序比 ACS、Task ID、卡名。文字相近只列候選，由 AI 判斷，確定另建才帶 `--new`。封存、多解、讀檔失敗先停。查無卡但輸出 `unlinked`（還沒掛卡的 task）且是同一件事 → 帶 `--task` 接手，該筆有列 `acs` 就一併帶 `--acs`。
2. `card_open.py open --level task|card --title "標題" --item "待辦"`（可重複 `--item`；帶 `--intent run|list|decide --source ACS/輪號` 時，逐項記入意圖及 `intake_src`，只派 `run` 或未帶意圖的舊項；沿帶選定線索；要掛父卡加 `--parent`，臨時中心代建必帶自己）預覽，補 `--apply` 執行。沿用已有實體，只補缺項。指定的 `--acs`、`--parent`、`--card`、`--hub` 掛不上就停並報錯，不默默略過；同專案同名卡在別的中心、同一實體已掛別張卡也停（沒有自己 `.ai-core` 的專案共用使用者層，一併比對）。輸出有 `warning` 先讀再補 `--apply`。僅 task 寫 `card_waiver: "僅 task"`；完整卡先定中心，再依序 task、pending items、ACS、登卡、link-fix。中斷照 `retry` 重跑。
3. 中心自身與一次性問答若須代建免 task 的 ACS，依 φ₂ 帶 `--no-task "理由"`，既有開卡與共編律照行。例行 `hub_ledger.py lint` 報斷鏈依 φ₅ 修復。
