---
name: workflow-role-audit
description: "Workflow 角色：並行審計拓樸（Parallel）。SESE + Critic 合流產出審計報告。由 workflow-create 動態載入。"
layer: 5
blocked-by: []
blocks: []
references: [skill-audit, workflows-contract]
related: [workflow-audit]
type: role
context-cost: light
user-invocable: true
disable-model-invocation: true
scope: core
---
# Workflow Role: Audit（並行審計拓樸）
## 定義
$$\text{Audit} = \text{task-read} \to (SESE \parallel (\text{Steelman} \to Critic)) \to \text{note-create}(\text{audit-report})$$

$$\text{對抗臂}: \text{steelman}(A \to A^+) \to \text{critic}(A^+)\;\|\;\text{sese}(A)\quad(\text{先強化再攻擊，防稻草人})$$
## 規則
$$\delta(\text{workflow-role-audit}) = \begin{cases} (-t\;T) \to \text{task-read}(T) \to (SESE(>\text{sese.md}) \parallel (\text{Steelman}(>\text{steelman.md}) \to Critic(<\text{steelman.md}>\text{critic.md})))[sub] \to \text{note-create}(T/\text{references/audit-report.formula.md} < \text{sese,critic}) \\ \sim(-t\;T) \to (SESE \parallel (\text{Steelman} \to Critic)) \to \text{note-create}(\text{audit-report.formula.md}) \end{cases} + \text{PhaseReady Gate} + \text{OutputSpec}$$
## 架構
無腳本／hook；純流程 skill，呼叫 skill-audit、workflows-contract
## 流程
## Pipeline DSL 模板
$$\text{Pipeline} = \begin{cases}
(-t\;T) & \to \text{task-read}(T) \to (SESE \parallel (\text{Steelman} \to Critic))[sub] \to \text{note-create}(T/references) \\
\sim(-t\;T) & \to (SESE \parallel (\text{Steelman} \to Critic)) \to \text{note-create}(audit\text{-}report)
\end{cases}$$

```python
# task-based（-t T）
(-t T): task-read({T}):
    agent-role-sese(scope > agents/sese.md)[sub]
        & agent-role-steelman(scope > agents/steelman.md)[sub]
            -> agent-role-critic(scope < agents/steelman.md > agents/critic.md)[sub]
    -> note-create({T}/references < agents/sese.md, < agents/critic.md)

# ad-hoc（~(-t T)）
~(-t T): agent-role-sese(scope)
    & agent-role-steelman(scope) -> agent-role-critic(scope)
    -> note-create(audit-report)
```

**單一審計員版本（輕量）**：

```python
# task-based
(-t T): task-read({T}): agent-role-sese(scope) -> note-create({T}/references)

# ad-hoc
~(-t T): agent-role-sese(scope) -> note-create
```

## 適用情境
$$\text{Use When}: \begin{cases}
\text{需要品質審查} & \to \text{SESE（完整性 / 結構性）} \\
\text{需要假設攻擊} & \to \text{Critic（反駁 / 漏洞）} \\
\text{兩者並行} & \to \text{節省時間，互補角度} \\
\text{需追根因並出修正案} & \to \text{review（本 role 為其節點；review}\ne\text{audit）}
\end{cases}$$

## PhaseReady Gate
$$\text{PhaseReady}(\text{note-create}) \Leftrightarrow \forall p \in \text{本分支啟用的審計節點}:\; p.status = completed$$

$$\text{本分支啟用的審計節點}=\begin{cases}\{\text{SESE}\} & \text{單一審計員版}\\ \{\text{SESE},\text{Steelman},\text{Critic}\} & \text{並行版}\end{cases}$$

## Output Spec
```
content output:
  task-based:  tasks/{T}/references/{item-id}-audit-report.formula.md
  ad-hoc:      audit-report.formula.md

tracking files（由 task-run 管理，role MUST NOT 寫入）:
  workflows/{item-id}-audit.{def.md, md, log}
```

## Frontmatter 補充
```yaml
nodes:
  - task-read
  - agent-role-sese
  - agent-role-steelman
  - agent-role-critic
  - note-create
```

---

