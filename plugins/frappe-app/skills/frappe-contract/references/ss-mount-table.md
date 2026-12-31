
# L12 系統球掛格表

$$\sigma(p,c)：p \in \{\text{需求,架構,設計,實作,整合,驗證,部署,維運,演進,退役}\}，\;c \in \{\text{品質,安全,紀錄,治理},\;—\}$$

「—」＝該格以本階段一般動作為主、不特屬某種關注。每支 skill 只落一個主格；新增／改名／封存 frappe-* skill 必同步本表。

## §1 skill → 格

| 階段 | 主落格 skill（關注） | 覆蓋 |
|---|---|---|
| 需求 | — | 空：交通用 `agent-role-ss-requirements` |
| 架構 | frappe-app-split（—）、frappe-app-merge（—） | 薄：選型交 `agent-role-ss-architecture` |
| 設計 | frappe-api-design（安全）、frappe-approval-flow（—） | 薄 |
| 實作 | frappe-app-scaffold、frappe-doctype-create、frappe-custom-field-create、frappe-hook-create、frappe-page-create、frappe-report-create、frappe-print-format-create、frappe-script-create、frappe-workspace-customize、frappe-rule-engine-create、frappe-to-zh-tw（皆 —）；frappe-permission-setup（安全） | 厚 |
| 整合 | frappe-app-link（紀錄）、frappe-fixture-export（紀錄）、frappe-mcp-setup（—） | 中 |
| 驗證 | frappe-app-audit（治理，唯一入口）、frappe-test-run（品質）、frappe-doctype-audit（品質）、frappe-zh-tw-scan（品質）、frappe-bench-integration-test（品質，多 App 整合＋解除安裝驗收） | 中 |
| 部署 | frappe-bench-init（治理）、frappe-site-setup（—，含多站 fixtures 搬運與 seed 參考）、frappe-app-deploy（—）、frappe-xlsx-import（—）、frappe-site-split（—，共用站台客戶移到獨立站台） | 厚 |
| 維運 | frappe-bench-ops（—）、frappe-app-read（紀錄）、frappe-app-sort（治理）、frappe-app-handover（紀錄） | 中 |
| 演進 | frappe-app-migrate（—）、frappe-fixture-migrate（紀錄）、frappe-dependency-upgrade（治理）、frappe-app-fork（—） | 中 |
| 退役 | frappe-doctype-deprecate（—）、frappe-app-archive（—） | 足 |
| 全階段 × 治理 | frappe-contract | — |

系統球角色查表方式：落格在 `agent-role-ss-{階段}`，專案技術棧含 Frappe → 本表該列即候選特化件；關注欄非「—」者優先交對應關注 role（例：安全 → `agent-role-ss-security` 審 frappe-permission-setup 產物）。

## §2 audit 檢查項 → 修復 skill（`frappe-app-audit` FAIL 時查此；機器可讀 SSOT＝`checks.yaml`，含 fix_class，兩者不一致以 yaml 為準）

