---
title: "WorkModeLaw：工作方式標記（迭代式／審核式／觀察中）"
updated: 2026-12-22
persona: fos
created: 2026-11-12
cases: ai-core-contract/resources/ledgers/cases.ndjson
---

# WorkModeLaw

$$\text{WorkMode}: \texttt{work\_mode} \in \{\underbrace{iterate}_{\text{迭代式＝先斬後奏}},\;\underbrace{review}_{\text{審核式＝先審後做}},\;\underbrace{observe}_{\text{觀察中＝先不動，第 3 次升級}}\}；\;\text{缺}\to\text{繼承}；\;\text{鏈盡}\to iterate$$

$$\text{TypeFlowLaw（SSOT＝}\texttt{sessions-contract/scripts/hub\_kinds.FLOW}\text{）}: iterate\;(\text{🔧 優化}) \xrightarrow{\text{你沒回＝直接 }\texttt{-w iterate}} \text{做完} \to \begin{cases}\text{不需你動作} & \to \text{📣 通知（最終人審）}\\ \text{需你動作} & \to \text{📌 待辦}\end{cases}；\;review\;(\text{⚖️ 待裁}) \xrightarrow{\text{未獲你回覆}} \neg\text{啟動} \;\vert\; \xrightarrow{\text{你通過}} \text{執行完} \to \begin{cases}\text{不需你動作} & \to \text{📣 通知（給你看現況）}\\ \text{需你動作} & \to \text{📌 待辦}\end{cases}；\;\text{📣 通知＝待裁或優化執行完的結果}；\;\text{來源}：\text{🔧 優化}\Leftarrow\texttt{-w review}\text{ 判可自主}\vee\text{👀 觀察第 3 次}；\;\text{⚖️ 待裁}\Leftarrow\texttt{-w review}\text{ 判不可逆／價值取向／原話互斥}$$

$$\text{IterateReview}: iterate\Rightarrow\text{全程不交審（開工前、做完後皆不開 ⚖️ 待裁）}；\;\text{做完的人審}=\text{每 item 一則 📣 通知（有驗收指令且自動驗收過者}\to\text{整張卡合成一行，見 human-review.formula.md V1）}\;（\neg\text{換皮成「📌 要你做：審…回 OK」，見 IterateNoReviewAsk}）；\;\text{你回「不對」}\Rightarrow\text{帶回饋再跑一次 }`-w iterate`；\;\text{TASKLIST 狀態對應}=`tasks-contract`\;\text{ItemStatusLaw}$$

$$\text{DepthLaw}: \forall\,m\in\{iterate,review,observe\}: \text{評估深度}=f(\text{改動範圍})，\text{與 }m\text{ 無關}：\begin{cases}\text{完整版}（\text{自調研→業界最佳實踐→方案比較→選定}） & \text{跨 skill}\vee\text{核心規則}\vee\text{判不準}\\ \text{簡易版}（\text{本地前例→候選}\ge2\text{→選定}） & \text{單一檔案}\wedge\text{可還原}\wedge\text{局部小改}\end{cases}；\;\text{分級細則 SSOT}=\texttt{workflow-role-review}\;\text{DepthTierLaw}\;(lite\mid deep，\text{其升 deep 條件照用})；\;\text{模式只決定「評估結果何時給使用者看」}：iterate\to\text{實作後連同架構一併回報}，review\to\text{實作前先交審}，observe\to\text{未滿 3 次不動、升級後照新值}；\;\neg\text{因 }iterate\text{ 省略或再降一級}$$

$$\text{OneFieldLaw}: \text{三者互斥（同一時刻一個實體只會是其一）}\Rightarrow\text{單欄三值}，\neg\text{三個布林欄}；\;\text{業界同型}=\text{OPA Gatekeeper }\texttt{enforcementAction: deny|dryrun|warn}、\text{Kyverno }\texttt{validationFailureAction: Enforce|Audit}（\text{一個列舉欄管「直接做／先審／只記」}）$$

