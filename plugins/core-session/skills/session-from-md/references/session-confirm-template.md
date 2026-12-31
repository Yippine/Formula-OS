---
name: session-confirm-template
description: session-from-md Step 9 Confirm 輸出模板，定義欄位順序與格式
type: template
---

# Session Confirm Output Template

```
✅ Session imported from md

Session ID:  {session-id}
Path:        .ai-core/sessions/{session-id}/
Title:       {FormalTitle}
Tags:        {tags}
Turns:       {|Turns[]|}  ({N_pending} 個尚未執行)
AI turns:    {N} 補齊  │  {M} 跳過（已有內容）  │  {P} pending（略過）  │  {E} 無對應（placeholder）
Concluded:   {true | false}
Related:     {Targets 列表 | "—（無關聯實體）"}
Mode:        {raw | punctuated}
Source:      {SourcePath}
```
