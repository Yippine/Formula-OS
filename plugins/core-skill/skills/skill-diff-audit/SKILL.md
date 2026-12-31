---
name: skill-diff-audit
description: "排查 agent 自動修改的 skills：偵測 git diff → DNA律審計 → Gate(Y) → 執行修正。"
argument-hint: "[skill-name...]"
user-invocable: true
layer: 4
type: tool
context-cost: medium
blocked-by: [skill-audit]
blocks: []
references: []
related: [skill-update]
scope: core
---
# Skill Diff Audit
## 定義
$$\text{SkillDiffAudit}:\;[skill\text{-}name\ldots]\to\texttt{git diff}\to\text{DNA 律審計}\xrightarrow{Gate(Y)}\text{Keep}\mid\text{Refactor}\mid\text{Remove}$$
## 規則
$$R_1:\;\text{Execute}\;\text{僅在使用者確認 Y 後批次執行}；\;∵\;\text{異動出自 agent 自動修改，刪改不可無人覆核}；\;\text{執行者}=\text{Gate(Y) 自律}$$
## 架構
$$A:\;\text{無腳本／hook；純流程 skill，呼叫}\;\texttt{git diff}、\texttt{skill-audit}(DNA律)、\texttt{skill-update}(auto\;re\text{-}audit)$$
## 流程
$$\text{SkillDiffAudit}(S^*?) = \text{Detect} \to \text{Read}_{all} \to \text{Analyze} \to \text{Report} \xrightarrow{\text{Gate(Y)}} \text{Execute}$$
## Step 1: Detect
$$\text{Detect}(S^*?) = \begin{cases}
\sim\!S & \to \texttt{git status + git diff --name-only HEAD} \to \text{filter}(\texttt{.claude/skills/**}) \to \text{ChangedSet} \\
S_1 \ldots S_n & \to \text{resolve}(\texttt{.claude/skills/}\{S_i\}\texttt{/}) \to \text{ChangedSet}
\end{cases}$$

$$\text{ChangedSet} = \{f_{modified}\} \cup \{f_{new/untracked}\} \cup \{f_{deleted}\} \quad f \in \texttt{.claude/skills/**}$$
## Step 2: Read
$$\forall\, \text{skill} \in \text{ChangedSet}: \text{git diff HEAD -- SKILL.md} + \text{Read}(\texttt{SKILL.md}) + \text{List+Read}(\texttt{references/*})$$
## Step 3: Analyze

$$R_3: \text{Analyze}(f) = \begin{cases}
f = \texttt{SKILL.md}_{modified} & \to \text{skill-audit DNA律} + \text{RedundancyCheck}(\text{新增內容} \cap \text{現有規則} \neq \varnothing?) \\
f_{new} \in \texttt{references/} & \to \text{NecessityCheck}(f) \\
f = \texttt{SKILL.md}_{new} & \to \text{skill-audit DNA律} + \text{ScopeCheck}(\text{應建全域 skill?}) \\
f_{deleted} & \to \text{列入報告，不自動恢復}
\end{cases}$$

$$R_2: \text{NecessityCheck}(f) = \begin{cases}
\text{formula-dense} \wedge \sim\!\text{instance-specific} & \to Keep \\
\text{NL-heavy} \vee \text{instance-specific} & \to Remove \\
\text{有效內容} \wedge \text{格式違規} & \to Refactor \to \text{提出 formula 重構方案}
\end{cases}$$

## Step 4: Report

$$\text{Report} = \forall\, \text{skill} \in \text{ChangedSet}: \text{Section}(\text{skill-name}) \to \text{Table}(\text{異動} \times \text{類型} \times \text{判斷} \times \text{理由}) \to \text{ActionPlan}$$

```
## {skill-name}
| 異動路徑 | 類型 | 判斷 | 理由 |
|---------|------|------|------|
| SKILL.md +Section | modified | Refactor→formula | ... |
| references/x.md   | new      | Remove           | ... |
```

$$\text{ActionPlan} = \{(\text{path},\; action) \mid action \in \{Keep,\; Refactor,\; Remove\}\}$$

## Step 5: Gate(Y)

$$\text{Gate} \to \text{等待使用者確認 Y 後批次執行 ActionPlan}$$

## Step 6: Execute

$$\text{Execute}(\text{ActionPlan}) = \begin{cases}
Refactor & \to \text{Edit}(\texttt{SKILL.md}) \to \text{skill-update auto re-audit} \\
Remove & \to \text{Delete}(f) \mid \text{Edit}(\texttt{SKILL.md},\; \text{移除段落}) \\
Keep & \to \text{no-op}
\end{cases}$$

$$\text{Post}: \texttt{git diff .claude/skills/} \to \text{Confirm（最終變更摘要）}$$

---

$$\delta(\text{skill-diff-audit}) = \text{Detect}(\sim\!S \Rightarrow git\text{-}diff \mid S_n \Rightarrow resolve) \to \text{Read}_{all} \to \text{Analyze}(\text{DNA} + \text{NecessityCheck}) \to \text{Report}(\text{Table} + \text{ActionPlan}) \xrightarrow{Gate(Y)} \text{Execute}(\text{Edit} \mid Delete)$$
