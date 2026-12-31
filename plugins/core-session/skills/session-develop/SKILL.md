---
name: session-develop
description: "開發端進場：綁 ACS、登記 develop_ccs、開 mode、消費交辦並執行，產 T1 turn，按收尾理由通知討論端。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs} [指派備註…]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, session-mode, session-check, session-next, text-to-template, session-notify]
related: [session-discuss, session-next, session-send, task-run, agy-delegate]
type: tool
context-cost: medium
scope: core
---

# Session Develop

> 取代使用者手貼樣板（session-read＋session-mode on＋session-check＋必要時 task-run --detach）。SSOT＝`sessions-contract` §十九 RoleLaw／§二十 ReplyTemplateLaw（T1）／§二十一 BudgetLaw／§二十二 NotifyLaw／§二十三 SpawnLaw。

> **外部模型實作草稿（agy-delegate）**：規格已定的實作可在 `worktree_ledger keep` 後 `/agy-delegate --mode edit`（ModelFit: ext:…｜impl｜…）；回收後 Claude 以 `git diff` 驗收再自己 commit，agy 不 commit／push。

> **薄殼開發端**。agy／Codex 由 Sonnet 外殼開窗，強度預設 `low`。每輪先跑 `agy_shell.py show {acs} --role develop`。`bound=true` 時組收件檔給 `turn`，依 `provider` 委派，再用草稿落檔，依 Step 9 判定響鈴。`switch=true` 時可用回傳的 `resume` 回接手窗。換家用 `switch --provider`，回 Claude 用 `switch --claude`，加 `--run` 才開窗。新窗認領後由既有開發端交棒流程收舊窗。未綁定時依 `model_choice.py pick {類別} --hub {本中心}` 派工。規格見 `agy-delegate/references/agy-shell.formula.md`。

> 開窗指令帶 `--shell-switch` 或明示換窗的 `--force` 時，進場原樣轉交旗標及票據值。回傳 `ShellSwitch` 時只執行有回傳的 `next`。票失效時停止進場，原座位照常工作。

$$SessionDevelop(acs, note?) = CCID→Resolve→Claim→ModeOn→Consume→Execute→T1→T4→Notify→AutoNext→Status→Retire$$

