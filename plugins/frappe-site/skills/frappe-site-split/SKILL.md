---
name: frappe-site-split
description: "把一個客戶從共用站台移到獨立站台：建站同序安裝→依客戶 Link 欄過濾匯出→主檔先交易後匯入→平台重建帳號→稽核核對筆數→共用站收角色。"
argument-hint: "<客戶> --from <共用站> --to <新站> --apps <a,b> [--tenant-doctype <客戶主檔>]"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract, frappe-site-setup/references/multi-site-provision.md]
related: [frappe-site-setup, frappe-permission-setup, frappe-bench-integration-test, frappe-app-audit]
scope: domain
domain_tag: frappe
persona: fos
---

# FrappeSiteSplit（共用站台 → 獨立站台）
## 定義
$$\text{SiteSplit} = \text{Backup}(L_{10}) \to \text{NewSite}(\text{同序安裝}) \to \text{Export}(\text{Link}=\text{客戶}) \to \text{Import}(\text{主檔}\prec\text{交易}) \to \text{Onboard}(\text{平台重建帳號}) \to \text{Verify}(\text{筆數}+\text{audit}+\text{tests}) \to \text{Revoke}(\text{共用站收角色，資料留觀察期})$$
## 規則
$$\text{前提}: \text{App 守住 }R1（\text{不動全站設定}）\wedge R6（\text{初始資料可重複建立}）\wedge R7（\text{不自建帳號}）\wedge \text{業務 DocType 帶客戶 Link 欄} \Rightarrow \text{本流程不需改任何 App 程式}$$
$$\text{禁止}: \text{搬 User／Has Role／User Permission 資料表}；\;\text{在共用站直接刪資料}；\;\text{密碼寫進指令列以外的檔案}$$
## 架構
scripts/（客戶資料匯出／匯入）｜frappe-contract L10｜平台開通 marketplace_core｜驗收 frappe-app-audit、frappe-test-run
## 流程
> Auto-loads: frappe-contract
**變數**：`{bench}` bench 根目錄、`{shared}` 共用站、`{new}` 新站、`{tenant}` 客戶主檔 name、`{tenant_dt}` 客戶主檔 DocType（預設 `Vendor Account`）。
## Step 1：備份共用站

```bash
bench --site {shared} backup --with-files
```

確認 `sites/{shared}/private/backups/` 有剛產生的 `.sql.gz`、大小大於 0（frappe-contract L10）。

## Step 2：建新站，照相同順序安裝

```bash
bench new-site {new} --db-root-password "$DB_ROOT_PASSWORD" --admin-password "$ADMIN_PASSWORD"
bench --site {shared} list-apps          # 抄下安裝順序
bench --site {new} install-app marketplace_core
bench --site {new} install-app {app}     # 只裝該客戶訂閱的 App，順序同共用站
```

初始資料（Role、Custom Field）由各 App 的 `after_install` 自動建好，不需手動補。

## Step 3：匯出該客戶的資料（只讀共用站）

```bash
cd {bench}/sites
{bench}/env/bin/python ${CLAUDE_SKILL_DIR}/scripts/tenant_data.py export \
  --site {shared} --tenant-doctype "{tenant_dt}" --tenant "{tenant}" --apps {app1},{app2} --out /tmp/split-{tenant}
```

腳本自動找出這些 App 中「有 Link 欄位指向客戶主檔」的 DocType，依該欄位過濾匯出，並依 Link 關係排好順序（主檔先、交易後）寫進 `manifest.json`。輸出每個 DocType 的筆數，請保留這份清單當核對依據。

> 某個業務 DocType 沒出現在清單 → 它沒有客戶 Link 欄位，代表這張表在共用站本來就沒有分客戶。先用 `frappe-custom-field-create`＋`frappe-permission-setup` 補欄位與 User Permission，再回來搬。

## Step 4：匯入新站

```bash
{bench}/env/bin/python ${CLAUDE_SKILL_DIR}/scripts/tenant_data.py import --site {new} --src /tmp/split-{tenant} --dry-run
{bench}/env/bin/python ${CLAUDE_SKILL_DIR}/scripts/tenant_data.py import --site {new} --src /tmp/split-{tenant}
```

先 dry-run 看要建幾筆。正式匯入保留原 name；已提交文件會重跑提交流程，有寄信或呼叫外部 API 的 App 先在新站關掉該設定。

## Step 5：重建帳號與角色

用平台開通流程（`marketplace_core`）在新站建該客戶的使用者並指派入場角色、功能角色；不搬 User 資料表。使用者需重設密碼或改用 SSO。

## Step 6：驗收

| 檢查 | 做法 | 合格 |
|---|---|---|
| 筆數 | 新站逐 DocType `frappe.db.count`，對照 Step 3 清單 | 全部相等 |
| 規範 | `/frappe-app-audit apps/{app}` | 零必修項 |
| 功能 | `/frappe-test-run --app {app}`（新站） | 全過 |
| 客戶確認 | 請客戶核對主要報表與筆數 | 書面確認 |

## Step 7：收尾

共用站收回該客戶使用者的角色（資料保留觀察期，不刪）；觀察期後再依公司規定封存。DNS 與登入網址改指新站。

---

$$\delta(\text{frappe-site-split}) = \text{backup} \to \text{new-site}+\text{同序 install-app} \to \text{tenant\_data export}(\text{Link}{=}tenant,\;\text{主檔}\prec\text{交易}) \to \text{import}(\text{dry-run}\to\text{正式}) \to \text{平台重建帳號} \to \text{筆數}+\text{audit}+\text{tests} \to \text{共用站收角色}$$
