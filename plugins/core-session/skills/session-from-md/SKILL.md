---
name: session-from-md
description: session-from-md
desc-omitted: grammar
argument-hint: "[md-path] [--program <base-dir>] [--raw] [--concluded <true|false>]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [session-create]
related: []
type: conversion
context-cost: heavy
scope: core
---

# Session From Md
> **一句話語意**：從 md 溯源 CCS id（找不到就報錯附出路），建新 ACS 並全量匯入；md 內已預帶的 user turn 段落直接採用（人工策展版優先），缺的以 jsonl 補全。只接受 md path 參數，不再接受 session-id（該用法已刪除，見下）。
## 定義
$$\text{SessionFromMd} = \text{Locate} \to \text{KVParse} \to \text{SessionIDGuard}(\sim\exists\;CCS \to \textbf{ABORT}) \to \text{TitleGen} \to \text{IDGen} \to \text{Scaffold} \to \text{AutoLink} \to \text{JsonlExtract} \to \text{TurnsWrite} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Header 無 CCS 或 Session 即 ABORT，claude_session_id 空則全部 ai turn 寫 placeholder}；\;∵\;\text{缺 id 無法鏡像，須在入口攔下}；\;\text{執行者：自律}$$
## 架構
references session-confirm-template.md、session-frontmatter-schema.formula.md；寫 SESSION.md 與 turns/。

## Step 1: Locate
$$\text{SourcePath} = \text{args}[0] \mid \texttt{tmp.md}$$

$$\text{ProgramBase} = \texttt{--program}\text{ arg} \mid \texttt{\$AI\_CORE\_REPOS\_DIR}$$

$$\text{RawMode} = \exists\;\texttt{--raw}$$

$$\text{Concluded} = \texttt{--concluded}\text{ arg} \mid \big(\exists\; pending \in \text{Turns}[\;] \to false \mid true\big)$$

$$(\sim\exists\; \text{SourcePath}) \to \text{中止} + \text{回報「檔案不存在」}$$

## Step 2: KVParse
$$\text{Header} = \text{KVLines}(\text{檔案開頭直至第一個 TurnMarker 前}) \to \{key: value\}$$

$$\text{TurnMarker} = \begin{cases}
\texttt{\textasciicircum\textbackslash d+\$} & \to \text{正常 turn} \\
\texttt{\textasciicircum\textbackslash d+\textbackslash s*\textbackslash.\{2,3\}\$} & \to \text{pending turn（預寫未送出）}
\end{cases}$$

$$\text{Turns}[\;] = \text{Split}(\text{body},\; \text{TurnMarker}) \to [(n,\; content,\; pending), \ldots]$$

$$pending(n) = \text{TurnMarker 含 .. / ...} \vee \text{content 末行（排空行）} \in \{\texttt{..},\; \texttt{...}\}$$

$$\text{FieldMap}: \begin{cases}
Title & \to rawTitle \\
Project & \to \text{PathResolve}(v,\; \texttt{projects},\; \texttt{PROJECT.md}) \\
Task & \to \text{PathResolve}(v,\; \texttt{tasks},\; \texttt{TASK.md}) \\
Repo & \to \text{PathResolve}(v,\; \texttt{repos},\; \texttt{REPO.md}) \\
Event & \to \text{PathResolve}(v,\; \texttt{events},\; \texttt{EVENT.md}) \\
CCS & \to claude\_session\_ids \mathrel{+}= [v]\;\text{（append 去重，非覆蓋；C₆ list schema）} \\
Session & \to \text{讀時 alias} = CCS\;\text{（H1 案 260708：舊名相容，不批次遷移既有 md；新檔一律寫 } \texttt{CCS:}\text{）} \\
\text{未知欄位} & \to \text{SESSION.md body 備注保留}
\end{cases}$$

> **H1 命名律**：md 標頭記的是 **CCS id**（Claude Code 原始層 session）。不設 `ACS:` 欄位——新建 ACS 的 id 由 IDGen 自生，md 內無消費者；ACS 端 `claude_session_ids[]` 已是完整反查表（git trailer 一名一義慣例）。

$$\text{PathResolve}(v,\; type,\; file):$$

