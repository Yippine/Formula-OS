---
name: note-read
description: note-read
desc-omitted: grammar
argument-hint: "<keywords> [domain] [--inbox] [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [note-create]
type: crud
context-cost: light
scope: core
---
# Note Read
## 定義
$$\text{NoteRead} = \text{QueryParse} \to \text{Search} \to \text{Rank} \to \text{Display} \to \sim(\text{found}) \to \text{suggest}(\text{note-create})$$
## 規則
$$R_1:\;\text{sensitivity}=\texttt{no-ai}\Rightarrow\text{只回 frontmatter 與路徑，不載入內文}；\;∵\;\text{敏感筆記不經 AI 讀取，除非使用者當輪明確要求}；\;\text{執行者}=\text{自律（notes-contract L9）}$$
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。
$$R_2:\;\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \exists\,\texttt{-t/-p/-n} \to \text{Glob 只掃}\;\texttt{.ai-core/\{C\}/references/**/*.md}；\;\text{無旗標} \to \texttt{notes/**} \cup \text{本 ACS 綁定（SESSION.md task／project）之}\;\texttt{\{C\}/references/}（\text{非 ACS}\to\text{notes only}）；\;\text{Display 每筆標來源容器}$$
$$R_3:\;\texttt{--inbox} \Rightarrow \text{Glob 改為}\;\texttt{.ai-core/notes/\_inbox/**/*.md}\;\text{（只看收集箱：網址抓取、未歸檔）；顯示時標來源子目錄（google-ai／gemini／zhihu…）}$$
$$R_4:\;\text{Search}\setminus(\texttt{archived/}\cup\texttt{\_*/})；\;(\text{單}\to\text{Read 全文})\wedge(\text{多}\to\text{列清單再問})\wedge(\text{無}\to\text{suggest}(\text{note-create}))；\;∵\;\text{系統目錄非知識節點；多筆直接展開會灌爆 context}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill，只用 Glob／Grep／Read；無結果 → 建議 note-create；規則見 notes-contract（L9 NoAiRead、L4 ContainerFlag、SystemDirLaw）
## 流程
## Step 1: QueryParse
$$\text{Query} = \text{keywords} + \text{domain?} + \text{tags?} + \text{date\_range?} + \texttt{--inbox?}$$
從使用者請求提取：主題關鍵字、domain 限定（可選）、tag 過濾（可選）。
## Step 2: Search（並行）
$$\text{Search} = \text{GlobAll} \;\&\; \text{GrepFrontmatter} \;\&\; \text{GrepContent}$$
```
Glob:  .ai-core/notes/**/*.md
Grep frontmatter: tags, note_type 過濾
Grep content: 關鍵字全文搜尋
```
排除 `archived/` 與 `_` 前綴系統目錄（`_inbox/` 收集箱等；notes-contract domain-resolve SystemDirLaw）。
## Step 3: Rank
$$\text{Rank} = \text{exact title match} > \text{tag match} > \text{content match}$$
## Step 4: Display
$$(\text{單一結果}) \to \text{Read 完整內容展示}$$
$$(\text{多個結果}) \to \text{列出清單} \to \text{詢問展開哪一個}$$
$$(\text{無結果}) \to \text{回報「未找到」} \to \text{建議 note-create}$$
```
Found: {N} notes matching "{query}"

1. .ai-core/{C}/references/{filename}.md   [{C}]
   Tags: {tags} | Type: {note_type} | Modified: {date}
   Preview: {first 100 chars of content}
```
---
$$\delta(\text{note-read}) = \text{QueryParse}(\text{keywords+domain?+tags?}) \to \text{ContainerFlag}(\texttt{-t/-p/-n}\to\{C\}\text{ only}\mid\varnothing\to notes\cup ACS\text{ 綁定容器，標來源}) \to \text{Search}(\text{GlobAll}\|\text{GrepFrontmatter}\|\text{GrepContent},{\sim}\text{archived/},{\sim}\texttt{\_*/};\;\texttt{--inbox}\to\texttt{\_inbox/**}\text{ only}) \to \text{Rank}(\text{title>tag>content}) \to \text{Display}(\text{single}|\text{list}) \to {\sim}\text{found}{\to}\text{suggest}(\text{note-create})$$
