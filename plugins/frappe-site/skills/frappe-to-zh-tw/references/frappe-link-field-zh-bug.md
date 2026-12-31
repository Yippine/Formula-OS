# Link 欄位下拉重複 Bug — 選擇律

## 症狀

Link 欄位搜尋下拉顯示兩行相同中文（primary + secondary 皆為翻譯後中文）。

## 根因（translated_doctype=1 已知 bug）

```
search.py build_for_autosuggest()
  → translated_doctype=True → to_string() 翻譯 description
  → d.description = "已翻譯中文"（d.value 仍為英文原始）
  → link.js: d.value !== d.description → TRUE 永遠成立
  → 強制顯示 secondary → 兩行相同中文重複
```

**⚠️ MUST NOT** 對有 `title_field` 的 DocType 使用 `translated_doctype=1`。

## 選擇律

| 情況 | 修法 |
|------|------|
| `name ≈ title_field`（同語意） | `show_title_field_in_link` + 更新 title_field 為中文 |
| `name` 獨立於顯示（代碼型） | `translated_doctype`（Country, UOM, Currency 等） |

## 正確修法（name 有 title_field 的 DocType）

```python
# Step 1：Property Setter（持久化為 fixture）
{"doc_type": "YourDocType", "property": "show_title_field_in_link", "value": "1"}

# Step 2：直接更新各 record 的 title_field 為中文
frappe.db.set_value('YourDocType', 'English Name', 'title_field_col', '中文名稱')

# Step 3：匯出 fixture → bench install-app 自動持久化
bench --site {site} export-fixtures --app {custom_app}
frappe.db.commit()
```

結果 UX：主行顯示中文 title_field，副行顯示英文 name 作識別碼，符合預期雙行語意。

## 持久化

```python
# hooks.py fixtures 加入 Property Setter
fixtures = [..., {"doctype": "Property Setter", "filters": [["doc_type", "=", "YourDocType"]]}]
```

持久性：`bench install-app` 自動套用 → `make down/up` ✅；title_field 中文值存於 DB，volume 不影響。
