---
name: hub-plain-template
description: "中心白話骨架（personal／work 同一份）：七類依序（自由格式→提醒→通知→待辦→待裁→優化→觀察），通知三欄背景／之前／結果、其餘結構類背景／現況／建議，照類型流轉。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract, plain-template, hub-turn-template]
related: [text-to-template, scroll-template, hub-scroll-template, entity-mark-observe, hub-scroll-ledger, entity-mark-iterate, entity-mark-review]
type: template
context-cost: medium
iteration: converge
scope: core
---

# hub-plain-template（中心白話）
> 律文＝不變量＋∵（為什麼）＋執（hook／腳本 id｜自律）；日期、原話、事故、不合格範例在 `resources/ledgers/cases.ndjson`（一行一事 `{law,date,src,quote,why}`）。章節名〈開頭律〉〈自由格式〉〈舊 plain 降級〉為外部引用錨點，不改名。

## 定義
| 項 | 內容 |
|---|---|
| 對象／讀者 | 中心 ACS（`hub:` 為真）白話檔 `turns/develop/{n}-ai.plain.md`，personal 與 work 同一份；讀者時間很少、同時看很多卡 |
| 定位／目標 | 看板不是翻譯：只放要知道／要處理的事，只看到七類：自由格式、提醒、通知、待辦、待裁、優化、觀察 |
| 歸屬 | FOS 管；人格不另設。取代 work 的 trim 與 personal 的 pareto 兩套，`plain_template` 鍵 P5 退場 |
| 寫入 | `session_views.py plain-write`（h24 擋手寫） |

## 規則
$$\phi_1\;\text{AtomBlockLaw}:\;\forall\;⚖️\text{待裁}\vee📌\text{待辦}\vee🔧\text{優化}\;\text{塊}：\text{單獨拿出來就能裁決（背景／現況／建議寫法見〈開頭律〉）}\;\;\text{∵ 使用者一次只看一塊，不會去開子卡 turn｜執 }\texttt{hub\_atom.py}\text{（plain-write 經 }\texttt{hub\_plain\_gate.problems}\text{ 拒寫）}$$

$$\phi_2\;\text{SevenKinds}:\;\text{顯示序}=\text{自由格式}\prec\text{提醒}\prec\text{通知}\prec\text{待辦}\prec\text{待裁}\prec\text{優化}\prec\text{觀察}；\;\text{SHAPE}\{\text{通知}=\text{背景／之前／結果},\;\text{其餘結構類}=\text{背景／現況／建議}\}\;\;\text{∵ 結構固定使用者才能掃讀｜執 }\texttt{template.yaml}\;\text{need\_field／order}、\texttt{hub\_kinds.py}\;\text{DISPLAY\_KINDS／SHAPE／FLOW}$$

$$\phi_3\;\text{TypeFlow}:\;\text{優化做完}\to\{\text{不需你動作}\to📣\text{通知（最終人審）},\;\text{需你動作}\to📌\text{待辦}\}；\;⚖️\text{待裁}\xrightarrow{\text{你通過}}\text{執行完}\to\{📣,📌\}；\;👀\xrightarrow{n\ge3}\{🔧,⚖️\}；\;\text{待裁沒得到回覆}\Rightarrow\neg\text{自行啟動；優化你沒回}\Rightarrow\text{直接 }\texttt{/task-run -w iterate}；\;\text{綁 TASKLIST item 不依賴中心（子卡白話落檔 }\texttt{plain-write}\text{ 即跑 }\texttt{item\_acceptance.sync\_from\_plain}\text{ 綁定＋流轉，不看卷軸開關；開發端收工 }\texttt{item\_sync.py}\text{ 只在白話未出時以同一 }src\text{ 暫建，PlainItemSyncLaw D68.2／D68.3）}\;\;\text{∵ 審核式與迭代式的差別就是「要不要先等你」｜執 }\texttt{hub\_kinds.FLOW}\text{、}\texttt{item\_acceptance.py}$$

