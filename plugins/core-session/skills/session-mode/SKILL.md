---
name: session-mode
description: "跨 turn 常駐開關：on 綁 ACS+啟 ZeroReplyGate 自動同步，off 關閉，status 查詢啟用態+TTL。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "on [acs-id] [--role develop|discuss] [--topic t] | off | status"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [session-current, session-check, session-update, session-develop, session-discuss]
type: tool
context-cost: light
scope: core
---
# Session Mode
## 定義
$$\text{SessionMode}(\text{args}) = \text{ModeRoute}(\texttt{on} \mid \texttt{off} \mid \texttt{status}) \to \text{Execute} \to \text{Confirm}$$

跨 turn 同步是顯式開關＋hook 確定性執行的結構義務，非每輪裁量。本 skill 只管**狀態機**（開 `on`／關／查），每輪寫入由已接線的 hook 執行：UserPromptSubmit（`h7_attention_inject.py`：user 半步確定性寫入＋ZeroReplyGate 提示注入）＋Stop（`h3_stop_gate.py`：孤兒 turn Gate，ai 半步缺項 exit 2 示警）。
## 規則
$$\text{ModeOnBehavior} = \text{UserPromptSubmit hook}(\text{確定性寫 user 半步} \to \texttt{TurnsDir(role)/\{n\}-user.md}) \to \text{main 正常執行} \to \text{Stop}(\text{main 需已補 ai 半步，ZeroReplyGate 生效}) \to \text{對話輸出} = \texttt{chat-template}\text{ 的標頭與指標}$$

$$\text{例外（非對話產物不受影響）}: \forall\;\text{該輪需寫入之其他實體}(\text{note} \mid \text{task} \mid \text{calendar} \mid \ldots) \to \text{照常落地至該實體既有路徑}；\;\text{此類輪次 TurnsDir(role)/\{n\}-ai.md 內容} = \text{"已完成 X 並寫入 \{其他實體路徑\}"之極簡確認句}$$

NotificationLaw（SSOT＝`sessions-contract` §四；回歸測試＝`.claude/hooks/tests/test_h7_h3_notification.py`）：非 user prompt（任務通知／排程喚醒），h7 不寫 `-user.md`、不占 index，僅記 `notifications.ndjson`；有產出寫獨立 `-ai.md`；h3 孤兒閘不對此類輪示警。
## 架構
hook h3、h7｜呼叫 sessions-contract；消費／寫入邏輯屬 session-check／session-send（本 skill 禁當一次性消費動作使用）
## Step 1: ModeRoute
$$\text{Mode} = \texttt{on}\;\{target?\}\;[\texttt{--role}\;r]\;[\texttt{--topic}\;t] \to \text{OnFlow} \mid \texttt{off} \to \text{OffFlow} \mid \texttt{status} \to \text{StatusFlow}$$

## Step 2: OnFlow
本窗 id 只認 `$CLAUDE_CODE_SESSION_ID`：

$$\text{CCID（防誤綁律，先於一切）}: cc\text{-}session\text{-}id = \texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;\text{唯一來源（禁 session-current FallbackLatest 推測值或任何其他來源寫入綁定／state）；}\emptyset \to \textbf{ABORT} + \text{回報「無法確定本視窗 id，拒絕綁定（防誤綁他窗）」，BindResolve/AutoBind/StateWrite 皆不執行}$$

$$\text{Target} = \begin{cases}
\text{args}[1]\;\text{存在（session-id 格式）} & \to \text{args}[1] \\
\text{省略} & \to \text{BindResolve（同 session-check Step 1 BindResolve：session-current}\to\text{查所有 SESSION.md.claude\_session\_ids[] 含本 CC id）}
\end{cases}$$

$$\text{BindResolve 結果} = \begin{cases}
\text{唯一命中} & \to \text{Target} \\
\text{多重命中（常態：fork 後一 CCS 可綁多 ACS）} & \to \text{列出候選}\to\text{使用者選擇（禁靜默猜測）} \\
0\;\text{命中} & \to \textbf{ABORT} + \text{回報「本對話尚未綁定任何 AIC session，請先 session-create / session-from-md 或明示 target-id」}
\end{cases}$$

$$\text{AutoBind（接回入口）}: cc\text{-}session\text{-}id \notin Target.claude\_session\_ids \to \text{FmUpdate}(Target/SESSION.md,\; claude\_session\_ids \mathrel{+}= [cc\text{-}session\text{-}id])$$

`mode on {acs-id}` 一個指令＝接回＋開同步：本窗未在該 ACS 的 `claude_session_ids` 內就自動 append，不要求使用者先跑 session-update。

$$\text{StateGuard}: \exists\;\texttt{.claude/state/session-mode-\{cc-session-id\}.json} \wedge acs\_session\_id \neq Target \wedge \text{未逾 TTL} \to \text{不覆寫，回報現有目標並請使用者確認（確認後方可覆寫）}$$

