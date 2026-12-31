---
name: ledger-create
description: ledger-create
desc-omitted: grammar
argument-hint: "{type} --kind rule|state|log [--shape event|state|config|snapshot] --desc D --reader R… [--title T] [--writer W] [--owner persona:X] [--fields JSON] [--instance-of persona|session|repo] [--set k=json]… [--allow-similar]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-read, ledger-update, ledger-sort, ledgers-contract]
type: crud
context-cost: light
scope: core
---

# Ledger Create
## 定義
$$\text{LedgerCreate} = \texttt{ledger\_store.py type-create}$$
## 規則
$$R_1:\;L_1(\text{不重複})\wedge L_3(\text{形狀定格式})\wedge L_7(owner,\,writer{=}1,\,readers{\geq}1)$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。任何 AI 窗與子代理都可寫（L18 AutonomousLedgerLaw：`--by` 只署名）。
## 流程
## Step 1: Run
先定類別（ledgers-contract KindLaw；`--kind` 必填，缺＝exit 2，A14 黃燈抓舊型別）：回答「遇到某情境怎麼做」＝`--kind rule`（骨架只收 when→then、≤ 12 條，寫法照 `rule-ledger-template`）｜「現在是什麼」＝`--kind state`（≤ 50 條）｜「何時發生什麼」＝`--kind log`（event＋90 天 rollup）；給了 kind 可省 `--shape`，不相容＝exit 4。建的是**型別**（`personas/ledgers/{type}.yaml`，origin: persona）；實例在人格第一次 `ledger-update` 時自動生成。先 `ledger-sort` 看既有型別；近重複（desc＋tags 雙字詞 Jaccard ≥ 0.6）引擎直接拒建並指向既有型別，確定不同才加 `--allow-similar`。core／package 型別只由 FOS 出貨（skill-update FosRoute）。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" type-create {type} --kind rule|state|log --desc "…" --reader {skill} [--fields '{JSON Schema}']
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-create}) = \text{type-create → schema＋查重 → Report}$$
