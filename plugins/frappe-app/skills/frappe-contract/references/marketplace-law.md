
# L11 上架律細則（MarketplaceLaw）

$$\text{scope} = \{app \mid \exists\;\texttt{\{app\}/marketplace.json}\}；\;\neg\exists \to \text{各 M 項降為 Warn}；\;\text{單機部署例外須在 hooks.py 該行旁註明理由}$$

## 1. manifest 宣告檔（`{app_path}/marketplace.json`）

```json
{
  "app_name": "{app_name}",
  "kind": "native | shell",
  "entry_role": "{app_slug}: {角色名}",
  "frappe_version": ">=16.0,<17.0",
  "required_apps": ["frappe"],
  "vendor_doctypes": ["{Prefix} 業務 DocType", "..."]
}
```

- `kind=shell`（殼型：外部服務掛進 Frappe）才檢查 M6。
- `entry_role`（入場角色，舊名 `required_role`；audit 仍接受舊名但記 Warn 要求改名）同時作為 `add_to_apps_screen.has_permission` 與 OAuth Client `allowed_roles` 的依據（一個 Role 通吃三層）。入場角色只管可見性，不帶任何 DocPerm；業務權限交功能角色。
- `vendor_doctypes` 為 M5 檢查對象；空陣列＝本 App 無需廠商隔離（須能說明理由）。

## 2. M 項判準（機械檢查見 `frappe-app-audit` Step 8）

| # | 規範 | PASS 判準 | 級別 |
|---|---|---|---|
| M1 | 禁覆寫 `frappe.apps.get_apps` | `hooks.py` 的 `override_whitelisted_methods` 無 `frappe.apps.get_apps` key | FATAL |
| M2 | icon 可見性只走 `add_to_apps_screen[].has_permission` | `add_to_apps_screen` 每項有 `has_permission`，且該函式依 `entry_role` 判斷 | FATAL |
| M3a／M3b／M14 | fixtures 只准本 App 自家物（L5 ForceOverwrite） | 非 Single DocType 條目皆為 dict 且含 `filters`（禁裸字串 `"Custom Field"`）；Single 只准本 App 自家（如 `{Prefix} Settings`）；`fixtures/workspace.json`、`fixtures/desktop_icon.json` 每筆 `module`／`app` 屬本 App；不含 Role、Workspace、Desktop Icon、Page、原生 Single（Website Settings、System Settings…）；交易／紀錄類 DocType（Log、申請單）不得匯出，改走 frappe-site-setup 的 data-provision seed | FATAL |
| M4 | 禁改全域入口 | `hooks.py` 無 `home_page`、`role_home_page`、`app_home`；`boot_session`／`extend_bootinfo` 不改 `desktop_icons`／`app_data`；`on_session_creation`／`on_login` 的導流只對持有自家入場角色者生效（無角色閘 → FAIL，有閘 → Warn 人工確認） | FATAL |
| M5 | 業務 DocType 帶 `vendor` 欄＋User Permission | `vendor_doctypes` 每支有 `vendor`（Link → Vendor Account）欄，且權限啟用 `if_owner`／User Permission | Major |
| M6 | 殼型管理 API 契約 | `kind=shell` 時有 開通／停用／查狀態／查用量 四端點；認證 per-vendor key 或 OAuth client_credentials；程式碼無靜態 admin key | Major |
| M7 | `entry_role`＋角色前綴 | manifest 有 `entry_role`；本 App 宣告的 Role 全為 `{app_slug}: ` 前綴；不借用他人或 Frappe 標準角色當入場角色 | Major |
| M8 | 版本範圍＋相依 | manifest `frappe_version` 為 v16 範圍；`pyproject.toml` `[tool.bench.frappe-dependencies]` 為有界範圍（含上界）；`hooks.py` 有 `required_apps` 且與 manifest 一致 | Major |
| M9 | 機構常數 Settings 化 | 程式碼無寫死的院區代碼／網域／機構名（改讀 `{Prefix} Settings` Single DocType） | Minor |
| M10 | 唯讀 boot（ReadOnlyBoot） | `boot_session`、`extend_bootinfo`、`on_session_creation`、`on_login` 及其可達函式無 DB 寫入（`set_value`／`save`／`insert`／`commit`／寫入型 `db.sql`）；只增改自家 bootinfo key | FATAL |
| M11 | 不覆寫律（NoLastWins） | `override_whitelisted_methods` 鍵只限本 App 方法；`override_doctype_class` 鍵只限自家 DocType（跨 App 改 `extend_doctype_class`）；`before_request` 等 hook 可達函式無 monkeypatch（對匯入模組屬性賦值／`setattr`） | FATAL |
| M12 | 不全站觸發 | 無 `doc_events["*"]`；`doc_events["User"]` 不寫權限資料（roles／Has Role／module_profile／role_profile） | FATAL |
| M13 | 不建帳號、不動全站（L13） | `after_install`／`after_migrate` 等可達函式不建 User、不寫 Has Role、不改 System／Website／Navbar／Portal Settings、不改 Administrator；直接下 DDL 記 Warn（交框架處理） | FATAL |
| M15 | 單一入場卡＋roles 閘 | `add_to_apps_screen` 恰一張卡（`get_route` 只取第一張）；自家 Workspace／Desktop Icon 的 `roles` 非空且含 `entry_role` | Major |
| P1 | press code_quality | `override_doctype_class`、`override_whitelisted_methods`、`doc_events["*"]` 出現即 Warn（與 Frappe Cloud 審核同款，恆不擋） | Major |
| P2 | press semgrep 多租戶 | 模組層（不在 def 內）不以 `frappe.db`／`frappe.conf`／`frappe.local`／`frappe.get_*`／`frappe.cache` 等賦值；不呼叫 `frappe.cache().get/set`（改 `get_value／set_value`） | FATAL |

