---
name: note-to-xmind
description: note-to-xmind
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

# Note To XMind
## 定義
$$\text{NoteToXMind} = \text{SourceResolve} \to \text{CheckExisting} \to \text{StructureCheck} \to \text{XMindGen} \to \text{Write} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{NoAiRead（引文）}：\text{sensitivity: no-ai 只回 frontmatter 與路徑}；\;\because\;\text{機敏內文不入模型}；\;\text{notes-contract L9 自律}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{references/\{stem\}.xmind.md}（\text{同 stem＋後綴}）$$
$$R_3\;\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{重構為心智圖；本 skill 為 transform，原文另由 note-import 保全}）$$
$$R_4:\;\text{產物已存在}\to\text{覆蓋前詢問}；\;\because\;\text{避免靜默毀損既有產物}；\;\text{自律（Step 2）}$$
## 架構
腳本：`note-import/scripts/ni_locate.py`（R_2）；references：`notes-contract/references/note-io-laws.formula.md`（R_3）；結構不符→改用 `note-to-mermaid`；無自有 hook。
## Step 1: SourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式} \\
\text{外部路徑} \mid \text{純文字} & \to \text{ImportFirst} \to \text{KB 模式}
\end{cases}$$

$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5 ImportFirst}） \to \texttt{\{domain\}/references/\{name\}.md}（\text{raw}）$$

$$\text{stem} = \begin{cases} \texttt{topic} & \text{source} = \texttt{topic.md} \\ \texttt{topic} & \text{source} = \texttt{topic.formula.md}（\text{去除 .formula 部分}）\end{cases}$$

$$\text{OutputPath} = \text{source.dir} / \text{stem} + \texttt{.xmind.md}$$

$$(\text{args} = \text{keyword}) \to \text{note-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: CheckExisting
$$(\texttt{*.xmind.md} \exists) \to \text{詢問：覆蓋或跳過？}$$

## Step 3: StructureCheck
$$\sim\text{Hierarchical}(\text{source}) \to \text{警告：建議改用 note-to-mermaid}$$

## Step 4: XMindGen
$$\text{Root} = \text{H1}, \quad \text{Branch}_i = \text{H2}, \quad \text{Sub}_{ij} = \text{H3/條目}, \quad \text{Leaf} = \text{細節}$$

$$\text{source\_type} = \texttt{formula.md} \Rightarrow \text{LaTeX} \xrightarrow{\text{翻譯}} \text{白話繁中 xmind nodes},\quad \sim\text{保留符號}$$

## Step 5: Write
```markdown
---
note_type: xmind
source: {source_filepath}
source_type: {formula | markdown}
xmind_root: {H1}
---
# Root：{H1}
## Branch 1：{H2}
- Sub 1.1：{重點}
```

## Step 6: Confirm
```
✅ XMind created: {stem}.xmind.md  Root: {H1}  Branches: {N}
```

$$\delta(\text{note-to-xmind}) = \text{SourceResolve}(KB|\text{ImportFirst}) \to \text{CheckExisting} \to \text{StructureCheck} \to \text{XMindGen}(H1=Root,H2=Branch,H3=Sub) \to \text{Write}(\{stem\}.xmind.md) \to \text{Confirm}$$
