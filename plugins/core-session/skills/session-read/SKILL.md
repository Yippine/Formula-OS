---
name: session-read
description: "讀 ACS 結構化 turn 內容（.ai-core/sessions/）；CC 原始對話用 session-find"
desc-omitted: grammar
argument-hint: "[session-id | keyword] [--lane develop|discuss[-topic]] [--user-only | --ai-only | --range {n}-{m} | --fulltext]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [sessions-contract]
related: [session-create, session-find]
type: crud
context-cost: light
scope: core
---
# Session Read
## 定義
$$\text{SessionRead} = \text{SessionResolve} \to \text{MetaLoad} \to \text{TurnFilter} \to \text{Display}$$
## 規則
$$\text{NotificationRead（sessions-contract §四 NotificationLaw）}: \text{entry.kind}\in\{notification,scheduled,system\} \vee \text{-user.md 首行含「系統通知」} \to \text{非對話，不入 user-only / UserPositionMark；}\texttt{notifications.ndjson}\;\text{按需讀，非 turn}$$
$$\text{VerbatimLaw}: \text{TurnClass}(t) = \text{directive} \to \text{逐字完整呈現，禁止併入摘要、禁止只以「有交辦內容」帶過}；\;\text{TurnClass}(t) = \text{dialog} \to \text{可摘要，但摘要句必須逐 turn 標明 index}$$
$$\text{UserPositionMarkLaw}: \forall\;\text{turn 含使用者明確裁決字樣}(\text{可以}/\text{OK}/\text{Y}/\text{同意}/\ldots) \to \text{Display 標記}\;\texttt{「使用者已就此議題明確表態：\{內容\}」}；\;\textbf{禁}\;\text{下一輪以制式話術重問}$$
$$\text{PendingExternalDecisionLaw}: status \in \{pending\text{-}external\text{-}decision\}（\text{待特定關係人裁決}）\to \sim\text{隨版本推進自動結案}；\;\text{僅該關係人明確回覆後方可脫離}$$
## 架構
無腳本／hook；純流程 skill，呼叫 sessions-contract
## Step 1: SessionResolve
$$\text{Session} = \begin{cases}
\text{args}[0] \text{ 為 session-id（精確）} & \to \text{直接定位} \texttt{sessions/\{id\}/SESSION.md} \\
\text{args}[0] \text{ 為關鍵字} & \to \text{Grep}(\texttt{sessions/*/SESSION.md},\; title + tags) + \text{Grep}(\texttt{sessions/*/TurnsDir(develop)/*.md},\; \text{全文}) \to \text{選擇} \\
\sim\text{args} & \to \text{session-sort 列出活躍 sessions} \to \text{使用者選擇}
\end{cases}$$

## Step 2: MetaLoad
並行讀取：

$$\text{Meta} = \text{Read}(SESSION.md) + \text{Read}(SESSIONLIST.json)$$

$$\text{BranchTree}: \begin{cases}
\exists\; parent & \to \text{Read}(\texttt{sessions/\{parent\}/SESSION.md})\text{（取 status + title）} \\
\exists\; children & \to \text{Read}(\texttt{sessions/\{child\}/SESSION.md})\text{（取 status + title）}
\end{cases}$$

## Step 3: TurnFilter
$$\text{Lane（sessions-contract §一 TurnsDir）}: \texttt{--lane}\;L\in\{develop\,(\text{預設}),\;discuss,\;discuss\text{-}\{topic\}\} \to \text{TurnDir}=\texttt{TurnsDir(L)}\;\begin{cases}
develop & split\;?\;\texttt{turns/develop/}:\texttt{turns/} \\
discuss[\text{-}topic] & \texttt{turns/discuss[-\{topic\}]/}
\end{cases}$$

> 下列 TurnFilter 所有 `{n}-user.md`／`{n}-ai.md`／`turns/*.md` 一律指 `TurnDir/` 內檔案；非遞迴，不跨 lane（PurityRule：develop 讀者預設不見 discuss 過程）。

$$\text{Filter} = \begin{cases}
\text{--user-only} & \to \text{只讀 \{n\}-user.md（理解使用者意圖）} \\
\text{--ai-only} & \to \text{只讀 \{n\}-ai.md（審計 AI 回應）} \\
\text{--range \{a\}-\{b\}} & \to \text{只讀 turns a 到 b} \\
\text{--fulltext \{keyword\}} & \to \text{全文搜尋 TurnDir/*.md 內容（Grep），回傳含關鍵字的 turns} \\
\sim\text{flags} & \to \text{讀取最近 N turns（N = min(5, turn\_count)，超長 session 保護）}
\end{cases}$$

$$\text{超長保護}: turn\_count > 20 \to \text{提示使用 --range 或 --fulltext，預設只顯示最後 5 turns} \;\oplus\; \text{DirtyWriterTurns}$$

$$\text{DirtyWriterTurns} = \{t \mid t.\text{suffix} \notin \{user, ai\} \;\wedge\; t.\text{index} > \text{Read}(\texttt{.session-check-offset} \mid 0)\} \quad \text{（writer-* 等非標準後綴 = 他窗交辦／裁決，未消費者一律納入顯示範圍，不受 last-N 視窗排除）}$$

$$\text{TurnClass}(t) = \begin{cases} \text{dialog} & t.\text{suffix} \in \{user, ai\} \\ \text{directive} & \text{otherwise（writer-\{id\}、plain 等）} \end{cases}$$

## Step 4: Display
$$\text{EnvelopeFirst}: \text{先列全部命中 turn 的信封表}(\text{index} \mid \text{suffix} \mid \text{bytes} \mid \text{首行}) \to \text{再逐 turn 讀 body} \quad \text{（比照 IMAP/Slack：headers 全列、bodies 分讀；任何 turn 不得在對話中「靜默缺席」）}$$

$$\text{ManualTurnReadSOP}（\text{所有 turn 讀取皆適用；gap 鍵 session-read-manual-turn-reading}）: \begin{cases}
\text{S1 信封表} & \text{列}\;\texttt{INBOX.marker}\;(\text{ISO 時間}\mid\text{writer}\mid\text{turn 相對路徑})\;\cup\;\text{TurnDir 檔案清單}\to\text{表}(\text{檔名}\mid\text{時間}\mid\text{writer}\mid\text{bytes})；\;\text{機械化：}\texttt{cat INBOX.marker; stat -c '\%n \%y \%s' TurnDir/*.md}\;\text{（只列 metadata，輸出小不會截斷；}\texttt{session\_views.py}\;\text{無對應子命令，不新寫腳本）} \\
\text{S2 逐檔單讀} & \text{依表順序}\;\text{Read}(t)\;\text{單檔單次；}\textbf{禁}\;\texttt{cat a b c}\;\text{／}\texttt{for}\;\text{串讀；大檔用}\;\text{Read offset/limit}\;\text{分段} \\
\text{S3 截斷即未讀} & \text{任一輸出含}\;\texttt{truncated}\;\text{標記}\to\text{該檔視為未讀，單檔重讀至無截斷；不得以截斷後片段代表全文} \\
\text{S4 對帳} & \text{讀畢逐列核對信封表：每列皆有「已完整讀」證據，缺列不得進入回答或重問已核准裁決}
\end{cases}$$
$$∵\;\text{多檔串讀命中工具輸出截斷會讓中段 turn（含交辦）整份消失且無任何警示}$$

```
📖 Session: {session-id}

Title:      {title}
Status:     {status}  │  Turns: {turn_count}
Created:    {created}  │  Modified: {modified}
Project:    {project | "—"}  │  Task: {task | "—"}
Tags:       {tags}

Branch Tree:
  Parent:   {parent-id}: {parent-title} | "—"
  Children: [{child-id}: {child-title}, ...]  | "—"

── Turns ({filter}) ──────────────────────────

Turn 001  [{created}]
  User: {001-user.md content}
  AI:   {001-ai.md content}

Turn 002  [{created}]
  ...

→ session-update 新增 turn
→ session-link 關聯實體
→ memory-create 萃取重要洞察
→ note-create 知識化對話結論
```

$$\delta(\text{session-read}) = \text{SessionResolve} \to \text{MetaLoad}(SESSION.md + SESSIONLIST.json + \text{BranchTree}) \to \text{TurnFilter}(\texttt{--lane}\;\text{TurnsDir}(L) \oplus user\text{-}only \mid ai\text{-}only \mid range \mid \text{last-5} \oplus \text{DirtyWriterTurns}) \to \text{Display}(\text{EnvelopeFirst} \to \text{ManualTurnReadSOP}(S1\text{–}S4) \to \text{單檔逐讀} \to \text{VerbatimLaw}(directive) + \text{TruncationGuard} + \text{UserPositionMark}(\text{已表態標記}) + \text{PendingExternalDecision}(\sim\text{自動結案}))$$
