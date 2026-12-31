---
name: agent-audit
description: "審查 agent-role-* 設計律（StatusWriteObligation/輸出路徑律/role純淨律/δ公式律）。靜態審計。"
argument-hint: [role-name | --all | --score <n>]
user-invocable: true
layer: 3
blocked-by: [agents-contract, agent-create]
blocks: []
references: []
related: [workflow-audit, skill-audit]
type: tool
context-cost: heavy
scope: core
---

# Agent Audit
## 定義
$$\text{AgentAudit} = \text{ContractPrime} \to \text{ScopeResolve} \to \text{AuditChecks}(A_{1..6}) \to \text{Score} \to \text{Report}$$
## 規則
$$R_1:\;\text{Audit}=\text{靜態規範審計}\neq\text{動態執行驗證}；\;\text{只報 Score 與建議，不改被審檔}；\;∵\;\text{審計者不得改被審物}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{先載入}\;\texttt{agents-contract}+\texttt{agent-create}\;(\text{ContractPrime})\;\text{再審}；\;∵\;\text{判準以兩者責任鏈為準}；\;\text{執行者}=\text{自律（Step 0）}$$
$$R_3:\;\text{formula 模式}\to A_{1..6}\;\text{Score}\in[0,6]；\;\text{DSL 模式}\to D_{1..5}\;\text{Score}\in[0,5]；\;∵\;\text{兩類目標檔格式不同，判準不可混用}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_4:\;\text{Grade}：\text{滿分}\to✅，\;\text{中段}\to⚠️，\;\text{低段}\to❌；\;\texttt{--all}\;\text{依 Score 升序、❌優先}；\;∵\;\text{先處理最嚴重者}；\;\text{執行者}=\text{自律（Step 4–5）}$$
## 架構
$$\texttt{scripts/agent\_role\_lint.py}\text{＝A}_{1..6}\text{ 機械檢查（先跑它，再人判語意；有紅 exit 1）；無 hook}；\;\text{讀}\;\texttt{agents-contract},\texttt{agent-create}；\;\text{審}\;\texttt{agent-role-*/SKILL.md}\;|\;\texttt{\{name\}.def.md}；\;\text{修正交}\;\texttt{skill-update}$$
## Step 0: ContractPrime
$$\text{ContractPrime} = \text{Load}(\texttt{agents-contract} + \texttt{agent-create}) \to \text{Internalize}(\text{責任鏈})$$

載入目的：
- `agents-contract`：StatusWriteObligation MUST 律、Schema 律、Ad-hoc Mode 律
- `agent-create`：Step 4 RoleExecution 尾端責任（作者視角）

$$\text{審計範疇}: \texttt{agent-role-*}(\text{主目標}) \quad \text{靜態規範審計} \neq \text{動態執行驗證}$$

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases}
role\text{-}name & \to \text{Read}(\texttt{.claude/skills/agent-role-\{name\}/SKILL.md}) \\
\texttt{--bare -t T name} & \to \text{Read}(\texttt{.ai-core/tasks/\{T\}/agents/\{name\}.\{def.md,\;md,\;log\}}) \\
\texttt{--all} & \to \text{Glob}(\texttt{.claude/skills/agent-role-*/SKILL.md},\; \overline{archived/}) \\
\texttt{--score \{n\}} & \to \text{Glob all},\; \text{先跑 AuditChecks},\; \text{filter Score} \leq n \\
\text{否則} & \to \text{Ask}
\end{cases}$$

## Step 2: ModeDetect（模式感知）
$$\text{Mode} = \begin{cases}
\text{formula 模式} & \text{目標} = \texttt{.claude/skills/agent-role-*/SKILL.md} \\
\text{DSL 模式} & \text{目標} = \texttt{.ai-core/tasks/\{T\}/agents/\{name\}.def.md}
\end{cases}$$

$$\text{formula 模式} \to \text{Step 3: AuditChecks}(A_{1..6})$$