| FAIL 項 | 修復 skill（依序） | 格 |
|---|---|---|
| L1 App 存在（Git／hooks／fixtures／pyproject） | frappe-app-scaffold | 實作 |
| L2 版本律 | frappe-dependency-upgrade → frappe-bench-init | 演進／部署 |
| L3 核心被改 | frappe-app-fork 或 frappe-hook-create（把修改搬進自家 App） | 演進／實作 |
| L3 保留 key 被覆寫 | frappe-hook-create | 實作 |
| L4 命名前綴 | frappe-doctype-audit → frappe-doctype-create／frappe-custom-field-create → frappe-app-migrate（改名 patch） | 驗證→實作→演進 |
| L5 fixtures | frappe-fixture-export | 整合 |
| L6 承接文件 | frappe-app-handover | 維運 |
| L7 skill 分層（僅審 frappe-* skill 本身） | skill-update | — |
| L8 Docker 外部備份 | frappe-bench-ops | 維運 |
| L9 MCP 連線 | frappe-mcp-setup | 整合 |
| L10 備份還原 | frappe-bench-ops | 維運 |
| M1 覆寫 get_apps | frappe-hook-create（移除 override，改 `add_to_apps_screen`） | 實作 |
| M2 icon 不走 has_permission | frappe-hook-create ＋ frappe-permission-setup | 實作 |
| M3a fixtures 無 filter | frappe-fixture-export | 整合 |
| M3b 匯出原生 Workspace／Desktop Icon | frappe-fixture-export → frappe-fixture-migrate（清既有 JSON） | 整合／演進 |
| M4 改 home_page／app_home／boot 覆寫／無閘登入導流 | frappe-workspace-customize（Marketplace 分支）＋ frappe-hook-create | 實作 |
| M5 缺 vendor 欄／User Permission | frappe-custom-field-create ＋ frappe-permission-setup ＋ frappe-doctype-create | 實作 |
| M6 殼型管理 API | frappe-api-design | 設計 |
| M7 entry_role／角色前綴 | frappe-permission-setup | 實作 |
| M8 v16 範圍／required_apps | frappe-app-link → frappe-dependency-upgrade／frappe-app-migrate | 整合／演進 |
| M9 機構常數寫死 | frappe-doctype-create（Settings）→ frappe-app-migrate | 實作／演進 |
| M10 boot／session／login hook 寫 DB | frappe-hook-create（ReadOnlyBootLaw）＋ frappe-workspace-customize（RolesGateLaw） | 實作 |
| M11 覆寫框架或他人方法／DocType、request monkeypatch | frappe-hook-create（改 `extend_doctype_class`／指名 `doc_events`） | 實作 |
| M12 `doc_events["*"]`／User 事件寫權限 | frappe-hook-create ＋ frappe-permission-setup | 實作 |
| M13 install／migrate 建帳號、改全站 Single／Administrator | frappe-site-setup（移交平台開站）＋ frappe-permission-setup | 實作／部署 |
| M14 fixtures 含 Role／Workspace／Desktop Icon／Page／原生 Single | frappe-fixture-export → frappe-permission-setup（Role 程式化）／frappe-workspace-customize（標準檔）→ frappe-fixture-migrate | 整合／演進 |
| M15 多張 apps 卡／自家 Workspace、Desktop Icon 未帶 roles | frappe-hook-create ＋ frappe-workspace-customize | 實作 |
| P1 press code_quality | frappe-hook-create | 驗證 |
| P2 press semgrep 多租戶 | frappe-script-create（包進函式／改 `get_value`） | 實作 |
| X1 跨 App import | frappe-app-link（宣告依賴）→ frappe-api-design（改走平台介面） | 架構 |
| H1 has_permission 型別／範圍／return | frappe-hook-create | 實作 |
| A1 API 端點未驗權限 | frappe-api-design ＋ frappe-permission-setup | 設計（安全） |
| V1 v15→v16 殘留 | frappe-dependency-upgrade ＋ frappe-hook-create ＋ frappe-test-run | 演進 |
| S1 `allow_guest=True` 未登記 `ALLOW_NO_PERMISSION` | frappe-api-design | 設計（安全） |
| S2 SQL 字串拼接 | frappe-script-create（改參數化）／frappe-api-design | 實作（安全） |
| S3 硬編碼金鑰 | frappe-api-design（改讀 site_config／Settings Password 欄） | 設計（安全） |
| S4 `ignore_permissions=True` 濫用 | frappe-permission-setup | 實作（安全） |
| 修後驗證 | frappe-test-run | 驗證（品質） |

## §3 缺格（需求驅動補，非缺陷）

| 缺格 | 現況 | 補法（真有專案需要時） |
|---|---|---|
| 驗證 × 安全 | 已由 `frappe-app-audit` 安全層（S1–S4）承接 | — |
| 維運 × — 備份還原 | L10 有規則，bench-ops 有指令；缺演練流程 | frappe-bench-ops 加一節 |
| 整合 × 品質 多 App 同 bench 整合測試（G5） | 已由 `frappe-bench-integration-test` 承接（指令層＋殘留檢查；介面截圖交 browser-verify） | — |
| G1 vendor 隔離批次套用 | 欄位／權限各有 skill，無批次流程 | frappe-custom-field-create 加一步 |
| G2 殼型 API 範本 | 無 per-vendor key 範本 | frappe-api-design 加一節 |
| G3 機構常數偵測 | audit M9 只能 grep 粗掃 | frappe-app-audit M9 精化 |
| G4 manifest 生成 | 手寫 `marketplace.json`（格式見 marketplace-law.md §1） | frappe-app-scaffold 加一步 |
