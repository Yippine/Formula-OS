---
name: frappe-app-audit
description: "Frappe 唯一入口：審 contract L1–L10＋上架 M1–M15／P1–P2＋X1／H1／A1／V1＋安全 S1–S4（AST 腳本），FAIL 帶修復 skill，修→test-run→重審。"
layer: 2
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract, frappe-contract/references/ss-mount-table.md, frappe-contract/references/marketplace-law.md]
related: [frappe-contract, frappe-app-scaffold, frappe-test-run]
scope: domain
domain_tag: frappe
---

# FrappeAppAudit（App 合規審計・frappe skills 唯一入口）

## 定義

> Auto-loads: frappe-contract

$$\text{AppAudit} = \underbrace{\bigwedge_{i=1}^{10} L_i}_{\text{contract}} \wedge \underbrace{\bigwedge_{j=1}^{15} M_j \wedge P_{1,2}}_{\text{上架層（L11／L13）}} \wedge \underbrace{\bigwedge_{k=1}^{4} S_k}_{\text{安全層}} \to \text{ComplianceReport}(\text{逐項}+\text{修復 skill}) \to \text{RepairLoop}$$

## 規則
$$\text{FATAL}: L_1 \vee L_2 \vee L_3 \vee S_3 = \text{Fail} \to \text{ABORT（禁止進入共用伺服器）}；\;manifest\,\exists \wedge M_{\text{FATAL}} = \text{Fail} \to \text{不得上架}$$

$$\text{入口律（L12）}: \text{frappe 專案任何改動} \to \text{本 skill} \to \forall\,\text{FAIL} \xrightarrow{\texttt{ss-mount-table.md §2}} \text{修復 skill}$$

**變數**：`{bench}` bench 根目錄、`{app_path}`＝`{bench}/apps/{app}`、`{mod}`＝`{app_path}/{app}`（Python 套件目錄）、`{site}` 測試站。Step 1–6 逐項判 Pass／不過：L1–L3 記 **FAIL**；L4 記 FAIL（「無全域通用詞」列記 Warn）；L5、L6 記 Warn。

## 架構
scripts：`extra_checks.py`、`hooks_ast.py`、`marketplace_audit.py`、`tests`｜契約：frappe-contract、frappe-contract/references/ss-mount-table.md、frappe-contract/references/marketplace-law.md｜連線：frappe-contract、frappe-app-scaffold、frappe-test-run

## Step 1：L1 App 存在律驗證

$$L_1 = \text{Git Repo} \wedge hooks.py \wedge fixtures/ \wedge pyproject.toml$$

| 項目 | 驗證方式 |
|------|---------|
| Git Repo | `git -C {app_path} status` |
| `hooks.py` | `ls {app}/{app_name}/hooks.py` |
| `fixtures/` | `ls {app}/{app_name}/fixtures/` |
| `pyproject.toml` | `ls {app_path}/pyproject.toml` |

$$L_1 = \text{Fail} \to \text{FATAL};\quad \text{App 不符合承接條件，立即 ABORT}$$

## Step 2：L2 版本律驗證

$$L_2 = \text{pinned tag} \wedge \sim\texttt{latest}$$

| 項目 | 驗證方式 |
|------|---------|
| 版本標籤存在 | `git -C {app_path} describe --tags` |
| 無 `latest` | pyproject.toml / requirements 無 `latest` |
| 主版本一致 | Frappe 主版本 = App 指定主版本 |

$$L_2 = \text{Fail} \to \text{FATAL};\quad \texttt{image:latest} \text{ 禁止}$$

## Step 3：L3 核心保護律驗證

$$L_3 = \forall f \in \{apps/frappe/\ldots,\; apps/erpnext/\ldots\} \to \text{READONLY}$$

| 項目 | 驗證方式 |
|------|---------|
| 無修改 `apps/frappe/` | `git -C apps/frappe diff HEAD` 為空 |
| 無修改 `apps/erpnext/` | `git -C apps/erpnext diff HEAD` 為空 |
| 保留 key 未覆寫 | `grep -n "frappe.apps.get_apps" {mod}/hooks.py` 無結果（或單機部署且旁註理由；有 `marketplace.json` 或 `--strict` 時無例外，依 M1） |

$$L_3 = \text{Fail} \to \text{FATAL};\quad \text{核心框架被修改，deploy 行為不可預測}$$

## Step 4：L4 命名律驗證

$$L_4 = \text{DocType 前綴} \wedge \text{Custom Field fieldname 前綴}$$