$$\phi_4\;\text{NotShown}:\;\text{不上卷軸}=\{\text{純進度}（\text{ProgressOnly}），\text{重述需求},\text{派送去向},\text{只剩 commit／推送／發布之通知},\text{FOS 小版本發佈},\text{建卡／轉發安排},\text{機械雜務 T（ChoreOut）},\text{交棒（HandoffOut）},\text{空單位（BlankOut）},\text{重複塊（OneBlockLaw）}\}；\;\text{例外}=\{\text{涉及 FOS 規則／流程變更的通知},\text{大版本／x.y.0 功能升級},\text{重大問題／臭蟲}\}\;\;\text{∵ 卷軸只放要知道或要處理的結果｜執 }\texttt{hub\_plain\_gate}\text{、}\texttt{plain\_skip.py}\text{、}\texttt{scroll\_blank.py}\text{、}\texttt{scroll\_query.progress\_only}$$

$$\phi_5\;\text{Ids}:\;\text{標題完整編號}=\{字母\}\{輪\}.\{序\}；\;\text{字母}=R\text{ 提醒}|N\text{ 通知}|T\text{ 待辦}|D\text{ 待裁}|I\text{ 優化}|W\text{ 觀察}|F\text{ 自由格式}；\;\text{同份內不撞號；每則標題下一行 }\texttt{<!-- src: \{acs\} | \{turn\} | \{item\} -->}\text{（中心自己寫 }\texttt{<!-- src: 中心 -->}\text{）}\;\;\text{∵ 卷軸標頭與指標要對得上來源卡｜執 }\texttt{hub\_kinds.full\_ids}\text{、}\texttt{plain-write}\text{ SrcLineGate}$$

$$\phi_6\;\text{SingleReport}:\;\text{一份 hub plain 只對一份來源回報；中心自己的輪用中心自己的編號；內容來源}=\text{子卡 plain 各欄 cp（腳本搬）}\cup\text{hub-turn 補欄}\;\;\text{∵ 兩張子卡的 Q2 會撞號｜執 }\texttt{hub\_render.py}$$

$$\phi_7\;\text{TwoLayerFilter}:\;\text{節標題硬擋}（\texttt{forbid\_re}）\;\perp\;\text{句子層剝除}（\texttt{hints}→\texttt{hub\_plain\_gate.strip}，回報 }stripped\text{，只剝命中行、欄位行只剝命中片段，不拒寫整份，由中心開發端在 hub-turn 以 ✂ 複核）}\;\;\text{∵ 句子 regex 會誤殺（例：「報告已提交給主管」是報告卡真正的結果），須人複核｜執 }\texttt{template.yaml}\text{（SSOT）；}\texttt{hub\_intake.py}\text{ 以 }\texttt{hints}\text{ 當分類提示}$$

### 開頭律：item block＝卷軸上最小的閱讀與裁決單位（AtomBlockLaw）
寫者（中心討論端，含 hub_render 草稿補欄）下筆前就知道：這份檔會切成一塊一塊上卷軸，使用者一次只看一塊，所以每個 ⚖️ 待裁／📌 待辦／🔧 優化塊都要單獨可裁決（φ₁）：

| 欄 | 要寫到什麼程度 |
|---|---|
| **背景** | 來龍去脈：這件事從哪來（哪張卡、做什麼時發現）、需求或原話是什麼、牽涉哪些既有規則或機制（用白話講它在做什麼，不只丟編號、turn 號或檔名）；至少兩句 |
| **現況** | 具體數據與證據：數量、清單、量測值、目前卡在哪 |
| **建議** | 推薦案＋理由；有備選就寫各選項的後果 |

機械閘＝`sessions-contract/scripts/hub_atom.py`（plain-write 經 `hub_plain_gate.problems` 拒寫）：三欄任一缺或空白；背景去掉編號／檔名後白話 < 15 字（待辦 < 10 字）；待裁／優化背景只有一句且 < 35 字；待裁／優化建議沒有理由或後果詞（括號補述也算）。子卡欄太薄時，討論端要讀子卡 turn／原話把背景補完整再寫（不是原樣轉貼）；`hub_render` 補位的空欄一定要填。不合格例與改寫範例（D569.1）見 cases。