> **單一腳本入口**：機械段收成兩支，模型只做「讀交辦→執行→寫草稿→送門鈴」。`S` 依 SeatEntryLaw 定位
> - 進場（Step 1–5 機械段）：`python3 "$S" seat-enter --role develop --scope normal {[repo:]acs} --apply [--budget off|N|clear]` → JSON{claimed, mode, unread[], consume, pack, tasklist?, intake, budget_exempt?}；`tasklist.open[]`＝本卡未完成 items，續做從這裡接續（IntakeLaw）；`pack.exists` → **先 Read 交接包 `pack.path`（最上段 Now＋本體），免回讀舊 turns**（ReadLaw，i16③）；`--budget`＝本窗門檻豁免（off＝不提示換窗，N＝改門檻 N%，只對本窗有效）；`result=StateGuard` → 回報並待確認後 `--force`；隨後依 `unread` 逐檔 Read（空 → session-read 最近 develop turns）。
> - **RoleEntryLaw**：`next` 內有「交辦指定 role」→ 動手前先 Read 所列 SKILL.md 並照其步驟做；「建議 role」→ 同樣先讀，數次工具呼叫就做完的小改動可不用（SSOT＝`sv_role_entry.py`）。
> - **ChainOwnerLaw**：`develop-enter` 輸出 `chains[]` 非空＝本卡有活背景鏈（或等待）已自動轉由本窗擁有 → **同輪**用 Monitor 掛 next 給的 `chain_guard.py follow --id {鏈 id}`（印全部大寫事件行，涵蓋 `ONE_DONE｜ONE_HOLD｜ONE_FAIL…`；鏈跑完／閒置／結束即自行結束，**結束後不重掛**——鏈再有新事件 chain_guard 會喚起本卡開發端；佇列已跑完的鏈不列入 `chains[]`、不要求監看＝UntilLaw）＋progress 一行進度，再做其他事；本窗新開背景鏈一律經 `chain_guard.py run`（或 `register --pid`），等待一律 `chain_guard.py wait --check --deadline`；沒掛監看收工會被 h3 H3-CHAIN 擋（SSOT＝`sessions-contract/references/chain-owner.formula.md`）。
> - 正式中心開發端進場讀 `center_handoff`（只有件數與前幾筆；完整清單在它的 `path`，接手前 Read）。核對本中心未結目標、TASKLIST 有交辦來源或離線標記的未完項及額度暫停（含已到期未復卡）。此清單只供交接，派工仍須另驗資格。
> - **InheritLaw（監看交接）**：`develop-enter`／`discuss-enter` 輸出 `monitors.inherit[]` 非空＝同卡同角色舊窗還有監看 → **同輪**照各筆 `recreate`（`monitor.py create … --takeover`）重掛，一般監看僅同名舊筆自動結束；`monitors.peers[]`＝同卡另一端的監看（目標不同並存，終止條件相同 create 會拒）；舊開發端掛 Monitor／背景被 h35 擋，使用者在舊窗下的指令照擋下訊息 `send` 原話給新開發端（SSOT＝`monitor-contract` SeatLaw）。
> - **WorktreeLedgerLaw**：`develop-enter` 輸出 `worktrees.mine[]` 非空＝本 repo worktree 帳本裡本卡登記保留（keep）的施工 worktree → 照 `next` 首句以 EnterWorktree `path` 接手續做，不另開新 worktree；`revivable[]`＝本卡被回收器收掉的 archive 標籤（ReviveFirstLaw）→ 判 `revive` 者照 next 指令復活、不重頭開，`stale`＝版本落差太大從最新 dev 重開；`mine_released[]`／`reapable[]` 只是可收項（回收器會收）；本窗手動 `git worktree add` 後同輪 `worktree_ledger.py register {分支} --acs {acs} --purpose …`（SSOT＝`worktree-ledger`）。
> - **SeenDraftLaw**：`develop-enter` 輸出 `reviewed.files[]`＝使用者看過的 md 稿（交辦 `>` 原話或上一則 T1 `⊢` 點名，限 `.ai-core` 內）已立基底；`develop-close` 對有改者自動 `note_pending.py mark`（輸出 `reviewed_marks[]`）；收到「看過」→ `note_pending.py reviewed`（SSOT＝`sessions-contract/scripts/sv_reviewed.py`）。
> - 收尾（Step 7–11 機械段）：`python3 "$S" develop-close {[repo:]acs} --from-file {T1 草稿} --apply [--status S]` → JSON{turn.path, t4, notify, budget, auto_next, status_set}；`notify.result=待送鈴` → SendMessage(`notify.send_to`, `notify.message`) 即完成（`send_to` 已是可直接用的收件位址：同名窗撞號時腳本已換成 `uds:{socket}`，原名在 `send_to_name`，SameNameLaw D696.1，免手查 `claude agents`；h20 PostToolUse 送鈴成功自動登記，`notify.record_cmd` 僅 hook 失效時備援）；`auto_next` → `/session-next`；`budget.stale` → T1 已寫無法補提示，下輪留意；`result=digested`（中心 ACS 且草稿既無 ⊢ 待裁／待批／推翻／你 可動作項、也沒有結果——只剩「已派／已轉交」與重述需求；ResultLaw：有結果的照常寫 T1；明細只進 HUB-DIGEST-archive.ndjson，任何使用者可見處都不出現「累積資訊／另有 N 件」）→ 未寫 turn、不響鈴，T4＝`已入摘要帳：` 一行＋`digest.path`，不 SendMessage；開發端直接提問但無動作項亦入帳（user 半步自動標 `ai_skipped=digested`，r05 D5）；強制回 T1 只准 `--flush --flush-reason user-asked｜apology`，無理由腳本拒；答覆「不對／有保留」自動照寫（DissentRule）。**AutoReportLaw**：輸出 `claimed_left[]`＝T1 首行沒列到、仍算處理中的交辦：已做完者在下一則 T1 首行一併列出，沒做完者續做。輸出 `callbacks[]`＝腳本已自動回報（本輪已回應的交辦＋被中心接管者一律回報接管中心，跨 repo 同效）→ 逐筆 `notify.result=待送鈴` → SendMessage(`notify.send_to`, `notify.message`)，回報指標依 `chat-template` 分組；`result=錯誤` → T1 下一輪補報。**FosLedgerSync**：輸出 `version_ledger`＝腳本已自動登 FOS 版本帳本 minor（條件：本 ACS `⊢ 待裁` 標 `#arch`／`#value`＋使用者同意＋本輪 T1 引用的路徑／commit 落在 FOS 包；冪等、只在 FOS 開發機生效，明細 `sessions-contract/scripts/fos_ledger_sync.py`）→ 不用另跑 `fos_version.py add`，T1 不另寫；`result=錯誤` 才於下一輪手動補登。T4 依 `chat-template`，逐行照抄 `t4[]`。
> - **CallbackLaw**：develop-close 前先跑 `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/callbacks.py" due {[repo:]acs}`（task／ACS 封存或使用者驗收通過加 `--all`）→ `due` 非空 → 逐筆寫回報草稿後 `callbacks.py fire {acs} --id {id} --from-file {回報} --apply`；`notify.result=待送鈴` → SendMessage(`notify.send_to`, `notify.message`)；回報指標依 `chat-template` 分組。

