---
title: "MECE Issue Tree：φ(S,廣) space-broad 商模參照"
tool: issue-tree
grid: space-broad
layer: L3
created: 2026-06-05
related: [agent-role-space-broad, space-broad-model-mindmap.formula, space-broad-model-taxonomy.formula]
---

# MECE Issue Tree（MECE 問題樹）

$$\text{起源} = \{\text{Barbara Minto (1963, McKinsey)},\; \text{金字塔原則（Pyramid Principle）},\; \text{全球諮詢業標準}\}$$

---

## Axiom 對應

$$\varphi(S,廣)_{\text{issue-tree}}:\; \text{Issue Tree = 把問題空間做 MECE 結構化分類的操作工具}$$

$$\text{Issue Tree 三形式}: \begin{cases}
\text{問題樹（Problem Tree）} & \text{「為什麼 X？」→ 橫向窮舉所有原因類別（MECE）} \\
\text{假設樹（Hypothesis Tree）} & \text{「X 是因為...？」→ MECE 假設空間} \\
\text{行動樹（Solution Tree）} & \text{「如何解決 X？」→ MECE 行動方案空間}
\end{cases}$$

$$\text{ME}:\; \forall i \neq j,\; \text{分支}_i \cap \text{分支}_j = \varnothing \quad \text{CE}:\; \bigcup_i \text{分支}_i = \text{問題空間}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{確認根問題}(X)\text{ + 選擇 Issue Tree 形式（問題/假設/行動）}$$

$$\text{Step}_2:\; \text{第一層分類}: \text{選擇單一切割維度} \to \text{生成 MECE 頂層分支} \{B_1, B_2, ..., B_n\}$$

$$\text{Step}_3:\; \text{ME 測試}: \forall i \neq j,\; \text{問「某元素是否同時屬於 }B_i\text{ 和 }B_j\text{？」→ 是 → 重定義}$$

$$\text{Step}_4:\; \text{CE 測試}: \text{問「是否有任何情況不屬於任何分支？」→ 是 → 補充或重定義}$$

$$\text{Step}_5:\; \text{遞迴展開}: \forall B_i \to \text{子 Issue Tree}（下層 MECE），直至「葉節點可直接驗證」$$

---

## space-broad 映射

$$\Phi_{\text{issue-tree}} = \begin{cases}
\text{根問題} & \mapsto X\text{（space-broad 的分析主題）} \\
\text{第一層分支} & \mapsto \text{頂層 MECE 類別（space-broad 核心輸出）} \\
\text{切割維度} & \mapsto \text{space-broad Step 1：Define(X) 的維度選擇} \\
\text{ME+CE 測試} & \mapsto \text{space-broad Step 3：MECEValidate}
\end{cases}$$

$$\text{DataFlow}: \underbrace{\text{IssueTree.out}(\text{MECE 分類框架})}_{\text{structure}} \xrightarrow{\text{通過 MECE 驗證}} \underbrace{\text{space-deep.in}(\text{縱向展開每個類別})}_{\text{後置格}}$$

---

## 工具判斷律

$$\text{Select(Issue Tree)} = \begin{cases}
\text{適用} & \text{諮詢/問題診斷場景} \wedge \text{需快速結構化} \wedge \text{10-20分鐘交付} \\
\text{適用} & \text{需要邏輯嚴謹性（可被客戶挑戰的框架）} \\
\text{改用 Mind Map} & \text{需要視覺化橫向發散，先求覆蓋再求結構} \\
\text{改用 Taxonomy} & \text{需長期維護的知識管理系統（工程化 MECE）}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{McKinsey/BCG/Bain/Deloitte 全球諮詢業必備} \\
&\text{認證}: \text{Minto Pyramid Principle 培訓；Case Interview 標準工具} \\
&\text{工具}: \text{Miro（協作 Issue Tree）+ Lucidchart + Creately + 諮詢公司內部模板} \\
&\text{市場}: \text{OKR 設計/產品優先序/策略規劃廣泛採用；Case Interview 必考}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{Issue Tree 假設問題邊界明確} \Rightarrow \text{問題定義模糊時，先用 Mind Map 探索再收斂}$$

$$L_2:\; \text{CE 難以窮盡}（\text{開放性問題}) \Rightarrow \text{接受「近似 CE + 標記已知缺口」（FuzzyDeliver）}$$

$$L_3:\; \text{強迫 MECE 可能過度簡化複雜現實} \Rightarrow \text{注意 polyhierarchy 場景（元素屬多類）}$$

$$L_4:\; \text{靜態結構} \Rightarrow \text{動態問題（時間演變）需搭配 time-broad 補充}$$

---

$$\delta(\text{issue-tree}) = \varphi(S,廣)\text{[三形式選擇]} \to \text{MECE分支生成} \to \text{ME+CE驗證} \to \text{space-broad.分類框架}$$