附帶：Module Def、Workspace、Print Format、Custom Field 名稱一律帶 App 前綴（併入 L4 前綴律檢查）。

## 3. 為何這些是 FATAL

共用全站入口（`get_apps`、Workspace、Desktop Icon、`boot_session`、`home_page`、fixtures、系統設定、帳號）者，同一 bench 後裝者蓋掉前者，或每次 migrate 覆蓋他人；事故案例見 `resources/ledgers/cases.ndjson`（law＝MarketplaceLaw）。

## 4. 單機部署例外

單一院所自用、確定不上架的 App，可沿用 `frappe-workspace-customize` 的 home_page／boot_session 白名單／原生 Desktop Icon 收納做法，但：

1. 不得放 `marketplace.json`；
2. `hooks.py` 該設定旁註明 `# single-tenant only: {理由}`；
3. 日後要上架 → 先移除這些設定，改走 `add_to_apps_screen` 與站台層設定，再跑 `frappe-app-audit`。

## 5. 候選做法（待驗證台實測，非定律）

以下兩點原始碼層有依據，但尚未在 Marketplace-Staging 實測；實測通過前不得寫成強制規則或 audit FAIL 項：

1. **平台閘去 monkeypatch**：平台以站台營運者身分，把入場角色寫進各 App 的 Desktop Icon 與入口 Workspace 的 `roles` 子表，並寫 `User.default_app`，取代現行包裝 `frappe.apps.get_apps`／`get_default_path` 的做法。驗證重點：兩種登入順序（run1／run3）、停用後落點、`after_app_install` 自動建的圖示是否被平台 after_migrate 補寫 roles。
2. **入場角色命名 `{slug}: Access`**：取代現行平台自動產生的 `Mkt: {app}`。驗證重點：Role rename 對 Has Role、DocPerm 的連動範圍。

App 側不受影響的部分（已是定律）：一張卡＋`has_permission` 只看 `entry_role`（M2、M15）、自家 Workspace／Desktop Icon 以標準檔出貨並帶 roles（M14、M15）。
