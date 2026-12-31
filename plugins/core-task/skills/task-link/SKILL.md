---
name: task-link
description: task-link
desc-omitted: grammar
argument-hint: "[source-task] [target-task] [direction: blocks|depends-on]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [tasks-contract]
related: [task-sort]
type: crud
context-cost: light
scope: core
---
# Task Link
## 定義
$$\text{TaskLink}(A, B) = \text{Locate} \to \text{DirectionResolve} \to \text{CycleCheck} \to \text{UpdateJson} \to \text{InjectLinks} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{CycleCheck}\;\neg\text{Cycle}(A\to B)\;\text{才建立}；\;∵\;\text{循環依賴使 blocks 鏈不可終止}；\;\text{自律（BFS/DFS）}$$
$$R_2:\;A.\text{blocks}\ni B\iff B.\text{blockedBy}\ni A\;\wedge\;\text{TASK.md 雙向 wikilink}；\;∵\;\text{單向連結讀端斷鏈}；\;\text{自律}$$
$$R_3:\;\sim\text{direction}\to\text{詢問，不臆測}；\;∵\;\text{blocks 與 depends-on 方向相反，猜錯則依賴反向}；\;\text{自律}$$
## 架構
呼叫 task-update 共用腳本，讀寫 `TASKLIST.json`＋`TASK.md`；references＝tasks-contract；related＝task-sort。
## Step 1: Locate
$$\text{A} = \texttt{.ai-core/tasks/\{source\}/TASKLIST.json}, \quad \text{B} = \texttt{.ai-core/tasks/\{target\}/TASKLIST.json}$$
$$\sim(\text{A 或 B 存在}) \to \text{錯誤：找不到任務，用 task-read 確認}$$
## Step 2: DirectionResolve
$$\text{direction} = \begin{cases} \text{A blocks B} & \text{"A 完成才能做 B" / "blocks"} \\ \text{A depends-on B} & \text{"A 等 B"（等同 B blocks A）} \end{cases}$$
$$\sim(\text{direction}) \to \text{詢問：A 完成後才能做 B？還是 A 要等 B 先完成？}$$
## Step 3: CycleCheck
$$\text{Cycle}(A \to B) = \exists\; \text{path}: B \xrightarrow{blocks^*} A \quad \text{（BFS/DFS 遞迴遍歷 blocks 鏈）}$$
$$\text{Cycle} = \text{True} \to \text{錯誤：循環依賴，無法建立}$$
## Step 4: UpdateJson（雙向）
先讀 `ai-core-contract/references/entity-write.formula.md`，雙方 JSON 逐份經 `tasklist_io.py exec` 鎖內去重，下一步雙方 TASK.md 各用 `replace` 追加缺少的連結。回讀核對四處一致，有衝突先重查循環再補缺邊。
$$\text{A.blocks} \mathrel{+}= [B], \quad \text{B.blockedBy} \mathrel{+}= [A]$$
## Step 5: InjectLinks（雙向）
$$\text{A.TASK.md} \mathrel{+}= \texttt{→ blocks: [[B/TASK.md]]}, \quad \text{B.TASK.md} \mathrel{+}= \texttt{← blockedBy: [[A/TASK.md]]}$$
## Step 6: Confirm
```
✅ Task link established
A: {source}  →blocks→  B: {target}
TASKLIST.json: A.blocks += [B] · B.blockedBy += [A]
TASK.md:       [[雙向連結]] injected（Obsidian wikilink syntax）
```

---
$$\delta(\text{task-link}) = \text{Locate}(A,B\;\text{TASKLIST.json}) \to \text{DirectionResolve}(\text{blocks}|\text{depends-on}) \to \text{CycleCheck}(\text{BFS/DFS},{\sim}\text{Cycle}) \to \text{UpdateJson}(A.\text{blocks}{+}{=}B,\;B.\text{blockedBy}{+}{=}A) \to \text{InjectLinks}(\text{TASK.md wikilink}) \to \text{Confirm}$$
