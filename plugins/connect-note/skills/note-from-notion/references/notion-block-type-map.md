# Notion Block Type → Markdown 對照表

> MUST 於 note-from-notion Page mode Convert 步驟中依此表執行 Block→MD 轉換。

| Block Type | Markdown 輸出 |
|---|---|
| `heading_1` | `# ` |
| `heading_2` | `## ` |
| `heading_3` | `### ` |
| `paragraph` | 純文字（保留 rich_text 格式） |
| `bulleted_list_item` | `- ` |
| `numbered_list_item` | `1. ` |
| `to_do` (unchecked) | `- [ ] ` |
| `to_do` (checked) | `- [x] ` |
| `code` | ` ```{language} ``` ` |
| `quote` | `> ` |
| `callout` | `> 📌 ` |
| `table` | Markdown table |
| `image` | `![]({url})` （外部 URL，不下載） |
| `child_page` | `[[{child_page_title}]]` （不遞迴 fetch） |
