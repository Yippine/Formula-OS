# Notion Note 輸出模板

> MUST 於 note-from-notion Save 步驟中依模式選擇對應模板輸出。

## Page Mode 模板

```markdown
---
created: {now，tz＝locale.json（note_now.py）}
modified: {now，tz＝locale.json（note_now.py）}
tags: [{domain}, notion, {inferred-tags}]
source_system: notion
note_type: literature
source_url: https://notion.so/{Id}
references: []
related: []
---

# {title}

> 來源：Notion  |  建立：{created_time}  |  最後編輯：{last_edited_time}

{converted blocks}
```

## Database Mode 模板

```markdown
---
created: {now，tz＝locale.json（note_now.py）}
modified: {now，tz＝locale.json（note_now.py）}
tags: [{domain}, notion, calendar, {YYYY-MM}]
source_system: notion
note_type: literature
source_url: https://notion.so/{DB_ID}
references: []
related: []
---

# {DB title} — {YYYY}年{M}月（共 N 筆）

> 來源：Notion  |  DB：{DB_ID[:8]}...  |  同步：{now}

## {YYYY-MM-DD}（{weekday}）

  * **[{event_title}]({notion_url})**
    - {prop_name}: {prop_value}
    ...

## {YYYY-MM-DD}（{weekday}）
  ...
```

> 已存在同路徑 .md → 覆寫（本次查詢範圍完整替換）
