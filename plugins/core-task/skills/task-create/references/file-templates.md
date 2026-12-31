# task-create 範本（逐字自 SKILL.md 抽出）

## FileInit：TASKLIST.json 與 TASK.md 範本

**TASKLIST.json**：
```json
{
  "task_name": "{name}",
  "status": "pending",
  "current_index": 0,
  "total_count": 0,
  "created": "{today}",
  "modified": "{today}",
  "items": []
}
```

**TASK.md**（formula 格式，tasks-contract 17-field frontmatter）：
```markdown
---
task_name: {name}
title: "{title}"
persona: {ray | hub-{名} | fos}  # PersonaTagLaw：使用者本人內容＝ray；AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current）
status: pending
priority: null
created: {today}
modified: {today}
parent: {parent | null}
origin: manual
blocked_by: []
follows_from: null
references: []
deliverable: ""
event: null
agents: []
workflows: []
related: []
---

# {Name}

$$\text{Task} = \text{BusinessIncrement} \to \text{PlanningAgent} \to \text{ExecutionAgent} \to \text{Delivery}$$

## 業務增量描述

$$\text{Problem} = \text{現狀缺口} + \text{建立此 task 的判準}$$
{待填寫}

## 目標

{待填寫}

## 交付物

{待填寫}
```

## Confirm 輸出範本

```
✅ Task created

Path:   .ai-core/tasks/{name}/
Files:  TASKLIST.json + TASK.md
Parent: {parent | "—（無）"}
Items:  {N} seeded | "—（空，使用 /task-update item add 補填）"
Fields: {filled fields | "—"}

→ 編輯 TASK.md 填入業務描述與目標
→ 使用 agent-role-planning 開始規劃
→ agents/ + workflows/ + references/ 按需建立（有檔案時自動產生）
```
