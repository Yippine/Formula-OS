---
name: session-reply
description: "送出卷軸回覆：讀 SCROLL.md 判已閱／回覆，逐字寫 writer turn，送出單位清空；{acs} 389Q1／389-401 只送點名單位；行首貼 plain 路徑＝點名。"
compatibility: "Claude Code only for ringing the other window (SendMessage doorbell); sending scroll replies works on any host"
argument-hint: "首頁不帶參數＝全部中心有改動的檔 [home｜find] [中心名｜中心 ACS]…；舊卷軸 [{[repo:]acs}] [{turn[/item]}[-{turn[/item]}]]… [--verbatim-all]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, session-send, session-notify, session-scroll-update]
related: [session-discuss, session-solo, session-check, hub-scroll-ledger, task-update]
type: tool
context-cost: low
scope: core
---

# Session Reply

> SSOT＝`sessions-contract` §二十六 ScrollLaw／UnitLaw（卷軸）；schema 與 ReplyEdge 表＝`sessions-contract/references/session-schemas.md` §二十六。設計出處見 `resources/ledgers/cases.ndjson`。
> 使用者直接在 `SCROLL.md` 上回覆，下 `/session-reply` 即送出；討論端不追問，答案已寫在卷軸裡。

$$\text{SessionReply}(acs?) = \text{Bind} \to \text{Preview}(\text{dry-run}) \to \text{ReplyEdge} \to \text{Classify} \to \text{Consume}(\texttt{--apply}) \to \text{Act} \to \text{T4}$$

`S=${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py`

## 定義

$$D:\;\text{SessionReply}=\text{SCROLL.md（你改過的單位）}\to\text{判已閱／回覆}\to\text{逐字 writer turn}\to\text{送出單位清空、其餘留卷軸}；\;\text{只 discuss／solo 端}$$

## 規則

$$R_1:\;role\in\{discuss,solo\}\;\text{（develop}\to\textbf{ABORT}\text{）；}\neg state\wedge\neg args\to\textbf{ABORT}；\;\text{HubBind：中心窗}\wedge args[0]=\text{子 ACS（全名／slug）}\Rightarrow\text{卷軸＝中心，}\texttt{scroll consume \{中心\} \{子 acs\} 389Q1}；\;\text{中心卷軸送出：子卡單位（含 }\texttt{turns/discuss/NNN-writer-callback-\{子 acs\}}\text{）依來源轉回該子 ACS（含跨 repo）；子卡 }ask[]\text{ 轉子卡回答，單位仍留中心等答；中心自己的 }ask[]\text{ 才由中心討論端 AnswerInline}；\;\because\text{開發端不寫也不收卷軸}；\;\text{執 session\_views.py}$$

$$R_2:\;\text{單位離開卷軸}\iff\text{送出（有改＋已閱，Accumulate：自 SCROLL.md／SCROLL.json 移除、不留流水）}\vee\text{刪塊／隱藏}\vee\text{來源事實了結（answered[]／decided[]／DecidedLanded）}；\;\text{未改}=unseen\text{ 留卷軸，整份未改＝還沒看，}\neg\text{當同意；你改過未送者原文原位保留（Preserve，記 }\texttt{SCROLL-edits.ndjson}\text{）；整塊砍掉＝已閱不補回（DeleteSticks），待批照舊補回；}missing\;(absent\mid wiped)\text{ 先和使用者確認再重產；}ack\_upto\;（「N 以下閱」）\text{、}\texttt{PasteReply／PasteId／選擇器}\text{點名未改＝已閱，但一次點名}>5\text{ 塊且含沒改字的 → }result{=}confirm\text{ 先列清單（NamedConfirm，}R_3\text{）；等答中的塊再點名仍等答、不清；SupersedeOut：整份送出時同卡 N 以前舊單位移出；靜默同意只管 AI 能否照建議做（未明確 y 的 FOS skill 待批不算）；中心 }scroll.query\text{ 送出後 consume 內 AutoChain 記已看／入 task review}；\;\because\text{未改}\ne\text{看過，使用者字不得被腳本吞掉}；\;\text{執 scroll consume}$$

