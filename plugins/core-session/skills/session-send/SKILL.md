---
name: session-send
description: session-send
compatibility: "Claude Code only for ringing the other window (SendMessage doorbell); writing turns into a session inbox works on any host"
desc-omitted: grammar
argument-hint: "[{repo}:]{acs}[,[{repo}:]{acs}...] {message | --file <path>} [--verbatim | --compact] [--notify | --no-notify | --hold <理由>] [--callback] [--handoff]"
layer: 1
blocked-by: [sessions-contract]
blocks: []
references: [session-update, sessions-contract, session-notify]
related: [session-check, session-update, session-current, text-to-template]
type: crud
context-cost: medium
scope: core
---

# Session Send

$$SessionSend = SessionResolve→WriterResolve→Segment→AppendTurn→MarkDirty→IndexUpdate→Notify→Confirm(T4)$$

> **定位**：跨 session 寫入（mailbox 範式，業界慣例：queue/append-only + inbox marker，非同步喚醒非打斷）。C₆'（定址）：以 **AIC session_id** 定址目標，非 CC id（多 CC 可續接同一 AIC，見裁決 1 N:1）。
## 定義

$$D: SessionSend=使用者唯一「寫入 turn」正式入口：訊息（文字／`--file`）逐字寫入 Target ACS 信箱→標髒→預設推播；入口統一律（I8 B 案）：心智模型 send=寫、check=開關＋讀；手動建檔＋補 marker＝internal/debug only（contract §十二）$$

## 規則

$$R_1: 原話段落逐字完整（VerbatimLaw）：Message=Header（來源 ACS／CC＋「使用者原話逐字」標記，T3 併入檔頭 `⟨{src}|{mode}|seg j/m⟩`）⌢ content⌢[`---`⌢Supplement]；Supplement 獨立置後（discuss：`## 我和使用者討論如下（參考）`、develop：`## {writer_id} 補充`），¬插入原話段落間；¬改寫／精簡／併入摘要／省略；使用者免每次聲明「請完整原封不動轉發」，content 為使用者原話即自動適用；Header 必含「使用者以 /session-send 明確交辦」 (CommissionedHeaderLaw)；∵訊息語意保真＝匯流排可信度；執 `session-send`$$

$$R_2: 定址（Step 1–2）：args[0]=t_1,t_2,..（逗號、各自可帶 `{repo}:`、去重保序）→∀ t_i 各跑 Step 1–6（同一份段檔），單一 t_i ABORT（不存在／已封存）只記該筆錯誤、其餘照送；多重命中待選不得用於多 ACS；`{repo}:`⇒`$AI_CORE_REPOS_DIR/{repo}/.ai-core/sessions/`；精準匹配 `SESSION.md`≻session-find fallback（唯一命中採用、多重列候選、0 命中 ABORT）；writer_id=使用者指定（`--as`）≻`session-current()` 綁定之 AIC session≻`main（unbound）`；∵寫錯信箱無法回收；執 session_views.py$$

$$R_3: append-only：¬改寫／刪除／覆蓋他人已寫 turn（含他人尚未消費的 dirty turn）；每個 t_i 只寫其信箱，¬擴散到 Target 清單外；¬turn-claim 鎖；¬解析 `~/.claude/projects/**/*.jsonl`（CC 原始層）；標髒＝append 一行 `INBOX.marker` 並讀回末行驗證，補登後仍無則報錯、¬回「已推播」（MarkerVerifyLaw）；∵append-only 已足夠、鎖為過度設計；Projection 單向；執 turn-write$$

