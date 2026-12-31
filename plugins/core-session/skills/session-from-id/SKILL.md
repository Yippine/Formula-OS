---
name: session-from-id
description: "CC session id → 建新 AIC session 並全量鏡像匯入（user+ai 全量 parse，非 md 策展；每次執行建一個新 ACS）"
argument-hint: "{ccs-id}"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [session-from-md]
related: [session-create, session-from-current]
type: conversion
context-cost: medium
scope: core
---

# Session From ID
## 定義
$$\text{SessionFromId}(\text{ccs-id}) = \text{Locate} \to \text{JsonlExtractFull} \to \text{ForkDetect} \to \text{Scaffold} \to \text{TurnsWrite} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{依 ccs-id 全量鏡像 user＋ai 對話，建新 session 後寫 turns}；\;∵\;\text{半量匯入會使 session 內容殘缺}；\;\text{執行者：自律}$$
$$R_2\,(\text{sessions-contract §十 投影}):\;\text{CC jsonl 唯讀，永不回寫}；\;∵\;\text{它是唯一合法讀取源}；\;\text{執行者：自律}$$
$$R_3\,(\text{AppendOnlyLaw §十一}):\;\text{恆建新檔、不覆寫既有 turn，撞號則 }\max{+}1；\;\text{執行者：自律}$$
## 架構
無腳本；讀 CC jsonl，寫 SESSION.md 與 turns/；關聯 session-from-current。

> **一句話語意**：每次執行 = 建一個新 ACS 並全量匯入該 CCS 的對話內容（fork 模型；同一 CCS 可被匯入多次，各建各自的 ACS）。`--acs {acs-id}` 為內部/委派參數，供 `session-from-current` 與 `session-update` 補齊缺漏 turn 時委派使用，不進使用者教學。

> **分工律**：`session-from-md` = 人工策展層（md 半結構化片段，使用者精選）；`session-from-id` = 全量鏡像層（不經人工節錄，jsonl 全部 RealUserTurns + 對應 ai text 逐輪落地）。兩者共用 JsonlExtract 機制（見 `session-from-md` §JsonlExtract），本 skill 為「全量套用」版本，不做片段過濾。

## Step 1: Locate
$$ccs\text{-}id = \text{args}[0] \quad (\sim\exists \to \text{中止} + \text{回報「缺少 ccs-id」})$$

$$encoded = PWD.\text{replace}(\texttt{/},\;\texttt{-})$$

$$\text{JsonlPath} = \texttt{\textasciitilde/.claude/projects/\{encoded\}/\{ccs\text{-}id\}.jsonl}$$

$$\sim\exists\;\text{JsonlPath} \to \text{中止} + \text{回報「找不到此 CC session jsonl」}$$

## Step 2: JsonlExtractFull
$$\text{RealUserTurns} = \{m \mid m.type = user,\; \sim tool\_result,\; \sim\text{系統前綴}\}$$

$$\text{系統前綴} = \{\texttt{<command-},\; \texttt{<local-command},\; \texttt{<system-reminder},\; \texttt{Base directory}\}$$

$$ai\_turns\_map[i] = \bigoplus_{m \in (u_i,\, u_{i+1})} \{c.text \mid c.type = text,\; |c.text| > 30\}$$

> 依 sessions-contract §十七 ContentScopeLaw：只收 user 原文 + AI text 輸出中的結論與依據，**不收** tool 呼叫參數 / 工具原始輸出 / 重試等執行軌跡（`ai_turns_map` 聚合只取 `type=text` 內容區塊，天然排除 tool_use/tool_result）。

$$\text{Turns}_{\text{全量}}[\;] = \{(n,\; \text{RealUserTurns}[n].content,\; ai\_turns\_map[n])\}_{n=1}^{|\text{RealUserTurns}|}$$

