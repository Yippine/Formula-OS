---
name: frappe-to-zh-tw
description: "為 Frappe 專案全量部署 zh-TW 繁中翻譯：CSV backfill、.mo stub、DB fixture、Sidebar label 中文化、Redis 清除。增量修復→frappe-zh-tw-scan。"
argument-hint: "[--update] [--scripts <腳本寫入路徑>]"
layer: 5
type: conversion
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references:
  - ".claude/skills/frappe-to-zh-tw/references/frappe-i18n-background.md"
  - ".claude/skills/frappe-to-zh-tw/references/frappe-i18n-execute.md"
  - ".claude/skills/frappe-to-zh-tw/references/frappe-link-field-zh-bug.md"
  - ".claude/skills/frappe-to-zh-tw/references/frappe-i18n-known-wrong.md"
related: [frappe-zh-tw-scan, frappe-workspace-customize]
scope: domain
domain_tag: frappe
---

# frappe-to-zh-tw
## 定義
$$\delta(\text{frappe-to-zh-tw}) = \text{Detect} \to \begin{cases} \texttt{--update} & \to \text{ClearCache} \to \text{Confirm} \\ \text{otherwise} & \to \text{Plan} \to \text{Generate}(\text{A+B+C+scan scripts}) \to \text{Execute}(\text{A: setup\_i18n.sh} \mid \text{B: export-fixtures} \mid \text{C: sidebar\_zh\_tw.py}) \to \text{Persist}(\text{A: volume} \mid \text{B: fixture} \mid \text{C: Makefile}) \to \text{KnownWrongCheck} \to \text{Confirm} \end{cases}$$
## 規則
> 技術背景：`.claude/skills/frappe-to-zh-tw/references/frappe-i18n-background.md`（MUST 執行前讀取）
$$R_2: \text{自家 App 字串走 {app}/locale/zh\_TW.po；四層機制只補站台原生字串} \;\because\; \text{隨 App 出貨、不依賴站台設定}（\text{自律}）$$
$$R_3: \text{有 title\_field 的 DocType 不用 translated\_doctype=1} \;\because\; \text{下拉選項會重複兩行}（\text{自律}）$$
## 架構
references/（frappe-i18n-background、known-wrong、execute、frappe-link-field-zh-bug）｜scripts/（fix_zhtw_terms.py、setup_i18n.sh、merge_zh_tw.py、sidebar_zh_tw.py）｜related frappe-zh-tw-scan（含 scan_all_workspaces.py）
## 流程
## 新 App 自己的字串：gettext `.po`（v16 正規路徑）
$$\text{四層機制}\to\text{整個站台（含 Frappe、ERPNext 原生字串）補繁中}；\;\text{自家 App 字串}\to\text{一律放 `{app}/locale/zh_TW.po`（隨 App 出貨）}$$

```bash
bench generate-pot-file --app {app}          # 掃出所有 _() 字串 → locale/main.pot
bench create-po-file zh_TW --app {app}       # 第一次建檔
bench update-po-files --app {app} --locale zh_TW   # 之後字串有變就更新
# 翻譯 locale/zh_TW.po 的 msgstr 後
bench compile-po-to-mo --app {app} --locale zh_TW
bench migrate-csv-to-po --app {app}          # 舊 translations/*.csv 一次轉換
```

驗收：`frappe-zh-tw-scan` 掃該 App 頁面無英文殘留。

## 四層翻譯機制
$$\text{Priority}: \underbrace{\text{DB}}_{\text{tabTranslation}} > \underbrace{\text{Redis}}_{\text{merged\_translations}} > \underbrace{\text{CSV}}_{\text{zh-TW.csv}} > \underbrace{\text{zh.mo}}_{\text{blocked by stub}}$$

