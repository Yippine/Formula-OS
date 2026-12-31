---
name: note-to-markdown
description: note-to-markdown
desc-omitted: grammar
argument-hint: "[source] [domain?]"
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
# Note To Markdown
## 定義
$$\text{NoteToMarkdown} = \text{SmartSourceResolve} \to \text{ModeDetect} \to \text{CheckExisting} \to \text{MarkdownGen} \to \text{Write} \to \text{FrontmatterUpdate} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{sensitivity}=\texttt{no-ai}\Rightarrow\text{只回 frontmatter 與路徑，不載入內文}；\;∵\;\text{敏感筆記不經 AI 讀取，除非使用者當輪明確要求}；\;\text{執行者}=\text{自律（notes-contract L9）}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2:\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{references/\{stem\}.clean.md}（\text{同 stem＋後綴白名單；}\textbf{恆不覆寫}\text{孿生}\;\texttt{\{stem\}.md}）$$
$$R_3:\;\text{OutputPath}=\texttt{\{stem\}.clean.md}；\;\text{恆不覆寫孿生}\;\texttt{\{stem\}.md}；\;(\exists)\Rightarrow\text{先問覆蓋或跳過}；\;∵\;\text{孿生是原文保全，覆寫即失真}；\;\text{執行者}=\text{自律}$$
$$R_4:\;\text{語意完整保留}\times\text{格式徹底重構}\times\neg\text{內容增刪}；\;\text{source.related}\mathrel{+}=[[\{stem\}.clean.md]]；\;∵\;\text{整理只動排版不動實質，互連才找得到衍生檔}；\;\text{執行者}=\text{自律（Edit）}$$
## 架構
無腳本；呼叫 `note-import/scripts/ni_locate.py`（ImportGate）與 note-read；locale 取 `.ai-core/personas/ray/ledgers/locale.json`；I/O 八律見 notes-contract `note-io-laws.formula.md`
## 流程
## Step 1: SmartSourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式} \\
\text{外部路徑（任何格式）} \mid \text{純文字貼上} & \to \text{ImportFirst} \to \text{KB 模式}
\end{cases}$$
$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5}） \to \texttt{\{C\}/references/\{stem\}.md}（\text{孿生，不改動}）$$
$$(\text{args} = \text{keyword}) \to \text{note-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: ModeDetect → OutputPath
$$\text{OutputPath} = \texttt{\{C\}/references/\{stem\}.clean.md}\;（\text{三模式一致；外部來源先 ImportFirst，孿生由 import 產，clean 為其衍生}）$$
## Step 3: CheckExisting
$$(\text{OutputPath} \exists) \to \text{詢問：覆蓋或跳過？}$$
## Step 4: MarkdownGen
核心指令（直接執行）：
> 閱讀 source 全文，重構為結構完整、以使用者 locale 語言（`.ai-core/personas/ray/ledgers/locale.json`）書寫的 Markdown 筆記。使用適當的 heading 層級（H1/H2/H3）、無序/有序列表、表格、code block、blockquote。修正排版混亂、ASCII 偽表格、多餘空行、缺失標點。保留原始語意與術語，不增加、不刪除實質內容。
$$\text{原則}: \text{語意完整保留} \times \text{格式徹底重構} \times \sim\text{內容增刪}$$
## Step 5: Write
```markdown
---
created: {今天 ISO 8601，tz＝locale.json（note_now.py）}
modified: {今天 ISO 8601，tz＝locale.json（note_now.py）}
tags: {source.tags or ContentInfer}
note_type: {source.note_type or permanent}
source: {source_filepath}
---

{structured markdown content}
```
## Step 6: FrontmatterUpdate
$$\text{source.related} \mathrel{+}= [[\text{stem}\texttt{.clean.md}]]$$
## Step 7: Confirm
```
✅ Markdown note created

Mode:    {KB | 外部（先 import）}
Output:  {output_path}（.clean.md）
Source:  {source_path}（孿生，未改動）
```
---
$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{重構標題階層、簡轉繁、補標點}；\text{本 skill 為 transform，原文另由 note-import 保全}）$$
$$\delta(\text{note-to-markdown}) = \text{SmartSourceResolve}(\text{KB} \mid \text{外部}\to\text{ImportFirst}) \to \text{MarkdownGen}(\text{語意保留} \times \text{格式重構}) \to \text{Write}(\texttt{\{stem\}.clean.md},\;\text{不覆寫孿生}) \to \text{Confirm}$$
