---
note_type: formula
tags: [AI-Core, skill-design, DNA, template, formula, skills-contract]
---

# Skill Templates（DNA 對齊模板）

$$\text{Template}(type) = \text{Frontmatter}(\text{schema}) + \text{Pipeline}(\text{一行}) + \text{Steps}(\text{極簡原子}) + \delta(\text{傳播摘要})$$

$$\text{DNA 律}: \text{Formula} = \text{最小生成規則} \quad \Leftrightarrow \quad \text{能解釋一切} \wedge \text{不枚舉細節} \wedge \text{參考} \not\in \text{憲法}$$

---

## Frontmatter Schema

> Schema 必填／選填定義（SSOT）→ `skills-contract §SKILL.md Frontmatter Schema`；本文僅提供欄位語意說明與 type templates。

| 欄位 | 規範 | 範例 |
|------|------|------|
| `name` | kebab-case：`entity-op` / `entity-role-name` / `entity-to/from-type` / `{x}-template` / `{genre}-style`（styles-contract） / `tool-name` | `skill-create` |
| `description` | 觸發詞（繁中英混）+ 一句目的，驅動 AI 自動匹配；字數上限依型別（`skills-contract` Law 14）| 見各 type 下方 |
| `context-cost` | **REQUIRED（HL2）**：`light`=0–2K body；`medium`=2K–8K；`heavy`=8K+ | `medium` |
| `layer` | 0=constitutional, 1=knowledge, 2=planning, 3=orchestration, 4=meta, 5=tool | `4` |
| `type` | `crud` \| `role` \| `conversion` \| `contract` \| `template` \| `style` \| `tool` | `crud` |
| `user-invocable` | `false` → AI-only（Layer 0 contract, Layer 5 role／template）；`true` → 雙方皆可 | `true` |
| `disable-model-invocation` | `true` → user-only 不可逆操作（不可逆 git 操作如 squash-release；archive 改由 UserConfirm gate 保護） | 省略=false |
| `blocked-by` | 可選。執行前置依賴 skill 清單（有 CycleCheck）| `[skills-contract]` |
| `blocks` | 可選。由 skill-link BiUpdate 寫入，禁止手動編輯 | `[skill-sort]` |
| `references` | 可選。設計引用清單（RelationLaw 統一欄位，單向）| `[skills-contract]` |
| `related` | 可選。對等連結清單（RelationLaw 統一欄位，雙向）| `[skill-audit]` |
| `destructive` | 條件（HL5）：`true` 當 skill 執行有破壞性副作用（archive/delete/overwrite 類）| `true` |
| `dedup` | 可選（HL6）：Layer 0 Contracts MUST 聲明 `session_singleton`（同 session 只載入一次）| `session_singleton` |
| `deviation_note` | 可選。記錄 Justified Deviation（偏離 peer group 模式的理由）| 見 skills-guard |

$$\text{Layer 對照}: \begin{cases}
0 & *\text{-contract（憲法層）} \\
1 & note\text{-*},\; memory\text{-*（知識層）} \\
2 & task\text{-*},\; project\text{-*（規劃層）} \\
3 & agent\text{-*},\; workflow\text{-*（協作層）} \\
4 & skill\text{-*},\; contract\text{-*（元管理層）} \\
5 & note\text{-to/from-*},\; agent\text{-role-*},\; *\text{-template},\; tools\text{（單功能工具／文字模板）}
\end{cases}$$

---

## Type Templates

