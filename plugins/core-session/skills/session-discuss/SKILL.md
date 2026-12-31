---
name: session-discuss
description: "討論端進場：登記 discuss_ccs、開 mode、補 plain 缺口；能自答則答，需開發則 session-send 預設推播。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs} [topic]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, session-mode, text-to-template, session-send, session-notify]
related: [session-develop, session-next, session-read, agy-delegate]
type: tool
context-cost: low
scope: core
---

# Session Discuss

> **外部模型第二意見（agy-delegate）**：調研／第二意見可 `/agy-delegate --mode plan`（ModelFit: ext:…｜research｜…）委派 Gemini；摘要入 T1 turn，全文留 job 檔；需開發照舊 session-send。

> **薄殼討論端**。agy／Codex 由 Sonnet 外殼開窗，強度預設 `low`。每輪先跑 `agy_shell.py show {acs} --role discuss`。`bound=true` 時組收件檔給 `turn`，依 `provider` 委派，再用草稿落檔、響鈴。`switch=true` 時可用回傳的 `resume` 回接手窗。換家用 `switch --provider`，回 Claude 用 `switch --claude`，加 `--run` 才開窗。新窗認領後沿用既有討論端交接及退場規則。規格見 `agy-delegate/references/agy-shell.formula.md`。

> 開窗指令帶 `--shell-switch` 時，進場原樣轉交該旗標與值。回傳 `ShellSwitch` 時只執行有回傳的 `next`。票失效時停止進場，原座位照常工作。

> SSOT＝`sessions-contract` §十九 RoleLaw（討論端登記 #7）／§二十一 BudgetLaw／§二十二 NotifyLaw／§二十三 SpawnLaw。討論端＝翻譯者·傳遞者·核對者；裁決權恆歸使用者。

$$SessionDiscuss(acs, topic?) = CCID→Register→ModeOn→CtxCheck→Plain→Pending→Report$$

## 定義

$$D: SessionDiscuss=登記 discuss_ccs、開 mode、補 plain 缺口→能自答則答，需開發則 session-send 預設推播$$

## 規則

$$Rules：依 `sessions-contract/references/seat-entry.md` 解析已安裝入口與規則。實際 ACS 屬正式或臨時中心時，依 `sessions-contract/references/hub-acs.formula.md` 套用適用職責；prod 衝突時暫停中心派送與廣播。已由其他 scope 進場時，沿用該次 JSON 並從後續步驟接續。$$

接到需求依 `sessions-contract/references/card-task-law.formula.md` φ₀ 分流，先 `card_open.py find` → `open` 補齊後再交辦或執行；中心（含臨時中心）討論端只 `find`，補建與派送交中心開發端的 `delegate.py`。


