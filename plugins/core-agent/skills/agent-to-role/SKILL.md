---
name: agent-to-role
description: agent-to-role
desc-omitted: grammar
argument-hint: "[task-name] [agent-name]"
user-invocable: true
layer: 5
blocked-by: [agents-contract, agent-create, skill-create]
blocks: []
references: []
related: [agent-create, agent-audit, skill-audit, skill-to-role, workflow-to-role]
type: conversion
context-cost: medium
scope: core
---

# Agent To Role
## 定義
$$\text{AgentToRole} = \text{Locate} \to \text{ReadSource} \to \text{Synthesize} \to \text{Scaffold} \to \text{DNAValidate} \to \text{AutoAudit} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{bare agent def.md }\text{不存在即報錯；升格 skill }\text{名不含 item-id}；\;∵\;\text{來源須可溯，名稱須乾淨}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{Scaffold 後須 DNAValidate }\text{與 AutoAudit}；\;∵\;\text{role 骨架須合 formula-contract}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；讀 .ai-core/tasks/*/agents/*.def.md，產 agent-role skill；契約 agents-contract、formula-contract
## Step 1: Locate
$$\text{Task} = \text{args}[0] \mid \text{Glob}(\texttt{.ai-core/tasks/*/agents/*.def.md}) \to \text{列出候選（}upgrade\_candidate: true\;\text{優先置頂）} \to \text{使用者選擇}$$

$$\text{Name} = \text{args}[1] \mid \text{Ask} \quad \text{（def.md 檔名} = \texttt{\{item-id\}\_\{name\}.def.md}\text{，name = 去 item-id 前綴——升格 skill 名禁含 item-id）}$$

$$\sim\exists\;\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{name\}.def.md} \to \text{錯誤：bare agent def.md 不存在}$$

$$\text{PromotionGate 檢核（task-run IterationLaw）}: \sim(\text{連續} \geq 2\;\texttt{user-verdict}{=}satisfied \wedge \text{版本穩定}) \to \text{警告未達升格門檻 + 續問（使用者主權可續行）}$$

$$\text{FileScan}: \begin{cases}
\sim\exists\;\texttt{\{item-id\}\_r*\_\{name\}*.md} & \to \text{警告：輪次公式檔缺失，Synthesize 僅基於 def.md + log（存在則取末輪）} \\
\sim\exists\;\texttt{\{item-id\}\_\{name\}.log} & \to \text{警告：log 缺失，升級後設計歷程不可追溯}
\end{cases}$$

$$\exists\;\texttt{.claude/skills/agent-role-\{name\}/} \to \text{警告：已存在，詢問：覆蓋 or 取消？}$$
## Step 2: ReadSource（三檔）
$$\text{ReadSource} = \text{Read}(\text{def.md} + \text{.md} + \text{.log}) \to \text{提取升級素材}$$

$$\text{從 def.md 提取}: \begin{cases}
\text{Mission} & \to \text{description frontmatter + 標題行} \\
\text{Input} & \to \text{argument-hint + ScopeResolve 觸發條件} \\
\text{Logic} & \to \text{執行步驟（DSL → formula 轉譯）} \\
\text{Output} & \to \text{輸出路徑聲明（A3 合規：agents/\{name\}.md）} \\
\text{Constraints} & \to \text{gate 條件 or 邊界警告}
\end{cases}$$

$$\text{從 .md 提取}: \text{執行輸出樣本} \to \text{理解 Logic 實際展開形式，輔助 Synthesize 品質}$$

$$\text{從 .log 提取}: \begin{cases}
\text{設計決策} & \to \text{description 背景說明} \\
\text{迭代歷程} & \to \text{理解最終 def.md 的演化脈絡} \\
\text{未解異常} & \to \text{log 末段有 Error/Warning → 警告後詢問是否繼續}
\end{cases}$$
## Step 3: Synthesize
$$\text{DSL} \xrightarrow{\text{轉譯}} \text{formula}: \begin{cases}
\text{Logic（步驟序列）} & \to \text{Pipeline Formula} + \text{Step sections}（OTA 循環律，見 formula-contract） \\
\text{Mission + Constraints} & \to \text{Trigger + Boundary sections}（role 型 SKILL.md 必要段落） \\
\text{Output 路徑} & \to A_3\;\text{合規：明確聲明「寫入: agents/\{name\}.md」}（{\sim}T\text{ ad-hoc 路徑由 agents-contract Ad-hoc Mode律 覆蓋）}
\end{cases}$$

$$\text{Frontmatter}: \begin{cases}
name & = agent\text{-}role\text{-}\{name\} \\
description & = \text{Mission}（一句話 + trigger 詞）\\
layer & = 5 \\
type & = role \\
user\text{-}invocable & = true \\
blocked\text{-}by & = [agents\text{-}contract] \\
blocks & = [] \\
references & = [agents\text{-}contract] \\
related & = []\;\text{（AI 按需填入，如 task-run、相關 workflow-role-*）}
\end{cases}$$

$$A_2(\text{StatusWriteObligation 聲明律}): \text{Synthesize MUST 插入：}$$
```
$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$
$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$
```

> 缺少 StatusWriteObligation = agent-audit A2 直接 Fail。Synthesize 步驟必須主動插入。

$$\delta(\text{agent-role-}\{name\}) = \text{一行角色摘要公式（A5 合規）}$$
## Step 4: Scaffold
```bash
mkdir -p ".claude/skills/agent-role-{name}"
```

寫入 `.claude/skills/agent-role-{name}/SKILL.md`（Synthesize 結果）。

$$\text{Scaffold 後自動}: \text{Edit}(\texttt{.ai-core/tasks/\{T\}/agents/\{name\}.def.md},\; status \to promoted)$$
## Step 5: DNAValidate
$$\text{DNAValidate}(s) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \to \begin{cases} \text{Pass} & \to \text{AutoAudit} \\ \text{Fail} & \to \text{指出違反項} + \text{重寫} \end{cases}$$

> A1–A4 定義見 skill-create Step 9（SSOT 原點；blocked-by 確保已載入）

$$A_4: \exists\; \delta(\text{agent-role-}\{name\}) \text{（可寫出一行傳播公式）}$$
## Step 6: AutoAudit
$$\text{DNAValidate Pass} \to \textbf{自動執行}\;\text{skill-audit}(\text{agent-role-}\{name\}) \to \textbf{自動執行}\;\text{agent-audit}(\{name\})$$

$$\text{AuditIssues} \neq \emptyset \to \text{列出違反項} + \text{OfferFix}$$
## Step 7: Confirm
```
✅ Agent promoted: {name}
Source: tasks/{T}/agents/{name}.def.md + .md + .log
Target: .claude/skills/agent-role-{name}/SKILL.md
Audit:  skill-audit {score}/6  agent-audit {score}/6  {✅/⚠️/❌}

→ bare agent 保留於 tasks/{T}/agents/（不刪除原始三檔）
→ def.md: status → promoted ✅（Scaffold 已自動更新）
```

---

$$\delta(\text{agent-to-role}) = \text{Locate}(\text{三檔}) \to \text{ReadSource}(\text{def+md+log}) \to \text{Synthesize}(\text{DSL} \to \text{formula} + \text{StatusWriteObligation MUST}) \to \text{Scaffold} \to \text{DNAValidate} \to \text{skill-audit} + \text{agent-audit}(\text{auto}) \to \text{Confirm}$$
