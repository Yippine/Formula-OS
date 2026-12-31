---
name: session-notify
description: "通知對端：Live 未滿送門鈴；離線可接續則 resume 舊端，否則 spawn 並退役舊端；10 分鐘去重，--verify 補查。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs}[,{[repo:]acs}...] [--to develop|discuss] [--verify] [--force]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, session-send, session-discuss, session-develop, session-next, text-to-template]
related: [session-check, session-mode]
type: tool
context-cost: low
scope: core
---

# Session Notify
## 定義
> SSOT＝`sessions-contract` §二十二 NotifyLaw。**唯一響鈴定義點**：session-send／discuss／develop(Step 9)／next(Step 7) 一律 chain 本 skill，不得各自內嵌門鈴。內容恆走檔，門鈴只喚醒。

$$SessionNotify(acs, r?) = Resolve→Live→Plan→Act→Record→Confirm；`--verify`→Verify→Act$$
## 規則
$$MultiAcsLaw: acs=t_1,t_2,.. (逗號、可帶 `repo:`、去重保序)→`notify-run` 逐一執行（各自 Dedup／`.notify.lock`／稽核，互不影響）→stdout=**單一 JSON 陣列**（每 ACS 一筆，含 target_arg）；新開窗（spawn）累計≥spawn.max_parallel→其後會 spawn 者改 action=hold、result=「已投遞：…達上限」（resume 不計）；單一 ACS 仍回單一物件（相容）；¬逐個重跑 `/session-notify` (一次 `notify-run t1,t2,..`，陣列逐筆處理即可)$$

> 機械判斷全在腳本：`S=${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py`。`SendMessage`／`ListAgents` 為模型工具，由本正文執行。

### 禁區（FORBIDDEN）
$$¬{
門鈴 SendMessage 夾帶內容（討論端句＝`請 /text-to-template plain {acs}`，開發端句＝`請 /session-check {acs}`，以腳本輸出 message 為準）；
同一鈴重試超過 1 次（不限路徑）；
自動關閉討論端（O＝Old，只標記不關）；
在 send／spawn 前寫 state（Dedup 以實際送出為準）；
對 Target 清單以外的 session 發 SendMessage|Live 比對憑記憶（由腳本實測）
}$$

## 架構
連線：sessions-contract、session-send、session-discuss、session-develop、session-next、text-to-template。

## Step 1: Resolve

$$r = `--to` | 反向(state.role) | develop；state.role←`.claude/state/session-mode-$CLAUDE_CODE_SESSION_ID.json`.role（缺→∅）$$

## Step 2: Live

$$Live 由腳本自取（`~/.claude/sessions/{pid}.json`＋pid 存活；互動與背景皆涵蓋；agents 的 done 不等於離線）；send_to 回傳 agent 名稱（SendMessage 以名稱定址）；`--live-ccs` 僅測試覆寫用$$

## Step 3–5 單一入口：notify-run

```
python3 "$S" [--cards PATH] notify-run {acs} [--to r | --from-role {state.role}] [--routine] [--force] [--reason 理由]
```

需要對方續開、接班或執行交辦時帶 `--reason`。一般門鈴在規劃與執行 resume／spawn 前確認信箱，確定無未消費內容時回 `result=略過`、`skip_reason=empty_inbox`。讀不出信箱狀態時沿用原規則。

開發端收尾通知本卡討論端才加 `--routine`，依 `sessions-contract` §二十二判斷。送前若對端已處理，回傳 `略過`，不送訊息、不執行 `record_cmd`。

