---
name: note-link
description: note-link
desc-omitted: grammar
argument-hint: "[filepath] [related-filepath...] [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [note-sort]
type: crud
context-cost: light
scope: core
---
# Note Link
## 定義
$$\text{NoteLink} = \text{ModeDetect} \to \text{SourceResolve} \to \text{RelatedFind?} \to \text{CandidateConfirm} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Candidates}\subseteq\texttt{.ai-core/notes/**}\setminus(\texttt{archived/}\cup\texttt{\_*/}\cup source\cup source.related)；\;∵\;\text{歸檔與系統目錄非知識節點，已連者不重連}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \text{旗標＝候選範圍}；\;\exists\,\texttt{-t/-p/-n} \to \text{只掃}\;\texttt{.ai-core/\{C\}/references/}；\;\text{無旗標} \to \texttt{notes/**} \cup \text{本 ACS 綁定（SESSION.md task／project）之}\;\texttt{\{C\}/references/}（\text{非 ACS}\to\text{notes only}）；\;\text{SourceResolve 同範圍；候選清單標來源容器}$$
$$R_3:\;\text{BiLink}(A,B)\Leftrightarrow A.related\ni B\wedge B.related\ni A；\;\text{候選須使用者確認後才寫}；\;∵\;\text{單向連結等於圖斷邊，未確認寫入會汙染 related}；\;\text{執行者}=\text{自律（Step 5）}$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 note-read（SourceResolve），以 `entity_fm.py replace` 更新 frontmatter `related:`；範圍規則見 notes-contract note-io-laws L4
## 流程
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{auto-discover} & \text{args} = [\text{single path}] \text{ 或 無 args} \\ \text{explicit} & \text{args} = [\text{path}_1, \text{path}_2, \ldots] \end{cases}$$
## Step 2: SourceResolve
$$\text{Source} = \text{args}[0] \mid \text{note-read}(\text{keyword}) \mid \text{Ask}$$
## Step 3: RelatedFind（auto-discover mode）
$$\text{Candidates} = \text{GrepTags}(\text{source.tags}) \;\&\; \text{GrepKeywords}(\text{source.title}) \;\&\; \text{GrepContent}(\text{source.keywords})$$
範圍：`.ai-core/notes/**/*.md`，排除 `archived/`、`_` 前綴系統目錄（`_inbox/` 收集箱、`_topics/` 主題池等；notes-contract domain-resolve SystemDirLaw，261110）、`source` 本身、雙方均已連結的。
$$\text{Rank} = \text{tag overlap count} > \text{title keyword match} > \text{content match}$$
## Step 4: CandidateConfirm
展示候選清單，讓使用者確認（可多選、可全選）：
```
Found {N} related notes for: {source}

1. [✓] {path_1}  tags: {matching_tags}
2. [✓] {path_2}  tags: {matching_tags}
3. [ ] {path_3}  content match only

Link all? (Y) / Select (1,2...) / Cancel (n)
```
## Step 5: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。
$$\text{BiLink}(A, B) = \text{FmUpdate}(A,\; \text{related} \mathrel{+}= [[B]]) \times \text{FmUpdate}(B,\; \text{related} \mathrel{+}= [[A]])$$
$$\text{BiLinkAll}(\text{Source}, \text{Targets}) = \prod_{T \in \text{Targets}} \text{BiLink}(\text{Source}, T)$$
草稿保留原 `related` 清單及其他欄位。
## Step 6: Confirm
```
✅ Note links created

Source: {source_path}
Linked ({N} notes):
  → {target_1}
  → {target_2}
  ...
```
---
$$\delta(\text{note-link}) = \text{ModeDetect}(\text{auto-discover}|\text{explicit}) \to \text{SourceResolve} \to \text{RelatedFind}?(\text{GrepTags}\|Keywords\|Content;\;\neg(\texttt{archived}\cup\texttt{\_*})\text{ SystemDir};\;\text{ContainerFlag}:\texttt{-t/-p/-n}\to\{C\}\text{ only}\mid\varnothing\to notes\cup ACS\text{ 綁定容器}) \to \text{CandidateConfirm} \to \text{BiLinkAll}(\text{related}{+}{=}[[T]]) \to \text{Confirm}$$
