---
name: monitor-link
persona: fos
description: "把喚醒監看連到脈絡目標（acs／task／chain／file／schedule），每次 WAKE 行附連結。"
compatibility: "Claude Code only"
argument-hint: "{name} {acs:ID|task:ID|chain:LABEL|file:PATH|schedule:SLUG}... [--unlink]"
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
# Monitor Link
## 定義
$$D=\texttt{link}\ \{name\}\ \{target\}…\to\text{每次 WAKE 行附連結}$$
## 規則
$$R_1:\;target \in \{\texttt{acs:}\{id\},\;\texttt{task:}\{id\},\;\texttt{chain:}\{label\}（chain\_guard\text{ 鏈}）,\;\texttt{file:}\{path\},\;\texttt{schedule:}\{slug\}\}；\;∵\;\text{前綴決定叫醒後讀哪種脈絡}；\;\text{執行者＝monitor.py 前綴驗證}$$
$$R_2:\;\text{單向登記（監看為窗內暫態，不回寫對端實體）}；\;∵\;\text{監看隨窗消亡，回寫會留懸空引用}；\;\text{執行者＝monitor.py}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py link}\}；\;\text{依賴}\ \texttt{monitor-contract}；\;\text{WAKE 行}\leftarrow\text{連結}$$
## 流程
$$\text{MonitorLink} = \texttt{python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" link \{name\} \{target\}… [--unlink]} \to \text{Confirm}\;(R_1,R_2)$$
$$\text{用途：叫醒後依 WAKE 行連結讀脈絡做 goal；改連結免重掛}$$
$$\delta(\text{monitor-link}) = \texttt{link}(\text{前綴驗證}) \to \text{Confirm}$$