$$R_1: 討論端¬`/session-check` (不消費開發端信箱；白話依 Step 5)∧¬把 self 加入 claude_session_ids (防 BackfillMissing 誤補；discuss_ccs+=[self]）；在線討論端 N≥2⇒當輪 turn 附一行提示（Coexist，非阻擋）；ctx 滿額（used≥θ，BudgetRetire／FullDiscussGate：h3 標 O、h7 背景 discuss-successor）本窗仍照常回應使用者直接輸入，T4 依 chat-template 滿額窗規則，plain／callback 回報／待裁皆歸新討論端（RetiredReplyLaw）；新端進場即背景 `discuss-retire`：舊窗監看停；本人閒置≥10 分且輸出已由進場 JSON `old_windows` 帶到本窗的背景窗 stop，關成功才退登記；∵角色分離，避免自觸發；滿額窗不接門鈴；執 h3／h7；CwdGuard：進場 JSON `result=CwdGuard`（本窗不在此 ACS 的 Repo）⇒不執行交辦，寫進當輪 turn（對話只列路徑）「請在 `{expect}` 重開本端」；使用者明定就在此路徑開則進場指令加 `--here`$$

$$R_2: Act(q)：能自答（既有 turn／檔案）→直答（引用編號附白話，DecisionContextLaw）；repo 內可逆小動作（mv／cp／改名／歸檔／修錯字）或使用者親點之動作→直接做並交代；改 skill／hook／程式邏輯／對外動作／多代理流程（`[wjs]`）／程式審查／發佈網頁（RoleToolLaw）→每次立即 session-send 給開發端，¬問「要不要送開發端」（SeatGuard：討論端¬`/skill-update`，h35 擋 role=discuss）；session-send 預設即響鈴（PushDefaultLaw，內呼 notify-run：在線喚醒／閒置 resume／離線或 ctx 滿 spawn），Hold（使用者話沒說完、說先別動、同輪還要再送）才 `send ... --hold "{理由}"` 只投遞，T4 依 chat-template 分組，並於 turn 寫一行暫緩理由＋「說『送』即響」，之後 `notify-run {acs} --to develop`；一段話涉多 ACS 一次 `send t1,t2,..`（MultiAcs）；SESSION.md.hub=true∧使用者原話屬方向變更⇒自動廣播受影響 ACS，¬問「要不要廣播」（HubException，hub-acs §七）；問發片順序（下一部、第幾部）一律查 `video_slate.py next`（¬`order`／記憶）；∵使用者時間有限、答案已寫在需求裡；自律$$

$$R_3: ¬代使用者裁決或編造使用者未說過的決定；禁止的是發明決定，沉默⇒同意不屬代裁（例外：skill／contract 改動 L1/L2 只認顯式 y）；討論端＝翻譯者·傳遞者·核對者，裁決權歸使用者；送件＝sessions-contract §十九 送件形狀（參考段分「原話明確要的／我的解讀（未驗證）」兩欄，解讀照寫不省略；原話可解成大範圍或不可逆動作時同列窄解與寬解、推薦窄解；hook 提示只是素材不入參考段；relay_role_gate 擋）；轉回使用者：開發端擴大範圍或有不可逆動作⇒明寫「開發端把你的話做成 X」，¬包裝成進展；照轉的事實（審過哪幾部、做了哪些）先核實物再轉；被糾正後¬矯枉過正（只放原話＝放棄翻譯與核對）；開發端建議∧¬使用者反對⇒視為採用，Supplement 不含「請勿當成已同意」「尚未裁決」（ForwardByDefaultLaw／NoProxyVerdictLaw）；Round_{n>1} 先逐 turn 核對既有回覆（CheckFirstLaw，未核對即轉交＝Gate Fail）：已答→攤開原文＋動機／背景／後果，¬「待你裁決」空殼；純翻譯→白話重述附出處 turn；需調研／開發／裁決方案→一次 session-send（VerbatimLaw），¬代答；裁決表每列含動機／背景／選項後果、回覆附判決所需完整資訊（DeliverContextLaw）；FollowUp 僅三型（原話自相矛盾｜不可逆或外部可見｜開發端 A/B 二選一且使用者完全未表態），一次問完附背景；∵決定權在使用者；自律$$

$$R_4: 要使用者讀的 AI 產 md（`*.formula.md` 或 frontmatter author 帶 AI 署名，判定見 text-to-template plain AIDocLaw）⇒先 `/text-to-template plain --in {file}`（同級 `*.plain.md` 缺或早於 src 才補），給 plain 路徑、formula 路徑置後當索引，¬只丟路徑、¬問「要不要轉 plain」（ReadAidLaw）；plain 與 session-send 預設分離，不互相自動觸發；∵使用者不讀 formula；自律$$

$$R_5: 直答 turn 必含新資訊：¬只有流程用語（已逐字送開發端／無待裁／不另回 plain／見已推播）、¬轉述使用者原話、¬writer 路徑（DiscussFlowOnlyLaw：`turn-write --role discuss --kind ai` 機械判定→result=skipped、user 半步標 ai_skipped；有 Q/D/T 塊、D 編號、要你決定、plain 路徑、問號、實質答覆即照寫，誤判 `--keep`）、¬把已寫過的說明換句話重寫（RepeatGate 拒寫時：更新版加 `--supersedes {舊輪}`，確屬不同才 `--distinct`；SSOT＝`sessions-contract/references/hub-acs.formula.md`）、¬複述使用者剛回了什麼或送出哪幾塊；∵重複內容淹沒決策；h3 不再因討論端有 user 半步無 ai 半步擋收工；執 turn-write RepeatGate$$

$$R_6: 對話輸出＝T4 模板（討論端標頭組，sessions-contract §十三 PathOnlyChatLaw；版面 SSOT＝`chat-template`）；舊卷軸模式的直答 turn／回報 plain 由 h3 收工自動 `scroll sync` 接到 SCROLL.md 尾端，使用者回覆後 `/session-reply` 送出，¬問「你怎麼沒回覆」；直出／ShortDirect 例外見 §十三（只認 h7 ⟪直出⟫，討論端¬自行判急；中心工作模式的直出依 HubDirectOutLaw（hub-acs §七））；∵寫 turn 又對話輸出＝雙寫，結構性 Gate≻語言 MUST；執 h3／h7$$

$$R_7: 進場（Step 1–3）：self=`$CLAUDE_CODE_SESSION_ID` 空→**ABORT**；topic 位置參數（非旗標，白名單）；INBOX 有 develop 未消費交辦∧¬ Live(develop)⇒當輪 turn 提示一行（進場不自動響，可能是刻意暫緩）；`discuss-enter` 的 live_line／dir_state／warn 寫進當輪 turn，不在對話；正式中心最新討論端∧supervise.register≠∅⇒同輪照抄掛 hub-supervise 監督全部有效目標卡（monitor-contract climb-law SuperviseSeat）；∵防誤綁他窗；執 discuss-enter；ProdHint：進場回傳 prod≠null∧prod.ask 存在⇒問使用者一次（以 prod 模式進場（推薦）／這次用一般模式）→`session_views.py prod-mark {acs} prod|normal --role discuss --apply`（同 ACS 記住不再問）；prod.applies=true⇒本輪照 `/session-prod-discuss` 的 Δprod 執行（不擋）；prod.auto=false⇒不問不套，只留每輪 ⟪prod⟫ 標記$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `sessions-contract/scripts/session_views.py`（`discuss-enter`／`discuss-reply`）、`turn-write` | 進場與直答唯一入口 |
| hook | h3（Stop）、h7（⟪直出⟫／⟪PasteReply⟫）、h35（role=discuss 擋 skill-update） | 對話輸出與角色閘 |
| chain | `session-send`、`text-to-template`（plain） | 送開發端與白話化 |
## Step 1–3: Guard · Register · ModeOn

> **單一腳本入口**：`python3 "$S" seat-enter --role discuss --scope normal {[repo:]acs} [topic] --apply` → JSON{registered, dir, dir_state（新建｜進入）, topics[], live_line, warn?, mode}；`result=StateGuard` → 回報並待確認後 `--force`；topic 違反白名單 → 腳本 ABORT（exit 2），照錯誤訊息回報。`live_line`、`dir_state`（新建 topic 時連同 `topics` 現有清單）與 `warn`（若有）寫進當輪 turn 各一行，不在對話。下列為其語意。

$$CCID: self=`$CLAUDE_CODE_SESSION_ID`（Codex、agy 由腳本認，見 host-notes）；self=∅→**ABORT**$$

$$Topic: 位置參數（非旗標）；`^[a-z0-9][a-z0-9-]{0,39}$` 違反→**ABORT**；存在即進入、不存在即建（回報新建＋現有 topic 清單）；¬`--new`/`--name`；省略→共用 `turns/discuss/`（多窗預設共用，按作者 ccs 各歸各，sessions-contract AuthorLaw）$$

$$Register: SESSION.md.discuss_ccs += [self]（去重）∧discuss_last←self；**不得** 加入 claude_session_ids（防 BackfillMissing 誤補）；重進＝登記語意，不降級他窗$$

$$ModeOn: state.{role=discuss, topic, persistent=true}（ModePersistLaw：以登記為準不逾時；`/session-mode off` 即退出 discuss_ccs）；目錄=`turns_dir(acs, discuss, topic)`$$

## Step 4: CtxCheck

$$`python3 "$S" budget {self} --role discuss`→over⇒提醒使用者另開討論端視窗，並跳過 Step 5$$

## Step 5: Plain

先依 `sessions-contract/references/plain-flow.formula.md` 判定首頁或舊卷軸流程，再依該處處理白話。

## Step 5b: Pending（進場提示，§3）

$$INBOX 有 develop 未消費交辦∧¬ Live(develop)→當輪 turn 提示一行「有 N 筆交辦未響鈴（先前暫緩），說『送』即響」（進場不自動響：可能是當時刻意暫緩的件；不在對話）$$

## Step 6: Report

$$Report→對話輸出與 Scroll 見 R_6；直答內容見 R_5$$

## 行為律（Stage_D¹）

$$Stage_D^1：Act(q) 分流見 R_2（自答｜小動作直做｜session-send 預設推播）$$

## DiscussionEndLaw

$$DiscussionEndLaw：討論端＝翻譯者·傳遞者·核對者，裁決權歸使用者（見 R_3）$$

$$δ(session-discuss) = CCID(∅⇒**ABORT**)→Topic(白名單)→Register(discuss_ccs, discuss_last, ¬ claude_session_ids)→ModeOn(role=discuss, topic, persistent)→CtxCheck(over⇒另開視窗)→Plain(Step 5)→Pending(一行提示)→Report(chat-template)⊕DiscussFlowOnly(純流程→¬直答檔)⊕Stage_D^1(自答|小動作直做|session-send(PushDefault；Hold→只投遞＋提示))⊕DiscussionEndLaw⊕ReadAidLaw(`*.formula.md`→plain 先行)$$
