---
name: skill-to-role
description: skill-to-role
desc-omitted: grammar
argument-hint: "[task-name] [skill-name]"
user-invocable: true
layer: 5
blocked-by: [skills-contract, skill-create]
blocks: []
references: []
related: [skill-create, skill-audit, agent-to-role, workflow-to-role]
type: conversion
context-cost: medium
scope: core
---
# Skill To Role
## 定義
$$\text{SkillToRole}:\;[task\text{-}name]\,[skill\text{-}name]\to\texttt{tasks/\{T\}/skills/\{name\}.def.md}+\texttt{.log}\to\texttt{.claude/skills/\{name\}/SKILL.md}$$
## 規則
$$R_1:\;\text{升級後保留原 bare 檔（def.md status}\to promoted\text{，不刪原始檔）}；\;∵\;\text{設計歷程須可追溯}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\text{無腳本／hook；純流程 skill，呼叫}\;\texttt{skill-create}(A_{1..3}\;\text{SSOT})、\texttt{skill-audit}(\text{AutoAudit})；\;\text{輸入}\;\texttt{tasks/\{T\}/skills/}\;\to\;\text{輸出}\;\texttt{.claude/skills/\{name\}/}$$
## 流程
$$\text{SkillToRole} = \text{Locate} \to \text{ReadSource} \to \text{Synthesize} \to \text{Scaffold} \to \text{DNAValidate} \to \text{AutoAudit} \to \text{Confirm}$$
## Step 1: Locate
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{T\}/skills/}$$