| 項目 | 驗證方式 |
|------|---------|
| DocType／Module／Workspace 有 App 前綴 | 腳本 L4（顯示前綴依序取 `--prefix`、manifest `prefix`、`modules.txt` 第一個模組的第一個詞、App 名的第一個詞） |
| Custom Field 前綴 | 腳本 L4：`create_custom_fields` 字典與 `fixtures/custom_field.json` 的 `fieldname` 以 `{slug}_` 或 `{app}_` 開頭（`--field-prefix` 可另加一個） |
| CSS 範圍 | 腳本 L4：`public/**/*.css|scss|less` 選擇器含 `.mkt-{slug}`；`:root` 只准定義 `--mkt-*` 變數；`app_include_*` 記 Warn |
| 無全域通用詞 | 無 `Project`/`Task` 等純通用名 |

$$L_4 = \text{Fail} \to \text{Major};\quad \text{命名衝突} \to \text{bench migrate 衝突風險}$$

## Step 5：L5 Fixtures 律驗證

$$L_5 = hooks.py[\text{fixtures}] \neq \emptyset \wedge \text{bench export-fixtures 已執行}$$

| 項目 | 驗證方式 |
|------|---------|
| `hooks.py` fixtures[] 存在且非空 | grep fixtures hooks.py |
| `fixtures/` 目錄有 JSON 檔 | `ls {app}/fixtures/*.json` |
| fixtures JSON 與 hooks 宣告一致 | 交叉比對 |

$$L_5 = \text{Fail} \to \text{Major};\quad \text{UI 設定未進 Git} \to \text{新環境 migrate 後消失}$$

## Step 6：L6 承接律驗證

$$L_6 = \text{README 存在} \wedge \texttt{bench get-app} \text{ 可重現}$$

| 項目 | 驗證方式 |
|------|---------|
| README.md 存在 | `ls {app_path}/README.md` |
| README 含 get-app 指令 | grep `bench get-app` README.md |
| Git remote URL 可觸達 | `git remote -v` 有效 |

$$L_6 = \text{Fail} \to \text{Minor};\quad \text{承接文件缺失，人工交接成本上升}$$

## Step 7：L7–L10 驗證

| 律 | 項目 | 驗證方式 | 級別 |
|----|------|---------|------|
| L7 | Skills 分層 | 僅在審 `frappe-*` skill 本身時適用；審 App → N/A | — |
| L8 | Docker 外部備份 | 環境為 frappe-docker（有 `docker-compose*.yml`／`Makefile` 含 `make clean`）→ volume 外存在 `local-backups-*/` 且 size>0；非 Docker → N/A | Major |
| L9 | MCP 查詢 | 專案設定 frappe MCP（`.mcp.json` 含 frappe）→ 連線可用；未設定 → N/A | Minor |
| L10 | 備份還原 | `ls -lt {bench}/sites/{site}/private/backups/*.sql.gz \| head -1` 存在、size>0、早於最近一次 migrate／deploy | Major |

## Step 8：上架層 Marketplace-Ready（L11／L13，M1–M15＋P1–P2）

$$\exists\;\texttt{\{app\_path\}/marketplace.json} \to \text{依 marketplace-law.md §2 級別}；\;\neg\exists \to \text{全項降 Warn（內部 App 不擋）}；\;\text{要上架但尚無 manifest} \to \texttt{--strict}$$