$$\text{RoleResolve（sessions-contract §十九 RoleLaw）}: role = \texttt{--role}\;r\;\mid\;develop\;(\text{預設})，\;r\in\{develop,discuss\}（solo\;\text{只由}\;\texttt{/session-solo}（\texttt{solo-enter}）\text{寫，persistent，turns/solo/；off 時讓出 solo\_ccs}）；\;topic = \texttt{--topic}\;t\;\mid\;null\;(\text{僅 discuss 有意義；對應 }\texttt{turns/discuss-\{topic\}/})$$

$$\text{StateWrite}(\texttt{.claude/state/session-mode-\{cc-session-id\}.json}) = \{cc\_session\_id,\; acs\_session\_id{=}Target,\; role,\; topic,\; enabled\_at{=}now,\; last\_synced\_turn{=}null,\; last\_heartbeat{=}now\}$$

`role`／`topic` 供 h7／h3 依 `TurnsDir(role, topic)` 決定 user／ai 半步落點（h7 DemoteCond 亦讀 role）；舊 state 無 `role` 欄 ≡ develop。mode 只管開關；`develop_ccs`／`discuss_ccs` 登記由 session-develop／session-discuss 負責，本 skill 不寫。

$$\text{新 CC session id 查不到舊 state}\to\text{預設 OFF；禁跨視窗繼承、禁手動移植}$$

$$\text{TTL} = 2h（\text{比照 attention-lock interactive TTL}）；\;\text{逾期}\to\text{讀取端須連帶清除 state file＋一次性提示，禁靜默續用，續用須重新 }\texttt{on}$$

$$\text{SlidingTTL}: age = now - \max(enabled\_at,\,last\_heartbeat)；\;last\_heartbeat \leftarrow now\;\text{於}\;\{\text{h7 每輪 prompt（含門鈴／通知）},\;\texttt{turn-write --apply}（\text{同 ACS 之本窗}）\}；\;\text{閒置 2h 仍失效（有界性不變，ModeWindowLaw (c)）}$$

$$\text{ModePersistLaw}: state.persistent{=}true\;\text{僅由}\;\texttt{develop-enter}／\texttt{discuss-enter}\;（\text{/session-develop、/session-discuss}）\text{寫入}；\;\text{本 skill 手動 }\texttt{on}\;\text{恆非 persistent（滑動 2h）}；\;persistent\to\neg TTL，\text{h7 每輪核對本窗仍登記}\wedge\text{ACS active，否則刪 state＋一次性提示}；\;\text{h3 Stop 每 24h 至多一次 GC 他窗殘留 state}$$

$$\text{StatePath}: \texttt{.claude/state/}\;\text{一律以 repo 根為錨（CLAUDE\_PROJECT\_DIR}\succ\text{git toplevel），與 hooks 一致；}\neg\text{以 cwd 拼（cwd=.claude/ 時會誤落 .claude/.claude/state）}$$

## Step 3: OffFlow
$$\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/../sessions-contract/scripts/session\_views.py" mode-off --apply}\;\to\;\text{Unlink(state)}\;\wedge\;(\text{本窗}\in discuss\_ccs\to\text{移除，}discuss\_last\text{ 指向本窗則退回前一位})；\;develop\_ccs\;\text{不動（交棒歸 session-next）}；\;\text{冪等；state 已不存在而要清登記}\to\texttt{--acs \{acs\}}$$

## Step 4: StatusFlow
$$\text{Read(state file)} \to \begin{cases}
\exists \wedge \text{未逾 TTL} & \to \text{「啟用中（目標 ACS：\{acs\_session\_id\}，role：\{role | develop\}\{-topic\}，TTL 剩餘 \{2h - age\}）」} \\
\sim\exists \vee \text{逾 TTL} & \to \text{「未啟用」（逾 TTL 者連帶刪除 state file）}
\end{cases}$$

## Step 5: Confirm
$$\text{Output（一行）} = \begin{cases}
\texttt{on} & \to \texttt{"session 模式已啟用（目標 ACS：\{Target\}，role：\{role\}，TTL 2h）"} \\
\texttt{off} & \to \texttt{"session 模式已關閉"} \\
\texttt{status} & \to \text{StatusFlow 顯示文字}
\end{cases}$$

$$\delta(\text{session-mode}) = \text{ModeRoute}(\texttt{on}\{target?, role?, topic?\} \mid \texttt{off} \mid \texttt{status}) \to \text{OnFlow}(\text{CCID}(\texttt{\$CLAUDE\_CODE\_SESSION\_ID}{\ne}\emptyset\;\text{else ABORT}) \to \text{BindResolve} \to \text{AutoBind}(\sim\exists\;cc\text{-}id \to \text{append}) \to \text{StateGuard} \to \text{RoleResolve}(role{=}develop\;\text{預設}) \to \text{StateWrite}(\texttt{.claude/state/session-mode-\{cc-id\}.json}\{role,topic\}, TTL{=}2h\;\text{sliding})) \sqcup \text{OffFlow}(\text{Unlink，冪等}) \sqcup \text{StatusFlow}(\text{Read} \to \text{啟用態+TTL 剩餘} \mid \text{未啟用}) \to \text{Confirm}(\text{一行輸出}) \quad \text{；enforcement 已接線 h7(UserPromptSubmit) + h3(Stop)，本 skill 僅狀態機}$$