### 七類（TypeFlowLaw；SSOT＝`sessions-contract/scripts/hub_kinds.py` `DISPLAY_KINDS`／`SHAPE`／`FLOW`）
| 順序 | 類 | 標題 | 必填欄位 | 工作方式 | 判準 |
|---|---|---|---|---|---|
| 0 | 自由格式 | 對話直出 `## F{turn}.1｜💬 對話直出：…`；? 提問塊沿用原標題 | 無（不套結構） | — | 對話直出、提問模式（見〈自由格式〉） |
| 1 | 提醒 | `## {id}｜🔔 提醒：…` | **背景**／**現況**／**建議** | — | 要你注意的事（日曆提醒也三欄：背景＝哪個事件、現況＝時間地點、建議＝要準備什麼） |
| 2 | 通知 | `## {id}｜📣 通知：…`（FOS 類加 `［FOS］`） | **背景**／**之前**（之前現況）／**結果** | 已完成 | **待裁或優化執行完、你看現況**；迭代式的最終人審就是這則通知 |
| 3 | 待辦 | 子卡 `## T{k}｜📌 要你做：…` 原樣標頭；中心自寫 `## {id}｜📌 待辦：…` | **背景**／**現況**／**建議**（子卡的 **內容** 由 hub_render 改標 **現況**，缺欄補位） | 你自己做 | **只有你能做**的事（驗收動作、填空、重載外掛、提供只有你有的資料）；待裁通過、執行完但需你動作者也落這類 |
| 4 | 待裁 | `## {id}｜⚖️ 待裁：…`；子卡 `## D{turn}.{k}｜⚠️ 要你決定：…`、`## T{k}｜📌 要你知悉：…` 原樣標頭 | **背景**／**現況**／**建議**（D 加**備選**；缺現況由 hub_render 補位） | 審核式（review）：**沒得到你回覆前不可自行啟動** | 要你選才能往下；來源＝`-w review` 判為不可逆／對外／價值取向／與原話互斥的修正案（舊名「⚖️ 裁決」照常解析） |
| 5 | 優化 | `## {id}｜🔧 優化：…` | **背景**／**現況**／**建議**＋**觀察**（鍵、第幾次）或 **來源**（review 出處） | 迭代式（iterate）：**你沒回＝直接 `/task-run -w iterate`，不必等卷軸顯示過** | 兩個來源：👀 觀察第 3 次升級，或 `-w review` 判為可自主迭代的修正案；做完發 📣 通知（舊名「❓ 問題」在中心白話退場） |
| 6 | 觀察 | `## {id}｜👀 觀察：…` | **背景**／**現況**／**建議**＋**觀察**（鍵、第幾次） | 先記 | 出現第 1–2 次只記；第 3 次升級為優化或待裁（ObserveLaw，`entity-mark-observe`）並提醒你 |

```skeleton
## {id}｜🔔 提醒：{主題}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **現況**：{…}
- **建議**：{…}
## {id}｜📣 通知：{主題}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **之前**：{…}
- **結果**：{…}
## {id}｜📌 待辦：{動作}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **現況**：{…}
- **建議**：{…}
## {id}｜⚖️ 待裁：{問題}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **現況**：{…}
- **建議**：{…}
## {id}｜🔧 優化：{主題}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **現況**：{…}
- **建議**：{…}
- **來源**：{review 出處}
## {id}｜👀 觀察：{主題}
<!-- src: {acs} | {turn} | {item} -->
- **背景**：{…}
- **現況**：{…}
- **建議**：{…}
- **觀察**：{鍵、第幾次}
```

