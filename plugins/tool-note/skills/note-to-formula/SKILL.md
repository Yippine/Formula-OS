---
name: note-to-formula
description: note-to-formula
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
# Note To Formula
## 定義
$$\text{NoteToFormula} = \text{SourceResolve} \to \text{CheckExisting} \to \text{FormulaGen} \to \text{Write} \to \text{FrontmatterUpdate} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{sensitivity}=\texttt{no-ai}\Rightarrow\text{只回 frontmatter 與路徑，不載入內文}；\;∵\;\text{敏感筆記不經 AI 讀取，除非使用者當輪明確要求}；\;\text{執行者}=\text{自律（notes-contract L9）}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2:\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{references/\{stem\}.formula.md}（\text{同 stem＋後綴}）$$
$$R_3:\;\text{OutputPath}=\texttt{\{stem\}.formula.md}（\text{同目錄}）；\;(\exists)\Rightarrow\text{先問覆蓋或跳過}；\;∵\;\text{不靜默覆寫既有產物}；\;\text{執行者}=\text{自律}$$
$$R_4:\;\text{source.related}\mathrel{+}=[[\{stem\}.formula.md]]；\;\text{內容}=\text{純繁中 LaTeX 公式（臺灣用語）}；\;∵\;\text{來源與衍生互連才可從原文找到公式版}；\;\text{執行者}=\text{自律（Edit）}$$
## 架構
無腳本；呼叫 `note-import/scripts/ni_locate.py`（ImportGate）與 note-read；生成規範 `references/formula-gen.formula.md`；I/O 八律見 notes-contract `note-io-laws.formula.md`
## 流程
## Step 1: SourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式，OutputPath} = \text{dir}/\text{stem}\texttt{.formula.md} \\
\text{外部路徑} \mid \text{純文字} & \to \text{ImportFirst} \to \text{KB 模式}
\end{cases}$$
$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5 ImportFirst}） \to \texttt{\{domain\}/references/\{name\}.md}（\text{raw}）,\quad \text{OutputPath} = \texttt{\{name\}.formula.md}（\text{同目錄}）$$
$$(\text{args} = \text{keyword}) \to \text{note-read}(\text{keyword}) \mid \text{Ask}$$
範例（KB 模式）：`references/API Design.md` → `references/API Design.formula.md`
範例（外部模式）：`~/tmp2.md` → `learning/references/tmp2.md`（raw）+ `learning/references/tmp2.formula.md`
## Step 2: CheckExisting
$$(\texttt{*.formula.md} \text{ 已存在}) \to \text{詢問：覆蓋還是跳過？}$$
## Step 3: FormulaGen
參考 `references/formula-gen.formula.md` 的生成規範。
核心指令（直接執行）：
> 閱讀 source 筆記全文，以純繁體中文 LaTeX 數學公式，用簡單・有效・系統・全面的方式分析和講解此主題。使用臺灣字詞與語法。繁中術語 + 數學運算符。大寫可運算函數，小寫特定值。
## Step 4: Write
```markdown
---
created: {今天}
modified: {今天}
tags: {source.tags}
note_type: formula
source: {source_filepath}
---

{generated LaTeX formula content}
```
## Step 5: FrontmatterUpdate（source 筆記）
$$\text{source.related} \mathrel{+}= [[\text{stem}\texttt{.formula.md}]]$$
## Step 6: Confirm
```
✅ Formula note created

Source:  {source_path}
Output:  {same_dir}/{stem}.formula.md
source.related: updated
```
---
$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{壓縮為公式；本 skill 為 transform，原文另由 note-import 保全}）$$
$$\delta(\text{note-to-formula}) = \text{SourceResolve}(KB|\text{ImportFirst}) \to \text{CheckExisting} \to \text{FormulaGen}(\text{verbatim繁中LaTeX}) \to \text{Write}(\{stem\}.formula.md) \to \text{FrontmatterUpdate}(\text{source.related}{+}{=}[\{stem\}.formula.md]) \to \text{Confirm}$$
