---
name: session-next
description: "收尾並交棒：T1 終輪→git-commit→task-next 決策→develop_ccs 清空→mode off→狀態 N→notify，輸出交接指令。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "[--no-commit] [--no-next]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract, git-commit, task-next, session-mode, session-develop, session-notify, skill-update, agent-role-sentinel]
related: [session-develop, session-discuss]
type: tool
context-cost: medium
scope: core
---

# Session Next
## 定義
> SSOT＝`sessions-contract` §十九 RoleLaw（收尾 #14）／§二十一 BudgetLaw／skills-contract ChainLaw。`session-next ⊃ AutoChain{git-commit, task-next}`。

$$SessionNext = Guard→ContinueMark→FinalTurn→StatePack→SelfImprove→AutoChain{git-commit, task-next}→Release→ModeOff→Status(N)→Notify→Handoff$$
## 規則
$$R_1: 收尾依 Step 順序：Guard 過才 FinalTurn，交棒後 mode off；∵防未收尾就釋放；執行者：自律＋sessions-contract$$

$$R_2: task-next∈{block,retry}⇒¬(develop_ccs←null∨mode off)；∵未完成不得釋放；執行者：自律$$

## 架構
references：`self-improve.formula.md`；連線：sessions-contract、git-commit、task-next、session-mode、session-develop、session-notify、skill-update、agent-role-sentinel。

## Step 1: Guard

$$Guard = {
state.role=develop∧develop_ccs=self｜→通過 ；
state.role=discuss｜→通過（git-commit 只收本端異動：討論端產出之檔，如 plain、self 動作）；
本窗未綁此 ACS（含未先 /session-develop）｜→`next-guard` 認領（不讀信箱）後通過
}$$

$$NextClaimLaw: Guard 前恆跑 `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" next-guard {acs} --apply`→{claimed｜→已認領為開發端、信箱未讀（交辦留給下一位開發端），照常收尾 ； rolled_back｜→進場後本窗沒產出新 turn（誤按 /session-develop 再 /session-next）→已讀位置已退回進場前 ； ok｜→本窗已有產出，照常收尾 ； StateGuard 等｜→回報，不收尾}；限制：/session-develop 已開始執行交辦但尚未寫 turn 時亦會退回，交辦會再被下一位開發端處理一次$$

## Step 2.1: ContinueMark（下一代由開發端收尾時自開）

$$Items={本 ACS 交辦中尚未完成∧免裁}；免裁判準（寫死）：不可逆∨對外可見∨與既有裁決衝突∨設計 A/B 選擇∨依賴未裁 D→¬列入（留 T1 `⊢ 待裁`）；目標達成→略過接續，Step 2 清空目標；Items=∅∧一般卡最後一窗未達標→仍跑下列通報；其餘 Items=∅→略過$$
$$`relay-plan {acs} [--repo D] [--commit SHA]`→{allow｜→Items 寫 $CLAUDE_JOB_DIR/tmp/（無則 /tmp/，唯一後綴）一行一項→`relay-mark {acs} --items-file F --ref {上一筆 T1 路徑／交接包} --ccs $CLAUDE_CODE_SESSION_ID [--commit SHA] --apply`→line 原樣放進 Step 2 T1（`⊢ 接續 R{g}/{cap}：…`）； off｜→略過；¬ allow｜→`relay-mark {acs} --items-file /dev/null --apply`（一般卡 goal 次數用完→停止續開、通報中心一次，失敗可重送；中心卡或無目標卡→SelfExtendLaw，wait 登記停住）→why 寫成 T1 一般一行，¬待批、¬問使用者}；relay-mark result=refused→why 同 ¬ allow 處理$$
$$一般卡∧goal≠∅→依中心核定次數持續迭代，¬自行加開；最後一窗未達標→hub.report.notify 待送鈴照 session-send 處理，由中心開發端評估 grant 推播續做或結案$$
$$OwnCommitLaw：無進展斷路只認本代 commit（T1 提到者自動計入；本窗已 commit 但 T1 未提到→`--commit` 申報）；--repo 預設=本窗專案根∪ACS 所在 repo，本窗主要在他 repo 開發時加 --repo$$
$$接線：relay 進 INBOX→Step 7 SelfSpawn 之 inbox_max>offset 自然成立→新開發端 `develop-enter` unread 含 `{n}-writer-relay.md`→RelayConsumeLaw 續做；H3-INBOX 不因 writer-relay 擋本窗收工（本窗¬`/session-check` 消費，留給下一代）$$

## Step 2: FinalTurn

$$T1 終輪：`turns_dir(acs, role)` 寫格式恆 T1（見 session-develop）；末附 Candidates 表（Step 2.5 產出）；中心 ACS 摘要帳由 turn-write 搬入 HUB-DIGEST-archive 純內部留檔，終輪 T1 不附任何摘要字樣（見 sessions-contract HubDigestLaw）；交接包照舊；中心 ACS 走 develop-close 須加 `--flush --flush-reason session-next`；FourEndRing：T1 終輪恆走 `develop-close`（¬單走 turn-write，否則接管中心／交辦來源收不到回報），輸出 callbacks[] 照 session-develop 逐筆響鈴$$

## Step 2.2: StatePack（交接包）

$$StatePack: `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" state-pack {acs} --now "now=…｜next=…｜block=…｜decided=…｜risk=…" --band {used}% --apply`→{path, latest_now}；未綁 task→path=null 略過$$
$$NowLaw: 五欄固定 formula，缺欄拒寫（無內容寫 ∅）；新段置頂、只留最近 3 段，更早的由腳本逐字搬同目錄 `handoff-history_{acs}.formula.md`（只搬不改不刪，平常不讀）；本體（Intent／Progress／Verdicts／Pending／Next／ArtifactTrail／Constraints）由腳本自正本重生；手寫交接摘要 **禁**（壓縮＝重導出非摘要）$$