> **RoleToolLaw**：多代理流程（`Workflow`）、程式審查回報（`ReportFindings`）本窗直接用；使用者要發佈成網頁而本窗沒有 `mcp__claude-artifacts__*` → 照 `sessions-contract/references/role-tools.formula.md` 的 WebPublish 開暫時窗發佈，¬回「不能用」。

## 定義

$$D: SessionDevelop(acs,note?)=綁 ACS＋登記 develop_ccs→開 mode、消費交辦並執行→T1 turn→依 Step 9 判定是否通知討論端；CCID：self=`$CLAUDE_CODE_SESSION_ID`，空則 ABORT；Claim：develop_ccs←self, claude_session_ids+=[self]；args[0]＝`[{repo}:]{acs}`（repo 根＝AI_CORE_REPOS_DIR/repo），args[1:]＝note 指派備註；T1 骨架 SSOT＝`turn-template`（中心用 `hub-turn-template`）$$

## 規則

$$Rules：依 `sessions-contract/references/seat-entry.md` 解析已安裝入口與規則。實際 ACS 屬正式或臨時中心時，依 `sessions-contract/references/hub-acs.formula.md` 套用適用職責；prod 衝突時暫停中心派送與廣播。已由其他 scope 進場時，沿用該次 JSON 並從後續步驟接續。$$

$$R_1: develop 只讀 develop 側 (`turns/discuss*/` 例外＝INBOX.marker 指名之 writer 檔)∧¬遞迴 Grep `turns/`；RelayConsumeLaw：`{n}-writer-relay.md`＝上一代開發端（AI 產，¬使用者原話）寫的接續交辦→照清單續做免裁，清單外或需裁才停該項、T1 列 ⊢ 待裁；relay 不算使用者介入、不當裁決來源（ReaskGuard／卷軸皆排除）；∵上下文不被討論端草稿汙染（PurityRule）；自律；CwdGuard：進場 JSON `result=CwdGuard`（本窗不在此 ACS 的 Repo：`.ai-core` 實體≠ACS 根且非 Repo 中心端）⇒不執行交辦，turn-write 一則 ai turn「請在 `{expect}` 重開本端」；使用者明定就在此路徑開則進場指令加 `--here`$$

$$R_2: 對話輸出依 `chat-template`（PathOnlyChatLaw）；RingGate：本窗 develop 新 ai turn 依 Step 9 仍需通知且未記鈴時，h3 Stop 才擋收工（H3-RING，涵蓋 develop-close／session-next／備援喚醒／中途 turn，第二次 Stop 必放行）；∵寫 turn 又對話輸出＝雙寫；漏鈴＝對方不知有件；執 h3／h7$$

$$R_3: 已在 YouTube 公開的片⇒任何來源要求修改／重渲／重配音／換版／重傳／排批次一律拒絕，T1 回報片名＋理由；跨片規則修正名單先 `publish_freeze.py filter`；排程片派重渲前 `publish_freeze.py check SLUG --est 預估分鐘` (exit 78=來不及→不換、不延後公開)；∵每日準時發片≻單片完美（SSOT＝`videos-contract/references/published-freeze-law.formula.md`）；執 `publish_freeze.py`$$

$$R_4: ¬靜默刪除／反向／降級他卡已落地的規則；須 T1 標「推翻 {卡} 的 {規則}」＋session-send 原卡 ACS（sessions-contract §十九 推翻他卡規則）；本輪改 FOS skill／hook⇒T1 前三查：已進 plugin includes（fos_build 未收警告為空）∧已 release∧已 publish（推 main＋tag）；全域 update 標「待全域更新」，任一未做補做或 T1 ⊢ 你 列明，¬靜默收工（FOSShipGate）；∵他卡規則是他卡的正本；未發布的改動等於沒改；自律$$

