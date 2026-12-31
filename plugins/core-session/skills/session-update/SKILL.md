---
name: session-update
description: session-update
desc-omitted: grammar
argument-hint: "[acs-id] [concluded|active] [--meta]"
layer: 1
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [session-create]
type: crud
context-cost: medium
user-invocable: true
scope: core
---
# Session Update
## 定義
$$\text{SessionUpdate}:\;acs\text{-}id\,[concluded|active|\texttt{--meta}]\to\text{BackfillMissing}\mid\text{MetadataUpdate}\mid\text{StatusUpdate}\to\texttt{SESSION.md}\;\text{與 turns}$$
## 規則
$$R_6:\;\text{StatusUpdate}(concluded)\Rightarrow\text{先經使用者確認}；\;∵\;\text{結束對話影響後續續跑判斷}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{references/confirm-templates.md}；\;\text{委派}\;\texttt{session-from-id --acs}；\;\text{hooks}\;h7(\text{UserPromptSubmit})+h3(\text{Stop})\;\text{確定性寫 turn}；\;\text{落檔}=\texttt{SESSION.md}+\texttt{SESSIONLIST.json}+\texttt{INBOX.marker}$$
## 流程
$$\text{SessionUpdate} = \text{SessionResolve} \to \text{ModeDetect} \to \text{Execute} \to \text{Confirm}$$
## Step 1: SessionResolve
$$\text{Session} = \text{args}[0] \mid \underbrace{\text{session-current}(\text{cc-id}) \to \text{查 AI Core}(claude\_session\_ids \ni \text{current-id})}_{\text{P2 自動鏈}} \to \begin{cases} \text{找到} & \to \text{繼續} \\ \text{未找到（P2）} & \to \text{session-find}(\text{by 主題/context}) \to \text{使用者確認} \to \text{FmUpdate}(claude\_session\_ids \mathrel{+}= [\text{new-id}]\text{，去重}) \end{cases}$$

> 舊 schema 單值 `claude_session_id` 讀時正規化為 list 視角（見 session-create 向後相容律）。

$$R_4: \text{Guard}: status = archived \to \text{中止} + \text{回報「已封存 session 無法更新，請先 session-archive 復原或建立新 session」}$$

**AutoBind（接回入口）**：

$$R_7: \text{cc-id} = \text{session-current}() \to \sim\exists\; cc\text{-}id \in \text{Session}.claude\_session\_ids \to \text{FmUpdate}(SESSION.md,\; claude\_session\_ids \mathrel{+}= [cc\text{-}id])$$

> 斷線接回入口：本 CCS 不在 `claude_session_ids` 時，`/session-update {acs-id}` 一個指令同時完成綁定＋補齊。

> **外部檔案輸入律**：使用者可在執行 session-update 前，將 user 內容預先寫入 `TurnsDir(role)/{n}-user.md`。session-update 偵測到該檔已存在時，直接使用其內容，不要求行內輸入。`{n}-ai.md` 仍由 AI 在 session-update 執行時生成。
## Step 2: ModeDetect
$$R_5: \text{Mode} = \begin{cases}
\text{args 含 positional}\;\texttt{concluded}\mid\texttt{active}\;\vee\;\text{提到「完成」「結束對話」（等同}\;\texttt{/session-update concluded}\text{）} & \to \text{StatusUpdate} \\
\texttt{--meta} \vee \text{提到 title／tags／標題／摘要} & \to \text{MetadataUpdate} \\
\text{否則（含僅 acs-id 或無參數）} & \to \text{BackfillMissing（預設）}
\end{cases}$$

## Step 3: Execute

### BackfillMissing 模式（新預設）

