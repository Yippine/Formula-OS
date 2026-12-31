---
name: workflow-link
description: workflow-link
desc-omitted: grammar
argument-hint: "[task-name] [source] [type: precedes|composes] [target]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: []
blocks: []
references: [workflows-contract]
related: [workflow-sort]
type: crud
context-cost: light
scope: core
---

# Workflow Link
## 定義
$$\text{WorkflowLink}(\text{src}, \text{type}, \text{dst}) = \text{Locate} \to \text{ValidateType} \to \text{MutateFrontmatter}(\text{src} \leftrightarrow \text{dst}) \to \text{Log}$$
## 規則
$$R_1:\;\text{type}\in\{precedes,composes\}；\;∵\;\text{Skill 節點由 Pipeline DSL body 定義（SSOT），frontmatter.nodes 唯讀，不經 link}；\;\text{自律（Step 2）}$$
$$R_2:\;\text{關係雙向寫入且冪等（已存在則跳過）}；\;∵\;\text{src／dst frontmatter 須互相一致}；\;\text{自律（Step 3）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

無自有腳本／hook；`workflows-contract`；寫 `workflows/*.md` frontmatter 與 `.log`；相鄰 `workflow-sort` 讀關係。
## 流程
## Step 1: Locate

$$\text{WorkflowDir} = \texttt{.ai-core/tasks/\{task\}/workflows/}$$

$$\text{type} \in \{\text{precedes},\; \text{composes}\} \to \text{src, dst} \in \texttt{.ai-core/tasks/\{T\}/workflows/*.md}$$

$$\sim(\text{src 存在} \wedge \text{dst 存在}) \to \text{錯誤：列出現有 workflows 供確認}$$

## Step 2: ValidateType

$$\text{type} \in \{\texttt{precedes},\; \texttt{composes}\}$$

| type | 語意 | 典型用法 |
|------|------|---------|
| `precedes` | src 完成後 dst 才能啟動 | `phase-1 precedes phase-2` |
| `composes` | src 包含 dst 為子協議 | `main composes sub-protocol` |

$$\text{原因}: \text{Skill 節點由 Pipeline DSL body 定義（SSOT），frontmatter.nodes 為唯讀參考快照，不透過 link 管理}$$

$$\sim(\text{type 合法}) \to \text{展示兩種類型，請使用者選擇}$$

## Step 3: MutateFrontmatter

$$\text{type} = \text{precedes}:$$

$$\text{src.precedes} \mathrel{+}= [\text{dst}],\quad \text{dst.depends\_on} \mathrel{+}= [\text{src}]$$

$$\text{type} = \text{composes}:$$

$$\text{src.composes} \mathrel{+}= [\text{dst}],\quad \text{dst.composed\_by} \mathrel{+}= [\text{src}]$$

$$(\text{關係已存在}) \to \text{跳過，提示：此關聯已建立}$$

## Step 4: Log

兩端主檔逐一 `replace` 並回讀，都成功後追加到 src 的 `.log`：`python3 "$E" log "{log 路徑}" "WorkflowLink: {src} --{type}--> {dst}" --apply`（腳本補時間與署名）。

```
✅ Workflow linked

{src} --{type}--> {dst}
Task: {task-name}
```

---

$$\delta(\text{workflow-link}) = \text{Locate} + \text{ValidateType}(precedes \mid composes) + \text{MutateFrontmatter}(\text{bidirectional}) + \text{Log}$$
