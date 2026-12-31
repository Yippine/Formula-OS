---
name: chat-bundle-create
description: "切割 view.jsonl bundles（cut）或 dispatch → resources/（dispatch）。"
argument-hint: "{view-slug} | --dispatch {bundle-slug} -t {task}"
user-invocable: true
layer: 1
type: tool
context-cost: heavy
blocked-by: [chats-contract]
blocks: []
references: [chats-contract]
related: [chat-read, chat-link, chat-sort]
scope: domain
domain_tag: gws
---

# Chat Bundle Create
## 定義
$$\text{Mode} = \begin{cases}
\text{cut} & \sim\!\texttt{--dispatch} \to \text{InputLoad} \to \text{Phase1Filter} \to \text{Phase2Slice} \to \text{BundleWrite} \to \text{Dashboard} \\
\text{dispatch} & \texttt{--dispatch}\;\{bundle\text{-}slug\}\;\texttt{-t}\;\{task\} \to \text{Dispatch}
\end{cases}$$

## 規則
$$\text{SourceLaw}: \text{chats-contract Law 0（來源＝個人帳號（`$PERSONAL_GMAIL_ACCOUNT`） 的 Google Chat；公司空間已不存在，既有 Pool 歷史唯讀）}$$

## 架構
references：260101-demo-ccb46b.md。

## Step 1: InputLoad
$$\text{arg[0] = view-slug} \to \text{Read}(\texttt{chat/views/\{view-slug\}.jsonl}) \to \text{messages}[\;]$$

$$\sim\text{arg[0]} \to \text{Glob}(\texttt{chat/views/*.jsonl}) \to \text{Ask（列出候選 slug）}$$

$$\text{命名規則參照 chats-contract Law 8}$$

## Step 2: Phase1 Filter
$$\text{myId} = users.json\text{ 中 }note=\texttt{"self"}\text{ 的 userId}$$

$$\text{Filter}(m) = \begin{cases}
\text{KEEP} & m.\text{spaceType} = \texttt{DIRECT\_MESSAGE} \\
\text{KEEP} & \text{myId} \in m.\text{mentionedUserIds} \\
\text{KEEP} & m.\text{mentionedUserIds} = \emptyset \;\wedge\; \text{IsContinuation}(m,\; \text{prev\_keep}) \\
\text{SKIP} & \text{others} \in m.\text{mentionedUserIds} \;\wedge\; \text{myId} \notin m.\text{mentionedUserIds}
\end{cases}$$

$$\text{IsContinuation}(m, \text{prev}) = \text{同 Space} \;\wedge\; \Delta t \leq 15\text{min} \;\wedge\; \text{語意延續} \to true$$

## Step 3: Phase2 SemanticSlice
$$\text{切割觸發} = \{\text{主題切換},\; \text{Space 切換},\; \Delta t > 4h,\; \text{語意斷裂}\}$$

$$\text{DM 附件延續原則}: \Delta t > 4h \;\wedge\; \text{空文字純附件} \;\wedge\; \text{語意連續} \to \text{合併入前 bundle}$$

$$\text{DM 鏡像合併}: \text{群組 + DM 同文字} \;\wedge\; \Delta t \leq 6\text{min} \to \text{合併，不建第二 bundle}$$

$$\text{Thread 納入}: isThreadReply = true \;\wedge\; \text{同脈絡} \to \text{納入對應 bundle}$$

$$\text{content-slug 生成}: \text{bundle 核心語意} \to \text{kebab-case，最多 5 個 token，全小寫}$$

## Step 4: BundleWrite
$$\text{bundle-slug} = \texttt{\{view-slug\}-\{n:02d\}-\{content-slug\}}$$

$$\text{Write}: \forall\; b_i \to \text{mkdir}(\texttt{chat/bundles/\{bundle-slug\}/}) \to \text{Write}(\texttt{chat/bundles/\{bundle-slug\}/bundle.jsonl})$$

$$\text{Skip 計算（不存檔）}: \text{View 訊息} \setminus \bigcup_i b_i \to \text{Dashboard 顯示，不寫檔}$$

## Step 5: Dashboard

```
✅ Bundle 切割完成

Input:  chat/views/{view-slug}.jsonl（{total} 則）
Filter: {keep} KEEP / {skip} SKIP

Bundles:
  chat/bundles/{view-slug}-01-{content-slug}/bundle.jsonl  ({n} 則)
  chat/bundles/{view-slug}-02-{content-slug}/bundle.jsonl  ({n} 則)
  ...

→ Next: 逐一 dispatch（chats-contract Law 8 合規路徑）：
  task-create → chat-bundle-create --dispatch {bundle-slug} -t {task}
  → 本 session 所有 bundle dispatch 完畢且 view 非 pinned → 刪除 chat/views/{view-slug}.jsonl
```

---

## Dispatch 模式（`--dispatch {bundle-slug} -t {slug}`）

$$\text{args}: \texttt{--dispatch}\;\{bundle\text{-}slug\}\;\texttt{--task}\;T \mid \texttt{-t}\;T \to \texttt{.ai-core/tasks/\{T\}/}$$

$$\text{Path Derivation（同名映射律）}: \begin{cases}
\texttt{chat/bundles/\{slug\}/bundle.jsonl} \xrightarrow{mv} \texttt{\{target\}/resources/\{slug\}.jsonl} \\
\texttt{chat/bundles/\{slug\}/*.md} \xrightarrow{mv} \texttt{\{target\}/references/} \\
\texttt{chat/bundles/\{slug\}/*.\{pdf,docx,xlsx,pptx\}} \xrightarrow{mv} \texttt{\{target\}/resources/} \\
\texttt{\{target\}/resources/\{slug\}.jsonl} \to \texttt{\{target\}/references/\{slug\}.md}\quad\text{（同名，副檔名 .md，WriteMD）}
\end{cases}$$

$$\text{MD 內容}: \text{讀 bundle JSONL} \to \begin{cases}
\text{摘要} & \text{1-3 句核心內容} \\
\text{原文（已加標點）} & \text{/text-punctuate 處理後全文} \\
\text{附件處理結果} & \text{連結 × 類型 × 狀態 × 輸出路徑（表格）} \\
\text{Deferred} & \text{待處理連結 × 原因 × 建議行動（表格）}
\end{cases}$$

$$\text{AD-HOC MD 禁止}: \text{references/\{slug\}.md 必須透過此模式建立，不得手動命名}$$

$$\text{CleanUp}: \texttt{rmdir chat/bundles/\{slug\}/}\text{（空目錄）}$$

```
✅ Bundle dispatch 完成

Bundle: chat/bundles/{slug}/bundle.jsonl → tasks/{T}/resources/{slug}.jsonl
MD:     tasks/{T}/references/{slug}.md（同名映射律）
```

---

$$\delta(\text{chat-bundle-create}) = \begin{cases}
\text{cut} & \to \text{InputLoad} \to \text{Phase1Filter} \to \text{Phase2Slice} \to \text{BundleWrite}(\texttt{chat/bundles/\{slug\}/bundle.jsonl}) \to \text{Dashboard} \\
\text{dispatch} & \to \text{Resolve}(\texttt{bundles/\{slug\}/}) \to \text{mv}(\texttt{bundle.jsonl→resources/\{slug\}.jsonl,\;*.md→references/,\;bin→resources/}) + \text{WriteMD}(\texttt{\{slug\}.md})\;\text{（同名映射律）} \to \text{rmdir}
\end{cases}$$
