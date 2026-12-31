---
name: formula-to-dsl
description: formula-to-dsl
argument-hint: "skill_content=<SKILL.md 完整文字> entity_type=workflow|agent|skill calling_task=<任務名稱>? target_name=<目標名稱>?"
user-invocable: false
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: []
related: [dsl-to-formula]
type: conversion
context-cost: medium
scope: core
---

# formula-to-dsl
## 定義
$$\text{formula-to-dsl} = \text{ParseFrontmatter} \to \text{SelectPipeline} \to \text{ParseIO} \to \text{AssembleDef}$$
## 規則
$$R_1: \text{輸出僅回傳 } def\_text \text{ 字串、不寫磁碟、SKILL.md 唯讀} \;\because\; \text{落檔由呼叫方 *-create 負責}（\text{自律}）$$
## 架構
無腳本／hook；純轉換 skill，由 *-create 以 role 模式呼叫，輸出 role-import def.md 文字
## 流程
## Step 1: ParseFrontmatter
$$\text{ParseFrontmatter}(skill\_content) = \begin{cases}
name & = strip\_prefix(\text{frontmatter.name},\; \texttt{"agent-role-|workflow-role-"}) \\
mission & = strip\_trigger\_words(\text{frontmatter.description}) \\
args & = \text{frontmatter["argument-hint"]} \mid \emptyset
\end{cases}$$

## Step 2: SelectPipeline
$$\text{SelectPipeline}(skill\_content) = \begin{cases}
\exists\;\delta(\text{skill-name}) & \to \text{優先選取底部 δ 行（最精煉）} \\
\exists\;\text{pipeline with most} \to & \to \text{次選含箭頭最多的 pipeline formula} \\
\text{否則} & \to \text{fallback: themed H2/H3 sections}
\end{cases}$$

$$steps[] = extract\_sequence(\text{selected pipeline})$$

## Step 3: ParseIO
$$\text{ParseIO}(skill\_content,\; steps[]) = \begin{cases}
inputs[] & = \text{from } steps[0] \quad \text{（Locate / Resolve / Args 類）} \\
outputs[] & = \text{from } steps[-1] \quad \text{（Confirm / Output / Report 類）} \\
constraints[] & = \text{from } \begin{cases}\cdots\end{cases} \text{ gate conditions}
\end{cases}$$

## Step 4: AssembleDef
$$\text{AssembleDef}(name,\; mission,\; steps[],\; inputs[],\; outputs[],\; constraints[],\; calling\_task) \to def\_text$$

輸出格式為 role-import def.md（由呼叫方 *-create 以 role 模式觸發時使用）：

```
---
name: {name}
type: role-import
source_role: {entity_type}-role-{name}   ← 來源 role 完整名稱（如 agent-role-planning）
task: {calling_task}        ← 呼叫方傳入；未提供填 ""
status: draft
created: {today}
modified: {today}
upgrade_candidate: false
---

# {name}

**職責**：{mission}

---

## Input       ← 內容用 fenced code block 包裹，typed params
## Output      ← 內容用 fenced code block 包裹，含 write_path
---
## Steps       ← 內容用 fenced code block 包裹，pseudocode 函數語法
## Constraints ← 內容用 fenced code block 包裹，condition → action
```

> 各 section 內容用 fenced code block 包裹；Steps 轉譯規則：
> LaTeX `\begin{cases}` → `if/else`；`\to` → `→`；pipe chain 縮排在函數體內；省略 AI 可推斷細節。

## Output 規範

$$\text{Output} = def\_text \in \text{string},\quad \text{不寫磁碟}$$

$$\text{Write} = \text{由呼叫方負責} \xrightarrow{\text{Scaffold}} \texttt{.ai-core/tasks/\{calling\_task\}/\{entity\_type\}s/\{name\}.def.md}$$

## Constraints

$$\text{Guard} = \begin{cases}
\nexists\;\text{pipeline} \wedge \nexists\;\text{themed sections} & \to \text{warn("無法識別步驟序列")} + \text{return null} \\
\text{SKILL.md} & \to \text{唯讀，不修改} \\
\nexists\;calling\_task & \to \text{frontmatter.task} = \texttt{""}\;\text{（不報錯）}
\end{cases}$$

---

$$\delta(\text{formula-to-dsl}) = \text{ParseFrontmatter} \to \text{SelectPipeline} \to \text{ParseIO} \to \text{AssembleDef} \to def\_text$$
