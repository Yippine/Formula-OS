---
name: frappe-zh-tw-scan
description: "掃描 Frappe 頁面／模組英文殘留，依四層架構分類增量修復並編譯 PO。全量部署→frappe-to-zh-tw；結構→frappe-workspace-customize。"
layer: 5
type: tool
context-cost: medium
user-invocable: true
blocked-by: [frappe-to-zh-tw]
# 依賴 frappe-to-zh-tw 建立的四層翻譯架構（volumes + scripts + fixtures）方可執行
blocks: []
references:
  - ".claude/skills/frappe-to-zh-tw/references/frappe-i18n-background.md"
  - ".claude/skills/frappe-to-zh-tw/references/frappe-i18n-known-wrong.md"
related: [frappe-to-zh-tw, frappe-bench-ops, frappe-workspace-customize]
scope: domain
domain_tag: frappe
---

# FrappeZhTwScan（翻譯殘留自動偵測與四層修復）
## 定義
$$\text{Scan} = \text{Detect}(\text{mode}) \to \text{Extract} \to \text{Classify}(\text{Layer A/B/C/D}) \to \text{Translate} \to \text{ApplyByLayer} \to \text{CompilePO + ClearCache} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{英文殘留依 Layer A／B／C／D 分類後各層修復，以 PO 的 msgid 精確比對，寫回後編譯並清快取}；\;∵\;\text{跨層混修會覆蓋他層翻譯或漏修}；\;\text{執行者：自律}$$
## 架構
scripts scan_page.py／scan_module.py／scan_all_workspaces.py；依賴 frappe-to-zh-tw 的四層架構。

> **前置**：`frappe-to-zh-tw` 已建立四層翻譯架構。本 skill 是其自動化偵測延伸。**絕不假設所有殘留都走 Layer A**——分類是核心步驟。

---

## 兩種掃描模式
| 模式 | 觸發 | 適用場景 |
|------|------|---------|
| **A — Live Page** | `args = URL` | 確認特定頁面殘留；最精準 |
| **B — DB + JSON Scan** | `args = module名或 site 名` | 批次補完整模組；速度快 |

$$\text{Mode} = \begin{cases} \text{URL passed} & \to \text{Playwright login + fetch} \\ \text{module / site} & \to \text{DB DocType query + glob JSON} \end{cases}$$

---

## scan_all_workspaces.py 完整覆蓋範圍
> 透過 DB query 自動掃描，**無需手動逐頁確認**。

| DocType / 來源 | layer_hint | 覆蓋方式 |
|---|---|---|
| `Workspace Sidebar Item` | `sidebar_link` / `sidebar_section` | 查詢 `Workspace Sidebar.items` 的子列 |
| `Number Card` | `number_card` | DB query |
| `Dashboard Chart` | `chart` | DB query |
| `Module Onboarding` | `onboarding_module` | DB query |
| `Onboarding Step` | `onboarding_step` | DB query |
| `DocField`（`*Settings` DocType） | `docfield_label` / `docfield_desc` | DB query（`parent LIKE '%Settings'`） |

DocField 只掃 `*Settings`（全部 DocField 太多，全掃無意義）：過濾 `parent LIKE '%Settings'` 後，所有 Settings 頁面的欄位標籤、說明文字、Tab Break 標題均可掃出。

> `docfield_label` 和 `docfield_desc` 均走 Layer A PO。

### 仍需手動的項目（真正的未覆蓋）
| 來源 | 說明 | 為何難自動化 |
|---|---|---|
| Query/Script Report filter labels | `filters` 定義在 Python/JSON 檔，非 DB | 需 glob JSON + 解析 `filters` 陣列 |
| Custom Field labels | `tabCustom Field` 可查，但通常已是中文 | 可加，優先級低 |
| JS hardcode 字串 | JS `__()` 但不在 DocType JSON | 需 grep source code |

---

## Step 1：偵測（Detect）
### Mode A — Live Page（Playwright）
> **憑證來源**：`~/.ai-core/config/.env` 的 `FRAPPE_ZH_TW_SCAN_URL` / `FRAPPE_ZH_TW_SCAN_EMAIL` / `FRAPPE_ZH_TW_SCAN_PASSWORD`（全域，適用任一目標 site）。**三者任一未設定時，MUST 請使用者把該次要掃描的 site URL／帳號／密碼填進該檔，禁止使用任何寫死的預設值或範例帳密頂替，禁止把密碼寫在指令列。** 下方逐行取值、不把該檔當程式執行（`source`／`.` 遇特殊字元會把密碼印出來）：特殊字元照填，成對外層引號會去掉。

