---
name: ledger-archive
description: "封存帳本型別或實例至 archived/。Archive ≠ Delete。User-only。"
argument-hint: "{type} [--instance]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-create, ledger-read, ledger-update, ledgers-contract]
type: crud
context-cost: light
destructive: true
scope: core
---

# Ledger Archive
## 定義
$$\text{LedgerArchive} = \texttt{ledger\_store.py archive}$$
## 規則
$$R_1:\;L_{14}(\text{搬 archived/ 不刪})\wedge L_{16}(core\to\text{拒})$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。
## 流程
## Step 1: Run
無 `--instance`＝封存型別（只限人格自建；`origin: package` 拒）；`--instance`＝封存本人格的實例（event 連同輪替分段）。core 型別一律拒（只隨 persona-archive 整人格封存）。人格自建型別與實例由 AI 自管封存（不開待裁）。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" archive {type} [--instance]
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-archive}) = \text{archive → CHANGELOG → Report}$$
