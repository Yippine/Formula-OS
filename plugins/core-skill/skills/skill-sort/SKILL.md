---
name: skill-sort
description: skill-sort
desc-omitted: grammar
argument-hint: "[--layer=0-5 | --type | --archived | --quadrant [--audit]]"
layer: 4
blocked-by: []
blocks: []
references: [skill-link, skills-contract]
related: []
type: crud
context-cost: light
user-invocable: true
disable-model-invocation: false
scope: core
---
# Skill Sort
## 定義
$$\text{SkillSort}:\;[\texttt{--layer}\mid\texttt{--type}\mid\texttt{--archived}\mid\texttt{--quadrant}]\to\text{Scan}\to\text{Index}\to\text{分組／QuadrantMatrix 顯示}$$
## 規則
$$R_1:\;\text{SkillSort}\;\text{唯讀（Scan→Index→Display）}；\;∵\;\text{整理動作交 skill-update／skill-archive 執行}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\text{無腳本／hook；純流程 skill，Glob}\;\texttt{.claude/skills/*/SKILL.md}；\;\texttt{--audit}\;\text{時呼叫}\;\texttt{skill-audit --all}；\;\text{references}=\{\texttt{skill-link},\texttt{skills-contract}\}$$
## 流程
$$\text{SkillSort} = \text{Scan} \to \text{Index} \to \text{ModeDispatch} \to \text{Display}$$
## Step 1: Scan & Index
$$\text{Active} = \text{Glob}(\texttt{.claude/skills/*/SKILL.md},\;\overline{\texttt{archived/}}) \to \text{Parse}(name,\; layer,\; type,\; blocked\text{-}by)$$

$$\text{Archived} = \text{Glob}(\texttt{.claude/skills/archived/*/SKILL.md}) \to \text{Parse}(name,\; layer,\; type)$$
## Step 2: ModeDispatch
$$R_3: \text{Mode} = \begin{cases}
\text{layer（預設）} & \text{依 Layer 0–5 分組，Archived 區段列出封存清單} \\
\text{type} & \text{依 type（crud/role/contract/...）分組} \\
\text{archived} & \text{僅列出 .claude/skills/archived/ 清單} \\
\text{quadrant} & \text{QuadrantMatrix}(axis_1 \times axis_2)\text{，estimate mode（快速估算，預設）} \\
\text{quadrant + audit} & \text{QuadrantMatrix + skill-audit --all 真實分數（⚠️ 高 token 消耗）}
\end{cases}$$

**自適應觸發（AI 自動叫用）**：

$$\text{skill-create 前} \to \text{layer mode（查重）}$$
$$\text{「哪些 skill 最需要整理」} \to \text{quadrant mode（estimate）}$$
$$\text{全局品質審計前} \to \texttt{--quadrant --audit}\text{（確認修復優先順序，需使用者確認 token 消耗）}$$
## Step 3: QuadrantMatrix（quadrant mode）

$$axis_1(\text{重要性}) = f(\underbrace{\text{layer 數字越小越重要}}_{\text{Layer 0} \gg \text{Layer 4}} + \text{被 blocked-by 依賴次數})$$

> Layer 4 skill-* 的 layer 維度得分較低，但若被許多 skill blocked-by，dependency 次數可補償，使其仍進入 Q1/Q2。

$$axis_2(\text{合規性}) = \begin{cases}
\text{estimate mode（預設）} & f(\text{frontmatter 完整度：有值欄位 / 應有欄位比例，作為合規性代理指標}) \\
\text{audit mode（--audit）} & \text{skill-audit --all} \to \text{真實 A1–A6 score}
\end{cases}$$

$$R_2: \text{TokenGuard（audit mode）}: |\text{Scope}| = \text{Active.count（含 filter 後）} \to \begin{cases} \leq 30 & \to \text{直接執行} \\ > 30 & \to \text{MUST 提示} + \text{建議 --layer \{n\} 分批 or --score \{n\} 篩選縮減 Scope} \end{cases}$$

**自定義軸（可插拔，非硬編碼）**：

$$\text{CustomAxis} = \texttt{--axis1=\{metric\}}\;\&\;\texttt{--axis2=\{metric\}} \mid \text{AI 推薦}$$

$$\text{可插拔 metric}: \{layer,\; dependency\text{-}count,\; audit\text{-}score,\; type,\; description\text{-}length\}$$

**Quadrant 分類**：

$$Q1: \text{重要且低合規} \to \text{立即修復}$$
$$Q2: \text{重要且高合規} \to \text{監控}$$
$$Q3: \text{次要且低合規} \to \text{補全後評估}$$
$$Q4: \text{次要且高合規} \to \text{考慮 archive}$$

## Step 4: Display

```
🛠 Skill Sort  [{mode}]  (N active · M archived)

Layer 0 — Constitutional ──────────────────── ({n} skills)
  {name}  [{type}]  {description 摘要}

Layer 4 — Meta-management ─────────────────── ({n} skills)
  skill-create  [crud]
  skill-update  [crud]
  ...

Archived ─────────────────────────────────── ({M} skills)
  {name}  [{type}]  {description 摘要}

[quadrant mode · estimate]          ← 或 · audit
  Q1 立即修復: [{skill-A}]
  Q2 監控中:   [{skill-B}]
  Q3 補全評估: [{skill-C}]
  Q4 考慮封存: []
  ─ 切換真實 audit 分數（TokenGuard: 須 ≤30 skills）：skill-sort --layer {n} --quadrant --audit
```

---

$$\delta(\text{skill-sort}) = \text{Scan}(\texttt{.claude/skills/*/SKILL.md}) \to \text{ModeDispatch}(\text{layer} \mid \text{type} \mid \text{QuadrantMatrix}(axis_1^{\text{custom}} \times axis_2^{\text{custom}} + estimate \mid audit)) \to \text{Display}$$