| Layer | 目標 | 機制 | 持久性 |
|-------|------|------|--------|
| A — CSV | `__()` 包裝的 UI 字串（含 field label / description / tab title / onboarding title） | `zh-TW.csv` volume mount | `make i18n` |
| B — DB fixture | context-keyed 翻譯（`...` 選單等） | `tabTranslation` + `translation.json` | `bench install-app` |
| C — Sidebar | Workspace Sidebar Item.label（Section Break / Link）| `frappe.db.set_value`（Vue 無 `__()`) | `make i18n` 後段 |
| D — .mo stub | 阻斷 gettext 回退至簡體 zh.mo | empty Catalog stub | `make i18n` 後段 |

### Layer A 涵蓋範圍（比想像大）
下列全部走 `__()` → 皆屬 Layer A CSV：

- DocType field `label`、`description`（Settings 頁面欄位說明最常見）
- Tab 標題（DocType JSON 的 Tab Break `label`，如 `Advanced Features`）
- Report filter labels（Query/Script Report 的 `filters` 定義，如 `From Date`）
- Table column headers（`in_list_view` 欄位的 `label`，如 `FIELDTYPE`）
- Module Onboarding `title` / Onboarding Step `title`（入門指南）
- Number Card `label` / Dashboard Chart `chart_name`
- Workspace shortcut `label`

$$\text{診斷}: \text{UI 仍顯示英文/舊譯} \Rightarrow \begin{cases} \text{CSV 無此 key} & \to \text{加 CSV，重跑 make i18n} \\ \text{CSV 有但 UI 錯} & \to \text{.mo 覆蓋 or Redis stale} \to \text{make i18n} \\ \text{CSV key 不符} & \to \text{雙空格陷阱：從 DocType JSON 取原始字串} \\ \text{... 選單/context entry} & \to \text{CSV 不支援 context 欄位} \to \text{加 DB fixture（Layer B）} \\ \text{左側導覽/分區標題} & \to \text{Vue 無 \_\_()，Layer C：frappe.db.set\_value} \\ \text{Link 欄位下拉顯示兩行} & \to translated\_doctype \text{ bug} \to \text{↓ 選擇律} \end{cases}$$

### Link 欄位下拉重複——選擇律
$$\text{LinkFieldZH} = \begin{cases} name \approx title\_field & \to show\_title\_field\_in\_link \\ name \text{ 獨立於顯示} & \to translated\_doctype \end{cases}$$

> **MUST**：有 `title_field` 的 DocType 禁用 `translated_doctype=1`（已知 bug 導致下拉兩行重複）。  
> 根因分析 + 修法 + 持久化：`references/frappe-link-field-zh-bug.md`（When：診斷發現下拉重複時 MUST 讀取）

---

## 已知錯譯 / 隱形陷阱

> 已知錯譯清單（SSOT）：`references/frappe-i18n-known-wrong.md`（持續增長，勿在此重複維護）。
> 執行翻譯補完前 MUST 讀取。隱形雙空格陷阱：DocType JSON description 含多餘空格，MUST 從 JSON grep 取原始字串當 CSV key。

---

## --update 模式

```bash
# CSV 修改後
make i18n                  # setup_i18n.sh + .mo stub + Sidebar DB + Redis DEL

# Translation doctype 修改後（Layer B）
make export-i18n           # 匯出 → fixtures/translation.json
make i18n
```

---

## 翻譯包啟動（新專案）

本 skill 不附翻譯語料庫（CSV／Translation fixture），只附腳本；語料在各專案的 `translations/`、`fixtures/translation.json` 累積，有既有專案可從那裡複製。

```bash
# sidebar_zh_tw.py 依需求修改 LINK_MAP / SECTION_MAP 後放入 scripts/
cp ${CLAUDE_SKILL_DIR}/scripts/sidebar_zh_tw.py  apps/{custom_app}/scripts/sidebar_zh_tw.py
make i18n
```

> Layer B fixture 的 `language` 欄位設 `zh-TW`，列入 hooks.py 的 fixtures 即在 `bench install-app` 時自動匯入。

---

## Step 1: Detect

讀 `docker-compose.yml` → image + volumes → installed apps、site name、container name

$$\text{TransDir} = \texttt{apps/\{custom\_app\}/translations/} \qquad \text{FixtureDir} = \texttt{apps/\{custom\_app\}/\{custom\_app\}/fixtures/translation.json}$$

