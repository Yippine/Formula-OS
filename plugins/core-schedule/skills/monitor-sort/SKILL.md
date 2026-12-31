---
name: monitor-sort
persona: fos
description: "列出並排序喚醒監看（預設本窗、依下次喚醒時間；可篩狀態、跨窗、看封存）。"
compatibility: "Claude Code only"
argument-hint: "[--by next|name|created|fires] [--state active|paused|done] [--all-windows] [--archived]"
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
# Monitor Sort
## 定義
$$D=\texttt{sort}\to\text{表格（name｜state｜alive｜when｜next｜fires｜goal）}$$
## 規則
$$R_1:\;active\wedge\neg alive\to\text{標「需重掛」}；\;∵\;\text{程序已死的監看不會叫醒}；\;\text{執行者＝monitor.py}$$
$$R_2:\;\text{多支時選定：先 sort 看名稱}\to\text{monitor-update／monitor-archive 用名稱操作}；\;∵\;\text{name 窗內唯一}；\;\text{執行者＝自律}$$
$$R_3:\;\texttt{--acs \{卡\}}\text{＝跨窗只看該卡（含 owner 角色），查同卡多開或交接前用}；\;∵\;\text{監看帳本按窗分檔，卡級要聚合}；\;\text{執行者＝monitor.py}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py sort}\}；\;\text{依賴}\ \texttt{monitor-contract}；\;\text{名稱}\to\texttt{monitor-update},\texttt{monitor-archive}$$
## 流程
$$\text{MonitorSort} = \texttt{python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" sort [--by next] [--state S] [--all-windows] [--archived] [--acs 卡]} \to \text{表格}\;(R_1,R_2)$$
$$\delta(\text{monitor-sort}) = \texttt{sort} \to \text{表格} \to \text{標需重掛}$$
