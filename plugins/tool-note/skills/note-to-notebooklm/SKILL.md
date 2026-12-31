---
name: note-to-notebooklm
description: note-to-notebooklm
desc-omitted: grammar
argument-hint: "[filepath | keyword] [scope: briefing|report|faq|podcast|summary]"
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

# Note To NotebookLM
## 定義
$$\text{NoteToNotebookLM} = \text{SourceResolve} \to \text{ScopeResolve} \to \text{Analyze} \to \text{PromptGen} \to \text{Write} \to \text{SourcesCollect} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{NoAiRead（引文）}：\text{sensitivity: no-ai 只回 frontmatter 與路徑}；\;\because\;\text{機敏內文不入模型}；\;\text{notes-contract L9 自律}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2\;\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \text{prompt}\in\texttt{references/\{stem\}/note-to-notebooklm/}，\text{複本包}\in\texttt{resources/\{stem\}/note-to-notebooklm/}$$
$$R_3\;\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{產 prompt 與來源包；本 skill 為 transform，原文另由 note-import 保全}）$$
$$R_4:\;\text{產物已存在}\to\text{覆蓋前詢問}；\;\because\;\text{避免靜默毀損既有產物}；\;\text{自律（Step 2）}$$
## 架構
腳本：`note-import/scripts/ni_locate.py`（R_2）；references：`notes-contract/references/note-io-laws.formula.md`（R_3）；產物：`references/{stem}/note-to-notebooklm/`＋`resources/{stem}/note-to-notebooklm/`；無自有 hook。
## Step 1: SourceResolve
$$\text{Source} = \text{args}[0] \mid \text{note-read}(\text{keyword}) \mid \text{Ask}$$

$$\text{stem} = \text{source.stem} \quad \text{（去除副檔名）}$$

$$\text{PromptPath} = \text{source.dir} / \text{stem} / \texttt{note-to-notebooklm} / \texttt{\{scope\}.prompt.md}$$

$$\text{SourcesPath} = \text{source.domain\_resources} / \text{stem} / \texttt{note-to-notebooklm} / \quad \text{（.ai-core/notes/\{domain\}/resources/\{stem\}/note-to-notebooklm/）}$$

範例：`references/期中報告.md` →
- `references/期中報告/note-to-notebooklm/briefing.prompt.md`
- `resources/期中報告/note-to-notebooklm/`（自動收集的上傳檔）

## Step 2: ScopeResolve
$$\text{Scope} \in \{\text{briefing},\; \text{report},\; \text{faq},\; \text{podcast},\; \text{summary}\} \quad\leftarrow\quad \text{args}[1] \mid \text{Infer}(\text{H1} + \text{tags}) \mid \text{Ask}$$

$$(\text{PromptPath} \exists) \to \text{詢問：覆蓋或跳過？}$$

## Step 3: Analyze
$$\text{Structure} = \text{H1} + \text{H2[]} + \text{frontmatter}(\text{tags},\; \text{related},\; \text{note\_type})$$

$$\text{Files} = \underbrace{\{P_\text{source}\}}_{\text{必要}} \cup \underbrace{\text{frontmatter.related}}_{\text{建議}} \cup \underbrace{\text{[[wikilinks]]}}_{\text{選用}} \cup \underbrace{\text{dir\_context}}_{\text{補充（|\text{Files}|<5 時）}},\quad |\text{Files}| \leq 20$$

## Step 4: PromptGen
$$\text{Prompt} = \text{Purpose} + \text{Audience} + \text{Format}(\text{scope}) + \text{Language} + \text{KeySections}(\text{H2}) + \text{Constraints}$$

$$\text{Format}(\text{scope}) = \begin{cases}
\text{N slides, section headers, 3–5 bullets/slide} & \text{briefing} \\
\text{structured document with TOC, H2 per section} & \text{report} \\
\text{N Q\&A pairs, question first, concise answer} & \text{faq} \\
\text{conversational script, two hosts, natural dialogue} & \text{podcast} \\
\leq 400\text{ words, bullet points, key metrics first} & \text{summary}
\end{cases}$$

## Step 5: Write
```markdown
---
note_type: notebooklm-prompt
source: {source_filepath}
scope: {scope}
sources_dir: resources/{stem}/
created: {今天 ISO 8601，tz＝locale.json（note_now.py）}
modified: {今天 ISO 8601，tz＝locale.json（note_now.py）}
---

# {scope} Prompt：{H1 title}

## 💬 Generation Prompt

> 複製以下 Prompt，貼入 NotebookLM 的 Chat 欄位

{crafted prompt}
```

## Step 6: SourcesCollect
$$\text{resources/\{stem\}/note-to-notebooklm/} = \text{reset} \to \text{copy}(P \in \text{Files} \mid P \exists)$$

- 重建 `resources/{stem}/note-to-notebooklm/`（先清空再複製，確保每次同步最新）
- 僅複製實際存在的檔案，缺失的 skip 並提示

## Step 7: Confirm
```
✅ NotebookLM package ready

Prompt:  references/{stem}/note-to-notebooklm/{scope}.prompt.md
Sources: resources/{stem}/note-to-notebooklm/  ({N} files)

→ 打開 resources/{stem}/note-to-notebooklm/ 拖入 NotebookLM，貼上 Prompt 生成
```

$$\delta(\text{note-to-notebooklm}) = \text{SourceResolve}(\text{KB note}) \to \text{ScopeResolve}(\text{briefing}\mid\text{report}\mid\text{faq}\mid\text{podcast}\mid\text{summary}) \to \text{Analyze}(\text{H2} + \text{related} + \text{wikilinks},\; \leq 20) \to \text{PromptGen}(\text{scope}) \to \text{Write} + \text{SourcesCollect} \to \text{Confirm}$$