**流轉補充（φ₃；SSOT＝`hub_kinds.FLOW`）**：TASKLIST 狀態由 `item_acceptance.py` 推進——待裁沒回覆＝pending、你通過＝in_progress；執行完不需你動作＝📣 通知（completed）、需你動作＝📌 待辦（awaiting_acceptance，你回過才 completed）；你沒回的優化直接 `-w iterate`，做完同樣分流；`-w review` 可自主→優化、不可逆／價值取向→待裁。👀 第 3 次升級的優化由 hub_render 自動升（帶 **觀察** 欄），review 來的帶 **來源** 欄；子卡 ❓ 問題到中心先記觀察；已寫滿交辦開發端迭代者＝已通過，不寫優化塊、做完寫 📣 通知。優化做完請審閱＝一則 📣 通知（**之前**寫原本怎樣、**結果**寫做了什麼），不轉 ⚖️ 待裁、不另造待驗收標籤；純進度不寫通知；親口交辦或事前明說免審＝已通過。中心開發端出流轉塊後跑 `hub_ledgers.py {中心} notify-writeback {acs} {turn} --apply` 推進 TASKLIST（優化寫成待裁、待裁未通過就報執行完會 skip 並寫原因）。

**DivisionLaw**：中心開發端 cp 子卡 plain、切段、補缺欄、在 hub-turn 標六類與觀察鍵（`hub_intake.py` 出草稿）；中心討論端只把 hub-turn 轉成本模板（`hub_render.py`），不自行判類。判類：要你做（驗收、填空、重載外掛）歸待辦（TodoContentGate）；要你決定／要你知悉歸待裁；標題命中 📌／要你做／待辦： 歸待辦；子卡 ❓ 到中心預設判優化，開發端判審核式改待裁、還要看次數改觀察；要你選才能往下、AI 不能替你動者＝待裁，現況逐項分組、建議依組給做法，不是一律拒絕。
**φ₄ 不顯示補充（ChoreOut／HandoffOut／NoChoreNotice／NoReleaseNotice／RoutineNoPlain）**：機械雜務 T 塊（未提交檔、同步失敗、git 操作、開 prod 窗）不算要你做；開發端本窗交棒整輪不屬七類，含只剩 🔁 一行的整檔單位（`hub_handoff.whole_handoff`），同輪有 ⊢ 待裁／待批照顯；通知結果只是 commit／推送／發布，句子層剝除後結果欄變空 → 整塊不寫（`hub_plain_gate.drop_empty_result`，hub-turn 只寫 ✂）；小版本 release／deploy 的完成或卡住整塊不寫（標題是發佈／release 且內文帶 FOS 包版號者，`hub_plain_gate.release_block`；大版本 x.y.0、重大問題／臭蟲、待裁 D／待辦 T 照寫）；開發端整輪只剩交棒／收尾無新結果／日常小版本發佈且無 ⊢ 待裁／待批／推翻／你 → `plain-claim` 落免 plain 標記（`plain_skip.routine_reason`，不響 plain 鈴；同輪有別的結果或功能升級照常寫）。
**OneBlockLaw（寫端，φ₆）**：同來源（卡｜輪｜項）有待辦或待裁時通知併入該塊；同一行事曆事件再提醒改寫上一塊（同編號、更新現況）；提醒／通知與既有待辦同一件事 → 不寫、不寫指回行；漏了卷軸也把多出的塊標已重複，依時間移出帳本。
**急件**：可帶 `⏰` 排同類最前，不使不顯示類別變顯示；哪類哪些情況不上卷軸由 `kind-hide-ledger` 記，不寫進本模板。

## 自由格式（不套結構；SSOT＝`hub_kinds.py` FREE，代號 `free`、顯示字母 `F`，不撞 R N T D I W）
不套必填欄，顯示序排七類最前：同一 turn 內自由格式單位排在結構類之前（`hub_layout.item_pos`）。帳本藏起理由字面值仍記「自由格式」（舊帳相容）。

| 子型（單位欄 `free`） | 是什麼 | 卷軸上 |
|---|---|---|
| `qmark`＝? 提問塊＋答題區 | 你在任一 item block 內寫「?」行提問 | 照常畫；答題區屬提問塊本身同一單位，不另起單位、不佔每卡最新三 turn 名額；免六類結構檢查 |
| `chat`＝對話直出 | 中心討論端直答輪（`turns/discuss/NNN-ai.md`）沒有六類標題 | 不進卷軸：帳本記 `expired`（理由「自由格式」），保留 72 小時後移出帳本；最新直答置頂（FreshChatPin）預設關；你 show 或問「在哪」時只浮一行指標到存檔 turn；不參與五屬性排序 |

