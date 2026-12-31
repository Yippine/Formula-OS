---
source: .claude/skills/archived/frappe-multi-site-provision/SKILL.md
date: 2026-10-19
topic: frappe-site-setup 參考：multi-site-provision
---


# Frappe Multi-Site Provision（跨 site fixture 傳輸）

$$\text{MultiSiteProvision} = \text{Precondition(ABORT律)} \to \text{Source}(\text{fixture-export 產物}) \to \text{Transfer}(\text{migrate per site}) \to \text{Conflict} \to \text{Verify}$$

$$\text{場景}(S_3): \text{同一 bench} \times \text{多 site（每專案一 site，DB 分開）} \times \text{相同 Custom App code}$$

---

## 三條正交宣告（職責邊界）

$$\text{O}_1\;\text{Precondition}: \text{site} \;\exists\;（\text{frappe-site-setup 職責}） \wedge \text{app installed}（\text{frappe-app-deploy 職責}）;\quad \sim\exists \to \textbf{ABORT} + \text{指引對應 skill}$$

$$\text{O}_2\;\text{Source}: \text{本 skill 消費 frappe-fixture-export 產物}(\texttt{\{app\}/fixtures/} \in \text{Git});\quad \text{不重複實作 export}$$

$$\text{O}_3\;\text{軸正交}: \text{frappe-app-deploy 軸} = \text{環境}(dev/staging/prod) \perp \text{本 skill 軸} = \text{同 bench 多 site};\quad \text{兩軸可組合，各管一軸}$$

## Step 1：Precondition Gate

```bash
ls sites/{target_site}/site_config.json || echo "ABORT → frappe-site-setup"
bench --site {target_site} list-apps | grep {app} || echo "ABORT → frappe-app-deploy"
```

## Step 2：Source 確認（fixture 即 Git 中介）

$$\text{TransferPath}: \text{site}_A \xrightarrow{\text{export-fixtures}} \texttt{\{app\}/fixtures/} \xrightarrow{\text{Git}} \xrightarrow{\text{migrate}} \text{site}_B \quad \text{（fixtures 隨 app code 同步，無檔案手搬）}$$

```bash
bench --site {source_site} export-fixtures --app {app}   # frappe-fixture-export 職責
git -C apps/{app} status fixtures/                        # 確認已 commit
```

## Step 3：Transfer（migrate 即 import）

```bash
bench --site {target_site} migrate    # fixtures 於 migrate 自動匯入
```

## Step 4：Conflict 處理

$$\text{Conflict} = \begin{cases}
\text{Translation 衝突} & \text{target site 已有同 key} \to \text{fixture 覆蓋為準（CSV/DB 分層 → frappe-to-zh-tw）} \\
\text{Role Profile 同步} & \text{隨 fixture 傳輸；site 特有帳號} \not\in \text{fixture} \to \texttt{references/data-provision.md} \\
\text{site 特有設定} & （\text{site\_config/品牌/網域}）\to \text{不入 fixture，留 site 層}
\end{cases}$$

$$\text{資料邊界律}: \text{設定類} \to \text{fixture（本 skill）};\quad \text{交易類/示範資料} \to \texttt{references/data-provision.md}$$

## Step 5：Verify

```bash
bench --site {target_site} migrate --skip-failing 2>&1 | grep -i error || echo OK
# 逐項驗證：Role/Workspace/Custom Field 在 target site 與 source site 一致
```

---

$$\delta(\text{multi-site-provision}) = \text{Gate}(\text{site}\exists \wedge \text{app installed} \mid \text{ABORT}) \to \text{Source}(\text{fixtures} \in \text{Git，不自行 export}) \to \text{migrate}(\text{= import}) \to \text{Conflict}(\text{translation覆蓋/RoleProfile隨fixture/site特有不入}) \to \text{Verify};\quad \text{軸} = \text{多site} \perp \text{deploy環境軸}$$