```bash
( while IFS= read -r l; do
    l=${l%$'\r'}; v=${l#*=}
    if [[ $v =~ ^\"(.*)\"$ || $v =~ ^\'(.*)\'$ ]]; then v=${BASH_REMATCH[1]}; fi
    export "${l%%=*}=$v"
  done < <(grep -E '^FRAPPE_ZH_TW_SCAN_(URL|EMAIL|PASSWORD)=' ~/.ai-core/config/.env)
  python3 scripts/scan_page.py "{TARGET_URL}" "{PO_PATH}" )
```

`PO_PATH` 見 Step 3，填目標 App 的 `locale/zh_TW.po` 路徑（`scripts/` 相對於本 skill 目錄）。以可匯入 Babel 的 Python 環境執行。腳本登入後取整頁文字，缺參數或環境變數、讀不到 PO、登入失敗皆報錯停下（exit 2，訊息不含密碼）。輸出三段：全部英文殘留（`MISS`／`OK`）、多濾掉的行（白名單、月份＋年份、200 字以上，附原因）、PO 缺漏。**多濾掉的行 MUST 逐行看過**，該翻的補回候選。

### Mode B — DB + JSON 掃描（完整版）
1. DB（Workspace／NumberCard／Chart／Onboarding／`*Settings` DocField）→ 在 bench 根目錄執行 `env/bin/python {scripts}/scan_all_workspaces.py {site}`。腳本比對站台已安裝 App 的 `locale/zh_TW.po` 及無 context 的 DB 翻譯，將缺漏寫至 `missing_translations.json`。
2. JSON glob → `{ERPNEXT_PATH}/{MODULE}/**/*.json`（`ERPNEXT_PATH` 為 ERPNext 的 Python 套件目錄，讀檔失敗略過；現成腳本 `scripts/scan_module.py <module> <erpnext_path> <po_path>` 三個參數必填（缺任何一個即報錯停下）；不取 `filters`、不標 layer_hint，`report_filter` 與分層須自行補）：取 `fields[].label`／`description`（`docfield_label`／`docfield_desc`）與 Report `filters[].label`（`report_filter`，dict 才取）。

> ⚠️ **隱形雙空格律（CRITICAL）**：DocType JSON description 可能含多餘空格（如 `Lead,  and Delivery Note.`）。
> 瀏覽器渲染會壓縮空格，MUST 從 JSON 取原始字串，禁止從瀏覽器複製。

---

## Step 2：Layer 分類（MUST）
$$\text{Classify}(key) = \begin{cases}
\text{Layer A — PO} & \text{一般 } \_\_(\text{"key"}) \text{，field label / description / tab title / onboarding} \\
\text{Layer B — DB} & \_\_(\text{"key"}, null, \text{"context"}) \text{ 帶 context，依既有 DB 翻譯流程補修} \\
\text{Layer C — Sidebar} & \text{tabWorkspace Sidebar Item.label，Vue 無 }\_\_() \\
\text{Layer D — .mo} & \text{由 PO 編譯產生} \\
\end{cases}$$

```
判斷流程：
1. __("key", null, "context") → Layer B
2. __("key")                  → Layer A
3. 找不到 __()，在 Sidebar    → Layer C
4. DocField label/description → Layer A（MUST 從 JSON 取原始字串）
5. Onboarding title/step      → Layer A
```

### Layer B / C 修復
見 `frappe-i18n-background.md` 陷阱 C + Context entries 章節。

> **Layer C 責任邊界**：此處執行的是**增量修補**（僅更新掃描偵測到的殘留條目）。前提：`frappe-to-zh-tw` 已完成初始全量 Sidebar 中文化。

---

## Step 3：PO Diff（精確 key 比對）
`PO_PATH` 指向承載翻譯的 App Python 套件內 `locale/zh_TW.po`。以 Babel 讀取 PO，比對解碼後的完整 `msgid`，保留空格、換行和標點。只有無 `msgctxt`、有譯文且非 fuzzy 的單數條目算作既有翻譯。帶 context 的候選須另外依完整 `msgid` 與 `msgctxt` 核對。

---

