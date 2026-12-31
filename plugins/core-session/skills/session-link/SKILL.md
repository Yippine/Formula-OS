---
name: session-link
description: session-link
desc-omitted: grammar
argument-hint: "[session-id] [target-path...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [sessions-contract]
related: [session-sort]
type: crud
context-cost: light
scope: core
---

# Session Link
## 定義
$$\text{SessionLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{ExistCheck} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{連結雙向寫入且冪等，已存在不重複}；\;∵\;\text{單向或重複連結會破壞 RelationLaw}；\;\text{執行者：自律}$$
## 架構
無自有腳本／hook；純流程 skill，依 ai-core-contract RelationLaw 寫 session 連結。

## Step 1: SourceResolve
$$\text{Source} \in \texttt{.ai-core/sessions/**/SESSION.md}$$

$$\text{Source} = \text{args}[0] \mid \text{session-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: TargetResolve
$$\text{Targets} = \text{args}[1..] \mid \text{AutoDiscover} \mid \text{Ask}$$

$$\text{AutoDiscover}: \text{Grep}(\text{source.tags} + \text{source.title}) \to \texttt{.ai-core/\{projects,tasks,schedule,repos,calendar,notes,memory,sessions\}/}$$

排除：`archived/`、`source SESSION.md` 本身、雙方均已連結的。

## Step 3: ExistCheck（前置條件）
$$\forall T \in \text{Targets}: \exists\; T \to \text{繼續},\quad \sim\exists\; T \to \text{回報「目標不存在」+ 建議先建立}$$

> 目標實體必須已存在才能建立連結（先建立實體，再 session-link）。

## Step 4: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。SESSION.md 另在 `sessions-contract/scripts/session_locks.py` 的 `session_lock(卡目錄)` 內取快照並寫回，逐卡釋鎖後才處理另一端。
$$\text{統一律}: \forall T \in \text{Targets},\; \text{TypeOf}(T) = \text{路徑辨別}$$

$$\text{EntityType}(T) = \begin{cases}
project & T \in \texttt{.ai-core/projects/} \\
task & T \in \texttt{.ai-core/tasks/} \\
schedule & T \in \texttt{.ai-core/schedule/} \\
repo & T \in \texttt{.ai-core/repos/} \\
event & T \in \texttt{.ai-core/event/} \\
note & T \in \texttt{.ai-core/notes/} \\
memory & T \in \texttt{.ai-core/memory/} \\
session & T \in \texttt{.ai-core/sessions/}
\end{cases}$$

$$\text{BiLink}(S, T) = \text{FmUpdate}(S/SESSION.md,\; related \mathrel{+}= [[T]]) \times \text{FmUpdate}(T,\; related \mathrel{+}= [[S/SESSION.md]])$$

$$\text{BiLinkAll} = \prod_{T \in \text{Targets}} \text{BiLink}(\text{Source}, T) + \text{FmUpdate}(SOURCE/SESSION.md,\; modified = \text{now})$$

> 所有實體類型均使用相同 `related` 雙向寫入，無例外。目標實體的入口檔（PROJECT.md / TASK.md / REPO.md / SESSION.md 等）若有 `related` 欄位則寫入；若無，詢問使用者是否跳過目標方寫入。

## Step 5: Confirm
```
✅ Session links created

Source:  {session-id}
Linked ({N}):
  → {target_path}  [{project | task | schedule | repo | calendar | note | memory | session}]
  → ...
```

$$\delta(\text{session-link}) = \text{SourceResolve} \to \text{TargetResolve}(\text{AutoDiscover: all entity types}) \to \text{ExistCheck} \to \text{BiLinkAll}(\text{related} \mathrel{+}= \text{統一律，路徑辨別}) \to \text{Confirm}$$
