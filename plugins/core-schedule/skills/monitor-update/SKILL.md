---
name: monitor-update
persona: fos
description: "改喚醒監看：on／off、改目標／時間／次數、登記 task id、到期重掛。"
compatibility: "Claude Code only"
argument-hint: "{name} [--state active|paused|done] [--done-why …] [--goal …] [--every …|--at …] [--count N] [--task-id ID] [--rearm]"
user-invocable: true
layer: 2
blocked-by: [monitor-contract]
blocks: []
references: [monitor-contract]
related: [monitor-create, monitor-read, monitor-update, monitor-archive, monitor-link, monitor-sort]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Monitor Update
## 定義
$$D=\texttt{update}\ \{name\}\ …\to\text{依輸出 launch／state 重掛、自退或確認}$$
## 規則
$$R_1:\;launch\ne\emptyset\to\text{必須照 launch 呼叫工具重掛，再回填 }\texttt{--task-id}；\;∵\;\text{舊程序已自退，不重掛即斷監看}；\;\text{執行者＝monitor.py 輸出＋自律}$$
$$R_2:\;state{=}paused\to\text{程序 ≤5 s 自退；要立刻收才 }\texttt{TaskStop(stop\_task\_id)}；\;∵\;\text{程序輪詢狀態檔自退，免強殺}；\;\text{執行者＝monitor.py}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py update},\ \text{Monitor／Bash 背景工具},\ \texttt{TaskStop}\}；\;\text{依賴}\ \texttt{monitor-contract}，\text{重掛同 monitor-create Step 2}$$
## 流程
$$\text{MonitorUpdate} = \texttt{python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" update \{name\} …} \to \text{Act}(\text{輸出})$$
$$\text{Act} = \begin{cases}launch \ne \emptyset & \to \text{照 launch 呼叫工具（同 monitor-create Step 2）}\to \texttt{--task-id}\;(R_1) \\ state{=}paused & \to \text{程序 ≤5 s 自退；要立刻收}\to \texttt{TaskStop(stop\_task\_id)}\;(R_2) \\ \text{else} & \to \text{一行確認}\end{cases}$$
| 想做 | 指令 |
|---|---|
| off（暫停） | `update {name} --state paused` |
| done（結束） | `update {name} --state done [--done-why "原因"]` → 程序自退（回傳 `stop_task_id`）；`--done-why` 只在 `--state done` 時記錄 |
| on（恢復） | `update {name} --state active` → 照 launch 重掛 |
| 收到 REARM | `update {name} --rearm` → 照 launch 重掛 |
| 改目標 | `update {name} --goal "…"`（下一次 WAKE 生效，免重掛） |
| 改時間 | `update {name} --every 5m` → 舊程序自退＋照 launch 重掛 |
$$\delta(\text{monitor-update}) = \texttt{update} \to (launch \to \text{重掛} \mid paused \to \text{自退}／\text{TaskStop}) \to \text{Confirm}$$
