# Agent def.md Templates

> SSOT for `agent-create` Step 3 (role path) and Step 5 (bare path) def.md scaffold.
> AI MUST use these templates verbatim when creating def.md files.

---

## bare 模式 def.md

```markdown
---
role: {name}
type: bare
task: {task-name}
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: false
status: draft
---

# {name} Agent Definition（Bare）

## Mission
{AgentDSLGen 生成 | opt-out: 空白}

## Input
{AgentDSLGen 生成 | opt-out: 空白}

## Logic
{AgentDSLGen 生成 | opt-out: 空白}

## Output
{AgentDSLGen 生成 | opt-out: 空白}
```

---

## role-import 模式 def.md（formula-to-dsl 填入 DSL）

```markdown
---
role: {name}
type: role-import
source_role: agent-role-{name}
task: {task-name}
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: false
status: draft
---

# {name} Agent Definition（Role-Import）

{formula-to-dsl(agent-role-{name} SKILL.md content) 生成的 DSL | opt-out: 空白}
```

> formula-to-dsl 呼叫：傳入 RoleLoad 讀取的 SKILL.md 完整文字，entity_type=agent，calling_task={task-name}，target_name={name}。
