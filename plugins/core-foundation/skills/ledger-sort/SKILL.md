---
name: ledger-sort
description: ledger-sort
desc-omitted: grammar
argument-hint: "[--shadows TYPE] [--orphans] [--json]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-create, ledger-read, ledger-audit, ledgers-contract]
type: crud
context-cost: light
scope: core
---

# Ledger Sort
## 定義
$$\text{LedgerSort} = \texttt{ledger\_store.py}\;\{types\mid sort\}$$
## 規則
$$R_1:\;L_6(\text{覆蓋表})$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。
## 流程
## Step 1: Run
`types` 列型別（使用者層 ≻ catalog）；`sort` 列各人格實例（最近寫入在前）；`--shadows X` 看誰同名覆蓋了 FOS 的 X；`--orphans` 列無型別的實例。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" types
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" sort [--shadows {type}] [--orphans]
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-sort}) = \text{types｜sort → Report}$$