$$R_3:\;\text{判定歸腳本、模型不重判}：result\in\{empty,missing,unchanged,silent,reply,confirm\}\to\text{confirm：整批未送、卷軸未動 → 把 }untouched[]\text{（沒改字的塊）與總數 }n\text{ 列給使用者，他說都看過了才以同一指令加 }\texttt{--expect \{n\}}\text{ 重送（原話以 }\texttt{--chat-file}\text{ 帶原本那則），}\neg\text{AI 自己確認；empty：記「卷軸無內容」不轉送不清；missing：}\texttt{--apply}\text{ 依正本重產＋turn 先確認；unchanged：全留；silent：只標 y／閱／可的塊已閱清空；reply：有改單位（含首單位前文字＝總回覆）}；\;carried／broken／LayoutBlind\text{ 由腳本判；選擇器（位置參數，無空格、含頭含尾）}=\texttt{\{turn\}[Q|D|T|S\{n\}]}\text{ 單點／}\texttt{a-b}\text{ 範圍／空白或逗號多個／「389 到 401」}\text{；}\texttt{/session-reply \{acs\} …}\text{ 或行首貼 plain 路徑（PasteReply，其餘字＝回覆、沒逐塊回應的塊＝靜默同意）或整行貼 }\texttt{\{acs\}/\{turn\}/\{item\}}\text{（PasteId）；只回 X＝點名＝看過；未點名單位一字不動；}no\_match\Rightarrow\text{整批不送、請使用者改寫法；預覽恆 }\texttt{--brief --auto}\text{，乾跑無回覆／提問／錯位／全文刪除／待批 y／對話原話則 }auto\_applied\text{ 直接送出；}\neg\text{替使用者補選擇器或只送一半}；\;\because\text{判定要決定性、可重現}；\;\text{執 session\_views.py}$$

$$R_4:\;writer=\text{腳本逐單位逐字搬運（AtomicWriter；T3 ⟨main|--verbatim|seg i/n⟩，原話以 > 逐字）}；\;\text{一個回覆單位}\ge\text{一份 writer，}\neg\text{跨單位打包、}\neg\text{改寫／摘要；討論端只用}\;\texttt{--supplement "seg k: …"}\;\text{補自己的想法；同則訊息的附註與對話框打的字併同一份 writer（}\texttt{--chat-file \{h7 本輪 user 半步\}}\text{，ChatAuto 自取 30 分鐘內 user 半步，ChatKeep／PointerGuard）}；\;\because\text{使用者寫過的字不重寫}；\;\text{執 scroll consume／自律}$$

$$R_5:\;ask[]\,/\,waiting[]\;\text{提問塊}\ne\text{已閱、}\neg\text{待批 y；塊內一行「?」／「？」或以其開頭＝整塊提問（前後皆原話逐字送出，標「？提問」，AskMark／SelAsk：}\texttt{/session-reply ? \{路徑\}}\equiv\texttt{\{路徑\} ?}\text{）；獨立「?」行＝白話補背景、「? 原文行」＝解釋該行（AskExplain）；塊內「%」＝已過期（ExpireMark，轉回子卡、單位清掉記 UserDismiss）；中心卷軸送出即收起等答，答案接上才浮出；答案經}\;\texttt{scroll answer}\;\text{接在原塊「答：」（AnswerInline／AskLink／AskLinkAny：T1／plain item 首行點名或逐字含「?」行亦自動接回；同塊再答取代舊答），}\neg\text{另寫新 plain、}\neg\texttt{/session-ask}\vee\neg\texttt{--ask}\text{；任一處寫「靜默同意／已閱」才清（AskConsent）；原樣再送}\to waiting[]\text{ 不重送}；\;\because\text{提問要等答才算完}；\;\text{執 scroll answer}$$

$$R_6:\;\text{直答一律}\;\texttt{discuss-reply}\;(\neg\text{直接 turn-write；DiscussDigestLaw：hub 且無提問／待裁／反問／異議／結果}\to digested\text{ 不寫 turn)；}\neg\text{複述使用者剛回的內容或送出哪幾塊，只寫新資訊（NoEcho）；對話只出 T4 指標行（PathOnlyChatLaw）}；\;\because\text{寫檔＋對話雙寫必漏}；\;\text{執 h3／h7}$$