**空單位不畫（BlankOut，φ₄）**：本文去掉對話直出檔頭後是空的或只剩一行工具旁白 → 不是 item block：任何中心卷軸不畫、不置頂，帳本記理由空單位（`scroll_blank.py`）；h3 自動入檔的對話直出紀錄（ChatOut）也不再被最新直答置頂帶上卷軸。
**? 提問塊的形態**：正本＝`scroll-template`〈骨架〉，送出後腳本自動排成、不手寫。? 片段＝? 行起同一段（空行為界，圍欄內空行不算）；AnswerKeepsOriginal：? 在塊首＝AI 原文整段保留，標在某句前＝只留那句。
**提問塊**：夾帶在同一塊、不屬 ? 片段的回覆文字＝送出時已逐字寫進 writer turn，答題時從塊裡清掉（以送出行雜湊比對，沒送出的字一個都不清）；討論端答題只跑 `scroll answer {acs} {uid} --from-file 答案 --apply`（該塊未登記等答會先自動送出再答，AskChain）；答完整塊存副本（AskDurable），被藏過再浮出或重排都照原形態畫；你回覆、刪掉、標閱／y／可、N 以下閱或靜默同意任一即清；等答中的提問塊不受焦點名單隱藏。

## 待審物與回覆

適用 `hub-scroll-ledger`〈首頁〉的 Feed 不變式。

## 編號與來源
**編號（φ₅）**：`{id}` 沿用來源編號（SrcUid；類型看標題標籤不看字母），中心自己的輪用 `Q{i}`／`D{turn}.{k}`／`T{k}`。**類別字母標題**：卷軸標題把 Q／T／D 換成 φ₅ 的類別字母＋原號（SSOT＝`hub_kinds.py` `LETTER`）；plain 直接寫字母標題也照切單位，在卷軸點 `1926N1` 對不到同號時反查內部 `Q1`（`DISPLAY_BACK`）；同份編號不可撞。
**FullIdLaw**（含流水號）：多張子卡回報併進一份時，提醒／通知／優化／觀察由 plain-write 改成類別字母＋本份流水號並補成 `{字母}{輪}.{序}`（輪＝標題下 `<!-- src -->` 指標的輪，中心自己的＝本份輪號，補滿 3 位，例 `## N132.4｜`），不沿用子卡 Q 號；待辦 T、待裁 D 沿用子卡原號（HubCopyGate 以編號核對）；卷軸指標 `{acs} | 132 | N4` 與 `N132.4` 同一單位（`hub_kinds.full_ids`）。

**SrcPointerLaw**：標題下一行 `<!-- src: {原始 acs} | {turn} | {item} -->`（中心自己寫 `<!-- src: 中心 -->`）；卷軸標頭值換成原始來源 `[{子卡} | {turn} | {item}](hub plain 連結)`，連結仍指 hub plain，兩則撞同一來源只有最新一則換；不手打：hub_render 已帶、plain-write 依同輪 hub-turn 的 `{來源指標}` 自動補（`［中心］`＝中心自己的；缺標 turn-write 拒寫，SrcLineGate）。

## 不顯示（兩層）
兩層＝φ₇。① 節標題：plain-write／本模板硬擋（`template.yaml forbid_re`）。② 句子：`template.yaml hints` 剝除（`hub_plain_gate.strip` 回報 `stripped`，開發端 `✂` 複核）。

