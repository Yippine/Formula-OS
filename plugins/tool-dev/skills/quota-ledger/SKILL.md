---
name: quota-ledger
description: "額度臨時帳本入口：查用量、改管法與上限、預留額度、排派工順序、等審閱、停卡與恢復。Trigger: 額度帳本, 今日上限, 預留額度, 等我看"
argument-hint: "show | today 家=% 到期 | today daily % | today off | mode burn/save/even 到期 | reserve 中心=比例… | prefer 家,家 | wait 中心… | go 中心… | plan off | stop 卡… 到期 | resume 卡…"
layer: 1
ledger_type: quota-mode
user-invocable: true
blocked-by: [ledgers-contract, statusline-sync]
blocks: []
references: [ledgers-contract, statusline-sync]
related: [ai-core-contract]
type: tool
context-cost: light
iteration: converge
scope: core
persona: fos
---

# quota-ledger（額度臨時帳本）

## 定義
> 型別＝`ledgers-contract/references/catalog/quota-mode.yaml`。本入口只把短參數轉給 `statusline-sync/scripts/quota_guard.py`。

## 規則
管法、上限、預留與事件依 [statusline-sync](../statusline-sync/SKILL.md)。

## 架構：短參數
| 使用者說 | 腳本參數 |
|---|---|
| `show` | `status` |
| `today claude=25 codex=16` | `cap claude=25 codex=16`（到當天 24:00） |
| `today daily 14.3`、`today off` | `cap --daily 14.3`、`cap --off` |
| `mode even 到期` | `set --mode even --until "MM/DD HH:MM"` |
| `reserve 甲=1/3 乙=20%` | `plan --reserve 甲=1/3 --reserve 乙=20%` |
| `prefer codex,agy,claude` | `plan --prefer codex,agy,claude` |
| `wait 甲 乙`、`go 甲` | `plan --wait 甲 --wait 乙`、`plan --go 甲` |
| `plan off` | `plan --off` |
| `stop 卡… 到期`、`resume 卡…` | `pause 卡… --until "MM/DD HH:MM"`、`resume 卡…` |

## 流程：執行
將 `$ARGUMENTS` 依表轉換。由模型替 `cap`、`set`、`plan`、`pause` 補上 `--quote`，逐字引用使用者原話。例：

```bash
python3 "${CLAUDE_SKILL_DIR}/../statusline-sync/scripts/quota_guard.py" plan --reserve 甲=1/3 --quote 'reserve 甲=1/3'
```

預留中的中心派工時要帶自己的名字，否則照扣除預留後的上限算：`model_choice.py pick {類別} --hub work`。

$$\delta(\text{quota-ledger}) = \text{短參數} \to \text{quota\_guard.py 子指令（補 --quote 原話）} \to \text{status 回報現值}$$