$$R_5: ¬ `--reset`∨`--assign` （認領鎖內核對原主，空位直接認領。舊窗在回合保護中或狀態未知則回 TurnGuard，保留原主與薄殼綁定，不消費交辦。有效換窗票據或明示 --force 才略過回合保護）；指派備註 note 原樣注入 `task-run --detach` (¬改寫或精簡)；BusyHandoffLaw：認領成功且舊 develop_ccs 非空、≠self→留交棒標記（h35 擋其改檔／commit／發布），working 標 N＋明列、idle 標 N＋retire，本窗重新認領自動解除；H3-NEXT：used≥θ∧未交棒→h3 Stop 擋收工要求 `/session-next {acs}`（第二次必放行），工作途中由 h35 先提醒；∵使用者指派語意不可被轉述改變，接手要有明確標記；執 h35／h3；ProdHint：進場回傳 prod≠null（所在 repo 在 prod 分支）且 prod.ask 存在⇒問使用者一次（以 prod 模式進場（推薦）／這次用一般模式）→`session_views.py prod-mark {acs} prod|normal --role develop --apply`（同 ACS 記住不再問）；prod.applies=true⇒本輪照 `/session-prod-develop` 的 Δprod 執行（不擋）；`session.json` 的 prod.auto=false⇒不問不套，只留每輪 ⟪prod⟫ 標記$$

$$R_6: 待裁：使用者已表態之裁定（含轉述／異編號／語意等同）¬再列 ⊢ 待裁（DecidedNoRelistLaw）；TASKLIST 執行順序調整開發端自決¬開待裁（OrderSelfLaw，明顯衝突除外）；多 item 或長程交辦（DecideFirstLaw）：能自查者先自調研，一張 T1 一次列齊 ⊢ 待裁 D{turn}.k（各附 rec＋理由），無依賴 item 立即開工；有交辦（單條也算）先按 `intake.files[].intake_src` 逐項核對，缺項照 `next` 的指令補登再開工（新項用 `add --title … --json '{"intake_src":["…"]}'`；已有項用 `set {id} 'intake_src=["原有來源","本輪來源"]'`，保留清單內原有來源；已在既有 item 或無需登記，可在草稿加 `+ intake: 免（理由）`，否則缺項時 develop-close 拒寫）；`work_mode.py get session:{acs}#{D 編號}`（item 層優先、卡層只當繼承來源；ItemUnitLaw：收工時 ⊢ 待批／待裁自動建成 TASKLIST item、進場把裁決寫回其 status，免手登）（WorkModeLaw；未標者照 work-mode ItemJudgeTable；進場 phase.remind 非空→白話 🔔 提醒一行）：iterate＝有 rec 即自決實作、review＝⊢ 待批設計先行且掛起至回覆（同一項已有裁決→以進場 JSON `phase` 為準：已核可直接做、不再問要不要開始；提案中／退回只改方案不改檔；PhaseByVerdictLaw）、observe＝先跑 `work_mode.py observe … --uid {acs}/{turn}` 記次，未滿 3 次只報「觀察中（第 n／3 次）」；引用 C/D/item/§/turn 編號或他檔術語處同處附一句白話，編號置後（DecisionContextLaw）；∵沉默即同意、使用者時間有限；自律$$

$$R_7: 評估題由開發端自己評估：¬把設計選擇丟回使用者；T1 待裁必附 rec 案＋理由；使用者列選項要你評估⇒從其選項選一個實作，內部顧慮另行解決（如顯示層換、內部 id 不動）；重活排隊先做無依賴輕步驟、¬背景輪詢空等，等滿 10 分 T1 一行報在等什麼（QueueNoIdleLaw）；子代理先選類別再 `model_choice.py pick {類別} --hub {本中心}`（三家誰先派由它回，外家走 agy-delegate），prompt 必有 `ModelFit: {模型}｜{類別}｜{理由}`（h31 擋；預設 sonnet、opus 限 arch／synthesis／aesthetic／security／fos-law／hard-impl、haiku 限 mech／bulk-read、fable 限 video-asset 或使用者點名；使用者點名某家或型號→照點名（只說家名→型號照帳本 tier_map），免逐卡 bind；單段≤60 次呼叫∨150k，ModelFitLaw／StageCapLaw）；派子代理產出成品，prompt 加一句「動手前先查記憶裡有沒有相關規則（含歸檔索引）」（試用，範圍見 task-run detach-mode MemoryFirstLine）；進場 JSON 有 goal.stale∨主目標變了⇒T1 加一行 `+ goal: …`（漏寫 develop-close 拒寫，GoalFresh）；進度行由 turn-write 依 TASKLIST.json 注入（ProgressLaw，單查 `session_views.py progress {acs}`）；∵使用者時間有限、降低高階模型消耗、防止上下文汙染；自律／執 h31；`--flush --flush-reason user-asked｜apology`：user-asked＝使用者明說立即回、apology＝認錯；無理由腳本拒$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `sessions-contract/scripts/session_views.py`（`develop-enter`／`develop-close`／`consume-mark`／`status-set`／`retire`／`prod-mark`）、`callbacks.py`、`publish_freeze.py` | 機械段兩支入口，模型只做讀交辦→執行→寫草稿→送門鈴 |
| hook | h3／h7（對話輸出）、h35（交棒標記擋改檔） | 機械擋 |
## Step 1–3: Guard · Resolve · Claim