## Step 4：AI 翻譯
$$\text{翻譯律} = \begin{cases}
\text{台灣慣用語} & \text{搜尋→搜尋、起始日期（非從日期）} \\
\text{會計術語} & \text{Chart of X → X科目表} \\
\text{製造術語} & \text{BOM → 物料清單、Work Order → 生產工單} \\
\text{HR 術語}  & \text{Leave → 假勤、Shift → 排班} \\
\text{Party}    & \text{→ 交易對象（非黨）} \\
\text{大小寫敏感} & \text{Title Case / lowercase 都補} \\
\text{單複數}   & \text{"Work Order" 與 "Work Orders" 分開補}
\end{cases}$$

> 翻譯前先查 `frappe-i18n-known-wrong.md` 確認是否已有錯譯需修正。

---

## Step 5：寫入 PO（Layer A）
使用 PO 編輯器或 Babel 的 `read_po`／`write_po` 更新 `locale/zh_TW.po`。既有條目更新 `msgstr`，缺漏條目新增原字串作為 `msgid`。保留原文的空白、換行與格式預留位置，確認譯文後清除該條目的 fuzzy 標記。

---

## Step 6：套用
```bash
bench compile-po-to-mo --app {app} --locale zh_TW
bench --site {site} clear-cache
```

---

## 已知陷阱
| 陷阱 | 說明 | 解法 |
|------|------|------|
| Substring 誤判 | `"key" in po_text` 誤中含該字串的行 | Step 3 精確比對 |
| 大小寫不符 | Source JSON lowercase，PO 只有 Title Case | 兩者都補入 |
| 單複數不符 | JSON singular，PO 只有 plural | 都補入 |
| 簡體混入 | OpenCC 誤判（`对`→簡體） | 替換後 `grep "对"` 驗證 |
| context-keyed | `__("Yes", null, "ctx")` 帶 context，依既有 DB 翻譯流程補修 | Layer B：DB tabTranslation |
| Sidebar Link | Vue `{{ item.label }}` 無 `__()` | Layer C：`frappe.db.set_value` |
| bench mariadb charset | WSL2 中文 UPDATE 亂碼 | 一律用 Python `frappe.db.set_value` |
| **隱形雙空格** | 見 Step 1 隱形雙空格律 | MUST 從 JSON grep 取原始字串再當 key |
| **已知錯譯** | PO 有但翻譯本身錯誤（如 `From Date → 從日期`） | 見 `frappe-i18n-known-wrong.md`，更新對應的 `msgstr` |
| **多行 description key** | 如 `minimum_password_score` 的說明文字是含 `\n<br>\n` 的整段字串作為一個 key | 用 PO 編輯器或 Babel 寫入，key 必須與 DocType JSON 完全一致包含 trailing 空格 |
| **Workspace title 可翻譯** | 桌面首頁 icon 標題走 `__()` → 可用 PO 翻譯（如 `ERPNext Settings → ERPNext 設定`） | Layer A PO 即可；FORBIDDEN：改 `tabWorkspace.title`（破壞 v16 URL 路由） |

> **已知錯譯清單持續成長**，維護於 `frappe-i18n-known-wrong.md`（SSOT），此表不重複記錄。

---

## 診斷工具：Live Translation Dict
PO 已編譯但 UI 仍顯示舊值時，在 `bench --site {site} console` 查 Frappe 實際載入的翻譯字典。

```python
from frappe.translate import get_all_translations

entries = {key: value for key, value in get_all_translations("zh-TW").items() if "Files" in key}
print(entries)
```

輸出範例：
```json
{"Files": "檔案", "Files:File": "檔", "Files:System Settings": "檔"}
```
帶 context 的翻譯在字典中以 `msgid:msgctxt` 表示。核對時使用呼叫端實際傳入的 context。

---

## Confirm
```
✅ frappe-zh-tw-scan
模式：{Live Page URL / DB+JSON Scan}
掃出英文殘留：{N} 筆（含 docfield_label/desc）
PO 缺漏：{M} 筆
補入翻譯：{M} 筆 → PO 已編譯且快取已清除
Layer C Sidebar 更新：{K} 筆（如有）
Layer B DB Translation：{J} 筆（如有）
已知錯譯確認：{通過 / 發現 X 筆已修正}
雙空格確認：{通過 / X 筆從 JSON grep 修正}
```

---

$$\delta(\text{frappe-zh-tw-scan}) = \text{Detect}(\text{Playwright} \mid \text{DB+JSON}) \to \text{KnownWrongCheck}(\text{known-wrong.md}) \to \text{Classify}(\text{A/B/C/D}) \to \text{Translate}(\text{台灣繁中律}) \to \text{ApplyByLayer} \to \text{CompilePO + ClearCache} \to \text{Confirm}$$
