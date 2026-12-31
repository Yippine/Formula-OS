---
name: session-check
description: session-check
desc-omitted: grammar
argument-hint: "[session-id | file_path]"
layer: 1
blocked-by: [sessions-contract]
blocks: []
references: [session-update, session-send, sessions-contract]
related: [session-send, session-current, session-update]
type: crud
context-cost: medium
scope: core
---

# Session Check
## 定義
$$SessionCheck = EntryRoute→OffsetResolve→InboxRead→OffsetWrite→ZeroReplyExecute→WriteBack$$
## 規則
$$R_1: 討論端不得執行，ZeroReplyGate 下一切內容寫入 turn 檔、對話僅留已寫入指標；∵討論端與開發端職責分離，對話複述會與 turn 重複；執行者：h3／session-mode$$
## 架構
state session-mode-{cc}.json；讀 INBOX.marker 與 turns/；規範見 sessions-contract，寫回 offset。

> **定位**：Session 消費入口（寫入感知：不打斷執行中 main，僅釋出點自檢 INBOX.marker 異動）。`/session-check` = 讀既有 dirty turn 執行；`/session-check file_path` = 入口 D 變體，先寫入再執行（C 的參數化超集）。
> **入口統一律**：心智模型「send=寫、check=開關+讀」。FileMode 的 AppendTurn 為 **check 的內部子步驟**（寫入對象恆為自身且立即消費，無信箱語意），非獨立寫入 API，對外寫入一律 session-send。

## Step 0: RoleGuard（sessions-contract §十九 RoleLaw 權限表）
$$state.role = discuss (`.claude/state/session-mode-{cc}.json`)→**ABORT** + 回報「討論端不得 /session-check」；role∈{develop, ∅}→繼續（預設 develop，舊 state 無 role 欄視為 develop）$$

## Step 1: EntryRoute
$$Mode = {
args[0] 為既存路徑（非 session-id 格式）｜→FileMode（入口 D）；
args[0] 匹配 `\d{6}-\d{6}-[\w-]+`｜→IdMode，Target = args[0] ；
無 args｜→BindMode，Target = 由本 CC session 綁定關係解析
}$$

$$BindResolve: session-current()→查所有 SESSION.md.claude_session_ids[] 含此 CC id→{
唯一命中｜→Target ；
多重命中｜→列出候選→使用者選擇 ；
0 命中｜→**ABORT** + 回報「本對話尚未綁定任何 AIC session，請先 session-create 或 session-from-md」
}$$

### FileMode（入口 D）
$$Content = Read(args[0])$$

$$Target = 由本 CC session 綁定關係解析(同 BindResolve) | 使用者於檔案中指定$$

$$AppendTurn(`sessions/{Target}/TurnsDir(develop)/{n:03d}-user.md`, Content)（as user turn，沿用既有 AddTurn 慣例，非 writer-{id} 前綴）$$

$$→直接跳至 Step 5 ZeroReplyExecute（新內容已知，免 Step 3 InboxRead）$$

## Step 2: OffsetResolve（IdMode / BindMode）
$$LastConsumed = Read(`sessions/{Target}/.session-check-offset`) | Read(`.session-go-offset` 舊檔名，讀時相容一輪) | 0$$

$$~∃ offset 檔→LastConsumed = 0（首次消費，讀全部既有 turn 視為已知基線，不重放歷史）；寫入恆用新檔名 `.session-check-offset`$$

## Step 3: InboxRead
$$Gate: ∃ INBOX.marker→Step 4（輪號 ≤ offset 仍執行，補登的舊輪號由認領帳找出）$$

$$InboxRead 路徑 = e.path（INBOX.marker 第三欄，相對 SessionDir；split ACS 下位於 `turns/discuss/{n}-writer-{src}.md`，舊 ACS 位於 `turns/`）→直接依該相對路徑讀，¬自行拼 `turns/`、¬遞迴 Grep（PurityRule #6）$$

$$NotificationLaw（sessions-contract §四）: `notifications.ndjson` 與通知輪獨立 -ai.md 不入 INBOX 消費（-ai.md 濾網＋非 turn），kind=notification 之歷史 -user.md 視為非對話，不當指令執行$$

## Step 4: Claim
$$Claim: `python3 ${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py consume-mark {acs} --apply`→末行 JSON{unread[]}→依序逐檔 Read（offset 由腳本寫）$$

$$unread=∅→對話恰一行「無新檔。」（session-mode off 時「{Target} 無新內容」）→**STOP**；拒絕（本窗非現任開發端）→回報現任開發端→**STOP**$$

## Step 5: ZeroReplyExecute
$$ZeroReplyGate = 一切內容寫入 turn 檔；對話=T4 模板（`chat-template`）$$

$$Execute(NewTurns 或 FileMode Content 之任務內容)（正常工具調用，僅對話輸出受 Gate 抑制）$$

$$UserPositionMarkLaw（同步 session-read）: 顯示/消費 NewTurns 前→∀ turn 含使用者明確裁決字樣→標記 `「使用者已就此議題明確表態：{內容}」`；**禁** 重問已答項目$$

$$PendingExternalDecisionLaw（同步 session-read）: status = pending-external-decision→~隨版本推進自動結案；僅該關係人明確回覆後方可脫離$$

## Step 6: WriteBack
$$結果→{
經 session-update(Target, AddTurn)｜→沿用既有 AddTurn Gate（O1-O4）；
或直接｜→AppendTurn(`TurnsDir(develop)/{n:03d}-ai.md`) + MarkDirty(INBOX.marker，writer_id=本 main)
}（執行結果一律寫回 Target 為 ai turn，供其他消費端感知）$$

$$DevelopCloseLaw（∵門鈴路徑也須跑 budget 才會自動 session-next）: state.role=develop→WriteBack 恆走 `session_views.py develop-close {acs} --from-file {T1 草稿} --apply`（同 session-develop Step 7–11：turn-write＋依收尾理由通知討論端（--routine）＋budget）；auto_next→`/session-next`$$

## Output Spec
$$Output=T4（chat-template，指標行以外零字）；錯誤→Q 行、決策點→待裁行皆寫 turn；僅 turn-write 本身失敗才對話一行；T1 寫 ai turn（formula 層），討論端轉 T2 白話$$

$$禁止={ZeroReplyGate 生效中於對話輸出執行過程／結果摘要（一切寫 turn 檔）, 解析 `~/.claude/projects/**/*.jsonl`（CC 原始層）, 把 offset 以前已消費 turn 重放成新任務, FileMode 覆寫／刪除既有 turn 檔（append-only）}$$

$$δ(session-check) = RoleGuard(role=discuss⇒**ABORT**)→EntryRoute(FileMode（入口 D）| IdMode | BindMode(session-current→claude_session_ids[] 反查))→OffsetResolve(`.session-check-offset`)→InboxRead→consume-mark(unread=∅⇒**STOP**)→ZeroReplyExecute(ZeroReplyGate: `"已寫入 {path}"`⊕白名單{turn-write 失敗}（錯誤、決策點寫 turn）⊕UserPositionMark⊕PendingExternalDecision(~自動結案))→WriteBack(role=develop⇒`develop-close`(auto_next⇒`/session-next`) | session-update AddTurn | 直接 AppendTurn+MarkDirty)$$
