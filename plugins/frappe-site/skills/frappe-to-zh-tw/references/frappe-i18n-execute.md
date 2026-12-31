# frappe-to-zh-tw — Execute & Persist 指令參考

## Step 4: Execute

### Layer A — CSV + .mo stub

```bash
docker exec {container} bash {ScriptDir}/setup_i18n.sh
```

### Layer B — DB Translation fixture

`bench install-app` 時自動匯入，無需手動執行。  
新增 context-keyed 翻譯後，手動匯出 fixture：

```bash
docker exec {container} bench --site {site} export-fixtures --app {custom_app}
```

### Layer C — Workspace Sidebar

⚠️ MUST 用 Python，禁用 `bench mariadb`（WSL2 有 charset bug）

```bash
# MUST 先建立 logs 目錄
docker exec {container} mkdir -p /home/frappe/frappe-bench/sites/{site}/logs

docker exec {container} bash -lc \
  'source env/bin/activate && cd /home/frappe/frappe-bench && \
   python apps/{custom_app}/scripts/sidebar_zh_tw.py'
```

### Link 欄位（條件）

當 DocType 有 title_field 且下拉顯示兩行時，見選擇律：  
→ `references/frappe-link-field-zh-bug.md`

---

## Step 5: Persist

### Layer A — Volume mount

⚠️ WSL2 MUST 目錄掛載，file-level bind 因 inode 替換崩潰。

```yaml
- ./apps/{custom_app}/translations/{app}:/home/frappe/frappe-bench/apps/{app}/{app}/translations
```

### Layer B — hooks.py + fixture

```python
fixtures = [..., {"doctype": "Translation", "filters": [["language", "=", "zh-TW"]]}]
```

持久性：`bench install-app` 自動匯入 → `make down/up` ✅；`make clean` → 需重跑 `make export-i18n + i18n`

### Layer C — Makefile 整合（冪等）

```makefile
sidebar-zh:
	docker exec $(CONTAINER) mkdir -p /home/frappe/frappe-bench/sites/$(SITE)/logs
	docker exec $(CONTAINER) bash -lc \
	  'source /home/frappe/frappe-bench/env/bin/activate && \
	   cd /home/frappe/frappe-bench && \
	   python apps/$(APP)/scripts/sidebar_zh_tw.py'

i18n: setup-i18n sidebar-zh
	$(REDIS_DEL_TRANS)
	$(REDIS_DEL_LANG)
```

持久性：`make down/up` ✅（腳本 git 版控）；`make down -v` → 需重跑 `make i18n`
