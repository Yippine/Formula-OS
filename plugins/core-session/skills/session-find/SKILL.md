---
name: session-find
description: "關鍵字搜 CC 原始層（~/.claude jsonl），非 ACS；找 ACS 結構化內容用 session-read"
desc-omitted: grammar
argument-hint: "[keyword ... | exact phrase | numbered prompt list | --include-self]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [session-read]
related: []
type: tool
context-cost: light
scope: core
---
# Session Find
## 定義
$$\text{SessionFind}(\text{input?}) = \text{InputClassify} \to \text{ProjectResolve} \to \text{SelfExclusion} \to \text{ContentSearch} \to \text{ResultPresent} \to \text{ResumeGuide}$$
## 規則
$$R_1: \text{SelfExclusion}：\text{預設排除當前 session（}\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;\text{優先，缺才 fallback mtime 最新）}；\;∵\;\text{自己的對話會污染搜尋結果}；\;\text{自律}$$
$$R_2: \text{搜尋範圍}=\text{CC 原始層}\;\texttt{\textasciitilde/.claude/projects/\{folder\}/*.jsonl},\;\neg\text{ACS}；\;∵\;\text{ACS 結構化內容走}\;\texttt{session-read}；\;\text{自律}$$
$$R_3: \text{唯讀搜尋}\;(\neg\text{改 jsonl})；\;|\text{matches}|=0\to\text{Alternatives}，\neg\text{臆造 session\_id}；\;∵\;\text{resume 目標須真實存在}；\;\text{自律}$$
## 架構
`scripts/search.py`（--exact／--keywords）→ `~/.claude/projects/{folder}/*.jsonl`；結果交 `cc --resume {session_id}`；相鄰 `session-read`（ACS 層）
## 流程
## Step 0: InputClassify
$$\text{InputClassify}(\text{input}) = \begin{cases}
\text{含獨立數字行 } \texttt{/\textasciicircum\textbackslash d+\$/m} & \to \text{Mode 1: PromptList} \\
|\text{input}| > 20 \;\lor\; \text{word\_count} > 3 & \to \text{Mode 2: ExactPhrase} \\
\sim & \to \text{Mode 3: Keywords}
\end{cases}$$
$$\text{PromptList} \xrightarrow{\text{strip 數字行}} \text{prompts}[] \xrightarrow{\operatorname{argmax}\,\text{len}} \text{MostDistinctive} \xrightarrow{\text{truncate}[:60]} \text{ExactPhrase}$$
> Mode 1 降維到 Mode 2：取最長 prompt 前 60 字元做精確搜尋。
## Step 1: ProjectResolve
$$\text{folder} = \$\text{PWD.replace}("/",\;"-") \quad \text{（完整替換，含首 "−"，e.g. ~/... → -home-user-...）}$$
$$\text{dir} = \texttt{\textasciitilde/.claude/projects/\{folder\}/}$$
$$(\text{dir 不存在}) \to \text{列出 \textasciitilde/.claude/projects/} \to \text{Ask user 確認對應資料夾}$$
## Step 2: SelfExclusion
$$\text{SelfExclusion}(\text{files}) = \begin{cases}
\texttt{--include-self} \in \text{input} & \to \text{files（不過濾）} \\
\texttt{\$CLAUDE\_CODE\_SESSION\_ID} \neq \emptyset & \to \text{files} \setminus \left\{\texttt{\{id\}.jsonl}\right\} \\
\sim & \to \text{files} \setminus \left\{\operatorname{argmax}_{\,\text{mtime}}(\text{files})\right\}
\end{cases}$$
> 當前 session 以 `$CLAUDE_CODE_SESSION_ID` 確定排除（260711 修復）；env 缺失才 fallback mtime 最新（多視窗時可能誤排他窗）。預設排除自己，避免當前對話污染搜尋結果。
## Step 3: ContentSearch
$$\text{ContentSearch}(\text{mode},\;\text{target},\;\text{dir}) = \begin{cases}
\text{Mode 1/2: exact} & \to \texttt{grep -F target[:60] dir/*.jsonl} \to \text{files[]} \\
& \quad (\text{no match}) \to \text{python3 json\_decode fallback} \\
\text{Mode 3: keywords} & \to \displaystyle\bigcap_{k}\,\texttt{grep -lF } k \;\texttt{dir/*.jsonl} \to \text{files[]}
\end{cases}$$
```bash
# Mode 1/2
python3 "${CLAUDE_SKILL_DIR}/scripts/search.py" "{dir}" --exact "{target[:60]}"

# Mode 3
python3 "${CLAUDE_SKILL_DIR}/scripts/search.py" "{dir}" --keywords kw1 kw2 ...
```
## Step 4: ResultPresent
$$\text{files (mtime DESC)} \xrightarrow{\text{for each}} \begin{cases}
\text{session\_id} & = \text{basename}(\text{file},\;".jsonl") \\
\text{snippet} & = \text{首次命中的 user message 前 80 字元}
\end{cases}$$
$$\text{display}: \underbrace{\text{\{rank\}}}_{\text{序號}} \cdot \underbrace{\text{session\_id}}_{\text{UUID}} \mid \underbrace{\text{mtime}}_{\text{⏱}} \mid \underbrace{\text{snippet}_{\leq 80}}_{\text{💬 上下文}}$$
## Step 5: ResumeGuide
$$\text{ResumeGuide} = \begin{cases}
|\text{matches}| = 1 & \to \texttt{cc --resume \{session\_id\}} \\
|\text{matches}| > 1 & \to \text{列表展示} \to \text{user confirm} \to \texttt{cc --resume \{session\_id\}} \\
|\text{matches}| = 0 & \to \text{Alternatives}
\end{cases}$$
$$\text{Alternatives} = \begin{cases}
\texttt{cc --resume} & \text{native 互動 picker（按 session 名稱過濾）} \\
\texttt{claude -c} & \text{continue 當前目錄最近一次 session} \\
\texttt{claude -n "name"} & \text{建議未來命名 session 以利搜尋} \\
\text{換關鍵字重試} & \text{縮短 / 換片段}
\end{cases}$$
---
$$\delta(\text{session-find}) = \text{InputClassify}(\text{PromptList}|\text{ExactPhrase}|\text{Keywords}) \to \text{ProjectResolve}(PWD{\to}folder{\to}dir) \to \text{SelfExclusion}({\sim}\texttt{\$CLAUDE\_CODE\_SESSION\_ID} \mid {\sim}argmax\_mtime\;fallback) \to \text{ContentSearch}(\text{grep-F}|\text{∩keywords}) \to \text{ResultPresent}(\text{mtime-DESC},\text{snippet}{\leq}80c) \to \text{ResumeGuide}(\texttt{cc --resume})$$
