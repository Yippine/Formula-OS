# Workflow def.md Templates

> SSOT for `workflow-create` Step 6 def.md scaffold（bare 模式 + role 模式）。
> AI MUST use these templates verbatim when creating def.md files.

---

## bare 模式 def.md

```markdown
---
name: {name}
type: bare
task: {task-name}
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: false
status: draft
---

# {name} Workflow Definition（Bare）

**職責**：{ContextRead 推導的 workflow 目標 | opt-out: 空白}

## Pipeline DSL

    ```python
    {DSLGen 生成的 Pipeline | opt-out: 空白}
    ```

## Constraints
{可選}
```

---

## role-import 模式 def.md（formula-to-dsl 填入 DSL）

```markdown
---
name: {name}
type: role-import
source_role: workflow-role-{role}
task: {task-name}
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: false
status: draft
---

# {name} Workflow Definition（Role-Import）

{formula-to-dsl(workflow-role-{role} SKILL.md content) 生成的 DSL | opt-out: 空白}
```

> formula-to-dsl 呼叫：傳入 RoleLoad 讀取的 SKILL.md 完整文字，entity_type=workflow，calling_task={task-name}，target_name={name}。生成的 def_text 寫入此檔 body。
