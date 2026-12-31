---
name: project-link
description: project-link
desc-omitted: grammar
argument-hint: "[slug] [target-path...]"
layer: 2
user-invocable: true
blocked-by: []
blocks: []
references: [projects-contract]
related: [project-sort]
type: crud
context-cost: light
scope: core
---
# Project Link
## 定義
$$\text{ProjectLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{RelationLaw}：T\in\text{notes}\mid\text{memory}\Rightarrow S.references\mathrel{+}=T；\;\text{其餘}\Rightarrow S.related\mathrel{+}=T；\;T.related\mathrel{+}=S；\;∵\;\text{ai-core-contract 五}；\;\text{自律}$$
$$R_2:\;(T\in S.related\vee T\in S.references)\wedge S\in T.related\Rightarrow\text{跳過}；\;∵\;\text{連結寫入冪等}；\;\text{自律}$$
$$R_3:\;\text{Source}\;\nexists\Rightarrow\text{錯誤，用 project-sort 確認 slug}；\;T\;\nexists\Rightarrow\text{回報並建議先建立}；\;∵\;\text{link 不創建實體}；\;\text{自律}$$
$$R_4:\;\text{AutoDiscover 排除}\;\texttt{archived/}，\text{source 本身，已連結者}；\;∵\;\text{避免自連與重複}；\;\text{自律}$$
## 架構
$$PROJECT.md\to\text{目標 EntryFile}（\text{雙向 FmUpdate}）；\;\texttt{projects-contract}；\;\text{上游 }project-sort；\;\text{無自有腳本／hook}$$
## 流程
## Step 1: SourceResolve
$$\text{Source} = \texttt{.ai-core/projects/\{slug\}/PROJECT.md}$$

$$\text{slug} = \text{args}[0] \mid \text{project-sort 列出} \mid \text{Ask}$$

$$\sim(\text{Source 存在}) \to \text{錯誤：找不到 project，用 project-sort 確認 slug}$$
## Step 2: TargetResolve
$$\text{Targets} = \text{args}[1..] \mid \text{AutoDiscover} \mid \text{Ask}$$

$$\text{AutoDiscover}: \text{Grep}(\text{source.tags} + \text{source.name}) \to \texttt{.ai-core/\{tasks,schedule,repos,calendar,sessions,projects,notes,memory\}/}$$

排除：`archived/`、`source PROJECT.md` 本身、雙方均已連結的。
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
T\text{（直接路徑）} & T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/schedule/} \mid \texttt{.ai-core/events/} \mid \texttt{.ai-core/memory/}
\end{cases}$$

$$\text{重複檢查}: (T \in S.related \;\lor\; T \in S.references)\wedge S\in T.related \to \text{跳過，不重複寫入}$$

$$\text{FmUpdate}(S/PROJECT.md,\; modified = \text{now})$$
## Step 5: Confirm
```
✅ Links created

來源：.ai-core/projects/{slug}/PROJECT.md
  related     += [{target_1}, {target_2}, ...]
  references  += [{note_1}, ...]（若有 notes/memory）

目標各方：
  related += [[../../projects/{slug}/PROJECT.md]]

建立連結數：{N} 筆雙向連結
```

$$\delta(\text{project-link}) = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll}(\text{RelationLaw}: notes/memory \to references,\; \text{其餘} \to related) \to \text{Confirm}$$
