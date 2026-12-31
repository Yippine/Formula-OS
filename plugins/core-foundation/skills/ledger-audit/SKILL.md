---
name: ledger-audit
description: "純讀取：帳本健康檢查 A1–A23（型別、形狀、欄位、孤兒、重複、輪替、規則／狀態／流水三類的收斂）→ 燈號＋可貼修復指令。"
argument-hint: "[--only A1,A9] [--json] [--root .ai-core]"
user-invocable: true
layer: 1
blocked-by: []
blocks: []
references: [ledgers-contract]
related: [ledger-sort, ledger-update, ledger-archive, templates-contract]
type: tool
context-cost: light
scope: core
---

# Ledger Audit
## 定義
$$\text{LedgerAudit}=\text{Scan}(\text{型別}\cup\text{各人格實例})\to\text{Light}(\text{紅}\succ\text{黃}\succ\text{資訊})\to\text{Fix}(\text{可貼指令})$$
## 規則
$$R_1:\;\text{audit}\perp\text{write}$$
$$R_2:\;A1\text{–}A23\text{ 檢查項與燈號（下表）}$$

| # | 檢查 | 燈 |
|---|---|---|
| A1 | 型別檔符合 `_meta/ledger-type.schema.json` | 紅 |
| A2 | 帳本目錄出現 md／格式偏離形狀（有 `format_reason`＝已附理由，只列資訊） | 紅／資訊 |
| A3 | active 型別 writer 未定（owner／readers 缺由 A1 擋） | 黃 |
| A4 | 實例記錄 `sv` 超出型別主版本（缺 `sv` 視同 1，不報） | 紅 |
| A5 | 抽樣驗信封與 `fields`、`edit: ref` 缺 quote | 紅 |
| A6 | 同名覆蓋表；overlay 實例含 FOS 沒有的鍵 | 資訊／黃 |
| A7 | 孤兒實例（無型別）；`legacy_path` 不存在：人格目錄已有實例＝搬完未清欄位（樣式路徑留給他機 cutover 則資訊）、兩邊都沒有＝從沒資料 | 黃／資訊 |
| A8 | 一事件多本（同人格跨本同 ref＋同 v） | 黃 |
| A9 | 近重複型別：雙字詞 Jaccard ≥ 0.6 只是候選；寫入程式不同或實檔鍵集合不同＝不算；兩邊近 30 天都在寫＝分區不算；一邊停寫＝黃；一邊無實檔＝資訊 | 黃／資訊 |
| A10 | personal 帳本含長段文字、超過輪替門檻、逾 `stale_h` | 黃 |
| A11 | KindLaw：kind×shape 不相容（紅）；規則帳實例混入案例（型別 `fields` 明訂的出處欄不算，內文帶日期才算）、未標 `when` 情境、情境重疊、超過上限（預設 12）；狀態帳超過 `limits.max_items`（黃） | 紅／黃 |
| A12 | 流水帳 `retention: forever` 且 purpose 未說明為何永久（彙總一筆） | 黃 |
| A13 | purpose 樣板句（≥ 3 型別同一句） | 黃 |
| A14 | 型別未宣告 `kind` | 黃 |
| A15 | 規則條目被多個 ACS 的案例引用＝升包候選 | 黃 |
| A16 | 規則帳生命週期：`when` 重疊＝衝突、`superseded` 未指向 active 條目 | 黃 |
| A17 | 案例流水帳新案例缺 `when`（會讓升級梯數不到） | 黃 |
| A18 | 狀態帳／規則帳同 key 多筆 | 黃 |
| A19 | 規則帳 active 條 `when` 近乎同義（Jaccard ≥ 0.8） | 黃 |
| A20 | 流水帳同 `cid` 重複 add | 黃 |
| A21 | 流水帳宣告 `retention` 卻無 `rotate.max_bytes`，或輪替段逾期未封存 | 黃 |
| A22 | 規則帳失效條目留在有效區（逾 30 天） | 黃 |
| A23 | 案例指向失效規則仍被當已升級 | 黃 |
## 架構
> 憲法＝`ledgers-contract`；檢查項 SSOT＝r5 §6.3。純讀：不改型別、不改實例、不寫 CHANGELOG；修復只輸出可貼指令（ledger-update／ledger-archive／ledger-create）。
## 流程
## Step 1: Scan
```bash
python3 "${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_audit.py" ledgers [--only A1,A9] [--json]   # kinds＝印每型別三類分類表
```

## Step 2: Report
$$\text{exit}\;0 \to \text{無紅燈，回報燈號計數＋黃燈前 5 項}；\;4 \to \text{有紅燈：逐項列「問題／位置／後果／修復指令」}；\;2 \to \text{參數錯}$$
$$\delta(\text{ledger-audit}) = \text{ledger\_audit.py ledgers} \to \text{燈號} \to \text{可貼修復指令（不自動修）}$$
