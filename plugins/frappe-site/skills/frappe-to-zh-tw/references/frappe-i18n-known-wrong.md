# Frappe zh-TW 已知錯譯修正清單（KNOWN_WRONG_MAP）

> **用途**：這些字串已存在於 CSV，但翻譯本身不正確（非缺漏）。
> 發現新錯譯時追加至此表，並在 `make i18n` 流程中修正。
> **此檔案是 SSOT**，勿在 SKILL.md 重複維護。

---

## 已確認錯譯

| 英文 key | 錯誤翻譯 | 正確翻譯 | CSV 位置 | 發現時間 | 根因 |
|---|---|---|---|---|---|
| `From Date` | 從日期 | 起始日期 | frappe/zh-TW.csv | 2026-06-01 | OpenCC 直譯，台灣慣用語應為起始日期 |
| `Switch To Desk` | 切換到台 | 切換至後台 | frappe/zh-TW.csv | 2026-06-02 | OpenCC 誤切詞，「到台」非台灣慣用語 |

---

## 修正方式（Python bytes 精確替換）

```python
# frappe/zh-TW.csv：From Date
FRAPPE_CSV = "apps/demo_app/translations/frappe/zh-TW.csv"
with open(FRAPPE_CSV, 'rb') as f: raw = f.read()
raw = raw.replace(
    b'From Date,\xe5\xbe\x9e\xe6\x97\xa5\xe6\x9c\x9f',   # 從日期
    b'From Date,\xe8\xb5\xb7\xe5\xa7\x8b\xe6\x97\xa5\xe6\x9c\x9f'  # 起始日期
)
# Switch To Desk
raw = raw.replace(
    'Switch To Desk,切換到台'.encode('utf-8'),
    'Switch To Desk,切換至後台'.encode('utf-8')
)
with open(FRAPPE_CSV, 'wb') as f: f.write(raw)
```

---

## 追加規則

新發現錯譯時：
1. 在本表追加一行（含根因說明）
2. 修正 CSV（上方 Python snippet 模式）
3. 執行 `make i18n`

---

## 相關陷阱

- OpenCC s2twp 對「從 X」的直譯傾向過於字面，需手動驗證語感
- `TERM_MAP`（在 `fix_zhtw_terms.py`）是系統性詞彙替換，優先加 TERM_MAP；只有單一 key 的錯譯才加此表
