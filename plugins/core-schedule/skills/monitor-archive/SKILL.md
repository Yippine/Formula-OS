---
name: monitor-archive
persona: fos
description: "停止並封存喚醒監看（名稱或 --all）；紀錄移入封存檔，不刪除。"
compatibility: "Claude Code only"
argument-hint: "{name}|--all"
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
# Monitor Archive
## 定義
$$D=\texttt{archive}\ \{name\}|--all\to\text{停止監看，紀錄移入封存檔}$$
## 規則
$$R_1:\;archive\ne delete：\text{移入 }\texttt{\textasciitilde/.claude/state/monitor/archived/\{ccs\}.json}\;(\text{鍵＝name@封存時間，可同名多次})；\;\text{查：}\texttt{/monitor-sort --archived}；\;∵\;\text{封存可回溯}；\;\text{執行者＝monitor.py}$$
$$R_2:\;\text{只是暫停（之後還要開）}\to \texttt{/monitor-update --state paused}，\neg\text{封存}；\;∵\;\text{封存＝結束生命週期，暫停可逆}；\;\text{執行者＝自律}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py archive}\}；\;\text{依賴}\ \texttt{monitor-contract}$$
## 流程
$$\text{MonitorArchive} = \texttt{python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" archive \{name\}|--all} \to \text{程序 ≤5 s 自退}\;(\text{急：TaskStop(stop\_task\_ids)}) \to \text{Confirm}\;(R_1,R_2)$$
$$\delta(\text{monitor-archive}) = \texttt{archive} \to \text{自退}\vee\text{TaskStop} \to \text{Confirm}$$