$$R_7:\;\text{卷軸只經 scroll 指令寫入：}\neg\text{手改 SCROLL.json／直寫 SCROLL.md（h18 ScrollWriteGate；WriteGuard／SendCut：編輯中先等 60 秒、SaveReq 讀前存檔）、}\neg\text{writer turn 寫 SCROLL.md 路徑；中心卷軸只在使用者觸發時寫（ReplyOnly／WriteMoment：reply／report／expand／hub／rebuild，背景 drainer 處理轉送響鈴）；}\texttt{scroll focus \{中心\} \{acs…\} --apply}\text{（FocusLaw，}\texttt{--clear}\text{ 取消）只收名單卡；展開／重看（}\texttt{scroll expand \{中心\} \{acs\}/427 --apply}\text{，ExpandLaw／NamedFirst／ReopenLaw：超過 5000 行預算外的單位不顯示、未送＝還沒看；點名一定收、依原檔重列）只動卷軸，}\neg\text{另寫 turn 宣告；expand 回 ok 卻沒出現照 }line／manual\_report[].why\text{ 說明；}\neg\text{主動清 KC }\texttt{tmp/}$$

> 逐案禁令、事故原話與設計出處＝`resources/ledgers/cases.ndjson`（law／date／src／quote／why）。

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `sessions-contract/scripts/session_views.py`（`scroll consume／answer／expand／forward／drain`、`discuss-reply`） | 判定與寫入唯一入口，模型照 result 分流 |
| hook | h3（Stop 收工 sync）、h7（⟪PasteReply⟫／⟪直出⟫）、h18（ScrollWriteGate） | 機械擋與注入 |
| 契約 | `sessions-contract` §二十六、`references/session-schemas.md` §二十六 | ScrollLaw／UnitLaw SSOT |
| 帳 | `resources/ledgers/cases.ndjson`、`SCROLL-edits.ndjson` | 案例與卷軸編輯留證 |

## 首頁與搜尋頁（本窗中心已開 `scroll.home.live`）

本節取代 Step 1–6。⟪ReplyFirst⟫ 已送出並刷新就不重跑。掛鉤未送才執行 `python3 "$S" scroll consume {本窗中心 ACS} [篩選字…] --role discuss --apply`。整段貼上的指令同樣自動送出；指令不在開頭時掛鉤只提醒、不送。首行可連寫 `home`、`find`、中心名或中心 ACS，後文是附言。省略篩選字就送所有啟用中心有改動的檔。

結果有 `ring_todo`＝字已送到、鈴還沒響：同一指令改帶 `--rings only`（不帶篩選字）只響鈴、不再送字。上次中斷沒響到的，下次送出也會補響。

逐筆 SendMessage `rings[]`，依 `files` 轉告錯誤、受阻原因、留在檔上的字（`held`）、補回的塊（`restored`）、各卡的 `notices` 和延後時間（含 `snooze_reason`、`snooze_unparsed`）。最後處理 `chat`，直接回答或用 `/session-send` 逐字轉送。若回的是首頁項目，用 `hub_ledgers.py {中心} task-list` 查 uid，答覆或轉送後跑 `hub_ledgers.py {中心} task-replied {uid}… --quote '原話' --apply`。

| 塊內新增（全半形皆可） | 送出結果 |
|---|---|
| 字 | 原話逐字回覆，保留標題即可 |
| 閱或只留標題 | 看過。整塊消失會補回 |
| `?` | 首行單寫問全文，段前單寫問下一段，接原句問該句，接自己的問題問全文。等答留頁尾，回答排頁首，其他回覆行照常推進。對舊版白話的提問會逐字送出，回報`已送但未登記等答` |
| `@` | 塊內新增的字只有一行延後標記時才延後。單寫等下一輪，有時間依時間，只有理由通常隔天早上九點，不急則三天後早上九點。像 `@ 25:99` 的無效時間沿用預設，回報實際延後到何時 |
| `%` | 行尾、空白或中文接在符號後才算過期。`%PATH%`、`%42` 是一般文字。僅有過期標記時記看過，另有其他行才整段轉送。若同時寫了 `?`，預覽及回報會說`整段以過期轉送，提問不登記等答` |

首頁與搜尋頁辨認`閱``已閱`或只留標題。下方舊卷軸表另列 `y`、可、同意、隱藏、點名與刪塊等手勢。

## Step 1: Bind

