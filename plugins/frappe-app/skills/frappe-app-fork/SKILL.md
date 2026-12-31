---
name: frappe-app-fork
description: "基於現有 Frappe App 建立衍生版本：clone + Python app_name 重命名 + upstream remote 保留 + frappe-contract 重新合規。"
layer: 3
type: tool
context-cost: medium
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-app-scaffold, frappe-app-audit]
scope: domain
domain_tag: frappe
---

# Frappe App Fork（衍生版建立）
## 定義
$$\text{Fork} = \text{Git}(\text{clone, upstream}) \xrightarrow{\text{rename}} \text{app\_name}(\text{client-prefix}) \xrightarrow{\text{inherit}} \text{frappe-contract}(L1..L6) \xrightarrow{} \text{frappe-app-audit}$$
## 規則
$$R_1:\;\text{fork 非複製：僅擴欄位優先 }\text{frappe-custom-field-create}；\;∵\;\text{非侵入式優於 fork}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{fork 後 app_name }\text{帶 client-prefix、}\text{保留 upstream remote、}\text{重過 frappe-contract }\text{L1..L6}；\;∵\;\text{衍生版須可追上游且合規}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 frappe-contract；下游 frappe-app-audit；hooks.py
## Step 1：Fork 場景確認
$$\text{ForkScenario} = \begin{cases} \text{客製化核心 app} & \text{非修改 upstream，而是 fork 衍生} \\ \text{客戶專屬版本} & \text{同一 app 不同客戶有差異邏輯} \\ \text{實驗性衍生} & \text{主幹不敢改，fork 試驗} \end{cases}$$

確認 fork 理由（非複製）：若僅需擴充欄位 → 優先用 `frappe-custom-field-create`（非侵入式）。

---
## Step 2：Git Clone + Upstream 設定
$$\text{Git策略}: \text{clone}(\text{origin=upstream}) \to \text{rename origin} \to \text{add own origin} \to \text{push}$$

```bash
# Step 1：clone 原始 repo（設為 upstream）
git clone --origin upstream {original-url} {fork-dir}
cd {fork-dir}

# Step 2：建立自有 remote origin
git remote add origin {your-repo-url}

# Step 3：驗證 remote 設定
git remote -v
# upstream  {original-url} (fetch/push)
# origin    {your-repo-url} (fetch/push)

# Step 4：push 至自有 repo
git push -u origin main
```

upstream 追蹤律：保留 `upstream` remote 便於未來 cherry-pick：

```bash
# 從 upstream 取得更新（不自動 merge）
git fetch upstream
git cherry-pick {commit-hash}  # 選擇性套用 upstream 修正
```

---
## Step 3：命名律（frappe-contract L4）
$$\text{命名律}: \text{fork.app\_name} \neq \text{original.app\_name};\quad \text{加入客戶前綴}$$

修改 `hooks.py`：

```python
# 原始 app
app_name = "healthcare"
app_title = "Healthcare"

# Fork 版本（加入客戶前綴）
app_name = "acme_healthcare"      # 客戶代碼前綴
app_title = "ACME Healthcare"
app_publisher = "ACME Corp"
app_description = "Fork of Frappe Healthcare for ACME Corp"
```

同步修改 `pyproject.toml`：

```toml
[project]
name = "acme_healthcare"
version = "0.1.0"
description = "Fork of frappe/healthcare for ACME Corp"
```

---
## Step 4：frappe-contract 繼承律
$$\text{繼承律}: \text{fork} \Rightarrow \text{重新合規}(L1..L6);\quad \text{原始合規} \neq \text{fork 合規}$$

Fork 後必須重新執行 `frappe-app-audit` 確認合規：

| 律 | 檢查項目 |
|----|---------|
| L1 App存在律 | hooks.py, fixtures/, pyproject.toml 存在 |
| L2 版本律 | frappe 版本需與目標 bench 一致 |
| L3 核心保護律 | 未修改 frappe/ 核心代碼 |
| L4 命名律 | app_name 已更新（非原始名稱） |
| L5 Fixtures律 | fixtures 仍完整（必要時重新 export） |
| L6 承接律 | bench get-app 可正常安裝 |

---
## Step 5：README fork 聲明律
$$\text{README律}: \text{fork} \Rightarrow \text{README.md}(\text{來源聲明} + \text{差異說明})$$

`README.md` 加入：

```markdown
## Fork 聲明

本專案 fork 自 [{original-app}]({original-url})。

### 與原始版本的差異

- {差異說明 1}
- {差異說明 2}

### Upstream 追蹤

```bash
git fetch upstream
git log upstream/main --oneline  # 查看 upstream 更新
```

### 原始授權

{原始 app 的授權聲明}
```

---
## Step 6：Fork 後 bench 安裝驗證
```bash
# 以 fork repo 安裝至測試 bench
bench get-app {your-repo-url}
bench --site {site} install-app {fork-app-name}
bench --site {site} migrate
bench restart

# 驗證安裝
bench --site {site} list-apps  # 確認 fork app 出現
```

---

$$\delta(\text{frappe-app-fork}) = \text{確認場景}(\text{fork 必要性}) \to \text{Git}(\text{clone-upstream} \to \text{add-origin} \to \text{push}) \to \text{命名律}(app\_name=\text{client-prefix}) \to \text{frappe-app-audit}(L1..L6) \to \text{upstream追蹤}(\text{cherry-pick}) \to \text{README}(\text{fork聲明+差異})$$
