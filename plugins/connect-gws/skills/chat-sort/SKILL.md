---
name: chat-sort
description: "列出 Chat spaces/views（活躍度/年齡象限）。"
argument-hint: ""
user-invocable: true
layer: 1
type: crud
context-cost: light
blocked-by: [chats-contract]
blocks: []
references: [chats-contract]
related: [chat-update, chat-read, chat-bundle-create, chat-link]
scope: domain
domain_tag: gws
---

# Chat Sort
## 定義
$$\text{ChatSort} = \text{MetaRead} \to \text{StaleCheck} \to \text{QuadrantMatrix}(\text{spaces}) \to \text{ViewMatrix} \to \text{BundleMatrix} \to \text{Display}$$

$$\text{SourceLaw}: \text{chats-contract Law 0（來源＝個人帳號（`$PERSONAL_GMAIL_ACCOUNT`） 的 Google Chat；公司空間已不存在，既有 Pool 歷史唯讀）}$$
## 規則
$$R_1:\;\text{來源＝個人帳號 Google Chat（}\text{chats-contract Law }\text{0）；既有 Pool 歷史唯讀}；\;∵\;\text{公司空間已不存在}；\;\text{執行者}=\text{自律＋chats-contract}$$
$$R_2:\;\text{Step 1 純讀取，不打 API}；\;∵\;\text{排序是顯示用途}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 chats-contract；資料 .ai-core/chat/（messages Pool／views／bundles）、spaces.json、.update-state.json；相關 chat-update、chat-bundle-create
## Step 1: MetaRead（純讀取，不打 API）
$$\text{Sources} = \{spaces.json,\; \texttt{.update-state.json},\; \text{Glob}(\texttt{views/*.jsonl}),\; \text{Glob}(\texttt{bundles/*/bundle.jsonl})\}$$
## Step 2: StaleCheck（非阻塞提示）
$$\exists\; space: \text{lastSyncTime} < \text{now} - 24h \to \text{⚠️ 提示：/chat-update 可同步最新訊息（不阻塞）}$$
## Step 3: QuadrantMatrix（Spaces）
$$axis_1 = \text{活躍度}(lastActiveTime)：近 24h \mid 近 7d \mid 更早$$

$$axis_2 = \text{同步狀態}(\texttt{.update-state.json}[spaceId].lastSyncTime)：已同步 \mid stale \mid 從未同步$$

```
高活躍 + 已同步    │  高活躍 + stale/從未
───────────────────┼──────────────────────
低活躍 + 已同步    │  低活躍 + stale/從未
```

$$\text{自適應觸發}: \text{使用者指定 --axis1/--axis2} \to \text{換軸；否則使用預設對}$$
## Step 4: ViewMatrix
$$axis_1 = \text{年齡}(age)：< 1d \mid 1\text{–}7d \mid > 7d（GC 候選）$$

$$axis_2 = \text{類型}：pinned \mid auto\text{-}named$$
## Step 5: BundleMatrix
$$axis_1 = \text{狀態}：pending\text{（bundles/\{view-slug\}-*/bundle.jsonl 存在）} \mid dispatched\text{（resources/\{view-slug\}-*.jsonl 存在）} \mid never\text{-}bundled\text{（兩者皆空）}$$

$$axis_2 = \text{週期}：\text{本週} \mid \text{上週} \mid \text{更早（依 view slug 中的 date 值推算）}$$

$$\text{dispatched 查詢}: \text{Glob}(\texttt{.ai-core/tasks/*/resources/\{view-slug\}-*.jsonl})$$

$$\text{never-bundled 提示}: \texttt{/chat-bundle-create \{view-slug\}}$$
## Step 6: Display
$$\text{同時輸出 QuadrantMatrix（Spaces）+ ViewMatrix + BundleMatrix + StaleHint}$$

---

$$\delta(\text{chat-sort}) = \text{MetaRead} \to \text{StaleCheck（非阻塞）} \to \text{QuadrantMatrix}(活躍度 \times 同步狀態) + \text{ViewMatrix}(age \times type) + \text{BundleMatrix}(pending \times week) \to \text{Display}$$
