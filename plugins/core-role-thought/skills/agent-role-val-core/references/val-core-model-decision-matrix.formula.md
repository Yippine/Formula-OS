---
title: "加權決策矩陣：φ(V,精) val-core 商模參照"
tool: decision-matrix
grid: val-core
layer: L3
created: 2026-06-05
related: [agent-role-val-core, val-core-model-okr, val-core-model-north-star]
---

# Weighted Decision Matrix（加權決策矩陣）

$$\text{起源} = \{\text{Benjamin Franklin (1772, 道德代數)},\; \text{現代化: Excel/Miro/Notion},\; \text{多準則決策分析（MCDA）標準}\}$$

---

## Axiom 對應

$$\varphi(V,精)_{\text{decision-matrix}}:\; w_{\max}\text{（最高權重標準）} = c^*\text{ 候選} \to \text{val-core Axiom 統攝性測試驗證}$$

$$\text{矩陣結構}: \begin{cases}
\text{標準列 }c_i & \text{所有評估維度（來自 val-broad）} \\
\text{權重 }w_i & \text{每個標準的相對重要性}，\sum w_i = 1 \\
\text{選項行 }o_j & \text{待評估的所有選項} \\
\text{得分 }s_{ij} & o_j\text{ 在 }c_i\text{ 的表現分數}
\end{cases}$$

$$\text{總分}: \text{Score}(o_j) = \sum_i w_i \cdot s_{ij}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{建立矩陣框架}: \text{標準列} \{c_i\}\text{（來自 val-broad）} \times \text{選項行} \{o_j\}$$

$$\text{Step}_2:\; \text{權重分配}: \forall c_i,\; \text{比較相對重要性} \to w_i \in [0,1],\; \sum w_i = 1$$

$$\text{Step}_3:\; \text{評分}: \forall (c_i, o_j),\; s_{ij} \in \{1,2,3,4,5\}\text{（或 0-10）}$$

$$\text{Step}_4:\; \text{計算加權總分並排序}: \text{Score}(o_j) = \sum_i w_i \cdot s_{ij}$$

$$\text{Step}_5:\; \text{識別 }c^*\text{ 候選}: w_{\max} = \arg\max_i w_i \to \text{val-core 統攝性測試（四問）}$$

---

## val-core 映射

$$\Phi_{\text{decision-matrix}} = \begin{cases}
\text{標準列} \{c_i\} & \mapsto \mathcal{C}\text{（val-broad 輸出的全部評估標準）} \\
w_{\max} & \mapsto c^*\text{ 候選（最高相對重要性標準）} \\
\text{加權排序} & \mapsto \text{val-core Step 2 候選識別（量化策略）} \\
\text{矩陣總分} & \mapsto \text{決策選項排序（val-core 的副產品，非主輸出）}
\end{cases}$$

$$\text{val-core 升階律}: \text{矩陣找 }w_{\max}\text{（量化識別候選）} \to \text{OKR O 測試（驗證統攝性）} \to \text{North Star（量化 }c^*\text{）}$$

$$\text{DataFlow}: \underbrace{\text{矩陣.out}(w_{\max}\text{ + 各標準影響力排序})}_{\text{候選識別}} \xrightarrow{c^*\text{ 候選}} \underbrace{\text{OKR O 測試.in}}_{\text{統攝性驗證}}$$

---

## 工具判斷律

$$\text{Select(加權矩陣)} = \begin{cases}
\text{適用} & \text{多準則比較} \wedge c_i\text{ 無法感性追溯} \wedge \text{需量化客觀化評估} \\
\text{適用} & \text{採購評估/產品優先序/策略選擇：已有標準清單，需排序} \\
\text{改用 OKR O} & c^*\text{ 可透過 KR 逆向追溯（感性策略更直觀）} \\
\text{改用 North Star} & \text{已確認 }c^*\text{，需量化追蹤指標形式}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{Franklin 1772；MCDA（Multiple Criteria Decision Analysis）學術標準} \\
&\text{認證}: \text{PMP（Decision Matrix 必考工具）；ASQ 品質工具} \\
&\text{工具}: \text{Excel/Google Sheets + Miro 決策矩陣模板 + Notion 資料庫 + Decision Matrix Pro} \\
&\text{市場}: \text{產品管理/採購評估/策略規劃/人才招募全球通用工具}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{權重分配主觀性高} \Rightarrow \text{需利益相關者共識（回 val-broad 多視角窮舉）}$$

$$L_2:\; w_{\max}\text{ 不一定是 }c^* \Rightarrow \text{矩陣只識別候選，統攝性測試（四問）才能確認}$$

$$L_3:\; \text{線性加法假設（各標準獨立）} \Rightarrow \text{標準間相互作用（如 CE × 品質 相關）需補充分析}$$

$$L_4:\; \text{靜態評分} \Rightarrow \text{動態市場需重跑矩陣；建議標記「評分時間戳」}$$

---

$$\delta(\text{decision-matrix}) = \varphi(V,精)\text{[量化多準則]} \to \sum w_i \cdot s_{ij} \to w_{\max}=c^*\text{候選} \to \text{val-core.統攝性測試}$$
