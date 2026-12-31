---
name: persona-link
description: persona-link
desc-omitted: grammar
argument-hint: "[persona-slug] [target-filepath...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [persona-read]
type: crud
context-cost: light
scope: tool
---

# Persona Link
## 定義
$$\text{PersonaLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{BiLink}：\forall(S,T)\;related\text{ 雙向互寫且去重}；\;\because\;\text{單向連結造孤島}；\;\text{自律（Step 4）}$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 `persona-read`（來源解析）；寫入 `.ai-core/{tasks,notes,videos,projects}/` 入口檔 `related:`。
## Step 1: SourceResolve
$$\text{Source} \in \texttt{.ai-core/personas/*/PERSONA.md}（\text{hub／user 類}）\cup \texttt{.ai-core/personas/*.formula.md}（\text{play 類}）$$

$$\text{Source} = \text{args}[0] \mid \text{persona-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: TargetResolve
$$\text{Targets} = \text{args}[1..] \mid \text{AutoDiscover} \mid \text{Ask}$$

$$\text{AutoDiscover}: \text{GrepKeywords}(\text{source.tags} + \text{source.title}) \to \texttt{.ai-core/\{tasks,notes,videos,projects\}/}$$

排除：`archived/`、`source` 本身、雙方均已連結的。

## Step 3: ExistCheck
$$R_2\;\forall T \in \text{Targets}: \exists\; T \to \text{繼續},\quad \sim\exists\; T \to \text{回報「目標不存在」+ 建議先建立}$$

## Step 4: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。
$$\text{FmUpdate}(S,\; related \mathrel{+}= [T]) \times \text{FmUpdate}(T,\; related \mathrel{+}= [S])$$

$$\text{EntryFile}(T) = \begin{cases}
\texttt{TASK.md} & T \in \texttt{.ai-core/tasks/} \\
\texttt{PROJECT.md} & T \in \texttt{.ai-core/projects/} \\
\texttt{video\_paths.py resolve}\;\text{之}\;md（\texttt{videos/\{domain\}/references/\{slug\}.md}） & T \in \texttt{.ai-core/videos/} \\
T\text{（直接路徑）} & T \in \texttt{.ai-core/notes/}
\end{cases}$$

$$R_3\;\text{重複檢查}: T \in S.related \wedge S\in T.related \to \text{跳過，不重複寫入}$$

$$\text{FmUpdate}(S,\; modified = \text{今天})$$

## Step 5: Confirm
```
✅ Persona links created

來源：{Source 實際路徑}
  related += [{target_1}, {target_2}, ...]

目標各方（{N}）：
  related += [{source_persona_path}]
```

$$\delta(\text{persona-link}) = \text{SourceResolve} \to \text{TargetResolve}(\text{AutoDiscover} \mid Ask) \to \text{ExistCheck} \to \text{BiLinkAll}(related \leftrightarrows related) \to \text{Confirm}$$
