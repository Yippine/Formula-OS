---
name: skill-link
description: skill-link
desc-omitted: grammar
argument-hint: "[source-skill] [relation: blocked-by|references|related] [target-skill]"
layer: 4
blocked-by: []
blocks: []
references: [skills-contract]
related: [skill-sort]
type: crud
context-cost: light
user-invocable: true
disable-model-invocation: false
scope: core
---
# Skill Link
## 定義
$$\text{SkillLink}(A, B) = \text{Resolve}(A,B) \to \text{RelationSelect} \to \text{CycleCheck?} \to \text{BiUpdate} \to \text{Confirm}$$
## 規則
$$\text{SymmetryLaw}: \forall s \in \text{Skills},\; s.\text{frontmatter} \supseteq \{blocked\text{-}by: [],\; blocks: [],\; references: [],\; related: []\}$$
## 架構
無腳本／hook；純流程 skill，呼叫 skills-contract
## Step 1: Resolve
$$A = \text{args}[0] \mid \text{Ask},\quad \text{Relation} = \text{args}[1] \mid \text{Ask},\quad B = \text{args}[2] \mid \text{Ask}$$

$$\text{Verify}: \texttt{.claude/skills/\{A\}/SKILL.md}\;\exists \wedge \texttt{.claude/skills/\{B\}/SKILL.md}\;\exists$$

## Step 2: RelationSelect
$$\text{Relation} \in \begin{cases}
blocked\text{-}by & A \text{ 依賴 B 先正確存在（執行前置依賴）} \\
references & A \text{ 的 formula/設計源自 B（設計引用，RelationLaw 統一欄位）} \\
related & A \text{ 與 B 操作性相關（對等連結，RelationLaw 統一欄位）}
\end{cases}$$

> 三者正交。例：`skill-sort references skills-contract`；`skill-create blocked-by skills-contract`；`skill-update related skill-audit`。

## Step 3: CycleCheck（僅 blocked-by）
$$blocked\text{-}by: \text{BFS}(A \to B \to \cdots \to A?) \to \text{Cycle?} \xrightarrow{\text{exists}} \text{中止} + \text{報告 Cycle 路徑}$$

$$references,\; related: \text{CycleCheck 不做}$$

> `references`：BiLinkLaw 已保證有向性（A.references→B，B.related←A 為 backlink）。若 A references B 且 B references A，屬冗餘設計，應改為 `A related B`（對等）。故不存在需要 CycleCheck 的 cycle 語義問題。
> `related`：對稱雙向連結本身就是 cycle（A↔B），允許且合理，無需 check。

## Step 4: BiUpdate（非對稱雙向標記）
**blocked-by（執行依賴）**：

$$\text{A.SKILL.md}: blocked\text{-}by \mathrel{+}= [B]$$
$$\text{B.SKILL.md}: blocks \mathrel{+}= [A]$$

**references（設計引用，RelationLaw BiLinkLaw）**：

$$\text{A.SKILL.md}: references \mathrel{+}= [B]$$
$$\text{B.SKILL.md}: related \mathrel{+}= [A] \quad \text{（B 收到 backlink）}$$

**related（對等連結，RelationLaw 對稱雙向）**：

$$\text{A.SKILL.md}: related \mathrel{+}= [B]$$
$$\text{B.SKILL.md}: related \mathrel{+}= [A]$$

**四欄位對稱律（所有 SKILL.md 必須預先存在，初始值為 []）**：

```yaml
blocked-by: []   # 執行依賴（有 CycleCheck）
blocks: []       # BiUpdate 寫入（被哪些 skill 依賴）
references: []   # 設計引用（RelationLaw 統一欄位）
related: []      # 對等連結（RelationLaw 統一欄位）
```

## Step 5: Confirm
```
✅ Skill linked

A: {source-skill}  →[{relation}]→  B: {target-skill}
A updated: {blocked-by|references|related} += [{B}]
B updated: {blocks|related|related} += [{A}]
```

---

$$\delta(\text{skill-link}) = \text{Resolve}(A,B) \to \text{RelationSelect}(blocked\text{-}by \mid references \mid related) \to \text{CycleCheck}(blocked\text{-}by) \to \text{BiUpdate}(\text{asymmetric}) \to \text{Confirm}$$

