---
name: event-link
description: event-link
desc-omitted: grammar
argument-hint: "[event-filepath] [target-filepath...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [events-contract]
related: [event-sort]
type: crud
iteration: eternal
context-cost: light
scope: core
---

# Event Link
## 定義
$$\text{EventLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{連結恆雙向：notes／memory 目標}\to S.references\wedge T.related，\text{其餘}\to\text{雙方 related；已存在則跳過}；∵\;\text{RelationLaw 保證反查可達且不重複寫入}；\text{自律（ai-core-contract 五）}$$
$$R_2:\;\text{目標須先存在（不存在→回報並建議先建立）；寫入只改 frontmatter 並更新 modified}；∵\;\text{避免懸空連結}；\text{自律（Step 3／4）}$$
## 架構
共用 `ai-core-contract/scripts/entity_fm.py`；讀寫各實體入口檔（PROJECT.md／REPO.md／TASK.md／SESSION.md 或 md 本體）frontmatter；解析來源＝event-read；契約＝ai-core-contract RelationLaw。
## Step 1: SourceResolve

$$\text{Source} \in \texttt{.ai-core/events/**/*.md}$$

$$\text{Source} = \text{args}[0] \mid \text{event-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: TargetResolve

$$\text{Targets} = \text{args}[1..] \mid \text{AutoDiscover} \mid \text{Ask}$$

$$\text{AutoDiscover}: \text{GrepKeywords}(\text{source.tags} + \text{source.title}) \to \texttt{.ai-core/\{tasks,schedule,projects,repos,sessions,notes,memory\}/}$$

排除：`archived/`、`source` 本身、雙方均已連結的。

## Step 3: ExistCheck

$$\forall T \in \text{Targets}: \exists\; T \to \text{繼續},\quad \sim\exists\; T \to \text{回報「目標不存在」+ 建議先建立}$$

## Step 4: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。SESSION.md 另在 `sessions-contract/scripts/session_locks.py` 的 `session_lock(卡目錄)` 內取快照並寫回，逐卡釋鎖後才處理另一端。

$$\text{RelationLaw（ai-core-contract 五）}: \begin{cases}
T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{FmUpdate}(S,\; references \mathrel{+}= [T]) \times \text{FmUpdate}(T,\; related \mathrel{+}= [S]) \\
\text{其餘實體} & \to \text{FmUpdate}(S,\; related \mathrel{+}= [T]) \times \text{FmUpdate}(T,\; related \mathrel{+}= [S])
\end{cases}$$

$$\text{EntryFile}(T) = \begin{cases}
\texttt{PROJECT.md} & T \in \texttt{.ai-core/projects/} \\
\texttt{REPO.md} & T \in \texttt{.ai-core/repos/} \\
\texttt{TASK.md} & T \in \texttt{.ai-core/tasks/} \\
\texttt{SESSION.md} & T \in \texttt{.ai-core/sessions/} \\
T\text{（直接路徑）} & T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/events/} \mid \texttt{.ai-core/memory/}
\end{cases}$$

$$\text{重複檢查}: (T \in S.related \;\lor\; T \in S.references)\wedge S\in T.related \to \text{跳過，不重複寫入}$$

$$\text{FmUpdate}(X,\; k \mathrel{+}= [Y]) \to \text{草稿合併 }k\cup[Y],\;modified=now$$

## Step 5: Confirm

```
✅ Event links created

來源：{event_path}
  related     += [{target_1}, {target_2}, ...]
  references  += [{note_1}, ...]（若有 notes/memory）

目標各方（{N}）：
  related += [{source_event_path}]
```

$$\delta(\text{event-link}) = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll}(\text{RelationLaw}: notes/memory \to references,\; \text{其餘} \to related) \to \text{Confirm}$$
