---
name: skill-read
description: skill-read
desc-omitted: grammar
argument-hint: "[skill-name | --list] [--layer=0-5] [--type=crud|role|conversion|contract|tool]"
user-invocable: true
layer: 4
blocked-by: []
blocks: []
references: [skills-contract]
related: [skill-create]
type: crud
context-cost: light
scope: core
---
# Skill Read
## 定義
$$\text{SkillRead}:\;[skill\text{-}name\mid\texttt{--list}]\to\text{Read SKILL.md／Glob frontmatter}\to\text{分層顯示}$$
## 規則
$$R_1:\;\text{SkillRead}\;\text{唯讀（Read／Glob，不寫檔）}；\;∵\;\text{讀入口不得有副作用}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\text{無腳本／hook；純流程 skill，直接 Read／Glob}\;\texttt{.claude/skills/*/SKILL.md}（\overline{\texttt{archived/}}）；\;\text{references}=\texttt{skills-contract}$$
## 流程
$$\text{SkillRead} = \text{ModeDetect} \to \text{Read} \to \text{Display}$$
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{detail} & \text{args}[0] \text{ 為 skill 名稱} \\ \text{list} & \text{--list 旗標或無 args} \end{cases}$$
## Step 2: Read
$$\text{detail}: \text{Read}(\texttt{.claude/skills/\{name\}/SKILL.md}) + \text{Glob}(\texttt{references/}) + \text{Glob}(\texttt{scripts/})$$

$$\text{list}: \text{Glob}(\texttt{.claude/skills/*/SKILL.md},\; \overline{\texttt{archived/}}) \to \text{Parse}(frontmatter:\; name,\; layer,\; type)$$

$$R_2: \text{list} \Rightarrow \text{動態掃描},\quad \sim\text{寫死 skill 名稱}$$
## Step 3: Display

$$\text{detail}: \text{Output}(SKILL.md) + \text{Exists}(\texttt{references/}) \to \text{List} + \text{Exists}(\texttt{scripts/}) \to \text{List}$$

$$\text{list}: \text{Group}_{layer \in [0,5]}(\text{skills}) \to \text{FromFrontmatter}$$

```
🛠 Skills  ({N} active · {M} archived)

Layer 0 — Constitutional Contracts
  {name}  [auto]  {description 摘要}

Layer 1 — Knowledge
  ...

Layer 2 — Planning
  ...

Layer 3 — Orchestration
  ...

Layer 4 — Meta-management
  ...

Layer 5 — Single-purpose Tools
  ...

Archived: {M} → .claude/skills/archived/
```

---

$$\delta(\text{skill-read}) = \text{ModeDetect}(\text{detail} \mid \text{list}) \to \text{Read} \to \text{Display}(\text{layer-grouped})$$