先跑機械腳本（唯讀，透過 AST 解析 Python 原始碼，無須 import 受審 App）。腳本涵蓋 M1–M15、P1、P2、X1、H1、A1、L4、S1–S4、V1。

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/marketplace_audit.py {app_path} [--strict] [--slug {app_slug}] [--prefix {Prefix}] [--known-apps a,b] [--json]
# 退出碼：0 無強制 FATAL｜4 有強制 FATAL FAIL｜5 路徑不存在；輸出已附 checks.yaml 修復 skill
```

| 項 | 機械檢查 | 級別 |
|----|---------|------|
| M1 | `grep -n "frappe.apps.get_apps" {mod}/hooks.py` 無結果 | FATAL |
| M2 | `add_to_apps_screen` 每項含 `has_permission`；該函式內出現 `entry_role` 值 | FATAL |
| M3a | `python3 -c` 載入 hooks 的 `fixtures`：非 Single 條目須為 dict 且有 `filters`；Single 條目須屬本 App（原生 Single → FAIL）；交易／紀錄類 DocType（名稱含 Log、Application、Request 等）整表匯出 → FAIL 轉 data-provision（∵ 紀錄會隨每次 migrate 灌進所有站） | FATAL |
| M3b | `{mod}/fixtures/workspace.json`、`desktop_icon.json` 每筆 `module`／`app` 屬本 App | FATAL |
| M4 | hooks.py 無 `home_page`／`role_home_page`／`app_home`；boot hook 未改 `desktop_icons`／`app_data`；`on_session_creation`／`on_login` 導流無角色閘 → FAIL，有閘 → Warn | FATAL |
| M5 | manifest `vendor_doctypes` 依 DocType 名稱比對 `{mod}/**/doctype/*/*.json`，每支須有 `fieldname: vendor`、`fieldtype: Link` 的欄位 | Major |
| M6 | `kind=shell` 時，AST 確認 `shell_endpoints` 的四個函式存在且有 `@frappe.whitelist` 裝飾；檢查 `api_key` 的字串字面值（賦值、關鍵字參數或字典值），報告遮罩該值 | Major |
| M7 | manifest 有 `entry_role`（舊名 `required_role` 記 Warn）；本 App Role（`role.json`＋fixtures filter）皆 `{app_slug}: ` 開頭 | Major |
| M8 | manifest `frappe_version` 在 v16 範圍；pyproject `[tool.bench.frappe-dependencies]` 有上界；hooks.py `required_apps` 存在且與 manifest 一致 | Major |
| M9 | AST 掃描 `{mod}` 內的 `.py`，字串含「院區」、`.com.tw`、`.org.tw`，或 `hospital_code` 使用字串或整數字面值 → Warn 待人工判讀，恆不擋關 | Minor |
| M10 | boot／session／login hook 可達函式無 DB 寫入（`set_value`／`save`／`insert`／`commit`／寫入型 `db.sql`） | FATAL |
| M11 | `override_whitelisted_methods` 鍵皆 `{app}.` 開頭；`override_doctype_class` 鍵皆自家 DocType；request／boot／install hook 可達函式無 monkeypatch | FATAL |
| M12 | 無 `doc_events["*"]`；`doc_events["User"]` 不寫 roles／module_profile／Has Role | FATAL |
| M13 | install／migrate 可達函式不建 User、不寫 Has Role、不改全站 Settings／Administrator；DDL → Warn | FATAL |
| M14 | fixtures 無 Role／Workspace／Desktop Icon／Page／原生 Single | FATAL |
| M15 | `add_to_apps_screen` 恰一張；自家 Workspace／Desktop Icon（標準檔＋fixtures）`roles` 非空且含 `entry_role` | Major |
| P1 | press code_quality（`override_*`、`doc_events["*"]`）出現即 Warn，恆不擋 | Major |
| P2 | press semgrep 多租戶（模組層以站台狀態賦值、`frappe.cache().get/set`） | FATAL |
| X1 | import 了同 bench 另一個 App（`apps/` 兄弟目錄或 `--known-apps`）→ 未列 `required_apps` 為 FAIL；已列但不是平台／官方 App 記 Warn（改走平台介面） | FATAL |
| H1 | `has_permission` 必為 dict、無 `"*"`、只指自家 DocType；函式無 return 或結尾可能落空回 None → FAIL（v16 視 None 為拒絕）；`permission_query_conditions` 同樣不准 `"*"`／他人 DocType | FATAL |
| A1 | 每個 `@frappe.whitelist` 函式（含同 App 可達呼叫）須有 `check_permission`／`has_permission`／`only_for`／`get_list` 或拋 `PermissionError`，否則須登記在模組層 `ALLOW_NO_PERMISSION`；以 `if frappe.db.exists` 包住流程記 Warn | FATAL |
| V1 | v15→v16 殘留——`doc_events` 可達函式內 `frappe.db.commit()`（FAIL）、`FrappeTestCase`、`/app` 路徑字串（Warn） | Major |

`kind=shell` 的 `marketplace.json` 用 `shell_endpoints` 宣告四種用途，依序為開通、停用、狀態與用量。每個用途各填一個本 App 模組層函式的完整 Python 路徑，四條路徑須各自獨立。以下為 manifest 片段。

```json
{
  "kind": "shell",
  "shell_endpoints": {
    "provision": "demo.api.provision",
    "deprovision": "demo.api.deprovision",
    "status": "demo.api.status",
    "usage": "demo.api.usage"
  }
}
```

## Step 9：安全層（S1–S4，系統球 驗證×安全 格）

S1–S4 已由同一支腳本自動檢查（S1：`allow_guest=True` 未登記 `ALLOW_NO_PERMISSION`；S2：`frappe.db.sql` 第一參數為 f-string／`+`／`.format`，恆 Warn 待人工判讀；S3：疑似硬編碼金鑰，只印 `<REDACTED>`；S4：對外端點本體內 `ignore_permissions=True`）。下表為判讀準則：

| 項 | 機械檢查 | 級別 |
|----|---------|------|
| S1 | `grep -rn "allow_guest=True" {mod}`：每處須登記在模組層 `ALLOW_NO_PERMISSION`（腳本判準；只寫 docstring／註解仍 FAIL），並註明為何允許匿名 | Major |
| S2 | `grep -rnE "frappe\.db\.sql\(\s*f[\"']\|\.format\(\|%\s*\(" {mod} --include=*.py`：SQL 字串拼接；逐處判讀：插值值皆經 `frappe.db.escape()` 或為程式內常數 → Pass（註記），含使用者輸入未參數化 → FAIL | Major |
| S3 | `grep -rnE "(api_key\|api_secret\|password\|token)\s*=\s*['\"][^'\"]{8,}" {mod}`：硬編碼金鑰（命中只印檔名行號，值遮罩） | FATAL |
| S4 | `grep -rn "ignore_permissions=True" {mod}`：每處須有註解說明（人工判讀），且不在 `@frappe.whitelist` 直接對外函式內（腳本只查此項，加註解不豁免） | Major |

> 無 `marketplace.json` 且未加 `--strict` 時，腳本把 S3 命中記 Warn、退出碼 0：仍須人工判讀，屬實即按 FAIL → ABORT。

> S3 命中時依 SecretHygiene：報告只寫 `{file}:{line} <REDACTED>`；已入 git 歷史者視同外洩，先輪換。

## Step 10：輸出 compliance-report.md

每個非 Pass 項必附「修復 skill」與 `fix_class`，查 `frappe-contract/references/checks.yaml`（id 對應）；無對應 → 寫「缺格」並列入 ss-mount-table.md §3。

```markdown
# Frappe App Compliance Report
App: {app_name}  Date: {date}  Marketplace: {有 manifest / 無}  Round: {n}

| 項 | 名稱 | 結果 | 級別 | 修復 skill | fix_class |
|----|------|------|------|-----------|-----------|
| L1 | App 存在律 | Pass/FAIL | FATAL | frappe-app-scaffold |
| ... | | | | |
| M1 | 禁覆寫 get_apps | Pass/FAIL | FATAL | frappe-hook-create |
| S3 | 硬編碼金鑰 | Pass/FAIL | FATAL | frappe-api-design |

## Action Items（依級別 FATAL > Major > Minor）
- [ ] {項} {file:line} → /{修復 skill}

## 結論
{ABORT / 可進入共用伺服器 / Listable}
```

## Step 11：RepairLoop（修復鏈）

$$\text{Loop}: \forall\,\text{FAIL}（\text{FATAL}\succ\text{Major}\succ\text{Minor}）\to \texttt{Skill}(\text{修復 skill}) \to \texttt{frappe-test-run} \to \text{重跑本 skill（Round}+1\text{）}；\;\text{同項連 3 輪 FAIL} \to \text{停止自動修，轉人工並回報}$$

- 驅動＝`system-sphere-contract/scripts/repair_loop.py`（與本 skill 同屬已安裝 FOS，下游在 core-foundation 包內）：`marketplace_audit.py {app} --json | repair_loop.py next --stack frappe --checks {frappe-contract}/references/checks.yaml --audit -`（內部 App 無 manifest 加 `--include-warn`）→ 依佇列修 → 重審再餵同一帳本；退出碼 0 全過／3 有待修／6 剩餘全轉人工；帳本在使用者層 state，不寫進被審 repo。
- `fix_class: safe` → 直接修；`needs-review` → 先列修法與影響、待人確認再修（安全 S 項、改部署行為者恆屬此類）。
- 修復 skill 必須以 Skill 工具正式調用（非直讀 SKILL.md），使調用可被統計（`system-sphere-contract/scripts/stack_usage.py --prefix frappe-`）。
- 使用者只要報告（`--report-only`）→ 跳過 Step 11。
- 修 fixtures／權限類（M3b、M5、M7、M13、M14、S4）前先 `bench backup`（L10）。

$$\delta(\text{frappe-app-audit}) = \bigwedge L_{1..10} \wedge M_{1..15}+P_{1,2}(\text{manifest 或 --strict 才強制；腳本 marketplace\_audit.py 機械化}) \wedge S_{1..4} \xrightarrow{L_{1|2|3}\vee M_{FATAL}\vee S_3=\text{Fail} \to \text{ABORT}} \text{compliance-report.md}(\text{逐項}+\text{修復 skill 查 L12 表}) \to \text{RepairLoop}(\text{Skill}\to\text{test-run}\to\text{重審},\;3\,\text{輪轉人工})$$