## Step 3: ForkDetect
$$\text{ExistingAcs} = \{s \in \text{Glob}(\texttt{.ai-core/sessions/*/SESSION.md}) \mid ccs\text{-}id \in s.claude\_session\_ids\}$$

$$\exists\;\text{ExistingAcs} \to \text{對話提示（不阻擋、不自動猜血緣；靜默略過＝禁）}: \texttt{"此 CCS 已有 ACS \{ids\}，本次另建新檔（fork）"}$$

$$\sim\exists\;\text{ExistingAcs} \to \text{跳過}$$

## Step 4: Scaffold
$$acs\text{-}id = \texttt{--acs}\;\text{arg}\;\text{（內部/委派參數：指定時不建新 ACS，改為補齊該 ACS 缺漏 turn）} \mid \text{恆建新 ACS}$$

$$\begin{cases}
\text{內部委派模式}(\exists\;\texttt{--acs}) & \to \text{Read}(SESSION.md + SESSIONLIST.json) \to \text{FmUpdate}(claude\_session\_ids \mathrel{+}= [ccs\text{-}id]\;\text{若尚未存在}) \to \text{BackfillMissing}(\text{Turns}_{\text{全量}} \setminus \text{既有 turns}) \\
\text{一般模式}(\sim\exists\;\texttt{--acs}) & \to \text{TitleGen}(\text{Turns}_{\text{全量}}[1].content_{前200字}) \to \text{IDGen} \to \text{Scaffold}(\text{比照 session-create：}\texttt{turns/develop/}+\texttt{turns/discuss/}，develop\_ccs{:}null，discuss\_ccs{:}[\,]，claude\_session\_ids{:}[ccs\text{-}id])
\end{cases}$$

$$\text{BackfillMissing}: \forall (n, u, a) \in \text{Turns}_{\text{全量}},\; n \notin \text{既有 SESSIONLIST.turns 索引} \to \text{寫入新 turn（IndexAllocLaw：} index = \max(\text{既有 index}) + 1\text{，禁撞號}）$$

IDGen 依 AcsIdLaw＋IdFormatLaw `{yyMMdd}-{slug}`，比照 session-create MetaGen：TitleGen 的中文標題只進 `title`，id 意譯成英文 kebab-case；中文或大寫 slug、帶 hhmmss 由 h28 擋。BackfillMissing 撞號取 `max+1`（R_3）。

## Step 5: TurnsWrite
$$\forall (n,\; u,\; a) \in \text{待寫 Turns}:\; i = n\;（\text{一般模式}）\mid \max(\text{既有 index})+1\;（\texttt{--acs}\text{ 補齊}）$$

$$\text{Write}(\texttt{TurnsDir(develop)/\{i:03d\}-user.md},\; u)$$

$$\text{Write}(\texttt{TurnsDir(develop)/\{i:03d\}-ai.md},\; a \mid \texttt{（AI 回應未記錄）})$$

$$\text{Update}(SESSIONLIST.json.\text{turns}): \text{append}\;\{index: i,\; user,\; ai,\; created: \text{now}\}$$

$$\text{FmUpdate}(SESSION.md,\; turn\_count = |\text{turns}|,\; modified = \text{now})$$

## Step 6: Confirm
Confirm 輸出格式：MUST 遵循 `session-from-md/references/session-confirm-template.md`（欄位定義 + 格式範例），Confirm 步驟依模板填入實際值後輸出，並註明新建 ACS id 與匯入 turn 數。

$$\delta(\text{session-from-id}) = \text{Locate}(ccs\text{-}id \to jsonl) \to \text{JsonlExtractFull}(\text{RealUserTurns} + ai\_turns\_map,\;\text{ContentScopeLaw 濾執行軌跡}) \to \text{ForkDetect}(\exists\;\text{既有 ACS} \to \text{提示不阻擋}) \to \text{Scaffold}(\texttt{--acs}\;\text{內部委派} \to \text{IndexAlloc}\,\max{+}1 \mid \text{一般}\to\text{新建 ACS 比照 session-create}) \to \text{TurnsWrite} \to \text{Confirm}$$