$$\text{載體}: \text{任一 md frontmatter}（task \texttt{TASK.md}、project \texttt{PROJECT.md}、skill \texttt{SKILL.md}、session \texttt{SESSION.md}、notes／resources／references 的 md、影片 md、圖片 md）\;\cup\;\texttt{TASKLIST.json}\;items[].\texttt{work\_mode}（\text{item 可用 }\texttt{ptr}\text{ 指名：}\texttt{work\_mode.py get session:\{acs\}\#D40.2}）$$

$$\text{InheritChain}: \text{item} \succ \text{檔案本身} \succ \text{最近實體祖先}（\text{TASK／PROJECT／SKILL／SESSION.md}）\succ \text{TASK.parent（遞迴）} \succ \text{專案}（\texttt{project:}\vee\texttt{related}\ni\texttt{projects/\{slug\}}；\text{SESSION 經 }\texttt{task:}／\texttt{project:}）\succ iterate$$

$$\text{語意}: \begin{cases}iterate & \to \text{調研評估（深度照 DepthLaw，不先交審）} \to \text{實作} \to \text{T1／回報「做了什麼＋架構設計」} \to \text{使用者事後調整}；\;\neg\texttt{⊢ 待裁}（\text{只剩不可逆／原話互斥才問}）\\ review & \to \text{先產設計／方案（T1 }\texttt{⊢ 待批}\text{ 或 def 草稿）} \to \text{停在該 item／實體} \to \text{使用者回覆核可（沒提到者依 UnmentionedLaw）} \to \text{才實作}；\;\text{無依賴之他 item 照常}\end{cases}$$

$$\text{PhaseByVerdictLaw}: \text{階段}(item)=f(\text{使用者對該項的裁決})，\neg\text{手動標記}：\begin{cases}\text{提案中} & \text{⊢ 待批／待裁未裁}\to\text{只改方案、答追問，}\neg\text{改檔；使用者新話一律當意見}\\ \text{已核可} & accept\vee\text{同意詞開頭＋附加要求（「可 而且要追加…」；附加要求留 item }extra\_ask\text{、另立新需求；整句每個詞都要是認得的同意／開工／附加／道謝用語，有不認得的詞就留給人判；唯「依建議／照 rec」開頭已點名採用哪案，只擋帶保留語者，AcceptExtraLaw＝}\texttt{accept\_extra.py}\text{）}\vee\text{沉默同意（UnmentionedLaw）}\to\text{直接實作，}\neg\text{再問「要開始嗎」}\\ \text{退回} & modify\vee clarify\vee\text{其他意見}\to\text{回提案中，改方案重交}\\ \text{不做／作廢} & reject\;／\;void（\text{含「撤回」}）\end{cases}；\;\text{子項（}\texttt{D31.1②=accept}\text{）各自裁決，母項＝部分核可}；\;\texttt{work\_mode}\text{ 只是「這張卡要不要先審」的預設，同一項有裁決時以裁決為準}；\;\text{階段正本}=\text{該項 TASKLIST item 的 status（pending＝提案中／退回、in\_progress＝已核可、completed／awaiting\_*＝已做完、cancelled＝不做、superseded＝作廢），}\texttt{phase\_ledger.py}\text{ 只解析裁決、缺 item 才自推（後援）}；\;\text{執}=\texttt{item\_sync.py}\text{（寫）＋}\texttt{phase\_ledger.py}\text{（讀）＋}\texttt{develop-enter}／\texttt{discuss-enter}\text{ 輸出 }\texttt{phase}$$

$$\text{ItemUnitLaw}: \text{一件事}=\text{一個 }src\;(\texttt{\{acs\}/\{turn\}/\{編號\}})，\text{兩份紀錄分工}：\begin{cases}\text{「這是什麼事」（類別、編號、內容）} & \text{正本}=\text{子卡白話 item}\\ \text{「做到哪」（}status\text{：待審、進行中、完成……）} & \text{正本}=\text{TASKLIST item}\end{cases}；\;\text{不一致}\Rightarrow\begin{cases}kind／work\_mode／title & \leftarrow\text{白話}（work\_mode\text{ 已由使用者明講改過者留使用者的值）}\\ status & \text{留 TASKLIST；類別變動時只動未結案者：改回 ⚖️ 待裁}\wedge\text{你尚未核可（看裁決紀錄，}\neg\text{看 status：優化一建立就是 in\_progress）}\Rightarrow pending；\text{仍 pending 而改成 🔧 優化}\Rightarrow in\_progress\end{cases}；\;\text{例：白話「⚠️ 要你決定：換字型」、清單「🔧 優化：換字型」進行中}\to\text{類別改回待裁、狀態退回待審}；\;\neg\text{另立第三本帳}；\;\text{執}=\texttt{item\_acceptance.\_plain\_wins}\text{（白話落檔即比對並改；使用者明講過的做法記 }\texttt{mode\_by: user}\text{，白話與卷軸都不覆蓋）}；\;\text{做法標在整項，子項（①②）不單獨標，以母項為準}$$

$$\text{ItemJudgeTable（寫白話時該寫 ⚖️ 待裁還是 🔧 優化）}: \text{寫成}(x)=\text{由上往下首個符合者}：\begin{cases}\text{照裁決做，不再問} & \text{使用者已裁決過 }x\\ \text{⚖️ 待裁（標迭代式亦不豁免）} & x\in\text{危險類}\vee\text{不確定是否危險（多等一次}<\text{先改錯）}\\ \text{照他講的} & \text{使用者對 }x\text{ 明講過審核式／迭代式／觀察式}\\ \text{⚖️ 待裁} & x\in\text{使用者明定一律審核式的那類事（memory／規則帳，開工前自查）}\\ \text{照標記} & \text{卡／任務／專案有標}\\ \text{🔧 優化} & \text{其餘}\end{cases}；\;\text{危險類}=\text{NeverFree 七類（SSOT＝}\texttt{sessions-contract/references/never-free.formula.md}\text{）}；\;\text{task-run、session-develop 引用本式，不另列}$$

$$\text{UnmentionedLaw}: \text{使用者回了那一則、但沒提到其中某個審核式項目} \Rightarrow \begin{cases}\text{一般項} & \to \text{算同意，照做}\\ \text{危險類} & \to \text{不算同意，維持待審；下一則白話用 🔔 提醒列一行，}\neg\text{重開待裁}\end{cases}；\;\text{「回了那一則」}=\text{原話提到該則任一編號}\vee\text{引用該則單位}\vee\text{討論端同意協定句}；\;\text{提到該項卻沒表態（只問問題、只改做法）}\ne\text{沒提到}\to\text{維持待審}；\;\text{只管審核式項目，迭代式本來就先做後看}；\;\text{不溯及生效日前的回覆}；\;\text{執}=\texttt{decision\_ledger.build}\text{（}held\text{）＋進場 JSON }\texttt{phase.remind}$$

ItemKindTable（類別 → 做法 → 進不進待辦清單；SSOT＝`sessions-contract/scripts/hub_kinds.py` 的 `SHAPE`／`WORK_MODE`／`FLOW`／`TASKLIST_KINDS`，觀察式來自本檔 WorkModeLaw；本表只是投影，改類別先改該檔）：

| 類別 | 結構 | 做法 | 進待辦清單 |
|---|---|---|---|
| 💬 自由格式 | 不套結構 | — | 不進（沒有類別標籤的 Q 提問塊按優化綁） |
| 🔔 提醒 | 背景／現況／建議 | — | 不進 |
| 📣 通知 | 背景／之前／結果 | —（做完的結果） | 不新建；來源項 → `completed` |
| 📌 待辦 | 背景／現況／建議 | —（你親手做） | 不新建；來源項 → `awaiting_acceptance` |
| ⚖️ 待裁（子卡 ⚠️ 要你決定；T1 `⊢ 待批`／`⊢ 待裁` 皆屬此類） | 背景／現況／建議 | 審核式 | 新建，`pending`；你核可 → `in_progress` |
| 🔧 優化（子卡 ❓ 問題） | 背景／現況／建議 | 迭代式 | 新建，`in_progress` |
| 👀 觀察 | 背景／現況／建議 | 觀察式 | 不進；第 3 次升級成優化或待裁才進 |

$$\text{ItemSyncHooks（ItemUnitLaw 的寫入點）}: \text{對外稱 }\texttt{ptr}\;(\texttt{\{D40.2\}})，\texttt{iNN}\text{ 只是內部序號}；\;\text{寫入函式 }\texttt{item\_sync.sync}\text{（T1／裁決側）＋}\texttt{item\_acceptance.sync\_from\_plain}\text{（白話側，PlainItemSyncLaw D68.2），三掛點：}\begin{cases}\texttt{plain-write} & \text{子卡白話一落檔}\to\texttt{bind\_from\_plain}\text{（⚖️ 待裁→review／pending、🔧 優化→iterate／in\_progress，做法查 }\texttt{hub\_kinds.WORK\_MODE}\text{、📌 待辦→todo／awaiting\_acceptance＝等你動手，}\neg\text{AI 的工作，}\texttt{todo\_items}\text{）＋}\texttt{notify\_writeback}\text{（📣／📌 收尾）；不看 hub／卷軸開關} \\ \texttt{develop-close} & \text{白話未出時暫建：本卡每個 }\texttt{⊢ 待批／待裁 D\{t\}.k}\to\text{upsert item（}src=\texttt{\{acs\}/\{提出輪\}/D\{k\}}\text{＝卷軸單位鍵（UnitIdLaw：與白話 D\{turn\}.k 同鍵）、}kind{=}work\_mode{=}review\text{、pending、}provisional{=}T1\text{；白話落檔以白話塊類別接管同一 src）；T1 }\texttt{item iNN D\{t\}.k}\text{ 行＝把既有 item 接到該單位} \\ \texttt{develop-enter} & \text{裁決}\to\text{只改該 item 的 status（見 PhaseByVerdictLaw）；}\texttt{+ verdict: D40.2=審核式｜迭代式｜觀察式}\text{ 或原話 }\texttt{> D40.2 審核式}\to\text{只改該 item 的 }work\_mode\text{（不算裁決、不算退回；別名唯一正本＝}\texttt{work\_mode.ALIASES}\text{）}\end{cases}；\;\neg\text{看 hub 開關}（\text{卷軸綁定 }\texttt{hub\_ledgers.after\_reply}\text{ 照舊、同一 }src\text{ 鍵}）；\;\text{只為提案中／退回／部分核可且你點名過的單位建 item（已結案、沉默帶過者不翻舊帳）}；\;\text{指到整張卡}\to\texttt{work\_mode.py set session:\{acs\}}；\;\text{指到一類事（「以後發布類都審核式」）}\to\text{規則（memory／規則帳），}\neg\text{硬塞 item}；\;\text{原話交辦仍走 IntakeLaw 由開發端登記（}\neg\text{從原話抓關鍵字自動建項）}；\;\because\text{一件事一張身分證（}src\text{），plain item／D 編號／TASKLIST 三種寫法指同一件事}$$

$$\text{ObserveLaw}: observe \to \text{AI 不實作也不開待裁，只記「遇見一次」}：\texttt{work\_mode.py observe TARGET --uid U}\;（U\text{＝遇見處，如 }\{acs\}/\{turn\}\text{；同 }U\text{ 冪等）} \to n\mathrel{+}=1 \to n\ge3 \Rightarrow \text{把標 observe 的那一層改成 }then\;(\texttt{set … observe --then iterate|review}，\text{預設 }review) \wedge \text{checkpoint 重新起算} \to \text{之後照升級後的值走}；\;\text{回報}：n<3\to\text{一行「觀察中（第 n／3 次）」}，n{=}3\to\text{一行「觀察滿 3 次，已改為 }then\text{」}$$

$$\text{ObserveStore}: \text{帳}=\text{ledgers-contract 型別 }\texttt{work-mode-observe}（\texttt{\{repo\}/.claude/state/work-mode-observe.ndjson}，\text{寫入恆經 ledger\_store}）；\;key=\text{標 observe 那層的 repo 相對路徑（item 帶 }\#ID\text{）}；\;\text{卷軸的「👀 觀察」}=\text{hub-scroll 帳 }scope{=}observe\text{（卷軸專用實例，同門檻 3，互不寫入）}$$

$$\text{ObserveLedgerLaw}: \text{推薦}=\underbrace{\texttt{work-mode-observe}}_{\text{FOS 全域觀察帳}}\oplus\underbrace{\texttt{hub-scroll}}_{\text{卷軸專屬}}；\;key\in\{\text{標 observe 的路徑},\;\texttt{obs:\{slug\}}\}；\;\texttt{work\_mode.py note obs:\{slug\} --uid U} \to \begin{cases}n<3&\to\text{卷軸 👀 觀察 item（第 n／3 次）}\\n=3&\to promoted\to\text{🔧 優化（iterate）或 ⚖️ 裁決（review）}\end{cases}；\;\neg\text{另建推薦引擎}$$

$$\text{ObserveInstance}=`personas/fos/ledgers/work-mode-observe.ndjson`\;（\text{跨 repo 一本}）；\;`obs:`\;\text{自由鍵}=\text{你在文件、實體或 turn 裡說「要／不要怎樣」，不依附檔案標記}$$

$$\text{PlacementLaw}: \text{判斷}=\text{確定性規則（讀標記→計數→第 3 次改值）}\Rightarrow\text{腳本＋帳本}；\;\text{入口}=\text{一值一支 tool skill（entity-mark-iterate／review／observe）}；\;\text{讀取端}=\text{既有執行入口（task-run Step 3.5、session-develop WorkModeLaw）}；\;\neg\text{hook}（\text{標記只在開工時讀，無事件可掛；h33 迭代先行屬 }\texttt{iteration}\text{ 軸}）；\;\neg\text{agent／workflow role}（\text{無需模型判斷、無多步協作}）$$

$$\text{正交}: \texttt{work\_mode}（\text{做之前要不要先審}）\perp \texttt{iteration: eternal|converge|static}（\text{skills-contract IterationField：會迭代多久}）；\;\text{兩欄並存，禁互相推導}$$

$$\text{GoalAxisLaw}: \texttt{work\_mode}（\text{人什麼時候審}）\perp\text{執行目標}（\text{做到什麼時候停}）\Rightarrow\texttt{work\_mode}\text{ 維持三值，}\neg\text{加 goal／rsi}；\;\texttt{/task-run -w goal｜rsi}\text{ 的 item 標 }iterate；\;\text{標 }iterate\not\Rightarrow\text{有執行目標}；\;\text{SSOT}=\texttt{sessions-contract/references/goal-ledger.formula.md}\text{ GoalBindLaw}$$

$$\text{ReviewTierLaw}: \texttt{work\_mode}\text{ 管「人什麼時候審」，}V_{0..3}\text{ 管「哪些真的要人審、哪些交給指令」}；\;\text{SSOT}=\texttt{human-review.formula.md}$$

$$\text{IterateNoReviewAsk}: iterate \Rightarrow \neg\,\text{「📌 要你做：審／看…回 OK」}（\text{換皮的待裁，同 }\neg\texttt{⊢ 待裁}）；\;\text{已授權免審}\Rightarrow \text{照 rec 做，通知塊只報結果}；\;\text{要你做} \equiv \text{使用者必須親手做的動作}；\;\text{上一輪列過未回} \equiv \text{沉默即同意} \Rightarrow \neg\text{重列}$$

- 同卡跨輪待辦與討論項可唯一辨認為同一件事時，T1／白話沿用 item 並更新來源與標題。首頁先取同件最新狀態（含完成）再判已讀，來源或交付物有歧義時分列。
- 機械閘：plain-write `todo_content.iterate_check`（iterate 卡 T 塊標題命中審／回 OK → 拒寫）＋ `item_dup` ChildAskOnce（一般卡 T／D 與近 5 輪同一件 → 拒寫）＋卷軸 `scroll_visible._ask_once`（同卡同一件只留最新一則，已畫舊塊退場）。

$$\text{不覆寫}: \text{Gate 類（不可逆：刪資料、對外發布、花錢、PromotionGate）}\;\text{恆照原 Gate}，\;iterate\;\text{不豁免}$$

## 機械

- 正本腳本：`ai-core-contract/scripts/work_mode.py`（`get`｜`set`｜`clear`｜`observe`｜`observed`；TARGET＝md 路徑｜實體目錄｜`task:SLUG[#ITEM]`｜`project:SLUG`｜`skill:NAME`｜`session:ID`）。
- 寫入：行級改 frontmatter（不重排既有欄位）、TASKLIST 經 `task-update/scripts/tasklist_io.py`（TasklistWriteLaw 持鎖重讀）只動該 item；md 用暫存檔＋`os.replace`；冪等。
- 標記入口：`/entity-mark-iterate`、`/entity-mark-review`、`/entity-mark-observe`（同一腳本，各固定一值；`--clear` 回到繼承；observe 可帶 `--then iterate|review`）。
- 自由觀察鍵：`work_mode.py note obs:{slug} --uid U [--quote Q] [--then iterate|review] [--dry-run]`（不依附檔案標記；`observed obs:{slug}` 查次數）。
- 觀察計次：`work_mode.py observe TARGET --uid U [--dry-run]`（有效值不是 observe → 回 `observing:false`，不計）；`observed [TARGET]` 查各鍵次數。
$$\text{讀取端}=`task-run`\;\text{Step 3.5 WorkModeGate}\oplus`session-develop`\;\text{DecideFirstLaw}（\text{交辦對應 ACS／task 的有效值}）\oplus`sessions-contract/scripts`\;\{`item\_sync`,`item\_acceptance`,`phase\_ledger`,`todo\_content.iterate\_check`,`hub\_ledgers`\}（\text{item 層}）\oplus`mode\_words`（\text{別名}）；\;\text{遇 observe}\Rightarrow\text{先跑 }`observe`\text{ 記次，未滿 3 次}\neg\text{實作}$$
- 他包定位：XpkgSh v1 `xpkg ai-core-contract scripts/work_mode.py`。
