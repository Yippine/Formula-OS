---
name: frappe-test-run
description: "dev→deploy 品質閘：pre-commit＋semgrep 靜態檢查→bench run-tests（app/module/doctype 三級），失敗 ABORT deploy，輸出摘要。"
layer: 3
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-deploy, frappe-app-scaffold]
scope: domain
domain_tag: frappe
---

# FrappeTestRun（Dev→Deploy 品質閘）
## 定義
$$\text{TestRun} = \text{Scope}(app \mid module \mid doctype) \xrightarrow{\text{bench run-tests}} \text{Result}(\text{pass} \mid \text{fail}) \xrightarrow{\text{fail} \to \text{ABORT}} \text{Summary}$$
## 規則
$$R_1:\;\text{deploy 前必過 bench run-tests 品質閘，失敗即 ABORT，tests 目錄須含 __init__.py}；\;∵\;\text{未過閘的程式不得部署，缺 __init__.py 則測試模組不被發現}；\;\text{執行者：自律＋CI}$$
## 架構
無腳本／hook；呼叫 bench run-tests、pre-commit、semgrep；為 frappe-app-deploy 前置。

$$\text{品質閘位置}: \text{frappe-app-deploy 前置必須} \wedge \text{CI 強制};\quad \sim\text{TestRun} \to \text{禁止 deploy}$$

---

## Step 1：執行範圍選擇
$$\text{Scope} = \begin{cases} \texttt{--app \{app\_name\}} & \text{全 App 測試（最廣）} \\ \texttt{--module \{module\}} & \text{模組級測試（中範圍）} \\ \texttt{--doctype \{doctype\}} & \text{DocType 測試（最小範圍）} \end{cases}$$

依需求選擇測試範圍，CI pipeline 使用 `--app` 全量測試。

---

## Step 1.5：靜態檢查（G1 格式＋G2 semgrep，跑測試前先過）
$$\text{Static} = \texttt{pre-commit run --all-files}（\text{G1：ruff／prettier／eslint，設定來自 bench new-app 骨架}）\wedge \texttt{semgrep}（\text{G2：Frappe 官方規則}）$$

```bash
cd apps/{app_name}
pre-commit run --all-files     # G1：沒有 .pre-commit-config.yaml → 先跑 frappe-app-scaffold 補
# G2：規則庫取一次放 bench 外的固定位置（與官方 linter.yml 同一套 frappe/semgrep-rules）
semgrep --config {semgrep-rules}/rules --error .
```

任一失敗 → 先修再測；G2 命中模組層讀站台狀態、直接用 `frappe.cache().get/set` 屬上架 blocking（同稽核 P2）。CI 上這兩關由骨架的 `linter.yml` 在 PR 時自動跑。

## Step 2：執行指令
測試站需開 `allow_tests`：`bench --site {site} set-config allow_tests true`（只在測試站）。

```bash
# App 全量測試（CI 強制使用）
bench run-tests --app {app_name}

# 模組級測試
bench run-tests --app {app_name} --module {module_name}

# DocType 測試
bench run-tests --app {app_name} --doctype "{DocType Name}"

# 詳細輸出模式（除錯用）
bench run-tests --app {app_name} --verbose
```

$$\texttt{--verbose} \Rightarrow \text{逐條輸出測試執行細節};\quad \text{正常 CI 省略（降低 log 噪音）}$$

---

## Step 3：測試檔案位置律
$$\text{TestPath}(app, name) = \texttt{\{app\}/tests/test\_\{name\}.py};\quad \text{遵循 Python unittest 命名律}$$

```
{app_name}/
└── tests/
    ├── __init__.py
    ├── test_{doctype_slug}.py    # DocType 測試
    └── test_{feature}.py         # 功能測試
```

$$\sim\texttt{tests/\_\_init\_\_.py} \to \text{bench 無法發現測試模組};\quad \text{MUST 存在}$$

測試類別範本（v16）：

```python
# {app_name}/tests/test_meal_order.py
import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase


class UnitTestMealOrder(UnitTestCase):          # 純邏輯，不碰資料庫
    def test_total(self):
        from {app_name}.utils import calc_total
        self.assertEqual(calc_total([100, 50]), 150)


class IntegrationTestMealOrder(IntegrationTestCase):   # 需站台；每個測試結束自動回滾
    def test_guest_cannot_read(self):
        doc = frappe.get_doc({"doctype": "Meal Order", "meal_date": "2026-01-01"}).insert()
        with self.set_user("Guest"):
            self.assertFalse(frappe.has_permission("Meal Order", "read", doc))
```

$$\text{TestClass（v16）}: \texttt{frappe.tests.IntegrationTestCase}（\text{需站台／DB}） \mid \texttt{UnitTestCase}（\text{純邏輯}）；\;\texttt{FrappeTestCase}\;\text{已棄用、v17 移除}$$

---

## Step 4：品質閘判定
$$\text{Gate} = \begin{cases} \text{ALL PASS} \to \text{proceed to frappe-app-deploy} \\ \exists \text{FAIL} \to \text{ABORT};\quad \text{MUST NOT proceed to deploy} \end{cases}$$

$$\text{FATAL 失敗}: \text{任一測試 FAIL} \to \text{停止 deploy 流程，回報失敗原因，等待修復後重新執行}$$

---

## Step 5：輸出摘要
測試完成後輸出結果摘要（繁體中文）：

| 項目 | 數量 |
|------|------|
| 通過（Passed） | N |
| 失敗（Failed） | N |
| 跳過（Skipped） | N |
| 總計 | N |

$$\text{失敗時}: \text{列出每個 FAIL 的測試名稱} + \text{錯誤訊息摘要};\quad \text{提供修復方向}$$

---

$$\delta(\text{frappe-test-run}) = \text{Static}(\text{G1 pre-commit}+\text{G2 semgrep}) \to \text{Scope}(\texttt{--app} \mid \texttt{--module} \mid \texttt{--doctype}) \xrightarrow{\text{bench run-tests}} \text{Result} \xrightarrow{\text{FAIL} \to \text{ABORT deploy}} \text{Summary}(\text{通過}/\text{失敗}/\text{跳過})$$
