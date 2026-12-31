---
name: user-view-ledger
description: "中心人格「對你的理解」時空帳：兩個中心各一本，每日覆盤寫一筆 checkpoint（當下完整理解＋出處），看得到理解怎麼隨時間變。"
argument-hint: "{hub-personal|hub-work} now | history | checkpoint --v JSON --ref ACS:NNN"
persona: fos
layer: 1
ledger_type: user-view
user-invocable: true
blocked-by: [ledgers-contract]
blocks: []
references: [ledgers-contract, daily-review-template]
related: [lessons-ledger, body-ledger, mood-ledger, hub-scroll-ledger]
type: tool
context-cost: light
iteration: converge
scope: core
---

# user-view-ledger（中心人格對你的理解）
## 定義
$$\text{UserViewLaw}:\;\text{每日覆盤}\vee\text{理解有變}\to\text{op: checkpoint},\;v=\{patterns[\,\{id{=}U\_n,\,text,\,since,\,seen,\,src[]\}\,],\;review\}\;（\text{完整現況，非差異}）$$
## 規則
> 型別＝`ledgers-contract/references/catalog/user-view.yaml`（event＋checkpoint＝時空型，ledgers-contract §0.1；欄位 patterns／review／note，本檔不抄）；實例＝`personas/{hub-personal|hub-work}/ledgers/user-view.ndjson`。261114 D137.5。

$$\text{Now}=\text{最新 checkpoint}；\;\text{演變}=\text{checkpoint 序列}；\;\text{本中心}\perp\text{另一中心}（\text{各記各的，不互抄}）$$

- 規律＝人格從你的行為看出的模式（例：00:30 後還在做 FOS、週五偏離多），每條附出處 turn（src）；同條再被印證 → seen+1、src 補一筆。
- 你本人的事實（心情、身體、目標、任務）不記這裡：寫 ray 帳本（user／body-ledger）；這裡只記「我怎麼理解你」。
- 規律被印證到 seen≥3 且兩中心都有 → 照晉升律提名成 FOS 共用理解（`ledger-audit` 提名，不加開關）。
- 讀者：中心開發端寫覆盤前先讀 Now；h34 可注入 Now 摘要。
## 架構
### 六原子
| 原子 | 做法 |
|---|---|
| create | 首次覆盤寫第一筆 checkpoint 建檔 |
| read | 最新 checkpoint＝現況；全序列＝演變 |
| update | 寫新 checkpoint（帶完整 patterns），不改舊筆 |
| archive | 滿 4MB 切月檔，新段首列 checkpoint；條目刪除＝新 checkpoint 不再列 |
| link | `src` → 印證的 turn；覆盤 turn 由 `ref` 指回 |
| sort | 依 ts；patterns 依 seen 排 |

$$\delta(\text{user-view-ledger})=\text{覆盤}\to\text{讀 Now}\to\text{改 patterns}\to\text{append checkpoint}(ref)$$
## 流程
## 執行
```bash
L="${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py"
python3 "$L" read user-view --persona {hub} --json                       # 取最新 checkpoint 當底稿
python3 "$L" append user-view --persona {hub} --op checkpoint --v '{"review":"261115","patterns":[{"id":"U1","text":"…","since":"261115","seen":1,"src":["{acs}:{NNN}"]}]}' --ref {acs}:{NNN}
```
