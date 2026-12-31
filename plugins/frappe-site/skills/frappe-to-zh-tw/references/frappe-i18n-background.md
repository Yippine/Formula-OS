# Frappe i18n 技術背景

## 翻譯查詢鏈

Frappe `translate.py` 載入順序（低→高優先）：

```
zh.mo（簡體 gettext）→ zh-TW CSV → Redis merged_translations → DB tabTranslation
```

zh-TW 空缺 → 自動回落 zh（簡體）。

## 已知陷阱（MUST 了解，否則 debug 會繞圈子）

### 陷阱 A — .mo 覆蓋 CSV

`sites/assets/locale/zh_TW/LC_MESSAGES/{frappe,erpnext}.mo` 在 sites **Docker volume** 中，`get_translations_from_mo()` 在 CSV 之後執行，會覆蓋 CSV。

- 刪除 .mo → `gettext.find()` fallback 到 `zh/LC_MESSAGES/*.mo`（簡體），全頁變簡體
- **正確修復**：用空的 babel stub .mo 取代（0 筆翻譯），CSV 自然生效
- 已寫入 `setup_i18n.sh` Step 2

### 陷阱 B — Redis 殘留

$$\text{`bench clear-cache`}\not\ni\text{清除 `{prefix}|merged_translations` hash key}\Rightarrow\text{必須額外跑：}$$

```bash
redis-cli KEYS "*trans*" | xargs -r redis-cli DEL
redis-cli KEYS "*lang*" | xargs -r redis-cli DEL
```

已寫入 Makefile `i18n` target。

### 陷阱 C — Workspace Sidebar 標籤無 `__()`

`tabWorkspace Sidebar Item.label` 由 Vue `{{ item.label }}` 直接渲染，**完全繞過 Frappe `__()` 翻譯機制**。

後果：
- CSV Layer A **無效**（`__()` 才會查 CSV）
- DB `tabTranslation` Layer B **無效**（同上）
- 只有直接改 DB 欄位才能生效

**正確修法**：

```bash
# 1. 建立 logs 目錄（frappe.init 寫 log 的前置要求）
docker exec {container} mkdir -p /home/frappe/frappe-bench/sites/{site}/logs

# 2. 用 Python 腳本跑 frappe.db.set_value
docker exec {container} bash -lc \
  'source env/bin/activate && cd /home/frappe/frappe-bench && python apps/{custom_app}/scripts/sidebar_zh_tw.py'
```

$$\neg\,\text{`bench mariadb`}\;\because\;\text{WSL2 對中文 UPDATE 有 charset bug，UPDATE 後 label 變亂碼}$$

**持久化**：腳本加入 git + Makefile `i18n` target 後段，每次 `make i18n` 自動補跑。

### 陷阱 D — hrms zh_TW.po 覆蓋律

hrms app 在 `apps.txt` 排在 erpnext 之後，其 `hrms/locale/zh_TW.po` 優先級高於我們的 erpnext CSV。
受影響 key 例：`Additional Salary`、`Employee Advance Summary` 等 hrms 專屬詞彙。
**修法**：用 Layer B（DB `tabTranslation`）強制覆蓋，再 `make export-i18n` 持久化。

### 陷阱 E — Vite SPA 無 `__()` → www 覆蓋 + DOM patch

HRMS Roster (`/hr/roster/`) 是 Vite 編譯的 Vue SPA，所有字串 hardcode 在 bundle JS 中，**沒有 `__()` 機制**。

**解法：www 頁面覆蓋 + MutationObserver DOM patch**

原理：Frappe 的 `website_pages` dict 由 `pages.update()` 依 `apps.txt` 順序建立，**後載入的 app 蓋前面的**。
`demo_app` 排在最後 → 在 `apps/demo_app/www/roster.html` 放同路由的頁面即可覆蓋 hrms。

$$\Delta\,\text{www}\Rightarrow\text{重啟 backend container}\;(\text{清除 in-memory `website_pages` 快取})：$$
```bash
docker restart my-backend-1
```

DOM patch 架構（`roster.html` 中的 script）：
```javascript
const ZH_MAP = { "Roster": "排班表", ... };
const observer = new MutationObserver(mutations => { ... });
document.addEventListener("DOMContentLoaded", () => {
    walkNode(document.body);
    observer.observe(document.body, { childList: true, subtree: true, ... });
});
```

`ZH_MAP` 需涵蓋：頁面標題、篩選器欄位、下拉選項（Branch/Designation/Department）、按鈕、成功訊息等。

### 陷阱 F — nginx absolute_redirect

hrms 的 `website_route_rules` hook 將 `/hr/<path>` 路由到 roster，nginx 有尾斜線重新導向規則。
若不加 `absolute_redirect off;`，`301 Location` header 會帶上 container 內部 port（`:8080`），導致瀏覽器被導向錯誤 URL。

**修法**：在 nginx template `location /` 區塊最頂加 `absolute_redirect off;`，透過 volume mount 持久化：
```yaml
# docker/compose.dev.yaml
frontend:
  volumes:
    - ./resources/frappe.conf.template:/templates/nginx/frappe.conf.template:ro
```

## Easy Win：erpnext zh_tw.csv 被 Frappe 忽略

`erpnext/translations/zh_tw.csv`（底線）有 **4,016 筆**已翻譯字串，Frappe 只載入 `zh-TW.csv`（連字號），導致這 4,016 筆完全被拋棄。`merge_zh_tw.py` 合併即可補上。

## 字串安全性

官方 Frappe apps（frappe/erpnext）所有 UI 字串均有 `_()` 包裝，doctype labels 全英文，翻譯機制完全覆蓋，無 hardcode 問題。

## TERM_MAP

**不在此維護 TERM_MAP**，以避免與實際腳本脫同。請直接讀取：

```
apps/demo_app/scripts/fix_zhtw_terms.py  →  TERM_MAP dict（30+ 詞）
```

TERM_MAP 原則：OpenCC s2twp 未覆蓋的語意/語域差異詞（設置→設定、用戶→使用者 等）。

## Context entries

$$\text{CSV}=3\,\text{欄}(source,translation,context)\;\wedge\;\text{`fix_zhtw_terms.py` read/write 僅處理 2 欄}\Rightarrow context\;\text{丟失}\Rightarrow\text{Context-keyed 翻譯（如 `...` 選單按鈕）}\to\text{必須寫入 DB fixture：}$$

```
apps/demo_app/demo_app/fixtures/translation.json
```

## 相關腳本路徑（demo_app 專案）

```
apps/demo_app/scripts/
  fix_zhtw_terms.py     # OpenCC + TERM_MAP 批次修正
  merge_zh_tw.py        # 合併 zh_tw.csv（底線版）到 zh-TW.csv
  setup_i18n.sh         # 完整 i18n 初始化（.mo stub + CSV mount + Redis flush）
  sidebar_zh_tw.py      # Layer C Sidebar DB 批次中文化
  scan_all_workspaces.py # Mode B 全量掃描（DB + JSON）
```
