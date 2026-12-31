---
source: .claude/skills/archived/frappe-data-provision/SKILL.md
date: 2026-10-19
topic: frappe-site-setup 參考：data-provision
---


# Frappe Data Provision（單 site 資料填充）

$$\text{DataProvision} = \text{BoundaryRoute} \to \text{ScriptCreate}(\text{位置律} + \text{冪等律}) \to \text{Execute} \to \text{Verify}(\texttt{down -v} \to \texttt{up} \text{ 還原}) $$

---

## 邊界宣告（資料分類路由）

$$\text{BoundaryRoute}: \begin{cases}
\text{設定類}（\text{Custom Field/Workflow/Translation/Workspace}） & \to \text{fixtures（frappe-fixture-export 職責）} \\
\text{交易類/示範/帳號資料}（\text{Employee/Shift Assignment/User/Leave Allocation}） & \to \textbf{本 skill（fixture 載不動 docstatus 文件）} \\
\text{跨 site 傳輸} & \to \texttt{references/multi-site-provision.md}
\end{cases}$$

## Step 1：ScriptCreate — 位置律 + 版本化律

$$\text{位置律}: \text{script} \in \text{容器可見路徑（bind-mounted）};\quad \text{本專案}: \texttt{apps/\{app\}/scripts/} \;\checkmark,\; \texttt{infrastructure/} \;\text{未掛載} \to \times$$

$$\text{版本化律}: \text{script} \in \text{Git} \to \texttt{down -v} \text{ 後可全自動重建（環境可重現性 = 承接律 L6 延伸）}$$

$$\text{Chain 律}: \text{configurator} \to \text{create-site} \to \textbf{provision-data} \to \text{services} \quad (\texttt{depends\_on: service\_completed\_successfully})$$

## Step 2：冪等律（MUST）

$$\text{Idempotency}: \forall\;\text{建立操作} \to \texttt{frappe.db.exists}(\ldots) \xrightarrow{\exists} \text{skip} \mid \xrightarrow{\sim\exists} \text{create};\quad \text{重跑恆安全}$$

## Step 3：Standalone 踩坑五律

$$\text{InitLaw}: \texttt{frappe.init(site, sites\_path="/home/frappe/frappe-bench/sites")} \quad \text{（獨立腳本必填，否則 site 解析失敗）}$$

$$\text{QueueLaw}: \text{Role Profile insert} \xrightarrow{on\_update \to queue\_action \to lock} \text{DocumentLockedError} \Rightarrow \text{monkey-patch } \texttt{Document.queue\_action = lambda *a, **kw: None}$$

$$\text{SubmittedDeleteLaw}: \text{刪 Submitted 文件} = \texttt{db.set\_value(docstatus=2)} \to \texttt{db.commit()} \to \texttt{delete\_doc(force=True)}$$

$$\text{RequiredFieldLaw}: \text{Employee.date\_of\_birth 必填} \to \text{placeholder } \texttt{"1990-01-01"}\text{（同類隱性必填欄先 insert 一筆試錯）}$$

$$\text{CommitLaw}: \text{批次結尾} \texttt{frappe.db.commit()};\quad \text{中途 exception} \to \text{rollback 自然冪等（重跑即補）}$$

骨架：

```python
# apps/{app}/scripts/provision_{topic}.py
import frappe
frappe.init(site="{site}", sites_path="/home/frappe/frappe-bench/sites")
frappe.connect()
frappe.set_user("Administrator")

for row in DATA:
    if frappe.db.exists("{DocType}", {"key": row["key"]}):
        continue                      # 冪等律
    frappe.get_doc({"doctype": "{DocType}", **row}).insert(ignore_permissions=True)
frappe.db.commit()
```

## Step 4：Execute + Verify

```bash
docker compose exec backend python apps/{app}/scripts/provision_{topic}.py
# 還原性驗證（承接律實測）：
docker compose down -v && make dev-up   # → 全部資料自動重建，零手動步驟
```

---

$$\delta(\text{data-provision}) = \text{Route}(\text{設定}\to\text{fixture} \mid \text{交易/示範}\to\text{本skill}) \to \text{Script}(\text{bind-mount位置} + \text{Git版本化} + \text{冪等exists-skip}) \to \text{五律}(\text{init sites\_path/queue patch/submitted force/必填placeholder/commit}) \to \text{Verify}(\texttt{down -v}\to\texttt{up}\;\text{零手動還原})$$
