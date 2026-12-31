---
name: dsl-to-formula
description: dsl-to-formula
layer: 5
type: conversion
context-cost: medium
argument-hint: "def_content=<bare def.md 全文> log_content=<bare .log 全文> entity_type=skill|agent|workflow target_name=<目標名稱>"
user-invocable: false
disable-model-invocation: true
blocked-by: []
blocks: []
references: []
related: [skill-to-role, agent-to-role, workflow-to-role, formula-to-dsl]
scope: core
---

# dsl-to-formula
## 定義
$$\text{DslToFormula} = \text{ExtractMission} \to \text{ExtractPipeline} \to \text{ExtractIO} \to \text{SynthesizeFrontmatter} \to \text{InjectObligations} \to \text{GenerateDelta} \to \text{AssembleBody}$$
## 規則
$$R_1:\;\text{轉譯保真：mission／pipeline／}\text{IO 皆可回溯 def_content }\text{與 log_content}；\;∵\;\text{憑空新增會讓 formula 偏離原 }\text{DSL}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；輸入 def_content＋log_content，輸出 formula 文件本文（含 frontmatter）
## Step 1: ExtractMission
從 `def_content` + `log_content` 提取一句話職責：

$$\text{Mission} = \begin{cases} \text{log\_content 補充說明} & \text{若 log 有修正或補充職責} \\ \text{frontmatter.mission} & \text{若 frontmatter 有明確欄位} \\ \text{content}[\textbf{職責} \mid \textbf{說明}]_{\text{首段}} & \text{否則} \end{cases}$$

輸出 `one_line_mission`（→ description + 標題行）
同時從 Input / 觸發條件段落抽取 `trigger_words`（→ description + argument-hint）
## Step 2: ExtractPipeline
從 `def_content` 提取步驟序列：

$$\text{Scan}(\text{Steps} \mid \text{執行步驟} \mid \text{步驟}) \to steps[] = \{(n_i, l_i)\}_{i=1}^{k}$$

每項提取 `step_name`（Step N 標題）與 `step_logic`（步驟內容），組合 Pipeline 主公式：

$$\text{TargetName} = \text{Step}_1 \to \text{Step}_2 \to \cdots \to \text{Step}_k$$
## Step 3: ExtractIO
$$\text{IO} = \begin{cases} \text{Input} & \to \text{argument-hint 參數列} + \text{觸發條件說明} \\ \text{Output} & \to \text{Confirm / Output section 結構} \\ \text{Constraints} & \to \text{Guard 條件（}\LaTeX\ \texttt{cases}\text{ 形式）} \end{cases}$$
## Step 4: SynthesizeFrontmatter
| 欄位 | 來源規則 |
|------|----------|
| `name` | `target_name` |
| `description` | `one_line_mission` + `trigger_words` |
| `argument-hint` | ExtractIO Input 參數化（AI 按輸入參數列化，格式依 skill 類型而定） |
| `layer` | role-* → 5；bare skill → 4；預設 4 |
| `type` | agent/workflow → role；skill → conversion \| tool \| crud |
| `user-invocable` | `*-role-*` 命名 → true；純內部呼叫工具 → false；其他視用途決定 |
| `blocked-by` | 從 `log_content` 提取；空則 `[]` |
| `blocks` / `references` / `related` | AI 推斷；空則 `[]` |
## Step 5: InjectObligations
$$\text{Inject}(\text{entity\_type}) = \begin{cases}
\text{StatusWriteObligation} & \text{if entity\_type} = \text{"agent"} \\
\text{TaskBranchRule} & \text{if entity\_type} = \text{"workflow"} \\
\emptyset & \text{if entity\_type} = \text{"skill"}
\end{cases}$$

**agent** 注入：
$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$
$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

**workflow** 注入：確保 Pipeline 含 $(-t\ T)$ / $\neg(-t\ T)$ 條件分支。
**skill**：無注入。
## Step 6: GenerateDelta
$$\delta(\text{target-name}) = \text{Step}_1 \to \text{Step}_2 \to \cdots \to \text{Step}_k$$
摘要 skill 核心拓樸，供 subagent 傳播上下文（AI Core δ 律）。
## Step 7: AssembleBody
組合最終 SKILL.md body 字串（不寫磁碟）：

$$\text{Body} = \text{Frontmatter} \oplus \text{Title} \oplus \text{Pipeline} \oplus \bigoplus_{i=1}^{k}\text{Step}_i \oplus \text{Obligations} \oplus \text{Output} \oplus \delta$$

呼叫方（*-to-role Scaffold 步驟）負責將此字串寫入磁碟。
## Confirm / Output
輸出 formula 格式 SKILL.md body（純文字字串，不寫磁碟），含 frontmatter + Pipeline Formula + k Step sections（k = def.md 步驟數）+ δ 末行。

$$\text{Guard} = \begin{cases}
\text{無法識別 DSL 格式} & \to \text{返回警告，要求補充說明} \\
\text{entity\_type} \notin \{\text{skill, agent, workflow}\} & \to \text{返回錯誤，中止}
\end{cases}$$

---

$$\delta(\text{dsl-to-formula}) = \text{ExtractMission} \to \text{ExtractPipeline} \to \text{ExtractIO} \to \text{SynthesizeFrontmatter} \to \text{InjectObligations} \to \text{GenerateDelta} \to \text{AssembleBody}$$
