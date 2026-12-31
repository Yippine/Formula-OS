---
name: ledger-read
description: ledger-read
desc-omitted: grammar
argument-hint: "[--why] [slug:]{type} [--type] [--json] [--since ISO] [--until ISO] [--limit N] [--acs A]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-create, ledger-update, ledger-sort, ledgers-contract]
type: crud
context-cost: light
scope: core
---

# Ledger Read
## 定義
$$\text{LedgerRead} = \texttt{ledger\_store.py read}$$
## 規則
$$R_1:\;L_6(\text{本人格}\to\text{fos})\wedge L_{13}(\text{即時渲染})$$
## 架構
> 實體：帳本型別（`.ai-core/personas/ledgers/{type}.yaml`，全域共享；部署前退回 `ledgers-contract/references/catalog/`）＋實例（`personas/{slug}/ledgers/{type}.{ndjson|yaml|json}`；`instance_of: session` 在 `sessions/{acs}/`）。憲法＝`ledgers-contract`（L1–L17：形狀定格式、引擎蓋時間、同名鏈本人格 → fos、core 不可封存、CHANGELOG 月檔）。`--persona` 缺省＝本窗人格（`persona_paths.current_persona`，未綁＝fos）。
## 流程
## Step 1: Run
預設輸出人看的渲染；`--json` 回結構（含 `rev`，給 ledger-update 樂觀鎖用）；`--type` 看型別定義；`slug:type` 跨人格讀（受 audience）；`resolve` 看解析鏈與命中路徑。

```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" read {type}            # 渲染
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" read {type} --json     # 結構＋rev
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py" resolve {type}         # 哪個人格的實例被讀到
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_recall.py" --persona {slug} --text "{情境}"   # --why：撈取結果＋理由碼 P／L／T／C／I
```

## Step 2: Report
$$\text{exit}\;0 \to \text{回報一行結果}；\;3 \to \text{不存在（先查 archived/，三態回報 active／archived／missing）}；\;4 \to \text{驗證失敗或被擋（照錯誤訊息修，不繞過）}；\;5 \to \text{rev 衝突（他窗已改：重讀再寫）}$$

$$\delta(\text{ledger-read}) = \text{read（同名鏈）→ render → Report}$$