$$R_4: 預設推播（PushDefaultLaw）：∅→notify (∀ role≠solo,∀ ACS；solo 不響鈴)；`--no-notify`∨`--hold "{理由}"` 僅限 AI 判定應暫緩（內容不完整、使用者說先別動／還沒講完），寫明理由並提示使用者，T4 列「已投遞：」；`--ring／--no-ring` 已 deprecated；響鈴只經 chain `session-notify`（一次 send 每 ACS 只響一次），¬自行內嵌門鈴 SendMessage；內容恆走檔；RingLedger（h3 H3-RINGDEFAULT）：send 自動入帳 `ring-pending-{ccs}.json`，收工缺 notify 稽核擋一次；Callback：hub_kind(src)≠∅⇒一律註冊（無關閉旗標）、一般 ACS 須 `--callback`；結案 `due`→`fire` 回報寫回 src 信箱 `writer-callback-{Target}` 並喚醒 src 討論端；HandoffMark／XCardLaw：src 為中心而 Owner(T)≠src∨`--handoff`⇒首段加「移交自 {src}→擁有中心 {owner}」、回報只回 owner；近 72h 送件鏈連到第三張卡只提示 `xcard_hint` 不擋；`text-to-template plain` 與 send 預設分離；∵漏鈴＝對方不知有件；省高階模型輪詢、防上下文汙染；執 h3／h20；SendMessage 回 `No agent is named`⇒`notify-name` 取即時名重送一次$$

$$R_5: 預設直接寫入送出：¬送出前展示草稿等審稿，除非使用者該次明說「先給我看」（R7-28）；Send 前比對待轉發內容與本 ACS 近期使用者已裁決之規則，矛盾⇒¬原樣送出，於 Supplement 攤開矛盾待確認（SelfConsistencyCheck）；session-send＝使用者說完後的送出動作，¬需再次同意（ForwardByDefaultLaw）；∵使用者時間有限；自律$$

$$R_6: Supplement 規格（DiscussionEndLaw，≤3 行）：末尾含「未被反對之建議項視為同意」，¬含「請勿當成已同意」「尚未裁決」；沉默⇒同意不屬代裁（禁止的是發明決定），例外 skill／contract 改動 L1/L2 只認顯式 y，補充行禁寫「未反對即同意」；本輪涉 T2「要你決定」編號項⇒最後一段附 `+ verdict: D133.1=accept D133.2=modify …`（accept／silent／modify／reject／clarify，判不出不標）；∵討論端是翻譯者非裁決者；自律$$

$$R_7: T4 依 `chat-template`，逐行照抄收件卡的 `t4[]`（多 ACS 同組並列，錯誤筆寫 turn 不進對話；ABORT 原因完整回報；已投遞附一行暫緩理由），¬在 Confirm 與本文明列的提示行之外輸出任何對話內容（含訊息摘要、分析、送鈴結果）；本 CC 未綁定 ACS（writer_id=`main（unbound）`）時 Confirm 後追加一行「本對話未綁定 ACS…需要時 /session-mode on {acs-id}」，¬自動執行 session-mode on（UnboundHint）；∵內容已在檔，對話不雙寫；執 h3／h7$$

> 逐案禁令與出處＝`resources/ledgers/cases.ndjson`。

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 腳本 | `sessions-contract/scripts/session_views.py`（send）、`callbacks.py` | 寫信箱＋INBOX.marker＋索引 |
| chain | `session-notify` | 響鈴唯一路徑 |
| hook | h20（PostToolUse notify-record）、h3（消費 INBOX） | 門鈴記錄與消費 |
| 契約 | `sessions-contract` §十一 WriterLaw、§十二 InboxMarkerLaw、§十六 SendFidelityLaw | SSOT |
| 帳 | `resources/ledgers/cases.ndjson`、`{Target}/CALLBACKS.json` | 案例／回報登記簿 |

## Step 1: SessionResolve

$$Target t_i→精準匹配≻session-find fallback；不存在／已封存→**ABORT**（R_2）$$

## Step 2: WriterResolve

$$writer_id←`--as`≻`session-current()`≻`main（unbound）`（R_2）$$

## Step 3: AppendTurn

> **StrongRef**：What＝T3_j 單段 turn 檔結構（檔頭／`>` 原話／`+` 補充）與 mode 三態（--verbatim／預設／--compact）定義／When＝Step 3 AppendTurn 寫每段 turn 檔時／**MUST** 讀取 `references/t3-segment.template.md` 並依之組檔。

$$AtomizeGate: ∃ seg_j, |seg_j| > 4000 (`--atomize-limit`)⇒**ABORT**（session_views send 擋；`--long-ok` 才放行）→`python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/turn_atomize.py {檔} --apply --acs {Target} [--bind {task}]`：依影片編號＞標題＞編號條列＞段落逐字切 m 段（跨片規則獨立段）＋索引 turn；`--bind` 每段建 pending item `src={acs}/{turn}/W{n}`$$

