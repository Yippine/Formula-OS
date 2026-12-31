---
name: monitor-read
persona: fos
description: "讀一支喚醒監看詳情：狀態、程序存活、下次時間、已喚醒次數、目標與連結（含封存）。"
compatibility: "Claude Code only"
argument-hint: "{name}"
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
# Monitor Read
## 定義
$$D=\texttt{read}\ \{name\}\to\{state,alive,when,next,fires,goal,links,task\_id,archived\}$$
## 規則
$$R_1:\;state{=}active \wedge \neg alive \to \text{程序已死（窗重啟／Monitor 到期未重掛）}\to \texttt{/monitor-update \{name\} --rearm}；\;∵\;\text{active 而無程序＝監看形同失效}；\;\text{執行者＝monitor.py 判 alive＋自律}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py read}\}；\;\text{依賴}\ \texttt{monitor-contract}；\;\text{需重掛}\to\texttt{monitor-update}$$
## 流程
$$\text{MonitorRead} = \texttt{python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" read \{name\}} \to \{state,\,alive,\,when,\,next,\,fires,\,goal,\,links,\,task\_id,\,archived\}$$
$$\delta(\text{monitor-read}) = \texttt{read} \to \text{判 alive} \to \text{需要時建議 rearm}\;(R_1)$$
