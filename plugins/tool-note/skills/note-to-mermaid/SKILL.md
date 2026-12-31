---
name: note-to-mermaid
description: note-to-mermaid
desc-omitted: grammar
argument-hint: [filepath | keyword]
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [note-create, skills-contract]
related: []
type: conversion
context-cost: medium
disable-model-invocation: false
scope: tool
entry: note-to-note
---

# Note To Mermaid
## 定義
$$\text{NoteToMermaid} = \text{SourceResolve} \to \text{CheckExisting} \to \text{TypeDetect} \to \text{MermaidGen} \to \text{Write} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{NoAiRead（引文）}：\text{sensitivity: no-ai 只回 frontmatter 與路徑}；\;\because\;\text{機敏內文不入模型}；\;\text{notes-contract L9 自律}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{references/\{stem\}.mermaid.md}（\text{同 stem＋後綴}）$$
$$R_3\;\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{結構轉圖；本 skill 為 transform，原文另由 note-import 保全}）$$
$$R_4:\;\text{產物已存在}\to\text{覆蓋前詢問}；\;\because\;\text{避免靜默毀損既有產物}；\;\text{自律（Step 2）}$$
## 架構
腳本：`note-import/scripts/ni_locate.py`（R_2）；references：`references/mermaid-patterns.formula.md`（Step 3）、`notes-contract/references/note-io-laws.formula.md`（R_3）；無自有 hook。
## Step 1: SourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式，OutputPath} = \text{dir}/\text{stem}\texttt{.mermaid.md} \\
\text{外部路徑} \mid \text{純文字} & \to \text{ImportFirst} \to \text{KB 模式}
\end{cases}$$

$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5 ImportFirst}） \to \texttt{\{domain\}/references/\{name\}.md}（\text{raw}）,\quad \text{OutputPath} = \texttt{\{name\}.mermaid.md}（\text{同目錄}）$$

$$(\text{args} = \text{keyword}) \to \text{note-read}(\text{keyword}) \mid \text{Ask}$$

範例（KB 模式）：`references/API Design.md` → `references/API Design.mermaid.md`
範例（外部模式）：`~/tmp2.md` → `learning/references/tmp2.md`（raw）+ `learning/references/tmp2.mermaid.md`

## Step 2: CheckExisting
$$(\texttt{*.mermaid.md} \text{ 已存在}) \to \text{詢問：覆蓋或跳過？}$$

## Step 3: TypeDetect
參考 `references/mermaid-patterns.formula.md` 的完整語法規範。

$$\text{Type} = \begin{cases} \text{flowchart} & \text{線性流程、決策分支（A→B→C, if/else）} \\ \text{sequenceDiagram} & \text{多主體互動（角色 + 動詞 + 箭頭）} \\ \text{mindmap} & \text{層次結構（\#\#/\#\#\# 嵌套，無橫向流程）} \\ \text{stateDiagram-v2} & \text{明確狀態名稱 + 轉換條件} \\ \text{classDiagram} & \text{實體 + 屬性 + 關係（has-a, is-a）} \end{cases}$$

$$(\text{結構混合或無法判斷}) \to \text{flowchart LR 為預設}$$

## Step 4: MermaidGen
- 節點命名使用 source 中的原始術語
- 中文 label 保留繁體
- 保持與 source 相同的語意結構和層次

## Step 5: Write
```markdown
---
created: {今天 ISO 8601，tz＝locale.json（note_now.py）}
modified: {今天 ISO 8601，tz＝locale.json（note_now.py）}
note_type: formula
source: {source_filepath}
diagram_type: {detected_type}
---

\`\`\`mermaid
{generated mermaid syntax}
\`\`\`
```

## Step 6: Confirm
```
✅ Mermaid diagram created

Source:  {source_path}
Output:  {same_dir}/{stem}.mermaid.md
Type:    {diagram_type}
```

$$\delta(\text{note-to-mermaid}) = \text{SourceResolve}(KB|\text{ImportFirst}) \to \text{CheckExisting} \to \text{TypeDetect}(\text{flowchart}|\text{sequence}|\text{mindmap}|\text{state}|\text{class}) \to \text{MermaidGen} \to \text{Write}(\{stem\}.mermaid.md) \to \text{Confirm}$$
