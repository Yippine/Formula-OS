---
name: memory-link
description: memory-link
desc-omitted: grammar
argument-hint: "[memory-filepath] [note-or-memory-filepath...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [memory-contract]
related: [memory-sort]
type: crud
context-cost: light
scope: core
---
# Memory Link
## 定義
$$\text{MemoryLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{TypeCheck} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1: \text{連結必雙向 BiLink（兩端 related 同步）}\;\because\;\text{單向連結使圖不可逆向檢索}\;[\text{memory-contract BiLinkLaw}]$$
$$R_2: \text{memory}\leftrightarrow\text{note 須 note 已存在}\;\because\;\text{懸空連結無法解析}\;[\text{自律}]$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 memory-read、note-create；規約見 memory-contract。
## Step 1: SourceResolve
$$\text{Source} \in \texttt{.ai-core/memory/**/*.md}$$

$$\text{Source} = \text{args}[0] \mid \text{memory-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: TargetResolve
$$\text{Targets} = \text{args}[1..] \mid \text{AutoDiscover} \mid \text{Ask}$$

$$\text{AutoDiscover}: \text{GrepKeywords}(\text{source.tags} + \text{source.title}) \to \texttt{.ai-core/notes/} \;\&\; \texttt{.ai-core/memory/}$$

排除：`archived/`、`source` 本身、雙方均已連結的。
## Step 3: TypeCheck
$$\text{LinkType}(T) = \begin{cases} \text{memory} \leftrightarrow \text{note} & T \in \texttt{.ai-core/notes/} \\ \text{memory} \leftrightarrow \text{memory} & T \in \texttt{.ai-core/memory/} \end{cases}$$

**前置條件**：`memory↔note` 連結要求 note 必須已存在（先用 note-create 建立）。見 memory-contract BiLinkLaw。
## Step 4: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。
$$\text{BiLink}(M, T) = \text{FmUpdate}(M,\; \text{related} \mathrel{+}= [[T]]) \times \text{FmUpdate}(T,\; \text{related} \mathrel{+}= [[M]])$$

$$\text{BiLinkAll} = \prod_{T \in \text{Targets}} \text{BiLink}(\text{Source}, T)$$
## Step 5: Confirm
```
✅ Memory links created

Source: {memory_path}
Linked ({N}):
  → {target_1}  [{note | memory}]
  → {target_2}  [{note | memory}]
```

$$\delta(\text{memory-link}) = \text{SourceResolve} \to \text{TargetResolve} \to \text{TypeCheck}(\text{memory} \leftrightarrow \text{note} \mid \text{memory}) \to \text{BiLinkAll}(\text{related} \mathrel{+}=) \to \text{Confirm}$$