| 類別 | 例 | 擋法 |
|---|---|---|
| 開頭總結 | `## 一句話`、`## 總結`、`## 階段`、`## 進度` | 節標題硬擋：`^##\s*(一句話｜總結｜摘要｜重點｜階段｜進度｜現況總覽｜順帶｜補充｜備註)` ；子卡 plain 的 `## 一句話`（S）與舊塊由卷軸 FormGate 擋：任何路徑都不上中心卷軸（`scroll_formgate`） |
| 重述需求 | 「你要求把三支 skill 收斂……」 | AI 判斷（hub-turn ✂ 重述需求） |
| 派送去向／已 commit／外掛更新／卡在誰 | 中心白話裡的轉派、提交、發布、卡住句 | 句子提示：`template.yaml hints` 對應四類 |
| 無結果進度 | 「🔄 處理中，尚未完成」 | 沿用 HubPlainParetoLaw 現有擋點 |
| 中心轉出／只建卡通知 | 中心自己的 📣 通知，標題講已轉出／已派／建卡／開工，且結果每句都只是轉送、建卡、註冊、開窗、照 X 做這類安排，沒有評估、結論、建議、風險或要你動作 | **寫入硬擋**（RelayNoticeGate／NoSetupNotice）：plain-write 拒寫（`hub_plain_gate.relay_notices`→`setup_block`）；任何來源寫了也不上卷軸，狀態判進度（`scroll_query`）；轉出與建卡只記 hub-turn，結果回來再寫 |
| 純進度 item | 還在背景跑、已推播等回報、已開研究、已轉給某卡、重述提問或需求 | 整段不寫入 hub plain；寫了也不上卷軸，狀態判進度（ProgressOnly，`scroll_query.progress_only`），總帳記 `expired=進度`；結果到了寫成同卡新的一輪 |
| 空項目 | 「要你做：無」 | 沿用 EmptyItemLaw |


**FOS 例外：涉及 FOS 的通知一定顯示**——判準：FOS 包內 skill／hook 的**規則或流程**變了（使用者會感受到行為不同）。版號、commit、推送仍屬不顯示細節（例外的是那則通知，不是細節）。

## 舊 plain 降級
沒有六類標籤的舊 plain：`## Q{i}｜` 塊一律當通知，`**結論**` 當結果；舊中心白話的 `❓ 問題` 讀取時當優化；缺「之前」交中心開發端補。切換日之前的舊輪不重產。

## 架構
| 元件 | 位置 | 角色 |
|---|---|---|
| 機械規則 | `.claude/skills/hub-plain-template/template.yaml` | forbid_re／need_field／order／when／hints（SSOT） |
| 六類 SSOT | `sessions-contract/scripts/hub_kinds.py` | DISPLAY_KINDS／SHAPE／FLOW／LETTER／FREE／`full_ids` |
| 寫入閘 | `sessions-contract/scripts/hub_plain_gate.py`、`hub_atom.py` | 七類閘、`strip`、`drop_empty_result`、`release_block`、`relay_notices` |
| 分診／渲染 | `hub_intake.py`（中心開發端：草稿＋✂）、`hub_render.py`（中心討論端：cp 各欄＋補位） | 分工見 DivisionLaw |
| 落檔 | `session_views.py plain-write`（h24 擋手寫） | frontmatter／進度行由腳本注入 |

**機械規則補充**：`forbid_re`＝總結類節標題、HTML 色字、`❓ 問題`；子卡原樣的 D 塊與 📌 要你做 由 `hub_render.shape_fill` 補位成三欄；`when: {hub: true}` 與 plain-template 同 glob、條件互斥。
**閘的去留**：保留 BlockSelfContainedLaw（塊內指上面 N 項／上述／見下方須本塊列出內容；SSOT＝`plain-template` 規則 10）、TodoContentGate、ChoreOut、PlainIdLaw、TurnRefLinkGate、SourceLinkLaw、HubParity；退場 HubCopyGate 六成長度上限、CopySimGate、pareto／trim 雙軌、`hub_plain_template()`。

## 流程
$$\text{子卡討論端 plain}\xrightarrow{\text{send 回報}}\text{中心開發端：}\texttt{hub\_intake.py}\;\text{草稿＋✂ 複核}\to\texttt{hub-turn}\xrightarrow{}\text{中心討論端：}\texttt{hub\_render.py}\to\texttt{plain-write}\to\text{卷軸（item block 切塊）}；\;\text{每步引用 }\phi_{1..7}\text{ 而非重述；流程細節＝}\texttt{sessions-contract/references/plain-flow.formula.md}\text{ §〇}$$

## 自檢
每一塊拿出來單獨看，能不能回答「這是七類的哪一類？我需要做什麼（看、親手做、選、審閱優化成果、或先不用管）？它下一步會流轉成哪一類？」

