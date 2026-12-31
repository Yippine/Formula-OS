---
name: render-window
description: "已改名 /workload-mode（指路 stub）。"
argument-hint: "light | heavy | status"
user-invocable: true
layer: 5
blocked-by: [workload-mode]
blocks: []
references: [workload-mode]
related: [workload-mode, workload-book, workload-run]
type: tool
context-cost: light
scope: core
persona: fos
---
# render-window（已改名）
## 定義
本指令已升級改名 `/workload-mode`（261130：輕／重載燈號改管所有吃硬體的重活，新增預約時段 `/workload-book`、掛牌執行 `/workload-run`）。請改下 `/workload-mode $ARGUMENTS`；舊狀態檔與 `videos-contract/scripts/{video_render,render_window}.py` 轉接照常相容。
## 規則
$$R_1:\;\text{呼叫}\Rightarrow\text{只轉指}\;\texttt{/workload-mode \$ARGUMENTS}，\neg\text{自行執行}；\;∵\;\text{已改名，舊狀態檔與轉接腳本相容}；\;\text{自律}$$
## 架構
無腳本／hook；純指路 stub，呼叫 `workload-mode`。
## 流程
$$\delta(render-window)=\text{redirect}\to\texttt{/workload-mode}$$
