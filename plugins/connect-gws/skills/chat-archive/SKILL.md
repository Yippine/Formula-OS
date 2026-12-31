---
name: chat-archive
description: "GC auto-named Views（age > 7d）；pinned 不 GC；不碰 Pool。"
argument-hint: "[{view-name}] [--force-gc]"
user-invocable: true
layer: 1
type: crud
context-cost: light
destructive: true
blocked-by: [chats-contract]
blocks: []
references: [chats-contract]
related: [chat-update]
scope: domain
domain_tag: gws
---

# Chat Archive
## 定義
$$\text{ChatArchive} = \text{ViewsScan} \to \text{GCFilter} \to \text{StatsSummary} \to \text{UserConfirm} \to \text{Archive} \to \text{Dashboard}$$

$$\text{SourceLaw}: \text{chats-contract Law 0（來源＝個人帳號（`$PERSONAL_GMAIL_ACCOUNT`） 的 Google Chat；公司空間已不存在，既有 Pool 歷史唯讀）}$$
## 規則
$$R_1:\;\text{來源＝個人帳號 Google Chat（}\text{chats-contract Law }\text{0）；既有 Pool 歷史唯讀}；\;∵\;\text{公司空間已不存在}；\;\text{執行者}=\text{自律＋chats-contract}$$
$$R_2:\;\text{pinned 不 GC，不碰 Pool；}\text{auto-named 過 7 天且 }\text{bundle 已 dispatch }\text{才可 GC}；\;∵\;\text{避免誤刪未處理資料}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 chats-contract；資料 .ai-core/chat/（messages Pool／views／bundles）、spaces.json；下游 chat-bundle-create
## Step 1: ViewsScan
$$\text{Scan} = \text{Glob}(\texttt{.ai-core/chat/views/*.jsonl}) \to \forall v: \{name,\; mtime,\; age,\; size\}$$

$$\text{指定 view-name 時}: \text{僅掃描該 view 是否符合 GC 條件}$$
## Step 2: GCFilter
$$\text{GCFilter}(v,\; flag) = \begin{cases}
v \in \text{pinned} & \to \text{Keep（永不 GC）} \\
flag = \texttt{--force-gc} \wedge \text{BundleDispatched}(v) = \text{dispatched} & \to \text{Candidate（略過 age 限制）} \\
v \in \text{auto-named} \wedge age(v) \leq 7\text{d} & \to \text{Keep（未到期）} \\
v \in \text{auto-named} \wedge age(v) > 7\text{d} & \to \text{BundleDispatched}(v)\text{ 判斷（見 chats-contract Law 4）}
\end{cases}$$

$$\text{BundleDispatched}(v) \to \begin{cases}
\text{pending} & \to \text{Keep（尚有 bundle 未 dispatch）} \\
\text{never-bundled} & \to \text{⚠️ 提示：/chat-bundle-create \{view-slug\}，Keep} \\
\text{dispatched} & \to \text{Candidate（可刪除）}
\end{cases}$$

$$\text{Pool 邊界律}: \texttt{.ai-core/chat/messages/*.jsonl} \Rightarrow \text{絕不碰觸}$$
## Step 3: StatsSummary（統計，先展示後詢問）
$$\text{StatsSummary} = \{Candidate[\;],\; \text{封存數},\; \text{pinned 數},\; \text{未到期數},\; \text{釋放空間} = \sum_{v \in Candidate} size(v)\}$$

$$\text{展示統計} \to \text{詢問使用者確認（是否繼續封存）}$$
## Step 4: UserConfirm
$$\text{UserConfirm} = \text{Yes} \to \text{Archive};\quad \text{No} \to \text{中止，無副作用}$$
## Step 5: Archive
$$\text{UserConfirm = Yes} \to \forall v \in \text{Candidate}: \text{Archive}(v)$$
## Step 6: Dashboard
$$\text{Dashboard}: \text{已封存數} + \text{保留數（pinned: N + 未到期: M）} + \text{實際釋放空間（精確）}$$

---

$$\delta(\text{chat-archive}) = \text{ViewsScan} \to \text{GCFilter}(\text{pinned} \to \text{skip};\; \texttt{--force-gc} \wedge \text{dispatched} \to \text{Candidate};\; age > 7d \wedge \text{dispatched} \to \text{Candidate}) \to \text{StatsSummary} \to \text{UserConfirm} \to \text{Archive（Pool 絕不碰）} \to \text{Dashboard}$$