$$\text{DSL 模式} \to \text{Step 3': DSLChecks}(D_{1..5})$$

---

## Step 3': DSLChecks（DSL 模式審查）
$$D_1(\text{Mission 律}): \exists\;\text{Mission section} \wedge \text{一句話角色定位（Role + Scope）}$$

$$D_2(\text{Input 律}): \exists\;\text{Input section} \wedge \text{輸入來源 + 格式 + 邊界條件已描述}$$

$$D_3(\text{Logic 律}): \exists\;\text{Logic section} \wedge \text{執行邏輯（DSL Pipeline 或步驟序列）非空且可理解}$$

$$D_4(\text{Output 律}): \exists\;\text{Output section} \wedge \text{輸出規範（格式 + 寫入路徑）已描述}$$

$$D_5(\text{執行律}): \exists\;\texttt{\{name\}.log} \wedge \text{log 記錄建立原因} \wedge (\exists\;\texttt{\{name\}.md} \to \text{執行結果可查閱，輸出品質可評估})$$

$$\text{DSL Score} \in [0, 5],\quad \text{Grade}: 5\to\text{✅},\;3\text{-}4\to\text{⚠️},\;\leq 2\to\text{❌}$$

```
🔍 Agent Audit (DSL mode): {name}
Source: tasks/{T}/agents/{name}.def.md + .log

D1 Mission  [Pass/Fail]
D2 Input    [Pass/Fail]
D3 Logic    [Pass/Fail]
D4 Output   [Pass/Fail]
D5 Log      [Pass/Fail]

Score: {n}/5  Grade: {✅/⚠️/❌}
→ 升級指令：/agent-to-role {task} {name}
```

---

## Step 3: AuditChecks（六律審查）
$$\text{AuditChecks}(a) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \wedge A_5 \wedge A_6$$

$$A_1(\text{frontmatter 完整律}): \text{frontmatter} \supseteq \{name,\; description,\; layer,\; type,\; user\text{-}invocable\}$$
$$\text{且}\quad layer = 5 \wedge type = role \wedge user\text{-}invocable = true$$

$$A_2(\text{StatusWriteObligation 聲明律}): \exists\;\text{MUST agent-update(status: completed | failed) 顯式聲明}$$
$$\text{位置}: \text{輸出規範 section 末端或獨立段落；缺失 = deadlock 風險}$$

$$A_3(\text{三檔律}): \text{SKILL.md} \ni \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{role\}.def.md} & \text{「由呼叫方建立，本 agent 不寫入」明確聲明} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{role\}.md} & \text{「本 agent 寫入」明確聲明} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{role\}.log} & \text{執行紀錄聲明}
\end{cases}$$
$$\text{且}\quad \text{content output} \perp \text{status signal}\text{ 公式化分離已聲明（G7 律）；缺失 = 格式語意混淆風險}$$

$$A_4(\text{role 純淨律}): \text{SKILL.md} \not\ni \{task\text{-}run,\; workflow\text{-}create,\; agent\text{-}create,\; workflow\text{-}update\}$$
$$\text{理由}: \text{caller-level 操作由 agent-create / task-run 負責，role 不得反向調用}$$

$$A_5(\delta\;\text{公式律}): \exists\;\delta(\text{agent-role-*}) \text{ 一行摘要，位於 SKILL.md 末端}$$

$$A_6(\text{體積律}): \text{Lines}(a) \leq 120 \to Pass \mid \text{Lines}(a) > 120 \to \text{ExtractScan}(a)$$

$$\text{Extractable}(c) = c \in \{\text{lookup table},\;\text{schema template},\;\text{example}\} \wedge \sim\text{CrossStep}(c) \Rightarrow \text{應抽至 references/}$$

## Step 4: Score
$$\text{Score}(a) = \sum_{i=1}^{6} \text{Pass}(A_i) \in [0, 6]$$

$$\text{Grade}(a) = \begin{cases}
6/6 & \to \text{✅ 規範對齊} \\
4\text{–}5/6 & \to \text{⚠️ 部分違反，建議修正} \\
\leq 3/6 & \to \text{❌ 結構性問題，需重寫}
\end{cases}$$

## Step 5: Report
```
🔍 Agent Role Audit: {name}

A1 frontmatter            [Pass/Fail] {layer=5/type=role/user-invocable=true 狀態}
A2 StatusWriteObligation  [Pass/Fail] {MUST agent-update 是否顯式聲明}
A3 三檔律                 [Pass/Fail] {def.md由呼叫方/md+log由agent/content⊥status 三項均聲明}
A4 純淨律                 [Pass/Fail] {是否含 caller-level 操作}
A5 δ公式律                [Pass/Fail] {δ(agent-role-*) 存在且位於末端}
A6 體積律                 [Pass/Fail] {行數 | Extractable 內容是否已抽取}

Score: {n}/6  Grade: {✅/⚠️/❌}

改善建議：
→ {具體違反項 + 最小修正方向}

→ skill-update agent-role-{name} 執行修正
```

**--all 模式**：依 Score 升序排列，❌ 優先顯示。

---

$$\delta(\text{agent-audit}) = \text{ContractPrime} \to \text{ScopeResolve} \to \text{ModeDetect}(\text{formula} \mid \text{DSL}) \to \begin{cases} \text{formula}: \text{AuditChecks}(A_{1..6}) \to \text{Score}[0,6] \\ \text{DSL}: \text{DSLChecks}(D_{1..5}) \to \text{Score}[0,5] \end{cases} \to \text{Report}$$
