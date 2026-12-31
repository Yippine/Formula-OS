---
name: ledger-update
description: ledger-update
desc-omitted: grammar
argument-hint: "{type} (--v JSON [--op obs|add|rollup|meta] | --item K --text T|--data JSON --rev N | --data JSON --rev N) [--ref R] [--quote Q] | --expire ID [--rev N] | --undo CHANGELOG-ID | --type --set k=json [--bump major|minor|patch]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-create, ledger-read, ledger-archive, ledgers-contract]
type: crud
context-cost: light
scope: core
---

# Ledger Update
## 定義
$$\text{LedgerUpdate} = \texttt{ledger\_store.py}\;\{append\mid set\mid expire\mid undo\mid type\text{-}set\}$$
## 規則
$$R_1:\;L_4(\text{引擎蓋章})\wedge L_5(\text{fields 驗證})\wedge L_8\wedge L_{10}$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。任何 AI 窗與子代理都可寫（L18 AutonomousLedgerLaw：`--by` 只署名）。
## 流程
## Step 1: Run
先看型別 `kind`：規則帳只寫 `{when, then}`，新案例不加條、改記流水帳並在同情境第 3 案時改那條 then（`rule-ledger-template`）；狀態帳超上限先 expire 或併條；流水帳只追加、更正追加新列。依型別形狀選子命令；時間（ts／updated）由引擎蓋，不要自己給；首次寫入＝寫時複製出本人格同名實例（fos 原檔不動）。state／config 必帶 `--rev`（先 `ledger-read --json` 取），不符＝exit 5 重讀再寫。`edit: ref` 型別每筆帶 `--ref {acs}:{turn} --quote 原話`（引擎驗子字串）。機密值一律拒寫。改型別定義加 `--type`（只限人格自建型別；FOS 出貨型別走 skill-update FosRoute）。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" append {type} --v '{JSON}' --ref {acs}:{turn}                     # event
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" set {type} --item {K} --text "…" --rev {N} [--ref … --quote …]   # state
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" set {type} --data '{"k": v}' --rev {N}                           # config
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" expire {type} --target {id|K} [--rev {N}]
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" undo {changelog-id}                                          # 近 3 個月
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" type-set {type} --set k=json [--bump minor]                   # --type
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-update}) = \text{append｜set（rev）｜expire｜undo｜type-set → CHANGELOG → Report}$$