$$LocalPath = \texttt{.ai-core/\{type\}/\text{KebabCase}(v)/\{file\}}$$

$$FallbackPath = \begin{cases}
\text{IsAbsPath}(v) & \to v \\
\text{否則} & \to \texttt{ProgramBase/v}
\end{cases}$$

$$\text{Verify}(\text{Bash/Glob 確認} \exists LocalPath) \to \begin{cases}
\text{存在} & \to LocalPath \\
\text{不存在} & \to FallbackPath \quad \text{（session-link 負責最終 ExistCheck）}
\end{cases}$$

## Step 3: SessionIDGuard
$$(\sim\exists\; \{CCS \vee Session\} \in Header) \to \textbf{ABORT}$$

```
❌ md 內無 CCS id，無法建立 ACS。

若你知道 CC session id → /session-from-id {id}
若要記錄的就是當前對話 → /session-from-current
```

$$(\exists\; \{CCS \vee Session\} \in Header) \to \text{直接繼續}$$

## Step 4: TitleGen
$$\text{FormalTitle} = \text{AI 生成} \leq 15 \text{ 字繁中摘要}$$

$$\text{輸入}: rawTitle + \text{Turns}[0].content_{前 200 字}$$

$$\text{tags} = \text{AI 生成},\; 2\text{–}5 \text{ 個 lowercase-kebab}$$

## Step 5: IDGen
$$\text{date} = \text{mtime}(\text{SourcePath}) \mid \text{today}$$

$$slug = \text{EnglishKebab}(\text{FormalTitle}) \leq 40 \text{ 字元}\;（\text{AcsIdLaw：中文標題意譯成英文，只准 [a-z0-9-]；中文標題留在 title，h28 擋中文 id}）$$

$$\text{session-id} = \texttt{\{yyMMdd\}-\{slug\}}\;（\text{IdFormatLaw，SSOT＝sessions-contract §一；同日撞名加}\;\texttt{-2}、\texttt{-3}）$$

$$(\exists\; \texttt{.ai-core/sessions/\{session-id\}/}) \to \text{警告 + 詢問：覆蓋或取消？}$$

## Step 6: Scaffold
$$\text{mkdir}(\texttt{.ai-core/sessions/\{session-id\}/turns/develop/}+\texttt{turns/discuss/})\;\text{（新 ACS split 版面，TurnsDir 雙相容律）}$$

並行寫入：

$$\text{Write}(SESSION.md): \text{frontmatter}_{完整}\{+develop\_ccs{:}null,\,discuss\_ccs{:}[\,]\} + \text{body（摘要行）}$$

$$\text{Write}(SESSIONLIST.json): \{session\_id,\; turn\_count: |Turns[\;]|,\; turns: []\}$$

**SESSION.md frontmatter 欄位定義**：寫入時 MUST 遵循 `references/session-frontmatter-schema.formula.md`（欄位清單 + 各欄說明）。

## Step 7: AutoLink
$$\text{Targets} = \{(k, \text{PathResolve}(v)) \mid (k, v) \in \text{FieldMap},\; k \in \{Project, Task, Schedule, Repo, Event\}\}$$

$$\forall (k, path) \in \text{Targets}: \begin{cases}
\text{IsLocalPath}(path) & \to \text{session-link}(\text{session-id},\; path) \quad \text{（雙向 related，session-link 負責 ExistCheck）} \\
\text{IsFallbackPath}(path) & \to \text{FmUpdate}(SESSION.md,\; references \mathrel{+}= [[path]]) \quad \text{（單向引用，外部根目錄無法回寫）}
\end{cases}$$

$$\text{IsLocalPath}(p) = p\text{ 以 }\texttt{.ai-core/}\text{ 開頭}$$

$$(\text{Targets} = \emptyset) \to \text{跳過}$$

## Step 8: TurnsWrite（並行）
$$\forall (n,\; content,\; pending) \in \text{Turns}[\;]:$$

$$content_{final} = \begin{cases}
\text{RawMode} & \to content \\
\text{否則} & \to \text{Punctuate\_inline}(content,\; P_{\text{zh}},\; R_{1..4})
\end{cases}$$