## Step 2.5: SelfImprove（三級制）

$$SelfImprove = Harvest(T3 糾正∪decision_ledger 未命中∪`gap_ledger due`∪AI 自評)⊕SentinelPump(unlabeled≥10→agent-role-sentinel [sub, sonnet, 背景])→Tier{L0 自動, L1 你一次 y, L2 human gate}→Apply_{L0}[sub, sonnet] + MachineGate(失敗降 L1)→`gap_ledger add --kind update`$$

> **StrongRef**：What＝Harvest 詞表、Tier 判準、MachineGate、Candidates 表格式／When＝每次收尾 FinalTurn 前／**MUST** 讀取 `references/self-improve.formula.md`。L0 commit 為獨立 `update(auto):`，在 Step 3 git-commit 之前完成；不 release、不 push。

## Step 3: AutoChain（ChainLaw）

$$AutoChain = {
¬`--no-commit`｜→`git-commit --chained`（含 AicoreCompanionLaw：本 repo＋~/.ai-core 一併分批提交，BranchReapLaw：提交後回收內容已在 dev 的施工分支／工作目錄，以及帳本登記自建且明確退件／放棄的版本；WorktreeLedgerLaw：本 ACS 建的 worktree 未完成要續用→先 `worktree_ledger.py keep {b} --acs {acs} --purpose …`，其餘依 `worktree-ledger` 標記退件／放棄或 `close --acs {acs}` 交回回收器；--chained＝不標 C，狀態由本 skill 標 N；照該 skill 預設：AutoCommitLaw 直接 commit，例外才 Gate；**不得**自加或略過 Gate）；
¬`--no-next`｜→`task-next`（其 Decision 由本 skill 採用）
}$$

$$`--no-commit`⇒T1 註明 .ai-core 未提交數 (AicoreCompanionLaw：¬只提交本 repo、留下 `~/.ai-core` 未提交)$$

$$task-next Decision 採用: {retry→修復後重跑 Step 3，block→停止、回報阻塞，不執行 Release, done| continue| ui_pause| new_chat| force_new_chat→進 Step 4}$$
$$ProdSync（CommitTimingLaw）: AutoChain 後恆跑 `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" prod-sync {acs} --reason next --apply`（非 prod 卡→skip；prod 卡→本卡＋同 repo 他 prod 卡一次 commit＋push，連同 git-commit 的程式碼 commit 一起推）；收工（h3 Stop）不再 commit，本步＝prod 卡交接出口$$

## Step 4–6: Release · ModeOff · Status

$$Release: SESSION.md.develop_ccs←null（僅 role=develop）$$
$$`/session-mode off`；`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" mark-code $CLAUDE_CODE_SESSION_ID N --apply`（名稱未登記略過；留 exit-mark＝機械標記證明，h3 收工才會自動退出——使用者手標 N 不退，ExitProvenanceLaw）$$

## Step 7: Notify

$$`notify-run {acs} --to discuss --routine`（例行收工鈴，其餘照 `/session-notify`）$$
$$RelayPlainLaw: 接續=同一收尾內 推播討論端（其 text-to-template plain 產 🔄 接續行）〔先〕∧SelfSpawn 新開發端〔後〕；¬跳過討論端∧¬跳過 plain；T1 含 `⊢ 接續`→中心摘要帳不吞（t1_actionable 視為動作項）；不採模式 1（討論端見標記才代開）：多一跳、討論端離線即斷鏈$$
$$SelfSpawnLaw（喚醒細則見 session-notify WakeLaw）: role=develop∧`notify-plan {acs} --to develop` 之 inbox_max > offset（有未消費交辦，如 relay_next 門鈴喚醒）→`notify-run {acs} --to develop --force`（develop_ccs=null→spawn 新開發端；`--force` 越過本鈴 Dedup）；無未消費→不開新端；討論端不再代開；Step 2.1 已 relay-mark→必命中（同一路徑，不另開機制）$$

## Step 8: Handoff

$$¬在對話重述 T1；對話輸出（一行）=`/session-develop {acs} {原指派備註}`；交接包路徑已由 develop-enter 自動帶出（pack.path），不必另貼$$
$$收尾後被通知喚醒：只回 `已收尾`（h7 Demote 會注入）$$
$$BusyHandoffLaw ③: mode off（develop）→`state/handoff-{ccs}.json` 交棒標記→h35 擋本窗後續改檔／git 改動／外掛發布；交棒後仍有未完成工作（背景子代理、待 commit、待發布）→`session_views.py relay-mark {acs} --items-file … --apply` 交新開發端，¬自己做完$$
$$δ(session-next) = Guard(develop∧develop_ccs=self| discuss)→ContinueMark(`relay-plan`→〔allow〕`relay-mark --apply`→T1 `⊢ 接續`|¬ allow→T1 寫明原因)→FinalTurn(T1+Candidates 表)→StatePack(`state-pack --now 五欄 --apply`)→SelfImprove(Harvest⊕SentinelPump→Tier L0/L1/L2→Apply_{L0}[sub]+MachineGate)→AutoChain{git-commit(Gate 不動)→〔¬`--no-commit`〕task-next(Decision)}_{¬`--no-next`}→develop_ccs←null→mode off→status-set N→Notify(chain session-notify→discuss)→SelfSpawn(inbox_max>offset⇒`notify-run --to develop --force`)→Handoff(`/session-develop {acs} {note}`)$$
