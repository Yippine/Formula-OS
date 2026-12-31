---
name: workflow-to-role
description: workflow-to-role
desc-omitted: grammar
argument-hint: "[task-name] [workflow-name]"
user-invocable: true
layer: 5
blocked-by: [workflows-contract, workflow-create, skill-create]
blocks: []
references: []
related: [workflow-create, workflow-audit, skill-audit, skill-to-role, agent-to-role]
type: conversion
context-cost: medium
scope: core
---
# Workflow To Role
## 定義
$$\text{WorkflowToRole} = \text{Locate} \to \text{ReadSource} \to \text{Synthesize} \to \text{Scaffold} \to \text{DNAValidate} \to \text{AutoAudit} \to \text{Confirm}$$
## 規則
$$\text{PromotionGate 檢核（task-run IterationLaw）}: \sim(\text{連續} \geq 2\;\texttt{user-verdict}{=}satisfied \wedge \text{版本穩定}) \to \text{警告未達升格門檻 + 續問（使用者主權可續行）}$$
$$\text{A2 合規律}: \text{Synthesize MUST 確保 Pipeline} \supseteq \begin{cases} (-t\;T)\;\text{task-based 分支} \\ \sim(-t\;T)\;\text{ad-hoc 分支 or 例外說明} \end{cases}$$
## 架構
無腳本／hook；純流程 skill
## Step 1: Locate
$$\text{Task} = \text{args}[0] \mid \text{Glob}(\texttt{.ai-core/tasks/*/workflows/*.def.md}) \to \text{列出候選（}upgrade\_candidate: true\;\text{優先置頂）} \to \text{使用者選擇}$$

$$\text{Name} = \text{args}[1] \mid \text{Ask} \quad \text{（def.md 檔名} = \texttt{\{item-id\}\_\{name\}.def.md}\text{，name = 去 item-id 前綴——升格 skill 名禁含 item-id）}$$

$$\sim\exists\;\texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_\{name\}.def.md} \to \text{錯誤：bare workflow def.md 不存在}$$

$$\text{FileScan}: \begin{cases}
\sim\exists\;\texttt{\{item-id\}\_r*\_\{name\}*.md} & \to \text{警告：輪次公式檔缺失，Synthesize 僅基於 def.md + log（存在則取末輪）} \\
\sim\exists\;\texttt{\{item-id\}\_\{name\}.log} & \to \text{警告：log 缺失，升級後 DSL 設計歷程不可追溯}
\end{cases}$$

$$\exists\;\texttt{.claude/skills/workflow-role-\{name\}/} \to \text{警告：已存在，詢問：覆蓋 or 取消？}$$

## Step 2: ReadSource（三檔）
$$\text{ReadSource} = \text{Read}(\text{def.md} + \text{.md} + \text{.log}) \to \text{提取升級素材}$$

$$\text{從 def.md 提取}: \begin{cases}
\text{Pipeline DSL} & \to \text{轉譯為 formula Pipeline（LaTeX 公式 + Step sections；DSL 僅保留於 bare def.md）} \\
\text{role/nodes} & \to \text{workflow-role-* frontmatter nodes 欄位} \\
\text{trigger} & \to \text{description trigger 詞 + frontmatter trigger} \\
\text{completion\_gate} & \to \text{frontmatter completion\_gate}
\end{cases}$$

$$\text{從 .md 提取}: \text{既有執行結果} \to \text{理解 Pipeline 實際展開形式，輔助 DSLGen 品質確認}$$

$$\text{從 .log 提取}: \begin{cases}
\text{DSL 迭代記錄} & \to \text{理解最終 def.md DSL 的演化決策} \\
\text{未解異常} & \to \text{log 末段有 Error/Warning → 警告後詢問是否繼續}
\end{cases}$$

## Step 3: Synthesize
$$\text{Synthesize}: \text{Bare def.md（DSL）} \xrightarrow{\text{升格}} \text{正式 workflow-role-* SKILL.md}$$

$$\text{workflow-role-* 正式結構}: \begin{cases}
\text{Mission} & \text{一句話（Role + Scope）} \\
\text{Pipeline Formula} & \text{LaTeX Pipeline + Step sections，含 (-t T) / }{\sim}\text{(-t T) 條件式分支（A2 合規）} \\
\text{對應 Frontmatter} & \{type, nodes, trigger, completion\_gate\} \\
\text{task-run 整合} & \text{聲明 task-run 消費 trigger/completion\_gate}
\end{cases}$$

$$\text{Frontmatter}: \begin{cases}
name & = workflow\text{-}role\text{-}\{name\} \\
description & = \text{Mission + trigger 詞（從 def.md + log 提取）} \\
layer & = 5 \\
type & = role \\
user\text{-}invocable & = true \\
blocked\text{-}by & = [workflows\text{-}contract] \\
blocks & = [] \\
references & = [workflows\text{-}contract] \\
related & = [] \text{（AI 按需填入，如 task-run、相關 agent-role-*）}
\end{cases}$$

$$\delta(\text{workflow-role-}\{name\}) = \text{一行 Pipeline 拓樸摘要（A5 合規）}$$

## Step 4: Scaffold
```bash
mkdir -p ".claude/skills/workflow-role-{name}"
```

寫入 `.claude/skills/workflow-role-{name}/SKILL.md`（Synthesize 結果）。

$$\text{Scaffold 後自動}: \text{Edit}(\texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.def.md},\; status \to promoted)$$

## Step 5: DNAValidate
$$\text{DNAValidate}(s) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \to \begin{cases} \text{Pass} & \to \text{AutoAudit} \\ \text{Fail} & \to \text{指出違反項} + \text{重寫} \end{cases}$$

> A1–A4 定義見 skill-create Step 9（SSOT 原點；blocked-by 確保已載入）

$$A_4: \exists\; \delta(\text{workflow-role-}\{name\}) \text{（可寫出一行傳播公式）}$$

## Step 6: AutoAudit
$$\text{DNAValidate Pass} \to \textbf{自動執行}\;\text{skill-audit}(\text{workflow-role-}\{name\}) \to \textbf{自動執行}\;\text{workflow-audit}(\{name\})$$

$$\text{AuditIssues} \neq \emptyset \to \text{列出違反項} + \text{OfferFix}$$

## Step 7: Confirm
```
✅ Workflow promoted: {name}
Source: tasks/{T}/workflows/{name}.def.md + .md + .log
Target: .claude/skills/workflow-role-{name}/SKILL.md
Audit:  skill-audit {score}/6  workflow-audit {score}/7  {✅/⚠️/❌}

→ bare workflow 保留於 tasks/{T}/workflows/（不刪除原始三檔）
→ def.md: status → promoted ✅（Scaffold 已自動更新）
```

---

$$\delta(\text{workflow-to-role}) = \text{Locate}(\text{三檔}) \to \text{ReadSource}(\text{def+md+log}) \to \text{Synthesize}(\text{DSL} \xrightarrow{\text{升格}} \text{role SKILL.md} + A2\;\text{合規律}) \to \text{Scaffold} \to \text{DNAValidate} \to \text{skill-audit} + \text{workflow-audit}(\text{auto}) \to \text{Confirm}$$

