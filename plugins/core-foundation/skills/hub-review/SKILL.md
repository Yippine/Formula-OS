---
name: hub-review
description: "覆盤入口：隨時可叫、不限每日；一次涵蓋兩中心＋使用者本人，收尾自動交代全部帳本（寫了或略過理由），免每次口述「更新所有帳本」。"
argument-hint: "[--daily] [--hub {中心名}|all]"
persona: fos
layer: 3
user-invocable: true
blocked-by: [daily-plan-ledger, self-management-contract]
blocks: []
references: [daily-plan-ledger, daily-review-template, user-view-ledger, hub-scroll-ledger, mood-ledger, lessons-ledger, body-ledger]
related: [session-hub-discuss, session-hub-develop, coach-ledger]
type: workflow
context-cost: medium
iteration: converge
scope: core
---
# hub-review（覆盤）
## 定義
覆盤的流程入口，不新增帳本型別：覆盤紀錄記在既有 `daily-plan` 帳本的 `review` 列（`daily_plan.py review-log`）。
$$\text{HubReview}(\texttt{--daily}?,\,\texttt{--hub}) = \text{Draft} \to \text{Talk} \to \text{Route} \to \text{Write}(\text{CloseSet}) \to \text{Log}；\;trigger=\begin{cases}daily & \texttt{--daily}：\text{每日覆盤，寫當日 plan（打「今日已覆盤」標記，h34 早上提示據此解除）}\\adhoc & \text{不帶旗標（預設）：只依覆盤內容調帳本，}\neg\text{打每日標記，僅留 review 列}\end{cases}；\;hubs=\begin{cases}\text{本窗中心} & \text{預設（單中心討論端下指令＝只覆盤本中心）}\\\text{該中心} & \texttt{--hub \{中心名\}}\\\text{全部中心} & \texttt{--hub all}（\text{或本窗非中心窗}）\end{cases}；\;\text{中心清單}=\texttt{hub\_route.py hubs}（\text{hub 帳本 }\texttt{sessions/hub-ledger.yaml}，\text{新增中心免改本 skill}）$$
## 規則
$$R_1: \text{CloseSet}=\text{7 本帳每本有 ref 或 skip 理由，缺一拒寫}；\;\because\;\text{免每次口述「更新所有帳本」（卷軸與人格帳本不等提醒才補）}；\;\texttt{daily\_plan.py review-log}\text{（exit 3）}$$
$$R_2: \text{夾帶他中心的句子逐字 session-send 該中心開發端（}\neg\text{改寫成建議）}\wedge\text{本窗不代寫他中心帳本}（\texttt{--hub all}\text{ 例外}）；\;\because\;\text{帳本歸屬以中心為界}；\;\texttt{hub\_route.py review-split}$$
$$R_3: \text{中心清單一律讀 }\texttt{hub\_route.py hubs}，\neg\text{寫死於旗標或流程}；\;\because\;\text{新增中心免改本 skill}；\;\text{自律}$$
$$R_4: \text{不帶 }\texttt{--daily}\Rightarrow\text{只留 review 列、}\neg\text{打每日標記、}\neg\text{重新 init（不當成新的一天、不重複帶入昨日延續項）}；\;\because\;\text{覆盤不限每日，h34 只判 plan 列}；\;\text{自律}$$
## 架構
腳本：`daily_plan.py`（self-management-contract；`show／init／done／review-log／review-list`）、`hub_route.py`（sessions-contract；`hubs／review-split`，中心清單＝`hub_route.py hubs`）；帳本：`daily-plan`／`user-view`／`hub-scroll`／`mood`／`lessons`／`body`／使用者人格的 `user`；hook：h34 DailyReviewLaw。
與現有機制（不加開關、不加規則）：h34 早上提示照舊（只判 `plan` 列），提示裡的「跟使用者對完後寫帳本」改由本 skill 收尾一次做完；`daily-plan-ledger`＝帳本政策、`daily-review-template`＝早上版面；本 skill 只串流程，不另存覆盤原文（`ref` 指回 turn）。
## 流程
1. **Draft**：每個涵蓋中心跑 `python3 "$D" show {hub}`（`D=${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/daily_plan.py`），多中心時草稿一起給使用者看；不帶 `--daily` 只列「今日 items 現況＋未勾完成」，不重問昨天。
2. **Talk**：使用者一起講兩中心不用分開；邊聽邊記要點，不打斷。
3. **Route（ReviewRouteLaw，自動，免下 `--hub`）**：使用者講完的原話存檔後跑 `python3 "$R" review-split --text-file {原話} --from-hub {本窗中心}`（R 定位：hub_route 在 core-session 包，跨包走 XpkgSh v1——`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; R=$(xpkg sessions-contract scripts/hub_route.py) || exit 3`）→ 逐句歸屬：點名中心 ≻ 卡名／ACS／repo／關鍵字判斷（high／medium 才採）≻ 歸本窗中心（列 `unsure`，不硬送）。
   - `local` → 本窗中心照下一步寫帳本。
   - `forward[他中心]` → 照 NamedHubForwardLaw 逐字 `session-send` 該中心開發端（附「覆盤夾帶，請照 hub-review 寫該中心帳本並 review-log」），由該中心自己寫帳本與 review-log；本窗不代寫他中心帳本。
   - `--hub all`／非中心窗 → 各中心都在本窗寫，不轉送。
4. **Write（CloseSet，每本都要有交代）**：

| ledger（review-log 的 key） | 寫什麼 | 入口 |
|---|---|---|
| `daily-plan` | 今日 items／守門／勾完成；`--daily` 才寫當日 plan；不帶時只用 `done` 勾完成，items 有增減才重 `init`（同日最後一筆為準） | `daily_plan.py init／done` |
| `user-view` | 本次覆盤後對使用者的完整理解 checkpoint（各中心人格一本） | `user-view-ledger` |
| `hub-scroll` | 使用者說看過／不要顯示／已完成的卷軸 item | `hub-scroll-ledger seen／hide` |
| `mood` | 中心人格心情（系統自動寫，手動補記會被核心帳本閘擋） | 收尾登記 `skip:"自動"`，不手寫 |
| `lessons` | 使用者糾正或抱怨的案例（覆盤中冒出的新做法也先記這；只收案例，同情境第三次才改 FOS 定義，不一案例一規則） | `lessons-ledger add` |
| `user:body` | 使用者提到的身體狀態短標籤 | `body-ledger add` |
| `user:user` | 使用者本人的近況、在想、心情、目標等（使用者人格的 `user` 帳本） | `persona_ledger.py`（user 型別） |

   沒內容的就不寫，在收尾登記 `skip` 一句理由；兩中心共用的使用者帳本只寫一次，另一中心登記同一個 `ref`。
5. **Log**：每個本窗寫了帳本的中心跑一次（轉送出去的中心由該中心開發端自己登）
   `python3 "$D" review-log {hub} --trigger {帶 --daily＝daily，否則 adhoc} --ref {acs}:{turn} --writes '[{"ledger":"daily-plan","ref":"…"},{"ledger":"hub-scroll","skip":"無卷軸異動"},…]'`
   CloseSet 缺一本（沒 ref 也沒 skip）→ exit 3 拒寫，補完再登。近期紀錄：`review-list {hub}`。

$$\delta(\text{hub-review})=\text{show}(hubs{=}\text{本窗}\mid\texttt{--hub})\to\text{talk}\to\text{route}(\texttt{review-split}：local\to\text{本窗寫}；forward\to\text{逐字送他中心})\to\text{write}(\text{CloseSet}_7)\to\texttt{review-log}(\text{缺本拒寫})$$
