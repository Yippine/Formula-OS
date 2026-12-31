---
name: daily-plan-ledger
description: "中心每日計畫帳：早上覆盤寫 plan（昨日完成／未完成延續、今日 items、時段守門），勾完成寫 done；放中心 ACS，h34 據此守門。"
argument-hint: "show {hub} [--date D] [--write] | init {hub} --item 'id|title|layer|due|ref' … | done {hub} {id} | guard-check {hub} | review-due {hub}"
persona: fos
layer: 1
ledger_type: daily-plan
user-invocable: true
blocked-by: [ledgers-contract, self-management-contract]
blocks: []
references: [ledgers-contract, self-management-contract, daily-review-template]
related: [coach-ledger, user-view-ledger, body-ledger, session-hub-develop, session-hub-discuss]
type: tool
context-cost: light
iteration: converge
scope: core
---

# daily-plan-ledger（中心每日計畫帳）
## 定義
> 型別＝`ledgers-contract/references/catalog/daily-plan.yaml`（event，session；欄位本檔不抄）；實例＝`sessions/{hub.acs}/daily-plan.ndjson`；唯一寫入者＝`self-management-contract/scripts/daily_plan.py`（h34 只讀）。∵ 有自己的覆盤規則、你每天看得到 → 獨立 skill，不併 coach-ledger。

## 規則
$$\text{DailyReviewLaw}:\;\text{邏輯日首則（}daily\_review.after\text{ 後）}\wedge\neg plan_{today}\to\text{早上覆盤}\to\texttt{init}\;\{review\{done,undone\},\,items,\,guards\}；\;\texttt{done}\to\text{解除綁該 item 的守門}；\;\text{覆盤原話點名他中心的句子}\to\texttt{hub\_route.py split}\to\text{逐字送該中心（NamedHubForwardLaw），不寫成本中心帳本的「建議」}$$

$$\text{Place}=\text{ACS}\;（\text{每天覆盤是這張中心卡的事件}）；\;\text{換卡時覆盤歷史由 }ref\text{ 指回，不搬人格目錄}$$

- 三型列：`plan`（同日多筆以最後一筆為準）、`done`（勾完成）、`review`（每次覆盤收尾一列：trigger daily|adhoc、寫了哪些帳本／略過理由，缺一本的交代 `review-log` 即拒寫 exit 3；流程＝`hub-review`，覆盤不限每日）；item 已完成＝`plan.items[].done` ∨ 當日 `done` 列。
- 昨日未完成預設延續（carry）進今日；要放棄用 `--drop`，寫進 `review.undone[].next=drop`，不默默消失。
- 守門 `guards`：`after／until／unless_done／when／action(remind|stop)`；stop 也只提醒不硬擋，使用者明說繼續就照做。同一 `unless_done` 多條命中只發一條。邏輯日以 `daily_review.after`（如 05:00）切：熬夜到凌晨仍算前一天，守門照樣有效。
- `ref` 指回出處 turn，不存原文；人格對你的長期理解寫 `user-view-ledger`，身體狀態寫 `body-ledger`，不寫進 plan。
- 覆盤樣子＝`daily-review-template`（`show --write` 另落 `sessions/{acs}/daily-review/{yyMMdd}.md`）。

## 架構：六原子
| 原子 | 做法 |
|---|---|
| create | 首次 `init` 建檔 |
| read | `show`（渲染）、`guard-check`、`review-due`；h34 ⑤ 注入 |
| update | 只追加：新 `plan` 列覆蓋當日、`done` 列勾完成 |
| archive | 滿 4MB 切月檔；中心卡封存時隨 ACS |
| link | `items[].ref` → 出處 turn；`daily-review/{yyMMdd}.md` 為渲染物 |
| sort | 依 date＋ts；同日最後一筆 plan 為準 |

## 流程：執行

```bash
D="${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/daily_plan.py"
python3 "$D" review-due {hub}                                  # exit 0＝今天該覆盤
python3 "$D" show {hub} [--write]                              # 草稿／今日覆盤
python3 "$D" init {hub} --item 'id|title|layer|due|ref' … [--guard JSON] [--drop id,…]
python3 "$D" done {hub} {id}
python3 "$D" guard-check {hub} [--offtrack]
python3 "$D" review-log {hub} --trigger daily|adhoc --ref ACS:NNN --writes JSON   # 覆盤收尾（hub-review）
python3 "$D" review-list {hub} [--days N]
```

$$\delta(\text{daily-plan-ledger})=\text{review-due}\to\text{show 草稿}\to\text{init plan}\to\text{guard-check（h34）}\to\text{done 解除}$$