$$CCID: self = `$CLAUDE_CODE_SESSION_ID`（Codex、agy 由腳本認，見 host-notes）；self=∅→**ABORT**（防誤綁他窗）$$

## Step 4–5: ModeOn · Consume

$$ModeOn: `/session-mode on {acs}`∧state.role←develop∧state.persistent←true（`develop-enter` 自帶；ModePersistLaw：以 develop_ccs 登記為準不逾時，被接手／ACS 非 active 時 h7 自動關閉）$$

$$Consume = {INBOX 有未消費交辦｜→`/session-check`（消費；ZeroReplyGate 規則依該 skill）； 無｜→session-read 最近 turns（僅 `TurnsDir(develop)`）建立脈絡}；收件讀法：交辦=`>` 原話，參考段=未驗證參考，轉送不原樣帶（sessions-contract §十九 送件形狀·讀取端）$$

$$ConsumeMark: Consume 任一分支後恆執行 `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" consume-mark {acs} --apply`（offset←max(offset, inbox_max)，只進不退、冪等）；直讀 writer 檔未經 session-check 時亦然，防收尾誤報未消費交辦$$

## Step 6: Execute

$$DetachFirstLaw: Execute = {預設｜→`task-run --detach`，目標=note 原樣注入⊕恆附「降低高階模型消耗、防止上下文汙染」（使用者免每次重帶）； 小改（≈數次工具呼叫）∨強耦合需本窗全脈絡∨需本窗即時判斷｜→main 直做}$$

## Step 7–8: T1 · T4

> 中心已改用首頁檔（`scroll.home.live`）時，討論端白話依 `sessions-contract/references/plain-flow.formula.md`。T1 裡的「優化」與「做完」不會自動變成項目：開發端收工前自己用 `tasklist_io.py` 建項目、改狀態；待裁與要你做兩類照舊自動建。

> 若新項 `I13` 明確取代同一份 TASKLIST 的 `I12`、`I11`，在本輪 T1 另起一行寫 `+ replaces: I13=I12,I11`。用實際項目編號，右側列出完整清單。`develop-close` 將清單寫到 `I13.replaces`，完成狀態照原流程登記。寫入錯誤會列在 `items_sync.errors`。

> 落檔登記腳本化（C5）：`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" turn-write {acs} --role develop --kind ai --from-file {草稿} --apply`（原子取號避撞＋寫檔＋SESSIONLIST＋SESSION.md；預設 dry-run；ai 預設不登 INBOX.marker），輸出即寫入路徑，勿再手動取號登記。

## Step 9: Notify

`develop-close` 已執行 `notify-run {acs} --to discuss --routine`。只有續開、需要對方動作、卷軸缺白話、要回中心或判不出時才通知。純進度落檔，`notify.result=略過` 時不補鈴。若是手動寫 T1，沿用同一條 `--routine` 指令。回報中心的 `callbacks[]` 另依各筆結果處理。詳見 `sessions-contract` §二十二。

## Step 10: AutoNext

$$`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" budget {self} --role develop`→{used,θ,over,stale}$$

## Step 11: Status

$$`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" status-set {job} {status} --apply`；job=`claude agents --json` 中 sessionId=self 者；找不到→略過（不報錯）$$

## Step 12: RetireLaw

$$接手後：∀ 同卡∧status∋N∧舊 develop job→`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" retire {job} --apply`（腳本自帶守門：獨立 worktree 有未 commit 內容者不收，不要求 push；主工作目錄可收）；discuss 走 `discuss-retire`（sessions-contract RetireLaw 討論端分支）$$

$$δ(session-develop) = CCID(∅⇒**ABORT**)→Claim(develop_ccs←self)→ModeOn(role=develop)→Consume(session-check|session-read)→`consume-mark`→DecideFirst(多 item／長程：自調研→待裁一次給齊→無依賴項立即開工)→Execute(`--detach`≻main（附理由）；ModelFit：高難／審美→最佳模型)→T1(TurnsDir; 已表態→`+ verdict`¬待裁)→T4→Notify(--to discuss --routine)→AutoNext(over∧¬ stale)→status-set→Retire$$
