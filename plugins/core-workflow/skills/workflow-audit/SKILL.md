---
name: workflow-audit
description: "審查 workflow-role-* 設計律（DSL條件式律/DataFlow明確律/role純淨律）。靜態審計。"
argument-hint: [role-name | --all | --score <n>]
user-invocable: true
layer: 3
blocked-by: [ai-core-contract, workflows-contract]
blocks: []
references: [skills-contract]
related: [workflow-role-audit]
type: tool
context-cost: heavy
scope: core
---
# Workflow Audit
## 定義
$$\text{WorkflowAudit} = \text{ContractPrime} \to \text{ScopeResolve} \to \text{AuditChecks}(A_{1..7}) \to \text{Score} \to \text{Report}$$
## 規則
$$\delta(\text{workflow-audit}) = \text{ContractPrime} \to \text{ScopeResolve} \to \text{ModeDetect}(\text{formula} \mid \text{DSL}) \to \begin{cases} \text{formula}: \text{AuditChecks}(A_{1..7}) \to \text{Score}[0,7] \\ \text{DSL}: \text{DSLChecks}(D_{1..5}) \to \text{Score}[0,5] \end{cases} \to \text{Report}$$
## 架構
`scripts/workflow_role_lint.py`＝A1–A7 機械檢查（先跑它，再人判語意；有紅 exit 1）；無 hook，呼叫 skills-contract
## Step 0: ContractPrime
$$\text{ContractPrime} = \text{Load}(\texttt{workflows-contract} + \texttt{task-run}) \to \text{Internalize}(\text{責任邊界律})$$

載入目的：
- `workflows-contract`：DSL 語法、DataFlow 明確律、PhaseReady Gate 定義
- `task-run`：AutoCreate 責任律（tracking 文件由 task-run 負責，role 不得染指）

$$\text{審計範疇}: \texttt{workflow-role-*}(\text{主目標}) \quad \text{靜態規範審計} \neq \text{動態執行驗證}$$

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases}
role\text{-}name & \to \text{Read}(\texttt{.claude/skills/workflow-role-\{name\}/SKILL.md}) \\
\texttt{--bare -t T name} & \to \text{Read}(\texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.\{def.md,\;md,\;log\}}) \\
\texttt{--all} & \to \text{Glob}(\texttt{.claude/skills/workflow-role-*/SKILL.md},\; \overline{archived/}) \\
\texttt{--score \{n\}} & \to \text{Glob all},\; \text{先跑 AuditChecks},\; \text{filter Score} \leq n \\
\text{否則} & \to \text{Ask}
\end{cases}$$

## Step 2: ModeDetect（模式感知）
$$\text{Mode} = \begin{cases}
\text{formula 模式} & \text{目標} = \texttt{.claude/skills/workflow-role-*/SKILL.md} \\
\text{DSL 模式} & \text{目標} = \texttt{.ai-core/tasks/\{T\}/workflows/\{name\}.def.md}
\end{cases}$$

$$\text{formula 模式} \to \text{Step 3: AuditChecks}(A_{1..7})$$

