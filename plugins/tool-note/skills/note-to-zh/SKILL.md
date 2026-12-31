---
name: note-to-zh
description: note-to-zh
desc-omitted: grammar
argument-hint: "[source] [--reply?]"
user-invocable: true
type: conversion
context-cost: medium
layer: 5
blocked-by: []
blocks: []
references: [note-create, skills-contract]
related: []
disable-model-invocation: false
scope: tool
entry: note-to-note
---

# Note to ZH

## 定義
$$\text{NoteToZh} = \text{SourceResolve} \to \text{Parse} \to \text{Translate}(b_i\text{-level}) \to \text{SymbolAnnotate} \to \text{Output}$$
## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

$$\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}；\;\text{產物}\to \texttt{references/\{stem\}.zh.md}（\text{同 stem＋後綴白名單；}\textbf{恆不覆寫}\text{孿生}\;\texttt{\{stem\}.md}）$$
## 架構
無自有腳本；純流程 skill，契約／依賴＝note-create、skills-contract
## 流程
## Step 1: SourceResolve
$$\text{SmartSourceResolve}: \text{args} \to \begin{cases}
\text{single-line} \mid \texttt{--reply} & \to \text{直接翻譯回覆，免建檔} \\
\texttt{.ai-core/notes/} \ni \text{path} & \to \text{KB 模式（直接翻譯）} \\
\text{外部路徑} \mid \text{純文字貼上} & \to \text{ImportFirst}（\text{孿生由 import 產，不改動}） \to \text{KB 模式}
\end{cases}$$

$$\text{ImportFirst}: \texttt{note-import}(\text{source})（\text{L5 ImportFirst}） \to \texttt{\{domain\}/references/\{name\}.md}（\text{raw}）$$

## Step 2: Parse
$$\text{Blocks}(c) = \{b_i\},\quad b_i \in \{\text{text},\; \LaTeX_{\text{block}},\; \LaTeX_{\text{inline}},\; \text{code},\; \text{struct}\}$$

| 區塊類型 | 識別方式 | 翻譯策略 |
|----------|---------|---------|
| `text` | 普通段落、標題文字、列表文字 | 翻譯 |
| `LaTeX-block` | `$$...$$` | 翻譯 `\text{}` 節點與 case 條件 |
| `LaTeX-inline` | `$...$` | 翻譯 `\text{}` 節點 |
| `code` | \`\`\`...\`\`\` | **不翻譯** |
| `struct` | markdown 語法符號（`#`, `-`, `|`） | 保留符號，翻譯文字 |

## Step 3: Translate（zh-TW）
$$\text{Translate}(b_i) = \begin{cases}
\text{text} \mid \text{struct} & \to \text{信達雅（信：忠實原意 / 達：語意流暢 / 雅：用詞精準）；專有名詞附 Term（中文）} \\
\LaTeX\text{-block} & \to \text{翻譯 \texttt{\textbackslash text\{\}} + case 條件} \oplus \text{FormulaAnnotate} \\
\LaTeX\text{-inline} & \to \text{翻譯 \texttt{\textbackslash text\{\}}（不加說明，行內不展開）} \\
\text{code} & \to \text{原文保留}
\end{cases}$$

$$\text{FormulaAnnotate}(f) = \text{緊接 \$\$...\$\$ 後插入} \begin{cases} \text{功能}：\text{此公式做什麼} \\ \text{設計意圖}：\text{為何這樣定義} \\ \text{流程脈絡}：\text{在整體流程中的角色} \end{cases}$$

**翻譯規則（硬約束）：**

$$R_1: \texttt{\textbackslash text\{English\}} \to \texttt{\textbackslash text\{繁體中文\}}$$

$$R_2: \text{case 條件敘述} \to \text{繁體中文（保留數學部分不動）}$$

$$R_3: \text{數學符號本身}（\forall,\;\exists,\;\to,\;\oplus,\;\ldots）\to \text{原樣保留}$$

$$R_4: \text{程式碼塊、frontmatter、路徑} \to \text{原文保留}$$

$$R_5: \forall\; \text{專有名詞} \to \texttt{English（中文）}\text{ 格式，每次出現均附注，原文優先}$$

## Step 4: SymbolAnnotate
$$\text{Annotate}(s) = \begin{cases}
s \in \text{CommonSet} & \to \text{不附說明} \\
s \in \text{RareSet} \wedge s \in \text{文中出現} & \to \text{末尾附加說明表格}
\end{cases}$$

$$\text{CommonSet} = \{=,\;\neq,\;+,\;\times,\;-,\;\div,\;\in,\;\notin,\;\subseteq,\;\to,\;\wedge,\;\vee,\;\neg,\;\leq,\;\geq\}$$

$$\text{RareSet} = \{\forall,\;\exists,\;\partial,\;\oplus,\;\otimes,\;\oint,\;\nabla,\;\delta,\;\Delta,\;\Psi,\;\Phi,\;\Sigma,\;\Pi,\;\sim,\;\overline{\cdot},\;\ldots\}$$

末尾附加格式（僅在文中有 RareSet 符號時）：

```markdown
---
**符號說明**

| 符號 | 名稱 | 用途說明 |
|------|------|---------|
| ∀    | 全稱量詞 | 表示「對所有...」，描述普遍性命題 |
| ...  | ...  | ... |
```

## Step 5: Output
$$\text{Mode} = \begin{cases}
\text{single-line} \mid \texttt{--reply} & \to \text{直接回覆（免建檔）} \\
\text{KB／外部（已 import）} & \to \text{Write}(\texttt{\{stem\}.zh.md},\; \text{同目錄於孿生 .md}),\quad \text{不覆寫孿生}
\end{cases}$$

$$\text{Output} = \text{Mode} \wedge \text{StructurePreserved} \wedge \text{SymbolTable}(\text{若有 RareSet})$$

- **保留原始結構**：標題層級、列表、表格、LaTeX 公式塊格式
- **末尾附符號說明**（若有 RareSet 符號出現，附加至末尾）
- **直接回覆模式**：翻譯結果輸出至對話，無建檔動作
- **建檔模式**：寫檔完成後回報儲存路徑，無多餘說明

---

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{翻譯＋FormulaAnnotate＋符號表＋Term（中文）皆增內容，僅結構保留}；\text{本 skill 為 transform，原文另由 note-import 保全}）$$

$$\delta(\text{note-to-zh}) = \text{SmartSourceResolve}(\text{KB} \mid \text{外部} \mid \texttt{--reply}) \to \text{Translate}(b_i\text{-level}: \LaTeX\text{-block} \oplus \text{FormulaAnnotate} \mid \text{text/struct} \to \text{信達雅},\; R_{1..5}) \to \text{SymbolAnnotate}(\text{RareSet}) \to \text{Mode}(\texttt{--reply} \to \text{reply};\; \text{KB／外部}\to\texttt{\{stem\}.zh.md}，\text{不覆寫孿生})$$
