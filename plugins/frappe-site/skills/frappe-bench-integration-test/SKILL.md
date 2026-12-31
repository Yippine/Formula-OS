---
name: frappe-bench-integration-test
description: "多 App 整合測試台（G5）：空白站 developer_mode=0 全裝→migrate 兩次→稽核＋測試→裝 N 卸 1 殘留檢查→介面驗收交 browser-verify。"
argument-hint: "--site it-{name} --apps <a,b,c> [--uninstall <a>] [--slugs a=x] [--prefixes a=X]"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract, frappe-contract/references/marketplace-law.md]
related: [frappe-app-audit, frappe-test-run, frappe-site-setup, frappe-app-archive, browser-verify]
scope: domain
domain_tag: frappe
persona: fos
---

# FrappeBenchIntegrationTest（多 App 整合測試台・G5）

## 定義
> Auto-loads: frappe-contract

$$\text{G5} = \text{NewSite}(\text{it-*},\;developer\_mode{=}0) \to \text{Install}(\text{平台}\prec apps) \to \text{Migrate}^{2}(\text{冪等}) \to \bigwedge_{app}(\text{Audit}_{strict} \wedge \text{Tests}) \to \forall a \in U:\;\text{Uninstall}(a) \to \text{Residue}(a)=\emptyset \wedge \text{Tests}(apps \setminus U) \to \text{UI}(\text{browser-verify})$$

## 規則
$$\text{SafetyLaw}: \text{只建、只刪 }\texttt{it-*}\text{ 測試站}；\;\text{正式站唯讀}；\;\text{密碼只走環境變數}（\texttt{IT\_DB\_ROOT\_PASSWORD}、\texttt{IT\_ADMIN\_PASSWORD}）$$

$$\text{Listable}(app) \Leftarrow \text{本台全過} \wedge \text{介面驗收截圖齊}（\text{frappe-contract }L_{11}\text{ IntegrationTest}）$$

**依據（Frappe v16 原始碼）**：`installer.remove_app` 先拒絕「被其他已裝 App 列在 `required_apps`」的卸載 → 自動備份 → `before_uninstall` → 刪該 App 模組下 DocType 並 DROP 資料表、刪連到這些模組的紀錄 → `after_uninstall`。Role 沒有 `module` 欄，App 自建的 Role 不會被框架清掉，所以殘留檢查一定要查 Role。

## 架構
scripts：`integration_test.sh`、`residue_check.py`｜契約：frappe-contract、frappe-contract/references/marketplace-law.md｜連線：frappe-app-audit、frappe-test-run、frappe-site-setup、frappe-app-archive、browser-verify

## Step 1：準備
| 項 | 做法 |
|---|---|
| bench | 與正式環境同一個 Frappe minor 版本；所有受測 App 已 `bench get-app` |
| 站名 | `it-{日期或分支}.localhost`，必須 `it-` 開頭（腳本強制） |
| 密碼 | `export IT_DB_ROOT_PASSWORD=...`、`export IT_ADMIN_PASSWORD=...`（不寫進指令列與報告） |
| 順序 | 平台 App（`marketplace_core`）放第一個，其餘依 `required_apps` 排 |

## Step 2：跑指令層測試

```bash
bash ${CLAUDE_SKILL_DIR}/scripts/integration_test.sh \
  --site it-$(date +%y%m%d).localhost \
  --apps marketplace_core,meal,clinic \
  --uninstall meal \
  --slugs meal=meal,clinic=clinic --prefixes meal=Meal,clinic=Clinic
```

腳本依序做：建空白站 → `developer_mode=0` → 依序 `install-app` → `migrate` 兩次（第二次驗 `after_migrate` 冪等）→ 每個 App 跑 `frappe-app-audit` 腳本（`--strict`）與 `run-tests` → 對 `--uninstall` 清單逐一 `uninstall-app` → `residue_check.py` 查殘留 → 再 `migrate` → 其餘 App 重跑測試。

產出：`{bench}/it-reports/{site}/integration-report.md`（每步 PASS／FAIL）與 `integration.log`（完整輸出）。退出碼 0＝全過、1＝有失敗。

只想查某站某 App 卸載後的殘留：

```bash
cd {bench}/sites && {bench}/env/bin/python ${CLAUDE_SKILL_DIR}/scripts/residue_check.py --site {site} --app meal --slug meal --prefix Meal
```

## Step 3：介面驗收（交 browser-verify）

指令層全過後，對同一個測試站叫用 `browser-verify`，每項附截圖：

1. **兩種登入順序**：只有 A 入場角色的使用者先登入、再換只有 B 的使用者；反過來再一次。看首頁落點與 App 選單是否各自正確（MVP-0 兩次失敗都出在這裡）。
2. **停用**：收回某使用者的 `{slug}: Access`，重新登入確認該 App 卡片與 Workspace 消失、其他 App 正常。
3. **解除安裝後**：其餘 App 的首頁、選單、主要表單可開。

## Step 4：判讀與修正

| 失敗步驟 | 常見原因 | 修正技能 |
|---|---|---|
| 安裝／migrate | 初始資料不冪等、fixtures 覆寫他人資料 | `frappe-hook-create`、`frappe-fixture-export` |
| 稽核 | 見稽核報告各項的修復技能 | `frappe-app-audit` RepairLoop |
| 解除安裝被拒 | 其他 App 把它列在 `required_apps` | 先卸依賴者，或檢討 `frappe-app-link` |
| 殘留 Role／Custom Field | Role 沒在 `before_uninstall` 清；Custom Field 沒填 `module` | `frappe-hook-create`（before_uninstall）、`frappe-custom-field-create` |
| 卸載後其他 App 測試失敗 | 跨 App import 或共用了對方的資料表 | `frappe-app-audit` X1 → 改走平台介面 |

## Step 5：收尾

介面驗收完成後刪測試站：`bench drop-site {site} --db-root-password "$IT_DB_ROOT_PASSWORD" --no-backup`。報告與截圖存進該 App repo 的 PR 或上架申請。

$$\delta(\text{frappe-bench-integration-test}) = \text{it-* 空白站}(developer\_mode{=}0) \to \text{依序安裝} \to \text{migrate}\times2 \to \text{audit}_{strict}+\text{run-tests} \to \text{裝 N 卸 1}+\text{residue\_check} \to \text{其餘 App 重測} \to \text{browser-verify（兩種登入順序／停用／卸載後）} \to \text{integration-report.md}$$