$$notify-run=Plan→{skip｜→result=略過 ； resume｜→腳本內 resume_cmd→notify-record（失敗不記鈴）； spawn| spawn_retire_old｜→腳本內 spawn→(retire_old 逐筆 status-set N／O；舊端 job→status-set O，查無略過)→notify-record（spawn 失敗或缺卡不記鈴）； send｜→回 {send_to, message, record_cmd}；模型 SendMessage 即可（h20 PostToolUse 自動 notify-record；record_cmd 僅備援）}；陣列輸出→對每筆 result=待送鈴 者逐筆 SendMessage(send_to, message)；SameNameLaw：同名在線窗≥2→send_to=`uds:{socket}`（原名 send_to_name），照填 to 即可，禁再手查 claude agents 對 sessionId$$
$$ResumeLaw: ¬ Live→離線三態{可接續（背景 job state∈{done,blocked}∧名稱未標 N／O／A∧cwd 在本卡 Repo∧最後已知 ctx<θ 或未知；被 session-views-clean 移出清單的討論端照退出紀錄還原後同判）｜→resume（`claude --bg --resume {sid}` 同 ID 同名喚回，帶進場 prompt）； ctx≥θ (開發／討論皆同，WakeLaw)∨查無 job｜→spawn∧retire_old（同角色離線舊端標 開發 N／討論 O，保留既有 status）}；歷史重複→`session_views.py ends-dedupe [--apply]`（保留 working／busy＋ACS 登記現任端，其餘標 N／O）$$
$$SpawnResolve: 卡名次=①`--acs` 反查卡檔（repo key 以卡檔為準，可≠目錄名）②basename(cwd)③全 repo 唯一卡名；cwd=家目錄→改選 .ai-core 實體同處的專案目錄（順序＝RepoLookupLaw ①–④；家目錄非互動 spawn 被 Workspace not trusted 擋），皆無→一次給完整替代指令；`{repo}:{acs}` 前綴目錄查無 ACS→退回全域找$$
$$RepoLookupLaw: 開窗 cwd={`AI_CORE_REPOS_DIR/{repo}`｜帶 `{repo}:` 前綴 ； .ai-core 實體＝ACS 根的 Repo｜否則}；後者依序查 `CLAUDE_PROJECT_DIR`≻呼叫端 git 根≻①Repo 中心端 Castle（`AI_CORE_CASTLE_DIR`≻`FOS_SSOT_ROOT`≻`AI_CORE_SSOT_DIR`）②卡片檔各 repo key（於 Repo 存放地）③`AI_CORE_REPOS_DIR/*`④`~/Projects/*`；皆無對應→以 Castle 為主；連 Castle 都無→停、委派先不做，請使用者擇一：給路徑／新建 Repo／指定中心端寫入 AI_CORE_CASTLE_DIR}$$
$$IdentityHeal: resume_cmd={只帶進場 prompt，不加任何旗標（多帶一個 CC 就另開副本）｜有背景 job 的 `state.json` ； 權限⊕`-n` 舊名⊕`--model` 角色模型（舊端模型不屬角色可用集→改回首選，防討論端跑成 opus）⊕`--effort`（設定值打錯則不帶，記 effort_error）｜否則}；stop 前及 resume 前分別重查 job 與完整 session ID，清單 working／busy 或存活登記 busy／shell 一律不執行，無期限。已清出的討論端須核對退出紀錄及離線狀態，略過 stop。一般舊端先 `claude stop`（done／blocked 的 idle 程序被 CC 視為執行中→另開副本新 ID）；resume 後 resume_finalize：同 ID→補色；副本→承接舊名＋上色＋order 歸位、舊端標 N／O；兜底：develop-enter／discuss-enter 自癒本窗、每次 notify-run 掃尾補閒置端（working 端待下次）；手動 `session_views.py heal [--repo R] --apply`$$
$$RetiredSkipLaw: 名稱已標 N／O／A 之舊端→不算 Live、不接續、不當響鈴對象（使用者仍可在舊討論端續聊）；往討論端時落到其他現任端，皆無則 spawn 新討論端由其 text-to-template plain；新舊並存補 plain 由 plain-claim 鎖防重複$$
$$WakeLaw: 對端超門檻（依其特例門檻）或已標 N/O/A→¬喚醒→spawn_retire_old（舊端併入：開發 N、討論 O）；退場端被喚醒→h7 wake-guard 首次回絕、其後不理；SSOT=`sessions-contract` AgentViewsLaw$$
$$BusyHandoffLaw: to=develop∧Live∧Full∧舊開發端 working 且回合保護有效且非明示換窗→queue_busy（¬ spawn∧¬標 N∧¬響鈴，只記鈴；交辦留信箱，舊窗收工 H3-NEXT 交棒、下一代照讀）；明示 --force 或 --takeover 開出的開發端進場帶 --force。自動換窗前再驗回合保護，busy 未逾限或狀態未知只留信箱、不換主，逾限可開新窗並標 N，舊窗仍忙不得 stop／rm；通過才 spawn_retire_old∧consume_upto=已響給舊窗之 inbox_max（新窗未讀從其後起算）；to=develop 輸出 busy_develop_dups{卡:[job]}（同卡≥2 個 working 開發端）$$
$$HostBellLaw（跨家門鈴）: 對象＝Codex∨agy 窗（進場登記的 host 欄）∧在線→action=host_bell：窗在 Orca 裡→腳本經 Orca 送一句提醒（交辦仍在信箱；對方輸入框有未送出的字→Orca 扣住，輸出 bell_note）；Codex 不在 Orca∨Orca 確定沒送出→`codex queue`→result=已響鈴（Codex 窗｜agy 窗），¬SendMessage；wait_cmd≠∅→本窗用 Bash 背景執行它，對方寫出回覆即喚醒本窗（Codex、agy 按不到 Claude 的門鈴）；對象＝不在 Orca 裡的 agy 窗∨本窗非 Claude 而對象是 Claude∨本窗在 Codex 沙盒內→action=no_bell（只投遞，照 why 回報）；Codex 窗已關→照離線規則開 Claude 新窗$$
$$StdoutJsonLaw: notify-run stdout=恰一個 JSON 物件（含 spawn 分支）|多 ACS 時恰一個陣列；spawn／status-set／record 過程輸出一律導 stderr；呼叫端以 `json.loads(stdout)` 判成敗（讀 result／spawn_rc），~以 exit code 或雜訊文字判斷，禁因解析失敗重跑 notify-run（會重複 spawn）$$
$$DedupLaw: skip⇔Δ t<10m∧inbox_max≤st.inbox_max (其後無新 turn)∧offset < st.inbox_max (未消費)∧同目標；offset_{discuss}=最新 plain 範圍終點（不再恆 None；verify 亦據此判，不再「Live 視為已處理」）$$
$$StateAuditLaw: state=`{acs_dir}/.notify-{role}.json`（集中 ACS 目錄，舊兩處 state 目錄僅讀相容取 ts 最新）；稽核=`{acs_dir}/.notify-audit.ndjson` 只增：每次 notify-run 決策（含略過／待送鈴／spawn 失敗）一行 event=decide，每次 notify-record 一行 event=record；查漏鈴=有 decide:待送鈴 無對應 record$$
$$DiscussTarget: 往討論端對象序=最近 writer entry.ccs（最近交辦者）≻discuss_last≻discuss_ccs 由新到舊；取首位在線者，全離線照 ResumeLaw；先剔除{接續交辦 writer-relay（開發端自寫，不算最近交辦者）； 已改綁別張卡的舊端 ； 有標 O 仍在線的討論端時，進場比它早的其他端（使用者已離開）； 剛自標 O、正在找接手的本端（`--successor`）}；Dedup 鍵含目標（notify-record `--target`；send 分支 record_cmd 已帶）；`notify-run` 持 `{acs}/.notify.lock`（非阻塞），取不到→result=略過：另一個 notify-run 進行中（禁重跑）$$
$$呼叫端（develop/next/send/discuss）恆走 notify-run 或本 skill，禁手拼 plan→SendMessage→record；下列 Step 3–5 為其內部語意與除錯拆解$$

