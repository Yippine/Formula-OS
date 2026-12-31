# AI 協作開發鐵律（Frappe v16 Custom App）

你正在開發一個要上架市集的 Frappe v16 Custom App。App 套件名與角色前綴為 `{slug}`，顯示前綴為 `{Prefix}`。
有安裝 frappe 技能（`/frappe-*`）時以技能為準；這份檔是沒有技能時的底線。

1. 只動自家資源：DocType 名稱用 `{Prefix} 名稱`，Role 用 `{slug}: 名稱`，Custom Field 欄位名用 `{slug}_`，Workspace 用 `{Prefix} 名稱`，CSS class 用 `.mkt-{slug}-`。
   不改全站設定（System Settings、Website Settings、home_page、default_app、Administrator），不改 Frappe 原生表的既有欄位。
2. hooks.py：`has_permission` 用 dict 且只指自家 DocType，函式結尾明確 `return True`。
   禁用 `override_whitelisted_methods`、`override_doctype_class`、任何 `"*"` 鍵；要擴充別人的 DocType 用 `extend_doctype_class`。
3. `boot_session`、`extend_bootinfo`、`on_session_creation`、`on_login` 只讀不寫，只加 `bootinfo.{slug}`。
4. 每個 `@frappe.whitelist()` 端點開頭先 `frappe.get_doc(...)` 再 `doc.check_permission(...)`；文件不存在要拋錯。不需權限的端點登記在 `ALLOW_NO_PERMISSION`。
5. Custom Field 用 `create_custom_fields()` 並填 `module`；Role 用程式冪等建立（`after_install`、`after_migrate`）。
   fixtures 只放自家 DocType 的資料且帶 filter，不放 Role、Workspace、Desktop Icon、Page。
6. 不建 User、不指派角色、不 import 其他 Custom App（共用能力找平台 App `marketplace_core`）。
7. 文件 hook 內不呼叫 `frappe.db.commit()`；快取用 `frappe.cache.hget／hdel`，不清全站快取。
8. 測試用 `IntegrationTestCase`／`UnitTestCase`。合併前跑 `python3 ci/marketplace_audit.py . --strict`，結束碼要是 0。
