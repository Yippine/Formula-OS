---
name: daily-review-template
description: "中心每日早上計畫覆盤版面（personal／work 兩變體同一份）：主線三件與今晚守門一眼可見。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, self-management-contract]
related: [text-to-template]
type: template
context-cost: light
iteration: converge
scope: core
---
# daily-review-template（中心早上覆盤）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 中心 ACS `daily-review/{yyMMdd}.md` |
| 讀者 | 使用者 |
| 定位 | 計畫版面 |
| 目標 | 主線三件與今晚守門一眼可見 |
| 產生 | `self-management-contract/scripts/daily_plan.py`（`render: script`）；`post: [readable]` |
## 規則
$$R_1:\;\text{六節骨架固定，主線只排三件；∵ 早上只看 10 秒要能抓重點；執行者＝template.yaml need_all_re}$$
$$R_2:\;\text{work 的 60 分口徑只屬 work，不套 personal（規則逐條註明適用中心）；∵ 兩變體目標不同；執行者＝daily_plan.py 依 on-track.json 選變體}$$
$$R_3:\;\text{覆盤寫回帳本走 daily_plan.py init／done；∵ 勾完成才解除守門；執行者＝daily_plan.py}$$
## 架構
`self-management-contract/scripts/daily_plan.py`（render: script）→ `references/personal.md`｜`references/work.md`；`template.yaml`；references＝templates-contract／self-management-contract。
## 流程
## 骨架（兩變體共用的六節）
```skeleton
# {label}・早上計畫覆盤　{date}
> 狀態：{status}｜來源：…｜{變體口徑}

## 一、昨天
### {做完了｜交出去的}
### {沒做完｜沒交的}（逐項問：延續／放棄）
## 二、今天行事曆
## 三、今天主線三件（{排序口徑}）
## 四、{生活待辦｜其他待辦}
## 五、今晚守門（到點提醒；勾完成才解除）
## 六、教練一句
> 寫回帳本：daily_plan.py init {variant} …；done {variant} {id}
```
## 變體（取代人格同名覆蓋；中心模板子目錄 P5 封存）
| 變體 | 骨架檔 | 口徑 |
|---|---|---|
| `personal` | `references/personal.md` | 100 分以上照原深度；主線三件依 `on-track.json` tiers 排先後；只提醒不硬擋 |
| `work` | `references/work.md` | 達標就交付；DeadlineFirst：依行事曆期限排，期限前不插隊做優化；「放棄不算失敗」 |

- 選用：`daily_plan.py` 依 `on-track.json` 的 `daily_review.template` 取 `daily-review/{variant}`（讀本 skill 的 `references/{variant}.md`）。
## 機械規則（＝`template.yaml`）
- `need_all_re`：`## 一、昨天`、`## 三、今天主線三件`、`## 五、今晚守門`。
- `supersedes: [daily-review-personal, daily-review-work]`（舊人格模板條目）。
## 自檢
使用者早上只看 10 秒，能不能知道今天最重要的三件事和今晚幾點要收工？

$$\delta(\text{daily-review-template})=\text{六節骨架}\times\text{variants}\{personal,\,work\}\to\text{readable}$$