$$旗標判定=`python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py notify-flag [--notify|--no-notify|--ring|--no-ring] --role {state.role}`→{notify, source, deprecated_hint}; deprecated_hint≠null→T4 後追加一行提示；一次 send 的 m 檔只響一次（每 ACS 一次）$$

$$Register（Step 3 寫檔後、Notify 前；一次 send 只註冊一筆，writer_turn=path_1）=`python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/callbacks.py register {Target} --from {src} --writer-turn {path₁} [--auto] --apply`；¬`--callback`→加 `--auto`（腳本依 hub_kind(src) 判定，非中心→skip）$$

> 腳本化：Step 3–6 一次完成 → `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" send {t1[,t2..]} --role {state.role} --writer {writer_id} --from-file {段1} [--from-file {段2}..] [--to develop|discuss] [--hold "{理由}" | --notify] [--callback] [--handoff] --apply`。逐 ACS：各段原子取號寫檔（INBOX.marker 讀回驗證＋SESSIONLIST＋SESSION.md）→ CallbackLaw 註冊（中心來源恆註冊、writer 非 ACS 略過）→ 預設響鈴（內部 `notify-run`，各自 Dedup／.notify.lock／稽核；多 ACS 新開窗數 ≤ `spawn.max_parallel`，超出者只投遞並註明，resume 不計）→ RingLedger 入帳。任一 `status=錯誤` → exit 1（逐筆核對 paths，¬整批重送）；stdout＝**單一 JSON 陣列**，每 ACS 一筆 `{acs, paths[], t4[], status: 已推播｜已投遞｜錯誤｜dry-run, notify{result, send_to, message, record_cmd}, callback, held?, handoff?, xcard_hint?, error?}`；預設 dry-run。
> **模型只做一件事**：陣列中 `notify.result=待送鈴` 者**逐筆** `SendMessage(to=send_to, message=message)`（同名窗撞號時 `send_to` 已是 `uds:{socket}`，照填；SendMessage 為模型工具，腳本無法代送；h20 PostToolUse 自動 notify-record，`record_cmd` 僅備援）；resume／spawn 已由腳本做完。禁因解析失敗重跑 `send`（會重複寫檔）。舊式單 ACS `turn-write {Target} --kind writer ...` 仍可用（亦接受逗號多 ACS，只寫檔＋入帳，響鈴另跑 `notify-run`）。

## Step 4: MarkDirty

$$∀ j: Append(`sessions/{Target}/INBOX.marker`, `{timestamp}\t{writer_id}\t {relpath_j}\n`)，relpath_j = 相對 SessionDir 的路徑（split→turns/discuss/{index}-writer-…，舊→turns/…）$$

## Step 5: IndexUpdate

$$append {index_j,writer_id,path,created}→SESSIONLIST.json, turn_count=n+m（R_3）$$

## Step 6: Notify → Confirm（T4）

依 R_7 輸出 T4。背景 job 同格式。

$$δ(session-send) = MultiAcs(t_1,t_2,.. 逐一) ∘ SessionResolve({repo}:acs→精準→fallback:session-find→**ABORT**)→WriterResolve(顯式 | session-current 綁定 | unbound)→SelfConsistencyCheck(矛盾→標記待確認)→Segment(T3:自然段｜引號回饋 一段一檔)→AppendTurn(VerbatimLaw(`>`)⊕`+`補充[≤3行；未反對即同意句]⊕CommissionedHeader→`inbox_dir(Target)/{n:03d}-writer-{src}.md`，mode∈{`--verbatim`,預設,`--compact`}，append-only)→MarkDirty(INBOX.marker 相對路徑→讀回驗證末行)→IndexUpdate(SESSIONLIST.json)→Notify(PushDefault=notify|`--hold 理由`→只投遞；`--ring/--no-ring` deprecated 別名→chain session-notify)→Confirm(T4 依 chat-template)→UnboundHint(~∃ACS 綁定→追加一行提示)；DiscussionEndLaw(ForwardByDefault∧~Blocking Phrase)∧NotifyLaw(響鈴唯一定義點=session-notify，內容恆走檔)∧SelfContained(⊥text-to-template plain 自動觸發)$$