$$\text{DSL 模式} \to \text{Step 3': DSLChecks}(D_{1..5})$$

---

## Step 3': DSLChecks（DSL 模式審查）
$$D_1(\text{Pipeline 律}): \exists\;\text{Pipeline DSL} \wedge \text{節點序列非空且可理解}$$

$$D_2(\text{DataFlow 律}): \exists\;[sub]\text{ 節點} \to \text{有 > / < 宣告} \mid \sim[sub] \to D_2 = N/A$$

$$D_3(\text{觸發律}): \exists\;\text{trigger 欄位 or 觸發條件描述}（\text{task-run 消費）}$$

$$D_4(\text{Gate 律}): \exists\;\text{completion\_gate 欄位 or 完成條件描述}$$

$$D_5(\text{執行律}): \exists\;\texttt{\{name\}.log} \wedge \text{log 記錄建立原因} \wedge (\exists\;\texttt{\{name\}.md} \to \text{執行結果可查閱，輸出品質可評估})$$

$$\text{DSL Score} \in [0, 5],\quad \text{Grade}: 5\to\text{✅},\;3\text{-}4\to\text{⚠️},\;\leq 2\to\text{❌}$$

```
🔍 Workflow Audit (DSL mode): {name}
Source: tasks/{T}/workflows/{name}.def.md + .log

D1 Pipeline   [Pass/Fail]
D2 DataFlow   [Pass/Fail | N/A]
D3 Trigger    [Pass/Fail]
D4 Gate       [Pass/Fail]
D5 Log        [Pass/Fail]

Score: {n}/5  Grade: {✅/⚠️/❌}
→ 升級指令：/workflow-to-role {task} {name}
```

---

## Step 3: AuditChecks（七律審查）
$$\text{AuditChecks}(w) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \wedge A_5 \wedge A_6 \wedge A_7$$

$$A_1(\text{frontmatter 完整律}): \text{frontmatter} \supseteq \{name,\; description,\; layer,\; type,\; user\text{-}invocable\}$$
$$\text{且} \quad layer = 5 \wedge type = role \wedge user\text{-}invocable = true$$

$$A_2(\text{DSL 條件式律}): \text{Pipeline} \supseteq \begin{cases} (-t\;T)\text{ 分支（task-based）} \\ \sim(-t\;T)\text{ 分支（ad-hoc）} \end{cases} \quad \text{為明確條件式，非純註解}$$
$$\text{例外}: \text{拓樸語意本身僅適合 task-based} \to \text{需有「僅限 task-based」顯式文字說明}$$

$$A_3(\text{DataFlow 明確律}): \exists\;[sub]\text{ 節點} \to \text{必有 } > \text{（output）} \wedge \text{合流節點必有 } < \text{（input）}$$
$$\sim\exists\;[sub] \to A_3 = N/A$$

$$A_4(\text{role 純淨律（單向依賴律）}): \text{DSL} \not\ni \{workflow\text{-}create,\; agent\text{-}create,\; workflow\text{-}update,\; agent\text{-}update,\; task\text{-}run\}$$
$$\text{理由}: \text{前四項由 task-run AutoCreate 負責；task-run 是 caller，role 不得反向調用}$$

$$A_5(\text{δ 公式律}): \exists\;\delta(\text{workflow-role-*}) \wedge \delta \supseteq \text{條件式分支（若 A2 有分支則 δ 應體現）}$$

$$A_6(\text{體積律}): \text{Lines}(w) \leq 120 \to Pass \mid \text{Lines}(w) > 120 \to \text{ExtractScan}(w)$$

$$\text{Extractable}(c) = c \in \{\text{lookup table},\;\text{schema template},\;\text{example}\} \wedge \sim\text{CrossStep}(c) \Rightarrow \text{應抽至 references/}$$

$$A_7(\text{Output Spec 律}): \exists\;\texttt{\#\# Output Spec} \text{ 節} \wedge \text{content output 路徑聲明至具體檔名（非僅目錄）}$$

$$\text{且} \quad \exists\;\text{tracking files 免責聲明（MUST NOT 寫入 def.md/md/log）}$$

## Step 4: Score
$$\text{Score}(w) = \sum_{i=1}^{7} \text{Pass}(A_i) \in [0, 7]$$

$$\text{Grade}(w) = \begin{cases}
7/7 & \to \text{✅ 規範對齊} \\
5\text{–}6/7 & \to \text{⚠️ 部分違反，建議修正} \\
\leq 4/7 & \to \text{❌ 結構性問題，需重寫}
\end{cases}$$

## Step 5: Report
```
🔍 Workflow Role Audit: {name}

A1 frontmatter  [Pass/Fail] {layer=5/type=role/user-invocable=true 狀態}
A2 DSL條件式    [Pass/Fail] {(-t T)/~(-t T) 是否均存在；或有無顯式例外說明}
A3 DataFlow     [Pass/Fail] {[sub] 節點 > < 宣告完整性 | N/A}
A4 純淨律       [Pass/Fail] {是否含 tracking 操作或 task-run 反向調用}
A5 δ公式        [Pass/Fail] {δ 存在且含條件式分支}
A6 體積律       [Pass/Fail] {行數 | Extractable 內容是否已抽取}
A7 Output Spec  [Pass/Fail] {## Output Spec 節存在 + 路徑明確至檔名 + tracking 免責聲明}

Score: {n}/7  Grade: {✅/⚠️/❌}

改善建議：
→ {具體違反項 + 最小修正方向}

→ skill-update workflow-role-{name} 執行修正
```

**--all 模式**：依 Score 升序排列，❌ 優先顯示。

---

