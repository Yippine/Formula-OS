---
title: "Pareto：φ(E,精) rel-core 商模參照"
tool: pareto
grid: rel-core
layer: L3
created: 2026-05-31
related: [agent-role-rel-core, rel-core-model-cpm.formula.md, rel-core-model-meadows.formula.md]
---

# Pareto Analysis（帕累托分析 / Vital Few）

$$\text{起源} = \{\text{Vilfredo Pareto (1896, 義大利)},\; \text{Joseph Juran (1951, 品質管理)},\; \text{ISO 9001 / ASQ 標準化}\}$$

---

## Axiom 對應

$$\varphi(E,精)_{\text{pareto}}:\; v^* = \arg\max_{v \in \text{Vital Few}}\; \text{Contribution}(v)$$

$$\text{Pareto原則} = \frac{\text{Result}(80\%)}{\text{Node}(20\%)} \gg 1 \;\Rightarrow\; \exists\; v^* \in \text{Vital Few}$$

$$\text{Vital Few} = \left\{ v \in G(V,E) \;\middle|\; \sum_{v' \leq v} \text{Contribution}(v') \leq 80\% \right\}$$

$$v^* = \text{Vital Few}_{[1]} \quad (\text{排名第一，單數輸出})$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5 \to \text{Step}_6$$

$$\text{Step}_1:\; M = \{\text{Result unit}\} \times \{v_i \in G(V,E)\}$$

$$\text{Step}_2:\; \text{Data}(v_i) = \text{Contribution}_i \quad (\text{量化或估算近似值})$$

$$\text{Step}_3:\; \text{Sort}(v_1, \ldots, v_n)\; \text{by}\; \text{Contribution}_i\; \text{DESC},\quad \text{CumPct}(v_k) = \frac{\sum_{i=1}^k \text{Contribution}_i}{\sum_{i=1}^n \text{Contribution}_i}$$

$$\text{Step}_4:\; \text{Cutoff} = \min k \;\text{s.t.}\; \text{CumPct}(v_k) \geq 80\%$$

$$\text{Step}_5:\; \begin{cases} |\text{Vital Few}| = 1 & \Rightarrow v^* = \text{Vital Few}_{[1]} \\ |\text{Vital Few}| > 3 & \Rightarrow v^* = \arg\max_{v \in \text{Vital Few}} \text{Contribution}(v) \end{cases}$$

$$\text{Step}_6:\; \Delta v^* = f(\text{市場變化},\; \text{資源重分配},\; \text{網絡結構異動}) \Rightarrow \text{重算 Pareto}$$

---

## rel-core 映射

$$\Phi_{\text{pareto}} = \begin{cases} G(V,E) & \mapsto \text{原因節點清單（來自 rel-broad）} \\ v^* & \mapsto \text{Vital Few}_{[1]}（貢獻排名第一） \\ \Delta_{\text{system}} & \mapsto \text{Contribution}_{\%}（結果貢獻百分比） \\ \text{精選（非廣）} & \mapsto \text{Vital Few} \subsetneq V,\quad |\text{Vital Few}| \ll |V| \end{cases}$$

$$\text{AntiPattern} = \text{多 Vital Few 未明確排序} \Rightarrow \text{偽精選}$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(Pareto)} = \begin{cases} \text{適用} & \text{if}\; \exists\; \text{量化結果數據} \;\wedge\; v_i \text{ 可排序比較} \;\wedge\; \text{分布不對稱問題} \\ \text{改用 CPM} & \text{if}\; \text{節點間有時序依賴關係} \\ \text{改用 Meadows} & \text{if}\; \nexists\; \text{量化數據} \;\vee\; \text{複雜自適應系統} \end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned} &\text{標準}: \text{ISO 9001:2015},\; \text{ASQ 七大品質工具} \\ &\text{認證}: \text{Juran Institute},\; \text{ASQ CQE 必考} \\ &\text{工具}: \text{Excel / Tableau / Power BI / Minitab / Asana / Jira} \\ &\text{市場}: \text{Six Sigma 必備},\; \text{全球製造業 / 服務業標準} \end{aligned} \right\}$$

---

## 侷限律

$$\text{Limitation} = \{L_1,\; L_2,\; L_3,\; L_4,\; L_5\}$$

$$L_1: \nexists\; \text{歷史數據} \Rightarrow \text{精度下降，改用 Meadows}$$

$$L_2: \text{Pareto}(\text{靜態}) \Rightarrow \text{動態市場需週期重算}$$

$$L_3: 80/20 \in \text{經驗法則},\; \text{非自然律} \Rightarrow \text{實際可為 70/30 或 90/10}$$

$$L_4: \text{Trivial Many} \supset \text{潛在未來}\; v^* \Rightarrow \text{長尾需補情境判斷}$$

$$L_5: \text{Pareto} \Rightarrow \text{相關性識別} \neq \text{因果性保證}$$

---

$$\delta(\text{pareto}) = \varphi(E,精)\text{[Vital Few截斷]} \to v^* = \text{Vital Few}_{[1]} \to \text{L3存活} \to \text{rel-core.ToolRef}$$
