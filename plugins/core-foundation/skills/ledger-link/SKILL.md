---
name: ledger-link
description: ledger-link
desc-omitted: grammar
argument-hint: "{type} [--reader R]… [--writer W] | --check slug:type#id"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-create, ledger-read, ledger-update, ledgers-contract]
type: crud
context-cost: light
scope: core
---

# Ledger Link
## 定義
$$\text{LedgerLink} = \texttt{ledger\_store.py link}$$
## 規則
$$R_1:\;L_7(readers{\geq}1,\,writer{=}1)\wedge L_6(\text{跨人格引用受 audience})$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。
## 流程
## Step 1: Run
型別 ↔ skill：加讀者或換寫入者（只限人格自建型別）；`--check slug:type#id` 驗跨人格引用（`ray:mood#01J…`）存在且可見。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" link {type} --reader {skill}
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" link --check {slug}:{type}#{id}
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-link}) = \text{link（type-set／check）→ Report}$$