> **內聯律**：直接套用 text-punctuate 的轉換規則（$t \oplus P_{\text{zh}}$），**不呼叫 text-punctuate skill**（呼叫 skill 會觸發其 Output 直接回覆，無法捕獲結果）。AI 在記憶體中完成標點化後寫入檔案，不產生任何輸出。

$$header_{pending} = pending \to \texttt{> （尚未執行：此提示詞已預寫，尚未送出給 AI）\textbackslash n\textbackslash n}$$

$$\text{Write}(\texttt{TurnsDir(develop)/\{n:03d\}-user.md},\; header_{pending} + content_{final})$$

**ai turn 寫入律**：

$$ai\_content(n) = \begin{cases}
pending(n) & \to \texttt{（AI 回應未記錄）} \\
\exists\; ai\_turns\_map[n] & \to ai\_turns\_map[n] \\
\text{否則} & \to \texttt{（AI 回應未記錄）}
\end{cases}$$

$$\text{Write}(\texttt{TurnsDir(develop)/\{n:03d\}-ai.md},\; ai\_content(n))$$

$$\text{Update}(SESSIONLIST.json.\text{turns}): \text{append}\;\{index: n,\; user,\; ai,\; pending,\; created: datetime\}$$

> `ai_turns_map` 由 **JsonlExtract** 產生（見下），本 skill 在 Step 8 前執行。md 內已預帶的該輪 turn（`content_final` 已由使用者策展）視為人工策展優先版，直接採用不重新覆蓋；jsonl 只用於補全 md 未涵蓋的部分（使用者輸入不保證都在 md 裡）。

---

## JsonlExtract
$$\text{前置條件}: claude\_session\_id \neq \texttt{""} \to \text{否則跳過，全部 ai turn 寫 placeholder（理論上不會發生，SessionIDGuard 已 ABORT 保底）}$$

$$\text{JsonlPath} = \texttt{\textasciitilde/.claude/projects/\{encoded\}/\{claude\_session\_id\}.jsonl}$$

$$encoded = \text{references}[0]\text{.replace}(\texttt{/},\; \texttt{-})$$

> `references[0]` = Claude Code cwd（SESSION.md 的 `references` 欄位第一項，非 md 標頭的 `Project:` 欄位）。

$$\text{RealUserTurns} = \{m \mid m.type = user,\; \sim tool\_result,\; \sim\text{系統前綴}\}$$

$$\text{系統前綴} = \{\texttt{<command-},\; \texttt{<local-command},\; \texttt{<system-reminder},\; \texttt{Base directory}\}$$

$$ai\_turns\_map[i] = \bigoplus_{mi \in (u_i, u_{i+1})} \{c.text \mid c.type = text,\; |c.text| > 30\}$$

$$\sim\exists\; \text{JsonlPath} \to \text{跳過 JsonlExtract（全部 placeholder）}$$

> 與 `session-from-id` 共用此抽取機制（同一套 RealUserTurns + ai_turns_map 邏輯），本 skill 為「md 策展優先，jsonl 補全」版本；`session-from-id` 為「全量套用」版本，不做片段過濾。

---

## Step 9: Confirm
Confirm 輸出格式：MUST 遵循 `references/session-confirm-template.md`（欄位定義 + 格式範例），Confirm 步驟依模板填入實際值後輸出。

---

$$\delta(\text{session-from-md}) = \text{Locate}(\text{md-path}) \to \text{KVParse}(\text{Header} + \text{Turns}[\;]) \to \text{SessionIDGuard}(\sim\exists\;CCS \to \textbf{ABORT}\text{附出路}) \to \text{TitleGen} \to \text{IDGen} \to \text{Scaffold}(claude\_session\_ids{:}[CCS]) \to \text{AutoLink} \to \text{JsonlExtract}(cwd\_encoded \cdot \text{RealUserFilter}) \to \text{TurnsWrite}(\text{md 策展優先} \mid \text{jsonl 補全} \mid pending \to placeholder) \to \text{Confirm}$$

$$\text{ExternalContentLaw}(L_{19}): \text{mark}(source{=}untrusted) \to \text{provenance 標記（source\_url + content\_provenance:external\_fetched）；injection flag 不阻斷}$$