$$\text{RunMode} = \begin{cases} \text{ScriptExist} \wedge \neg\text{ProjectChanged} & \to \text{ExecuteOnly} \\ \text{otherwise} & \to \text{FromTemplate + Execute} \end{cases}$$

## Step 2: Plan（唯一確認 gate）

```
📋 frappe-to-zh-tw 執行計劃
專案：{root}  Site：{site}  Container：{container}
Apps：{list}
Layer A：{TransDir}（CSV backfill + .mo stub）
Layer B：{FixtureDir}（DB Translation fixture）
Layer C：tabWorkspace Sidebar Item（Section Break + Link 批次中文化）
確認執行？（Y / 說明調整）
```

## Step 3: Generate（FromTemplate）

模板位於 `${CLAUDE_SKILL_DIR}/scripts/`（已含 TERM_MAP + pangu + 全形標點）：

```
fix_zhtw_terms.py    五層修正（TERM_MAP → zh_TW.po → zh.po → pangu → 全形標點）
setup_i18n.sh        OpenCC install → merge → fix → .mo stub → clear-cache
merge_zh_tw.py       erpnext zh_tw.csv（底線）→ zh-TW.csv（連字號）合併
sidebar_zh_tw.py     Workspace Sidebar Section Break + Link 標籤批次中文化
```

**新專案只需修改**（各腳本頂部常數）：

- `fix_zhtw_terms.py`：`APP_CONFIGS`（app 名稱 + 路徑）
- `setup_i18n.sh`：`SITE`、`SCRIPTS`、app 清單（.mo stub 迴圈）
- `merge_zh_tw.py`：來源/目標 CSV 路徑
- `sidebar_zh_tw.py`：`SITE`、`LINK_MAP`、`SECTION_MAP`（英→繁中對照表）

TERM_MAP、pangu 函數、全形標點邏輯無需修改，直接沿用。

$$\text{Generate} = \text{Copy}(\text{scripts/}) \to \text{SubstConfig}(\text{SITE} + \text{APPS} + \text{container}) \to \text{WriteToScriptDir}$$

## Step 4: Execute

$$\text{Execute} = \text{Layer A}(\texttt{setup\_i18n.sh}) \mid \text{Layer B}(\texttt{export-fixtures}) \mid \text{Layer C}(\texttt{sidebar\_zh\_tw.py},\;\text{初始全量中文化}) \mid \text{Link}(\text{條件，選擇律})$$

> **Layer C 責任邊界**：此處執行的是**初始全量中文化**（依 LINK\_MAP + SECTION\_MAP 批次設定所有 Sidebar 項目）。若系統已初始化後發現殘留，請改用 `frappe-zh-tw-scan`（增量修補）。

> **MUST**：指令細節（docker exec 語法 + WSL2 charset 注意事項）見  
> `references/frappe-i18n-execute.md`（When：Plan 確認後按 Layer 順序執行時 MUST 讀取）

## Step 5: Persist

$$\text{Persist} = \text{Layer A}(\text{volume mount}) \mid \text{Layer B}(\text{hooks.py fixture}) \mid \text{Layer C}(\text{Makefile i18n 整合})$$

> **MUST**：volume/fixture/Makefile 範本 + 持久性矩陣見  
> `references/frappe-i18n-execute.md`（When：Execute 完成後驗證持久性時 MUST 讀取）

## Confirm

```
✅ frappe-to-zh-tw
Layer A（CSV）：frappe {N} 筆 / erpnext {N} 筆 → {TransDir}（volume-mounted）
Layer B（DB）： {N} 筆 → fixtures/translation.json（bench install-app 自動匯入）
Layer C（Sidebar）：分區標題 {N} 筆 / Link 標籤 {N} 筆 → Sidebar Item（make i18n 後段）
KNOWN_WRONG_MAP：已確認 From Date → 起始日期
後續修改：直接改 CSV 或告訴 /frappe-to-zh-tw「把 X 改成 Y」，AI 自動套用
```
