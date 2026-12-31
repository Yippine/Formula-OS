---
name: session-current
description: session-current
compatibility: "Claude Code only"
desc-omitted: grammar
argument-hint: ""
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [sessions-contract]
related: []
type: tool
context-cost: light
scope: core
---

# Session Current
## 定義
$$\text{SessionCurrent}() = \text{ProjectResolve} \to \text{GroundTruth}(\text{env}) \mid \text{FallbackLatest}(\text{dir}) \to \text{DisplayID}$$
## 規則
$$R_1:\;\text{寫入類流程只認 GroundTruth（環境變數），Fallback 結果僅供顯示並附警語}；\;∵\;\text{fallback 取最新 mtime 為推測值，多窗下會綁錯 session}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；讀 CLAUDE_CODE_SESSION_ID 與 sessions 目錄，供 session-mode 等引用。

## Step 1: ProjectResolve
$$\text{folder} = \$\text{PWD.replace}("/",\;"-") \quad \text{（完整替換，含首 "−"，e.g. ~/... → -home-user-...）}$$

$$\text{dir} = \texttt{\textasciitilde/.claude/projects/\{folder\}/}$$

## Step 2: GroundTruth（260711 修復：env 確定值 ≻ mtime 推測）
$$\text{session\_id} = \begin{cases}
\texttt{\$CLAUDE\_CODE\_SESSION\_ID} \neq \emptyset \;\wedge\; \exists\;\texttt{dir/\{id\}.jsonl} & \to \text{直接採用（harness 注入之確定性地面真相，無誤判可能，免警語）} \\
\text{env 缺失} \vee \text{sanity 失敗} & \to \text{FallbackLatest}
\end{cases}$$

```bash
id="$CLAUDE_CODE_SESSION_ID"
if [ -n "$id" ] && [ -f ~/.claude/projects/{folder}/"$id".jsonl ]; then
  echo "$id"                                          # GroundTruth（CC 2.1.206 實證 260711）
else
  ls -t ~/.claude/projects/{folder}/*.jsonl | head -1  # FallbackLatest，MUST 附 MultiWindowWarn
fi
```

$$\text{FallbackOnly}: \text{FallbackLatest 結果只可顯示，標註「推測值，禁止用於任何寫入（綁定／state／turn）」；寫入類流程（session-mode 等）一律只認 GroundTruth，空則 ABORT}$$

$$\text{FallbackLatest}(\text{dir}) = \operatorname{argmax}_{\,\text{mtime}}(\text{dir/*.jsonl}) \quad \text{（推測值，多視窗並存時會誤判——260711 實錘：8 視窗場景 argmax 抓到他窗 id）}$$

## Step 3: DisplayID
$$\text{session\_id} = \text{GroundTruth.id} \mid \text{basename}(\text{FallbackLatest},\;".jsonl")$$

$$\text{MultiWindowWarn（僅 Fallback 路徑）}: \text{FallbackUsed} \to \textbf{恆}\text{附警語}\texttt{"⚠️ 環境變數 CLAUDE\_CODE\_SESSION\_ID 不可用，已 fallback 取最新 mtime，此 id 可能非本視窗真實 id，多視窗並存時請手動核對（推測值，禁止用於任何寫入：綁定／state／turn）"}$$

$$\text{output}: \text{session\_id} \;\Big|\; \texttt{claude --resume \{session\_id\}} \;\Big[\;\Big|\;\text{MultiWindowWarn}\;\Big]$$

## Step 4: BindingDisplay（G 案，fork 模型下常態多綁）
$$\text{Bindings} = \{s \in \text{Glob}(\texttt{.ai-core/sessions/*/SESSION.md}, \overline{archived/}) \mid \text{session\_id} \in s.claude\_session\_ids \cup \{s.claude\_session\_id\}\}$$

$$\text{ActiveTarget} = \text{ReadState}(\texttt{.claude/state/session-mode-\{session\_id\}.json}).acs\_session\_id \mid \bot$$

$$\text{output} = \begin{cases}
\text{Bindings} = \emptyset & \to \texttt{"綁定 ACS：（無）"} \\
\text{Bindings} \neq \emptyset & \to \texttt{"綁定 ACS（全列）："} + \forall\; b \in \text{Bindings}: \texttt{"\{b.acs-id\}\{● 若 } b.acs\text{-}id = ActiveTarget\text{\}  最後同步：\{SESSIONLIST.json.turns[-1].created\}（turn \#\{index\}）"}
\end{cases}$$

> fork 模型下一 CCS 可綁多 ACS（同一 CCS 反覆執行 from-* 即建新 ACS），故全列而非挑一；「● 作用中」標記取自 Step 5 ModeDisplay 的 state file 指定目標，不由本步驟猜測哪個為主。

> **last-synced 資料源**：`SESSIONLIST.json.turns[-1].created`（turn 級精度，對應「內容真的被寫入」的瞬間），非 `SESSION.md.modified`（metadata 更新亦會刷新，精度不足會誤報，理由見 I9-FG §七）。

## Step 5: ModeDisplay（F 案）
$$\text{ReadState}(\texttt{.claude/state/session-mode-\{session\_id\}.json}) \to \begin{cases}
\exists \wedge \text{未逾 TTL(2h)} & \to \texttt{"Session 模式：啟用中（目標 ACS：\{acs\_session\_id\}，TTL 剩餘 \{t\}）"} \\
\sim\exists \vee \text{逾 TTL} & \to \texttt{"Session 模式：未啟用"}
\end{cases}$$

---

$$\delta(\text{session-current}) = \text{ProjectResolve}(PWD{\to}folder{\to}dir) \to \text{GroundTruth}(\texttt{\$CLAUDE\_CODE\_SESSION\_ID} \wedge \exists\,\texttt{dir/\{id\}.jsonl} \to \text{確定值}) \mid \text{FallbackLatest}(\operatorname{argmax}_{mtime}(\texttt{*.jsonl}) + \textbf{恆}\text{MultiWindowWarn}) \to \text{DisplayID}(session\_id + \text{resume-cmd}) \to \text{BindingDisplay}(\text{Glob SESSION.md} \ni claude\_session\_ids{\to}\text{全列}\{\text{acs-id}+\text{last-synced}+\text{●作用中}\}_{0..N}) \to \text{ModeDisplay}(\text{ReadState}(\texttt{session-mode-\{id\}.json}) \to \text{啟用態+TTL 剩餘} \mid \text{未啟用})$$
