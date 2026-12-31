# session-create 範本（逐字自 SKILL.md 抽出）

## Scaffold：SESSION.md 與 SESSIONLIST.json 範本

**SESSION.md**（實體 schema）：

```yaml
---
session_id: "{session-id}"
created: "{ISO 8601 +08:00}"
modified: "{ISO 8601 +08:00}"
status: active
persona: "{建卡窗人格：hub-{名} | fos | ray}"  # PersonaTagLaw；與卡歸屬中心不同義
title: "{AI-generated}"
tags: ["{tag1}", "{tag2}"]
turn_count: 0
project: ""
task: ""
parent: {null | "{parent-session-id}"}
children: []
merge_from: []
claude_session_ids: ["{ccs-id}"]
develop_ccs: null
discuss_ccs: []
references: []
related: []
---

# {title}

> Session 建立於 {created}，記錄對話主題：{title}
```

**SESSIONLIST.json**（T1 turn 索引）：

```json
{
  "session_id": "{session-id}",
  "generated_at": "{ISO 8601 +08:00}",
  "turn_count": 0,
  "turns": []
}
```

## Confirm 輸出範本

```
✅ Session created

Session ID:  {session-id}
Path:        .ai-core/sessions/{session-id}/
Title:       {title}
Tags:        {tags}
Parent:      {parent | "—"}
綁定 CC session：{ccs-id}
卡片：{已登卡 {repo}/{卡名} | 已補綁 {卡名}}

→ 歷史內容要一併帶入 → session-from-current
→ 開自動同步 → /session-mode on
→ 使用 session-link 關聯 project / task
```
