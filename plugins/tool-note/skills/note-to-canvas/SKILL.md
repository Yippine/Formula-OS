---
name: note-to-canvas
description: note-to-canvas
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
# Note To Canvas
## 定義
$$\text{NoteToCanvas} = \text{SourceResolve} \to \text{CheckExisting} \to \text{TypeDetect} \to \text{CanvasGen} \to \text{Write} \to \text{LinkUpdate} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{sensitivity}=\texttt{no-ai}\Rightarrow\text{只回 frontmatter 與路徑，不載入內文}；\;∵\;\text{敏感筆記不經 AI 讀取，除非使用者當輪明確要求}；\;\text{執行者}=\text{自律（notes-contract L9）}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2:\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{resources/\{stem\}.html}$$
$$R_3:\;\text{OutputPath}=\texttt{notes/\{domain\}/resources/\{stem\}.html}；\;(\exists)\Rightarrow\text{先問覆蓋或跳過}；\;∵\;\text{不靜默覆寫既有產物}；\;\text{執行者}=\text{自律}$$
$$R_4:\;\text{Tech}=\text{zero-CDN}\times\text{CSS/JS inline}；\;\text{ExecutiveSummary}\le4\text{ 句}；\;\text{md}\leftrightarrow\text{html 雙向連結}；\;∵\;\text{自包含才能離線開，雙向連結才不成孤島}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本；呼叫 `note-import/scripts/ni_locate.py`（ImportGate）與 note-read；產物 `resources/{stem}.html`；I/O 八律見 notes-contract `note-io-laws.formula.md`
## 流程
## Step 1: SourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式} \\
\text{外部路徑} \mid \text{純文字} & \to \text{ImportFirst} \to \text{KB 模式}
\end{cases}$$
$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5 ImportFirst}） \to \texttt{\{domain\}/references/\{name\}.md}（\text{raw}）$$
$$\text{OutputPath} = \texttt{.ai-core/notes/\{domain\}/resources/\{stem\}.html}$$
$$(\text{args} = \text{keyword}) \to \text{note-read}(\text{keyword}) \mid \text{Ask}$$
例（KB 模式）：`.ai-core/notes/work/references/AI Design.md` → `.ai-core/notes/work/resources/AI Design.html`
例（外部模式）：`~/report.md` → `work/references/report.md`（raw）+ `work/resources/report.html`
## Step 2: CheckExisting
$$(\texttt{resources/\{stem\}.html} \exists) \to \text{詢問：覆蓋或跳過？}$$
## Step 3: TypeDetect
$$\text{VisualType} \in \{nodeGraph,\; timeline,\; hierarchy,\; dashboard\}$$
## Step 4: CanvasGen
$$(\texttt{.ai-core/notes/*/resources/*.html} \exists) \to \text{Scan} \to \text{StyleAlign},\quad \sim\exists \to \text{UseDefault}$$
$$\text{Layout} = [\text{Header}] \to [\text{ExecutiveSummary}] \to [\text{Sections}(\text{VisualType})] \to [\text{Footer} \leftarrow \text{原始筆記}]$$
$$\text{Style} = \begin{cases}
bg & \texttt{\#0f172a} \\
header & \texttt{\#1e3a5f} \to \texttt{\#2d6a9f} \\
card & \{bg: \texttt{\#1e293b},\; border: \texttt{\#334155},\; radius: 12px\} \\
accent & \{\texttt{\#38bdf8},\; \texttt{\#34d399},\; \texttt{\#f59e0b}\} \\
font & \{body: 15px,\; title: 20px,\; summary: 17px,\; family: \text{system-ui}\}
\end{cases}$$
$$\text{Language} = \text{繁中口語} \times \sim\text{LaTeX} \times \text{formula} \xrightarrow{\text{翻譯}} \text{白話},\quad \text{ExecutiveSummary} \leq 4\text{ sentences}$$
$$\text{Tech} = \text{zero-CDN} \times \text{CSS/JS-inline} \times \{hover,\; accordion,\; responsive\}$$
## Step 5: Write
$$\texttt{resources/\{stem\}.html} = \text{CSS + JS 內嵌自包含 HTML}$$
## Step 6: LinkUpdate（雙向）
$$\text{md frontmatter}: \texttt{canvas: "resources/\{stem\}.html"}$$
$$\text{html}: \texttt{<a href="../references/\{stem\}.md">← 原始筆記</a>}$$
## Step 7: Confirm
```
✅ Canvas created
Source: {source}  Output: .ai-core/notes/{domain}/resources/{stem}.html
Type: {visual_type}  Links: md ↔ html（雙向）
```
---
$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{視覺化再詮釋；本 skill 為 transform，原文另由 note-import 保全}）$$
$$\delta(\text{note-to-canvas}) = \text{SourceResolve}(KB|\text{ImportFirst}) \to \text{CheckExisting} \to \text{TypeDetect}(\text{nodeGraph}|\text{timeline}|\text{hierarchy}|\text{dashboard}) \to \text{CanvasGen}(\text{dark-theme,zero-CDN HTML}) \to \text{Write}(\texttt{resources/\{stem\}.html}) \to \text{LinkUpdate}(md{\leftrightarrow}html) \to \text{Confirm}$$