$$acs = args[0]\;\mid\;\text{本窗 session-mode}\;state.acs\_session\_id；\;role = state.role\in\{discuss,\,solo\}；\;role{=}develop \to \textbf{ABORT}（\text{開發端不寫也不收卷軸，產出經 plain 進卷軸}）；\;\neg state\wedge\neg args \to \textbf{ABORT}；\;args[1..]=\text{選擇器（Step 2）}$$

## Step 2: Preview

$$\text{FastClear（取代先預覽）}: \text{第一個呼叫就清卷軸}：\texttt{python3 "\$S" scroll consume \{acs\} [\{選擇器\}…] --role \{role\} --brief --fast [--chat-file \{本輪 user turn\}]}；\;\text{之後才分流（Step 4）、送件、響鈴，三者不綁清空}；\;\text{中心卷軸：子卡轉送／響鈴／重排／prod 同步交背景 drainer，回傳帶}\;relay.next\to\text{Bash 背景跑該指令，完成後}\;notify[]\;\text{待送鈴逐筆 SendMessage＋一行轉告}\;line（dead[]\;\text{＝未送達，卷軸已加單位附原話與重送指令）}；\;\text{Step 4 判要送開發端}\to\texttt{scroll forward \{acs\} --turn \{turns\} --apply}\;（\text{當場算鈴}）；\;verdict\text{ 補充改 session-send}；\;fast\_held{=}true\;（\text{全文刪除、標頭錯位／補回、待批 y、選擇器對不到}）\to\text{未送，照下方預覽流程看完再 }\texttt{--apply}$$

$$\texttt{python3 "\$S" scroll consume \{acs\} [\{選擇器\}…] --role \{role\} --brief --auto}\;（\text{dry-run，不寫不清}）\to \text{JSON}\{result,\,reply[],\,ack[],\,carried[],\,kept[],\,broken[],\,preface\_kept,\,pending\_left[],\,segments,\,preview[]\}；\;reply/ack/carried/kept\;\text{皆列單位 id（}ack\text{＝已閱清單，與 }\texttt{scroll unit seen}\text{ 同一出口 ExitOne）}$$

| 想只回 | 下法 | 送哪些單位 |
|---|---|---|
| 某 turn 的某 item | `/session-reply {acs} 389Q1`（`389/Q1` 同；OneIdLaw（D478.1）：畫面每塊只露一個 id，照卷軸標題的編號點名即可；舊塊的六類字母 `389N1`／`389I2` 對不到同號時仍相容反查內部 Q／T／D） | 只 389 的 Q1 |
| 不下指令，直接貼路徑 | 對話框行首貼 `.ai-core/sessions/{acs}/turns/354-ai.plain.md`（`-writer-*.plain.md` 亦收），下面寫回覆（PasteReply） | 只 354 的單位＝對整份 plain 一次回覆：你寫的字＝回覆，沒逐塊回應的塊＝靜默同意（只授權 AI 照建議執行；卷軸上的塊仍只因送出／刪塊離開，SilenceScope） |
| 不下指令，只貼編號 | 依 `chat-template` 貼整行指標，或貼 `{acs}/{turn}/{item}`（PasteId，可多行、可反引號） | 點名 TASKLIST 項目或舊卷軸單位 |
| 只想問、不是回覆 | 該塊任一行是「?」或以「?／？」開頭（AskMark）；或路徑／編號旁加「？」：不下指令貼路徑，或 `/session-reply ? {路徑}`／`/session-reply {路徑} ?`（SelAsk，四種寫法等價） | 整塊＝提問：前後文字都當原話送出；中心卷軸送出即收起（等答中，AskHide i17），答案接上後才 append 到卷軸尾端浮出，一般卡卷軸塊留卷軸；路徑旁只標「？」沒附字＝整份講白話補背景 |

`paste_items[]` 是已查到的 TASKLIST 項目、使用者附言與提問標記。先依回傳的 `tasklist`、`id` 讀該項，再按 Step 4 判斷要回答或送開發。中心首頁的項目若確已回覆，照首頁流程以對應 uid 登記。只有指標時保留原項目。首頁模式回傳 `paste_turns[]` 時，讀取該輪回應附言。