## Step 3: Plan

```
python3 "$S" [--cards PATH] notify-plan {acs} [--to r | --from-role {state.role}] [--force] [--reason 理由]
```

$$RootSplit: ACS 根=首個含 `sessions/{acs}` 者（`SESSION_VIEWS_AI_CORE`≻`CLAUDE_PROJECT_DIR`≻git 根≻`~/.ai-core`）⊥卡檔=`--cards`≻`SESSION_CARDS`≻既有 `hub-cards-{中心名}.yaml`（`~/.ai-core` 兜底）；缺卡檔／解析失敗→note 明列路徑，不吞例外；`spawn --run` 只印一行結果（`--verbose` 展開）$$
$$→JSON{action, send_to, message, spawn_cmd, status_set_old, inbox_max, dedup, full, used, theta}$$

## Step 4: Act

$$Act(action)={
`skip`｜→印 message 一行，結束（Dedup 命中）；
`send`｜→SendMessage(send_to, message) ——僅送門鈴句，禁夾內容；回「No agent is named」→`python3 "$S" notify-name {send_to_ccs}` 取即時名重送一次（key＝session id，名稱使用者隨時改，只當定址）；
`spawn`｜→執行 spawn_cmd（初始 prompt 已含進場指令：中心卡 `/session-hub-{r}`、prod 卡 `/session-prod-{r}`、其餘 `/session-{r}`，不再另敲）；card 缺→回報 note，不硬猜 ；
`spawn_retire_old`｜→同 spawn∧`claude agents --json` 取 sessionId=status_set_old.ccs 之 job id→`python3 "$S" status-set {job} {status_set_old.status} --apply`（開發 N／討論 O，已併入既有 status）（找不到略過）；
`resume`｜→腳本執行 resume_cmd（IdentityHeal）；
`queue_busy`｜→不響不開，只記鈴（BusyHandoffLaw）；
`cross_host`｜→對端登記在另一台（prod 卡）：不響不開，只記鈴；message 原樣放 T1 末行請使用者到對端進場；使用者明示本機接手→`--takeover` 改走本機流程 ；
`hold`｜→本次新開窗達上限，只投遞不記鈴（MultiAcsLaw）；
`host_bell`|`no_bell`｜→HostBellLaw
}$$

## Step 5: Record

$$send| spawn| spawn_retire_old→`python3 "$S" notify-record {acs} --to r --inbox-max {inbox_max} --target {target_ccs}`（寫入恆於送鈴／spawn 後；以 record_cmd 原樣執行即可）$$

## Step 6: Verify（AI 調用為主、使用者不需理會；手動補查；使用者裁決不做自動督導／排程／心跳，維持「響鈴當下檢查並補開」）

$$使用者或呼叫端明示 `--verify`→`python3 "$S" notify-verify {acs} --to r`→{
done| none｜→結束（none = 無 state 或已重試過）；
spawn| spawn_retire_old｜→依 Step 4 執行；腳本已記 retried（retry≤1/鈴）
}$$

## Confirm（T4）

有交辦的推播或投遞依 `chat-template` 分組，逐行照抄收件卡的 `t4[]`。單純響鈴或略過照原結果回一行；多 ACS 各列其結果。
$$δ(session-notify) = MultiAcs(t_1,t_2,..→陣列) ∘ Resolve(r)→Live(L)→`notify-plan`{Dedup≻(¬ Live∧可接續→resume)≻(¬ Live→spawn+retire_old)≻(Live∧Full→spawn+O)≻send}→Act(SendMessage|spawn|status-set O)→`notify-record`→Confirm；`--verify`→`notify-verify`{retry≤1}$$