$$\text{Task} = \text{args}[0] \mid \text{Glob}(\texttt{.ai-core/tasks/*/skills/*.def.md}) \to \text{列出候選} \to \text{使用者選擇}$$

$$\text{Name} = \text{args}[1] \mid \text{Ask}$$

$$\sim\exists\;\texttt{.ai-core/tasks/\{T\}/skills/\{name\}.def.md} \to \text{錯誤：bare skill 不存在，請先用 skill-create bare mode 建立}$$

$$\sim\exists\;\texttt{.ai-core/tasks/\{T\}/skills/\{name\}.log} \to \text{警告：log 缺失，升級後將缺乏設計歷程背景（詢問是否繼續）}$$

$$R_2: \exists\;\texttt{.claude/skills/\{name\}/} \to \text{警告：正式 skill 已存在，詢問：覆蓋 or 取消？}$$
## Step 2: ReadSource
$$\text{ReadSource} = \text{Read}(\text{def.md}) + \text{Read}(\text{.md}) + \text{Read}(\text{.log}) \to \text{提取升級素材}$$

$$\text{從 def.md 提取}: \begin{cases}
\text{name} & \text{skill 名稱（frontmatter.name）} \\
\text{type} & \text{skill 類型（frontmatter.type or AI 推斷）} \\
\text{Mission} & \text{一句話職責 → description frontmatter + pipeline 首句} \\
\text{Input} & \text{觸發條件 + 輸入格式 → description trigger + argument-hint} \\
\text{Steps} & \text{執行邏輯 → Steps section（DSL → formula 轉譯）} \\
\text{Output} & \text{交付物格式 → Confirm section 結構}
\end{cases}$$

$$\text{從 .log 提取}: \begin{cases}
\text{設計決策} & \text{為何設計成現在這樣（填入 description 補充說明）} \\
\text{迭代歷程} & \text{def.md 修改記錄 → 理解最終定義的背景} \\
\text{未解異常} & \text{log 末段是否有 Error/Warning → 升級前必須確認已解決}
\end{cases}$$

> log 末段有未解異常 → 提示使用者確認後才繼續升級。

$$\text{從 .md 提取}: \begin{cases}
\text{測試案例} & \text{執行過測試的 input/output pair → 補充 Confirm/Output 範例} \\
\text{設計取捨} & \text{曾討論但放棄的方案 → 填入 description 或 notes 補充} \\
\text{已知限制} & \text{.md 中標記的 TODO/FIXME → 在 SKILL.md Constraints 補充說明}
\end{cases}$$
## Step 3: Synthesize

$$\text{Synthesize} = \text{ReadSource 結果} \to \text{轉譯為 formula 格式 SKILL.md 結構}$$

$$\text{DSL} \xrightarrow{\text{轉譯}} \text{formula}: \begin{cases}
\text{Steps（列表）} & \to \text{LaTeX Pipeline} + \text{Step sections} \\
\text{Mission（一句話）} & \to \text{description frontmatter} + \text{標題行} \\
\text{Constraints} & \to \text{gate 條件 or 警告 box（> ⚠️）}
\end{cases}$$

$$\text{Frontmatter 合成}: \begin{cases}
\text{name} & = \text{def.md.name} \\
\text{description} & = \text{Mission + trigger（從 Input 提取）} \\
\text{argument-hint} & = \text{Input 參數化} \\
\text{layer} & = \text{AI 推斷（參照 skill-create TypeSelect 層級規範）} \\
\text{type} & = \text{def.md.type or AI 推斷（crud / role / conversion / contract / tool）} \\
\text{user-invocable} & = \text{*-role-* 命名 → true；純內部呼叫工具 → false；其他視用途決定} \\
\text{blocked-by} & = \text{def.md 或 log 中提及的前置依賴；空則 []} \\
\text{blocks} & = \text{[]（無強制；視需求填入）} \\
\text{references} & = \text{[]（無強制；視需求填入）} \\
\text{related} & = \text{[]（AI 按需填入相關 skills）}
\end{cases}$$

$$\delta(\text{name}) = \text{一行傳播公式（對稱 AI Core δ 律）}$$

> Synthesize 輸出直接寫入 Scaffold，非獨立步驟輸出。

## Step 4: Scaffold

```bash
mkdir -p ".claude/skills/{name}"
```

寫入 `.claude/skills/{name}/SKILL.md`（Synthesize 結果）。

$$\text{Scaffold 後自動}: \text{Edit}(\texttt{.ai-core/tasks/\{T\}/skills/\{name\}.def.md},\; status \to promoted)$$

> 若需要 references/ 子目錄（formula 規範文件），視 Synthesize 結果按需建立。

## Step 5: DNAValidate

$$R_3: \text{DNAValidate}(s) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \to \begin{cases} \text{Pass} & \to \text{AutoAudit} \\ \text{Fail} & \to \text{指出違反項} + \text{重寫對應部分} \end{cases}$$

> A1–A4 定義見 skill-create Step 9（SSOT 原點；blocked-by 確保已載入）

$$A_4: \exists\; \delta(\text{name}) \text{（可寫出一行 subagent 傳播公式）}$$

## Step 6: AutoAudit

$$\text{DNAValidate Pass} \to \textbf{自動執行}\;\text{skill-audit}(\text{name}) \to \text{AuditReport}$$

$$\text{AuditIssues} \neq \emptyset \to \text{列出違反項} + \text{OfferFix} \to \text{使用者確認後修正}$$

> AutoAudit 結果內嵌於 Confirm，不需使用者手動觸發。

## Step 7: Confirm

```
✅ Skill promoted: {name}
Source: tasks/{T}/skills/{name}.def.md + .md + .log
Target: .claude/skills/{name}/SKILL.md
Layer:  {layer}
Type:   {type}
Audit:  {Score}/6  {✅/⚠️/❌}
{若有問題：列出違反項 + inline 修正建議}

→ bare skill 保留於 tasks/{T}/skills/（升級後不刪除原始檔）
→ def.md: status → promoted ✅（Scaffold 已自動更新）
```

---

$$\delta(\text{skill-to-role}) = \text{Locate}(\text{def.md + log}) \to \text{ReadSource} \to \text{Synthesize}(\text{DSL} \to \text{formula}) \to \text{Scaffold} \to \text{DNAValidate} \to \text{skill-audit}(\text{auto}) \to \text{Confirm}$$
