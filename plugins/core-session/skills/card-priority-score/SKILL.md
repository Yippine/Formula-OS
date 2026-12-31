---
name: card-priority-score
description: "中心卷軸選卡評分：每個 ACS 的緊急、重要 0–100 與總分（公式 v1，迭代可調），寫進卷軸總帳；卷軸取前三。"
argument-hint: "{中心} [--apply]"
layer: 1
user-invocable: true
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [hub-scroll-ledger, hub-cards-ledger, session-scroll-update]
type: tool
context-cost: light
iteration: eternal
scope: core
---
# card-priority-score（ACS 緊急重要）
## 定義
$$U=\min\big(100,\;85|60|25+5\min(\text{擋住},3)+2\min(\text{熱度桶},4)\big)；\;I=\min\big(100,\;95|80|55|30_{P0..P3}+10|7|4_{\text{主線主題序}}\big)；\;\text{Total}_{v1}=\text{round}(0.55I+0.45U+0.10\min(U,I))\wedge100$$
## 規則
$$R_1:\;\text{U、I、Total 只由 hub_score.py 依 card_facts×主線主題算，已結束＝0；∵ 公式單一出處才可迭代；執行者＝hub_score.py}$$
$$R_2:\;\text{只存最新一次，分數沒變不寫，置頂歸 hub-scroll-ledger pin；∵ 避免帳本噪音與雙重置頂；執行者＝hub_score.py＋自律}$$
## 架構
- 事實來源：`card_rank.card_facts`（P 級、🔴／期限、擋住張數、回覆熱度）＋`scroll_query.topic_map`（人格主線主題）；已結束＝0。
- 只存最新一次（分數沒變不寫）；置頂由 `hub-scroll-ledger pin` 管。卷軸重排時超過 60 分鐘自動重算。
- 與 `hub-cards-ledger sort` 分工：那邊排視窗卡序（Priority 0–99），這邊給卷軸選 ACS（緊急、重要分開記）。
## 流程
```bash
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/hub_score.py" {中心} card [--apply]
```
$$\delta(\text{card-priority-score})=\text{card\_facts}\times\text{主線}\to(U,I,\text{Total}_{v1})\to\text{hub-scroll}(scope{=}card,node{=}score.card)$$