$$R_1: \text{BackfillScope（sessions-contract §十九 #7）}: \text{BackfillMissing 只處理 }claude\_session\_ids；\;\text{永不回填 }discuss\_ccs\text{ 的對話（}discuss\_ccs \cap claude\_session\_ids=\emptyset\text{）；落點 = TurnsDir(develop)}$$

$$\forall\; ccs \in \text{Session}.claude\_session\_ids\;(\text{develop 側}): \text{缺漏 turn 掃至最新完整輪次}\to\text{委派}\;\texttt{session-from-id}(ccs,\; \texttt{--acs}\;\text{Session})\;\text{（內部委派參數，見 session-from-id ForkDetect/Scaffold 內部委派模式）}$$

> AddTurn 是單輪寫入的**內部 op**（介面不提供只記本輪），由 BackfillMissing 對每個缺漏輪次呼叫；補齊不簡化義務，每輪仍完整跑 O1-O5 Completion Gate。session-mode 的 h7（UserPromptSubmit）＋h3（Stop）仍每輪確定性寫 user/ai 半步，機制不變。

**AddTurn（內部 op，每輪缺漏皆呼叫一次）**

$$n = turn\_count + 1,\quad \text{index} = \texttt{\{n:03d\}},\quad \text{Dir} = \text{TurnsDir}(role)\;\text{（role 取 session-mode state；BackfillMissing 恆 develop；split → turns/develop｜turns/discuss[-topic]/，舊 ACS develop → turns/）}$$

**WriterResolve（session-send 對稱）**：

$$writer\_id = \begin{cases}
\text{使用者明確指定} & \to \text{採用} \\
\text{否則} & \to \texttt{main}\text{（本 session 自身更新，預設值，向後相容既有行為）}
\end{cases}$$

> 純本地 user/ai 對話輪次維持既有 `{n}-user.md`/`{n}-ai.md` 命名不變；$writer\_id \neq \texttt{main}$（如經 session-send 轉發）時沿用 session-send 已寫入之 `{inbox_dir}/{index}-writer-{writer_id}.md`，不重複寫入。

**State File 啟動寫入**（執行前，hook 識別層）：

$$\text{Write}(\texttt{.claude/hooks/state-\{session\_id\}.json},\; \{skill,\; mode,\; session,\; task,\; started\})$$

> **StrongRef**：What＝State File JSON 範本／When＝AddTurn 執行前寫入 State File 時／**MUST** 讀取 `references/confirm-templates.md` §State File JSON 範本 套用。

並行寫入（O1、O2）：

$$\text{Write}(\texttt{Dir/\{index\}-user.md},\; \text{user input 內容}) \quad [O1]$$

$$\text{Write}(\texttt{Dir/\{index\}-ai.md},\; \text{AI output 內容}) \quad [O2]$$

更新索引（O3、O4）：

$$\text{FmUpdate}(SESSION.md): turn\_count \mathrel{+}1,\; modified = \text{now} \quad [O3]$$

$$\text{Update}(SESSIONLIST.json): \text{append turn entry} \{index, user\_path, ai\_path, created\} \quad [O4]$$

$$R_3: \text{NotificationLaw（sessions-contract §四）}: \text{系統通知輪無 user 半步} \to \text{獨立 ai entry }\{index, ai, created\}\;(\text{無 user 鍵})\;\text{，index = max(SESSIONLIST}\cup\text{Dir 前綴)+1；不補 -user.md}$$

標髒（O5，session-send MarkDirty 對稱）：

$$\text{Append}(\texttt{sessions/\{session\}/INBOX.marker},\; \texttt{\{timestamp\}\textbackslash t\{writer\_id\}\textbackslash t \{relpath(Dir)\}/\{index\}-ai.md\textbackslash n}) \quad [O5]$$

> O5：本 session 產出新 turn 亦標髒自身 INBOX.marker，供跨 session 監看方（session-check 綁定同一 session 的其他 main）感知。

**Completion Gate**（O1–O5 全部驗證）：

$$R_2: \text{Gate} = \begin{cases}
O1: & \texttt{Dir/\{index\}-user.md} \;\exists \wedge \text{非空（系統通知輪免，}R_3\text{）} \\
O2: & \texttt{Dir/\{index\}-ai.md} \;\exists \wedge \text{非空} \\
O3: & SESSION.md.turn\_count = n \\
O4: & SESSIONLIST.json.\text{latest.ai\_path} = \texttt{Dir/\{index\}-ai.md} \\
O5: & \texttt{INBOX.marker}\;\text{末行} = \texttt{\{...\}\textbackslash t \{relpath(Dir)\}/\{index\}-ai.md}
\end{cases} \to \begin{cases} \forall\; O_i \text{ pass} & \to \text{清除 State File} \\ \exists\; O_i \text{ fail} & \to \text{回報缺漏項 + 補救執行} \end{cases}$$

**State File 結束清除**（Gate 通過後）：

$$\text{Delete}(\texttt{.claude/hooks/state-\{session\_id\}.json})$$

### MetadataUpdate 模式

$$\text{AI 重新判斷}: \begin{cases}
title & \to \text{依當前 session 完整內容重新生成摘要標題} \\
tags & \to \text{依當前 session 內容重新判斷主題標籤}
\end{cases}$$

$$\text{FmUpdate}(SESSION.md): title \mid tags,\; modified = \text{now}$$

> 只更新使用者明確指定的欄位，不覆蓋其他 frontmatter。

### StatusUpdate 模式

$$\text{Value} = \texttt{concluded} \mid \texttt{active}\;\text{（positional，封閉枚舉，與 session-id 形狀不撞）}$$

$$(\text{Value} = concluded) \to \text{向使用者確認}:$$

> **StrongRef**：What＝concluded 確認提示範本／When＝StatusUpdate Value=concluded 向使用者確認時／**MUST** 讀取 `references/confirm-templates.md` §StatusUpdate concluded 確認提示 套用。

$$\text{使用者} = \begin{cases}
yes & \to \text{FmUpdate}(SESSION.md,\; concluded = true,\; modified = \text{now}) \\
no & \to \text{中止} + \text{回報「取消，concluded 未更新」}
\end{cases}$$

$$(\text{Value} = active) \to \text{直接}: \text{FmUpdate}(SESSION.md,\; concluded = false,\; modified = \text{now})$$

## Step 4: Confirm

> **StrongRef**：What＝Confirm 通用輸出與 BackfillMissing 額外顯示範本／When＝Step 4 Confirm 回報時／**MUST** 讀取 `references/confirm-templates.md` §Confirm 輸出範本（通用＋BackfillMissing） 套用。

**BackfillMissing 自主判斷律**：補齊後主動評估 title/tags 是否仍準確反映主題；已顯著演化就在 Confirm 提示下行，不強制自動執行（控制權留使用者）：
```
→ 對話主題已演化，建議 /session-update --meta 更新 title/tags
```

> **StrongRef**：What＝MetadataUpdate／StatusUpdate 額外顯示範本／When＝Step 4 Confirm 回報時／**MUST** 讀取 `references/confirm-templates.md` §Confirm 輸出範本（MetadataUpdate／StatusUpdate） 套用。

$$\delta(\text{session-update}) = \underbrace{\text{SessionResolve}(\text{session-current} \to \text{P2:session-find} \to \text{確認} \to \text{FmUpdate}) \to \text{AutoBind}(\sim\exists\;cc\text{-}id \in claude\_session\_ids \to \text{append})}_{\text{SD1}} \to \text{ModeDetect}(BackfillMissing \mid MetadataUpdate \mid StatusUpdate) \to \text{Execute}\left(BackfillMissing: \forall\;ccs \in claude\_session\_ids\;(\neg discuss\_ccs) \to \text{委派 session-from-id --acs} \to \underbrace{\forall\;\text{缺漏輪}: \text{StateFile}_{open} \to \text{WriterResolve} \to O1{-}O5 \to \text{Gate}(O1..O5) \to \text{StateFile}_{close}}_{\text{SD2 內部 AddTurn op}} \mid MetadataUpdate: title/tags \mid StatusUpdate: concluded[true \to \text{確認}]\right) \to \text{Confirm}$$