**舊卷軸 `SCROLL.md` 手勢**（`?`、`@`、`%` 放行首。單寫 `@` 或 `%` 也可。帶字時，`@` 後接空白、時間詞或中文，`%` 後接空白或中文）

| 你在塊裡做的 | 意思 | 這塊會怎樣 |
|---|---|---|
| 寫字 | 回覆 | 逐字送出，塊清掉 |
| `?`／`？` | 提問，不算看過 | 送出後等答；中心卷軸先收起，答案接上才浮回 |
| `@`、`@ 明天` | 稍後再看，不回覆也不算看過 | 先拿下，到時再出現。只寫 `@` 等那張卡有新一輪。帶字但認不出時間時先藏一小時，依 `snooze_unparsed` 轉告。同一塊另起一行寫了別的字會照字送出（依 `snooze_off` 轉告）。時間後面同一行接的話會在塊再出現時附在標題下（依 `snooze_note` 轉告） |
| `%`、`% 說明` | 已過期 | 轉告子卡，塊清掉 |
| `閱`／`y`／`可`／`同意` | 看過、同意 | 塊清掉；待批的塊寫 `y`＝你的回覆，照樣送出；但塊內寫了 `y`、這次又把它的路徑加「？」貼來＝先當提問，仍待批 |
| `隱藏` | 拿出卷軸，不算看過 | 不再顯示 |
| 整塊刪掉 | 看過 | 不補回；待批的塊會補回 |
| 沒動、也沒點名 | 還沒看 | 留在卷軸（一般卡：你已回同卡較新一輪時，較舊的未改塊一併算看過；中心卷軸不會） |
| 沒動、但點名（編號、範圍、貼編號、貼路徑） | 看過 | 塊清掉；一次超過 5 塊先列清單給你確認（沒列過清單就帶 `--expect` 不算，會重列）。等答中的塊例外：仍等答；貼路徑附字＝追問，答案已接上則＝回覆。貼路徑附的字一定送出（SaidNeverLost）：塊內已寫 `?` 就併成提問；塊內寫了 `@`／隱藏或整塊刪掉，仍以附的字當回覆 |

