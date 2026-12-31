---
name: skill-fragment-resolver
description: "[wjs] 節點 agent() 前綴注入（CapabilityExtract→SkillResolve→SnippetExtract→Inject；MECE+SESE；作用域限 [wjs] 內部）。"
compatibility: "Claude Code only for running the generated workflow.js; generating it works on any host"
layer: 4
type: tool
context-cost: medium
user-invocable: false
disable-model-invocation: false
blocked-by: [skills-contract, workflows-contract]
blocks: []
references: [skills-contract]
related: [workflow-dsl-transpiler]
scope: core
---
# skill-fragment-resolver
## 定義
$$\text{Resolver}(\varphi_i) = \text{CapabilityExtract} \to \text{SkillResolve} \to \text{SnippetExtract} \to \text{Inject}$$

> SSOT: skills-contract Law 18（SnippetLaw）。呼叫者：workflow-dsl-transpiler Step 4。
> 作用域硬約束：**[wjs] 節點內部 transpile 出的 agent() only**。
> main / [sub] 節點天然繼承 AI Core skill 生態（h26 於 SessionStart／SubagentStart 注入常駐層），不經 Resolver。

---
## 規則
$$\text{精度律}: \text{snippet}(c_i) = \text{最小可操作規則}\;\not\supseteq\;\text{完整 skill 流程（細胞核非全基因組）}$$
## 架構
hook h26｜呼叫 skills-contract
## Step 1: CapabilityExtract（mandate 關鍵詞 → 能力清單 $\{c_i\}$）
$$\text{Heuristic}: \text{mandate keywords} \to \{c_i\}$$

| 關鍵詞訊號（含同義） | 能力 $c_i$ | 對應 skill |
|---|---|---|
| formula / LaTeX / 公式 / CFDS | formula-literacy | formula-contract |
| Triage / 16 格 / thought-sphere / 混沌引擎 / PriorityRank | sphere-navigation | thought-sphere-contract |
| note / 筆記 / report / 寫檔 / 匯總 | note-writing | note-create |
| web fetch / scrape / 動態頁面 / SPA / playwright | web-fetch | web-fetch-dynamic |
| memory / 洞察 / 記憶 / 對話洞察 | memory-store | memory-create |
| frappe / doctype / ERPNext / bench | frappe-entity | frappe-contract |
| provenance / structure-only / content-verified | provenance | formula-contract |

$$\delta\;\text{層（h26 注入）}: \forall\;\texttt{agent()} \Rightarrow \sim\!\text{注入}（M1\text{-}M5 + \text{Entity-First 天然繼承}）$$

---

## Step 2: SkillResolve（能力 $c_i$ → skill $s_i$）
$$\text{Resolve}(c_i) = \text{上表} \;\mid\; \text{命名文法}(\texttt{skills-contract}) \;\mid\; \text{SemanticMatch}(c_i,\;\texttt{.claude/skills/index.json}) \to s_i$$

$$\text{InjectionSource} = \begin{cases}
\text{Contract 層（按需）} & \in \{\text{formula-contract},\;\text{thought-sphere-contract},\;\text{frappe-contract},\;\text{skills-contract},\;\ldots\} \\
\text{Skill 層（按需）} & \in \{\text{note-create},\;\text{web-fetch-dynamic},\;\text{memory-create},\;\text{任意 CRUD/tool skill}\}
\end{cases}$$

---

## Step 3: SnippetExtract（抽「最小可操作規則」片段）
$$\text{SnippetSource}(s_i) = \begin{cases}
\textbf{顯式（優先）} & \text{SKILL.md body 內 } \texttt{<!-- inject:core -->}\;\ldots\;\texttt{<!-- /inject -->}\;\text{區塊} \\
\text{fallback} & \text{description}(s_i) + \delta(s_i)\;\text{傳播行（末行）}
\end{cases}$$

$$\text{token 預算}: \sum_i |\text{snippet}(c_i)| \leq \text{格子 context 預算} \Rightarrow \text{超預算} \to \text{核心律 > 邊界例外（優先級裁剪）}$$

---

## Step 4: Inject（agent() prompt 前綴注入 + MECE/SESE 自審）
$$\text{Inject}(\texttt{agent}(p)) = \texttt{agent}\!\left(\underbrace{\bigoplus_i \text{snippet}(c_i)}_{\text{fragments prefix}} + \texttt{"\textbackslash n"} + \underbrace{p}_{\text{原 mandate}},\;\{schema,\;label,\;phase\}\right)$$

$$\text{MECE 自審}: \{c_i\} \xleftrightarrow{1:1} \{\text{snippet}_i\}\;\text{（無遺漏} \cap \text{無多餘）}$$

$$\text{SESE 自審}: \forall i \neq j,\;\text{snippet}(c_i) \cap \text{snippet}(c_j) = \varnothing\;\text{（無跨能力片段重疊污染）}$$

---

## Confirm（transpile-time 自審表，附 .js 標頭）
```
// [SkillFragmentResolver]
// Node:       {node-label} ({Triage type})
// Capability: {c1}, {c2}, ...
// Skills:     {s1}→{inject:core|fallback}, {s2}→{...}
// MECE:       ✅ / ❌ missing: {capability}
// SESE:       ✅ / ❌ overlap: {skill_i} ∩ {skill_j}
// Tokens:     {total} / {budget}
```

---

$$\delta(\text{skill-fragment-resolver}) = \text{CapabilityExtract}(\text{keyword heuristic} \to \{c_i\};\;\delta\text{層不注}) \to \text{SkillResolve}(c_i \to s_i:\;\text{Contract 全} \cup \text{Skill 全}) \to \text{SnippetExtract}(\texttt{inject:core}\text{ 優先} \mid \text{desc}+\delta\text{-line fallback；精度律；token 裁剪}) \to \text{Inject}(\text{prefix concat + MECE/SESE 自審表 emit → .js 標頭})\quad\text{作用域: [wjs] 內部 agent() only}$$

