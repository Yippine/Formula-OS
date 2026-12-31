---
name: item-effort-score
description: "中心卷軸難度評分：完成一個 item 要你花的人力、時間、心力、精力各 0–100 與總分；不依賴其他 item 比較。"
argument-hint: "{中心} --kind remind|notice|iterate|review|observe --text-file F"
layer: 1
user-invocable: true
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [hub-scroll-ledger, task-update]
type: tool
context-cost: light
iteration: eternal
scope: core
---
# item-effort-score（難度）
## 定義
$$\text{Effort}=\text{round}(0.3\,人力+0.3\,時間+0.25\,心力+0.15\,精力)；\;\text{底分}=\{通知10,提醒30,優化25,裁決55,觀察15\}+\text{文字特徵（要你動手、時數字樣、備選數、篇幅）}$$
## 規則
$$R_1: \text{Effort}=\text{round}(\sum w_i\cdot part_i)\;\text{且寫入總帳 }effort/effort\_parts\;\because\;\text{排序依據須可回溯校正}\;[\text{hub\_score.py}]$$
## 架構
$$\text{hub\_score.py effort}\to\text{總帳}；\text{session-reply AutoChain}\to\text{task-update --item}$$
## 流程
- 卷軸重排時自動算並記進總帳（`effort`、`effort_parts`）；綁定的 tasklist item 由 `/session-reply` AutoChain 帶過去（task-update `--item`）。
- 公式迭代式：之後由精力帳實測校正權重。

```bash
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/hub_score.py" {中心} effort --kind {類} --text-file {本文檔}
```

$$\delta(\text{item-effort-score})=\text{種類底分}+\text{文字特徵}\to\{人力,時間,心力,精力\}\to\text{總分}$$
