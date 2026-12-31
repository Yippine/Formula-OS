---
name: agent-link
description: agent-link
desc-omitted: grammar
argument-hint: "[task-name] [src] [type] [dst]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [agents-contract]
related: [agent-sort]
type: crud
context-cost: light
scope: core
---

# Agent Link
## 定義
$$\text{AgentLink}(\text{src}, \text{type}, \text{dst}) = \text{LocateBoth} \to \text{ValidateType} \to \text{MutateFrontmatter}(src \leftrightarrow dst) \to \text{Log}$$
## 規則
$$R_1:\;\text{type}\in\{\texttt{depends\_on},\texttt{informs},\texttt{validates}\}；\;\text{否則展示三類請使用者選}；\;∵\;\text{關聯語意固定}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_2:\;\text{src 與 dst 皆存在}；\;\text{雙向寫}\;frontmatter\;\text{並於兩份}\;log\;\text{記錄}；\;∵\;\text{單向會斷鏈，缺端則無從建立}；\;\text{執行者}=\text{自律（Step 1,3,4）}$$
$$R_3:\;\text{關係已存在}\Rightarrow\text{跳過並提示}；\;∵\;\text{冪等，避免重複項}；\;\text{執行者}=\text{自律（Step 3）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

$$\text{無自有腳本／hook；純流程 skill，不呼叫其他 skill}；\;\text{寫}\;\texttt{agents/\{src\}.md},\texttt{\{dst\}.md}\;frontmatter\;\text{與}\;.log$$
## Step 1: LocateBoth
$$\text{AgentDir} = \texttt{.ai-core/tasks/\{task\}/agents/}$$
$$\text{Src} = \texttt{.ai-core/tasks/\{T\}/agents/\{src\}.md},\quad \text{Dst} = \texttt{.ai-core/tasks/\{T\}/agents/\{dst\}.md}$$

$$\sim(\text{src 存在} \wedge \text{dst 存在}) \to \text{錯誤：列出現有 agents 供確認}$$

## Step 2: ValidateType
$$\text{type} \in \{\texttt{depends\_on},\; \texttt{informs},\; \texttt{validates}\}$$

| type | 語意 | 典型用法 |
|------|------|---------|
| `depends_on` | dst 執行前必須讀 src 的輸出 | `execution depends_on planning` |
| `informs` | src 的輸出餵給 dst 作為輸入 | `mece informs planning` |
| `validates` | src 是 dst 的品質閘道 | `sese validates execution` |

$$(\text{type 未指定或不合法}) \to \text{展示三種類型，請使用者選擇}$$

## Step 3: MutateFrontmatter
$$\text{src.md frontmatter 追加（或更新）：}$$

```yaml
informs: [{dst}, ...existing]       # type = informs
validates: [{dst}, ...existing]     # type = validates
# type = depends_on 時 src 不修改
```

$$\text{dst.md frontmatter 追加（或更新）：}$$

```yaml
depends_on: [{src}, ...existing]    # type = depends_on or informs
validated_by: [{src}, ...existing]  # type = validates
```

$$(\text{關係已存在}) \to \text{跳過，提示：此關聯已建立}$$

## Step 4: Log
兩端主檔逐一 `replace` 並回讀，都成功後兩份 `.log` 各追加：`python3 "$E" log "{log 路徑}" "AgentLink: {src} --{type}--> {dst}" --apply`（腳本補時間與署名）。

```
✅ Agent linked

{src} --{type}--> {dst}
Task: {task-name}
```

---

$$\delta(\text{agent-link}) = \text{LocateBoth}(src.md,dst.md) \to \text{ValidateType}(\text{depends\_on}|\text{informs}|\text{validates}) \to \text{MutateFrontmatter}(\text{BiDir:src+dst}) \to \text{Log}(\text{both .log}) \to \text{Confirm}$$