$$\text{AnswerInline}: \text{回答}\;\texttt{ask[]}\;\text{提問塊}\to\texttt{scroll answer \{acs\} \{uid\} --from-file \{答案\} --apply}（\text{AskChain：該塊還沒登記等答但塊上有你的「?」行}\to\text{腳本先 consume --apply 只送這塊再答，回傳 chain，不再 not\_asked}；\;\text{ReplyStrip：塊內保留 ? 片段（同段、``` 圍欄算同段）＋你留下的原文，已逐字送出的夾帶回覆清掉，塊尾接「答：」，形態見 hub-plain-template〈第七類〉}；\;\text{答案接在原塊下標「答：」；正本入 ai turn、不另成新單位；你以任一已閱方式表示才清：回覆、刪掉、標閱／y／可／同意、「N 以下閱」口令、靜默同意口令}）；\;\text{編輯中腳本先就地等 60 秒}；\;result{=}queued\to\text{已入佇列，背景補寫}\;\wedge\;\text{Bash 背景跑}\;\texttt{next}\;\text{欄的}\;\texttt{scroll drain \{acs\} --report}\;\wedge\;\text{結束時對話一行轉告}\;line\;（\text{WriteQueueLaw，不受 PathOnlyChatLaw 限制；}\neg\text{手動重跑}\wedge\neg\text{等使用者追問}）；\;\neg\text{另寫新 plain 回答提問塊}$$

> ConsumeFirstLaw（work.L18，入口強制）：使用者本輪下過 /session-reply 卻還沒 consume，`discuss-reply --apply` 回 `result=consume_first`（附 `next` 指令）＝先跑該 consume --fast，再答他附的那句話。

## Step 3: ReplyEdge（§6，腳本判定，模型照 result 分流）

$$result\in\{empty,missing,unchanged,silent,reply,confirm\}\to\text{依 }R_3\text{ 分流；}carried／broken\text{ 腳本自理，模型不重判}$$

## Step 4: Classify（只 discuss；solo 直接執行）

$$\text{Read}(preview) \to \text{session-discuss 行為律 Stage\_D}^1：\begin{cases}\text{能自答} & \to \text{不送開發端，}\texttt{discuss-reply}\text{ 直答（分組見 T4；}ask[]\text{ 必逐塊作答）} \\ \text{需調研／開發／裁決方案} & \to \text{送開發端（Step 5 加}\;\texttt{--to-develop}）\end{cases}；\;\text{涉 T2「要你決定」編號項}\to\texttt{--supplement "verdict: D..=accept …"}（\text{判不出不標}）；\;\text{送開發端時再加}\;\texttt{--supplement "未被反對之建議項視為同意"}$$

$$\text{DiscussDigestLaw}: \text{直答一律}\;\texttt{python3 "\$S" discuss-reply \{acs\} --from-file \{草稿\} [--ask \{ask[]\}] [--flush --flush-reason user\text{-}asked｜apology] --apply}；\;\text{hub（formal／temp）}\wedge ask{=}\varnothing\wedge\neg(\text{⊢ 待裁／待批／推翻／你｜要你決定／要你做｜D 編號｜反問｜不對／有保留（DissentRule）})\wedge\neg\text{結果}\to digested（\text{不寫 turn、不產 plain，入 HUB-DIGEST.ndjson 純內部留檔，本輪 user 半步標 ai\_skipped}）；\;\text{否則照常寫 turn，不附任何摘要字樣（ResultLaw）}；\;\texttt{--flush}\to\text{強制寫}；\;\text{非 hub}\equiv\text{turn-write}$$

## Step 5: Consume

$$\texttt{python3 "\$S" scroll consume \{acs\} [\{選擇器\}…] --role \{role\} [--to-develop] [--supplement S]… [--chat-file \{本輪 user turn\}] [--verbatim-all] --apply} \to turns[]$$

## Step 6: Act

$$role{=}discuss: \text{FourEndRing：}\texttt{--to-develop}\text{／中心轉回子卡}\to\text{consume 當場算鈴，輸出}\;notify[]\;（\text{中心 CLI 送出改由背景 relay 響鈴，}notify[]\;\text{在}\;relay.next\;\text{的 report 裡}）；\;result{=}\text{待送鈴}\to\text{逐筆 SendMessage(send\_to, message)，spawn／resume 腳本已做完，免另跑 /session-notify}；\;\text{AI 判定暫緩（未說完／使用者說先別動）}\to\text{加}\;\texttt{--no-notify}\;\text{只投遞並提示，見 session-discuss}；\;role{=}solo: \text{讀 turns 後直接執行，turn-write --role solo 回白話 turn}$$

## Step 7: T4（PathOnlyChatLaw）

依 `chat-template` 分組，`discuss-reply` 照抄 `t4[]`。卷軸無內容時在 turn 記「卷軸無內容」。HubDirectOut 依 `sessions-contract/references/hub-acs.formula.md` §七。

## 卷軸改壞怎麼重產

| 情境 | 口令 |
|---|---|
| 卷軸被改壞、想照正本重來 | `/session-scroll-update {acs} rebuild`：依 `SCROLL.json` 重產；**你改過的單位原文保留不被蓋掉**（同時記進 `SCROLL-edits.ndjson`），只重產沒動過的單位 |
| 整份刪光後送出 | 不用重產：`/session-reply` 會判 `missing` 自動依正本重產並先問你確認 |

$$\delta(\text{session-reply}) = \text{Bind}(role\in\{discuss,solo\}) \to \texttt{scroll consume}(\text{dry-run}) \to \text{ReplyEdge}(empty\mid missing(\text{含全文刪除})\to\text{重產＋確認}\mid unchanged\mid silent\mid reply\mid confirm(>5\text{ 塊含未改}\to\text{列清單，使用者確認}\to\texttt{--expect n})) \to \text{Classify}(\text{自答}\mid\texttt{--to-develop}) \to \texttt{scroll consume [選擇器] --apply}(\text{writer turn 逐字}\oplus\text{MultiTurn}\oplus\neg\text{卷軸路徑}\oplus\text{送出單位清空}\oplus carried\cup\text{未點名}\;\text{留卷軸}\oplus\text{Preserve}\oplus PendingY\;\text{重列}\oplus\text{AskMark＋AskHide（「？」塊送出即收起，答案接上才浮出）}) \to \text{Act}(\text{觸發語}\to\text{session-notify}) \to \text{T4}$$