$$\text{Body}=\texttt{skill-def-template}\;\langle\texttt{\#\# 定義},\texttt{\#\# 規則},\texttt{\#\# 架構},\texttt{\#\# 流程}\rangle；\;\text{下列各型只給 frontmatter 與填入哪一格的式子（Pipeline／Steps}\to\text{流程，Laws／Mission}\to\text{規則，}\delta\to\text{定義）}$$

### crud（實體 CRUD 操作）

```yaml
name: {entity}-{op}
description: >
  {一句話目的}.
  Trigger when user says "{觸發詞1}", "{觸發詞2}", "{觸發詞3}".
argument-hint: [{arg1}] [{arg2}?]
user-invocable: true
layer: {1|2|3|4}
type: crud
```

$$\text{CrudSkill} = \text{Read}(\text{entity state}) \to \text{Validate} \to \text{Execute} \to \text{Write} \to \text{Confirm}$$

$$\delta(crud) = \text{Read} \to \text{Validate} \to \text{Write} \to \text{Confirm}$$

> Step 設計律：每 Step 一個原子 Formula，無跨 Step 枚舉，無操作手冊。

---

### role（AI 角色背景定義）

```yaml
name: {entity}-role-{name}
description: >
  Background role: {Mission 一句話}. Load when {觸發條件}.
user-invocable: false
layer: 5
type: role
```

$$\text{RoleSkill} = \text{Mission}(\text{一句話}) + \text{Trigger}(\text{何時載入}) + \text{Boundary}(\text{不做什麼})$$

$$\delta(role) = \text{Mission} \wedge \text{Trigger} \wedge \text{Boundary}$$

> role 型無 Confirm 步驟，無 CRUD 語義。Mission 即全部。

---

### conversion（格式轉換）

```yaml
name: {entity}-to-{format} | {entity}-from-{source}
description: >
  Convert {source} to {target format}. 
  Trigger when user says "{觸發詞}".
argument-hint: [{source-path}]
user-invocable: true
layer: 5
type: conversion
```

$$\text{ConversionSkill} = \text{SourceResolve} \to \text{Parse} \to \text{Gen}(\text{target format}) \to \text{Write} \to \text{Confirm}$$

$$\delta(conversion) = \text{Source} \to \text{Gen} \to \text{Write}$$

---

### contract（憲法契約）

```yaml
name: {entity}-contract | {m}-contract
description: >
  AI Core Constitutional Contract {Mx}：{一句話定義}.
  Auto-loaded as Layer 0. 所有 session 隱式依賴。
user-invocable: false
layer: 0
type: contract
```

$$\text{ContractSkill} = \text{Laws}(\text{存在律} + \text{硬約束} + \text{邊界}) + \delta(\text{傳播摘要})$$

$$\text{Contract} \supseteq \{\text{存在律},\; \text{硬約束},\; \text{邊界定義}\}$$

$$\text{Contract} \not\supseteq \{\text{枚舉值},\; \text{schema 欄位},\; \text{默認數值},\; \text{操作流程}\}$$

$$\delta(contract) = \text{Laws}(\text{最小}) + \delta(\text{subagent 傳播公式})$$

$$\text{entity-contract 特化律（LifecycleLaw 設計）}: \begin{cases}
\text{status 枚舉 + 語意差異} & \to \text{各自 entity-contract 為 SSOT（行為律留在本 skill）} \\
\text{設計一致性參照} & \to \texttt{ai-core-contract/references/ai-core-status.formula.md}（全景對照表）\\
\text{active vs in\_progress} & \to \text{結構體用 active；agent 驅動用 in\_progress（見 StatusRef）}
\end{cases}$$

---

### tool（單一功能工具）

```yaml
name: {tool-name}
description: >
  {Goal 一句話}.
  Trigger when user says "{觸發詞}".
argument-hint: [{arg}?]
user-invocable: true
layer: 5
type: tool
```

$$\text{ToolSkill} = \text{Goal}(\text{一行}) \to \text{Steps}(\text{原子扁平}) \to \text{Confirm}$$

$$\delta(tool) = \text{Goal} \to \text{Steps} \to \text{Confirm}$$

---

### template（文字模板，templates-contract）

```yaml
name: {x}-template
description: "{誰讀}＋{管什麼檔}一句（Type 3 ≤120c）"
user-invocable: false
layer: 5
references: [templates-contract]
related: [text-to-template]
type: template
context-cost: light
iteration: eternal | converge | static
```

$$\text{TemplateSkill} = \text{SKILL.md}(\text{讀者}+\text{對象／定位／目標}+\text{骨架}+\text{寫法規則}+\text{反例}+\text{自檢}) + \texttt{template.yaml}(\text{機械規則，schema＝templates-contract/references/\_meta/template.schema.json})$$

$$\delta(template) = \text{Spec} \times \text{Rules} \to \texttt{/text-to-template \{x\}}$$

> 模板非實體：不建 `{x}-template-*` 或 `template-{op}` 原子 skill；套用一律 `/text-to-template`。

---

## DNA 自檢四律（TemplateGen 後必跑）

$$\text{DNACheck}(s)=A_1\wedge A_2\wedge A_3\wedge A_4；\;\text{各條定義＝}\texttt{skill-create}\;\text{SKILL.md Step 9 DNAValidate}$$
