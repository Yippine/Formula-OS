# note-from-pdf 輸出範本

> SKILL.md Step 5／Step 6 StrongRef 指向本檔。

## §Digest（`{C}/references/{stem}.digest.md`）

```markdown
---
created: {PDF metadata created_date | stat Modify | today，ISO 8601，tz＝locale.json（note_now.py）}
modified: {today ISO 8601，tz＝locale.json（note_now.py）}
tags: [{domain}, {inferred-topic-tags}]
source_system: pdf
note_type: literature
related: [[references/{stem}.md]], [[resources/{stem}.pdf]]
---

# {Title}（digest）

> 來源：{original_pdf_filename}  |  {pages} 頁  |  作者：{author | 不詳}  |  逐字孿生：[[references/{stem}.md]]

{structured summary｜分型／章節重點——僅此檔允許摘要}
```

## §Confirm

```
✅ PDF digest

Twin:     .ai-core/{C}/references/{stem}.md（note-import）
Resource: .ai-core/{C}/resources/{stem}.pdf（note-import）
Digest:   .ai-core/{C}/references/{stem}.digest.md
Pages:    {N}  |  PDF 判型: image {a}／hybrid {b}／text {c}  |  OCR: {engines | 未啟用}  |  Type: {note_type}
Route:    A {頁數}／B {頁數}（VisionPass: sonnet {done}/{B}，VisionPageGate min_recall {x}）
```
