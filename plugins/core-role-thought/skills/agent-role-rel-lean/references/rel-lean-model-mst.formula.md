---
note_type: formula
title: "rel-lean 工具 reference：MST 最小生成樹（Kruskal / Prim）"
skill: agent-role-rel-lean
tool_class: MST
created: 2026-06-13
related: [agent-role-rel-lean, rel-lean-model-core-triangle.formula]
---

# rel-lean 工具 Reference：MST 最小生成樹（Kruskal 1956 / Prim 1957）

$$\varphi(E,簡) = \text{MST}(\mathcal{V},\mathcal{E}) \Rightarrow \mathcal{E}^* \;\text{s.t.}\; |\mathcal{E}^*|=|\mathcal{V}|-1,\;\sum_{e \in \mathcal{E}^*} w(e) = \min,\;G(\mathcal{V},\mathcal{E}^*)\text{ 連通}$$

---

## 適用場景

$$\text{ToolChoice} \to \text{MST}: \begin{cases}
\text{邊權重可量化（成本/延遲/摩擦）} & \checkmark \\
\text{節點數} > 5 & \checkmark \\
\text{工程/電網/供應鏈/晶片 EDA} & \checkmark \\
\text{已有關係圖，需精簡非橋邊} & \checkmark \\
\text{求精確最優骨架（非近似）} & \checkmark
\end{cases}$$

---

## Kruskal 演算法（邊排序法）

$$\text{Kruskal}: \begin{cases}
\text{Step 1} & \text{列出所有邊，依} w(e) \text{ 從小到大排序} \\
\text{Step 2} & \text{初始化：每個節點自成一個連通分量（Union-Find）} \\
\text{Step 3} & \text{依序取邊：若邊兩端點屬不同連通分量 → 加入} \mathcal{E}^*\text{，合併分量} \\
\text{Step 4} & \text{若兩端點已在同一分量 → 跳過（加入會成環）} \\
\text{Step 5} & \text{重複至} |\mathcal{E}^*|=|\mathcal{V}|-1\text{（骨架完成）}
\end{cases}$$

$$\text{時間複雜度}: O(E \log E) \quad \text{（主要耗時在排序）}$$

$$\text{商業對應}: \text{邊 = 合作關係（成本/摩擦）；排序 = 成本由低到高選夥伴；確保每個業務端點可達}$$

---

## Prim 演算法（節點擴張法）

$$\text{Prim}: \begin{cases}
\text{Step 1} & \text{選任一起始節點} v_0 \in \mathcal{V}\text{，加入已訪集合} S=\{v_0\} \\
\text{Step 2} & \text{找所有「一端在} S\text{，一端在} \mathcal{V} \setminus S\text{」的邊中，選最小權重邊} e^* \\
\text{Step 3} & \text{將} e^*\text{加入} \mathcal{E}^*\text{，將新端點加入} S \\
\text{Step 4} & \text{重複至} S = \mathcal{V}\text{（所有節點納入骨架）}
\end{cases}$$

$$\text{時間複雜度}: O(E \log V) \text{（使用優先佇列）}$$

$$\text{商業對應}: \text{從核心夥伴出發，每次拉入成本最低的新夥伴，逐步建立骨架}$$

---

## 橋邊識別（Bridge Detection）

$$\text{橋邊定義}: e \in \mathcal{E}\text{ 是橋邊} \Leftrightarrow G(\mathcal{V},\mathcal{E} \setminus \{e\})\text{ 的連通分量數增加}$$

$$\text{橋邊識別（Tarjan 演算法）}: \begin{cases}
\text{DFS 遍歷，記錄} disc[v]\text{（發現時間）和} low[v]\text{（可達最小 disc）} \\
e=(u,v)\text{ 是橋邊} \Leftrightarrow low[v] > disc[u]
\end{cases}$$

$$\text{移除測試法（定性版）}: \begin{cases}
\text{假設移除邊 }e=(u,v) & \to \text{檢查} v\text{ 是否仍可從其他路徑觸達} u \\
\text{不可達} & \Rightarrow e\text{ 是橋邊，}\in \mathcal{E}^* \\
\text{仍可達} & \Rightarrow e\text{ 是冗餘邊，可剪}
\end{cases}$$

---

## 商業場景映射

$$\text{MST 商業存活}: L_3 \checkmark \quad \begin{cases}
\text{電網/電信} & \text{TCP/IP 路由（OSPF）；電力公司輸電骨架設計} \\
\text{供應鏈優化} & \text{Amazon Fulfillment Network；跨廠倉儲最小物流連結} \\
\text{晶片 EDA} & \text{PCB 佈線/VLSI（Steiner Tree = MST 變體）；Intel/TSMC 使用}
\end{cases}$$

$$\text{生態啟動（MVP Partner MST）}: \begin{cases}
\text{Apple App Store(2008)} & \text{Developer-Apple-Consumer；移除任一方 → 生態崩解} \\
\text{Uber 啟動} & \text{Driver-Uber-Rider；最小骨架城市切入} \\
\text{早期 AWS(2006)} & \text{Developer-S3/EC2-End User；先最少節點再擴展}
\end{cases}$$

---

## 代表工具

$$\text{Tool Set}: \begin{cases}
\text{NetworkX（Python）} & \text{nx.minimum\_spanning\_tree(G, algorithm='kruskal')} \\
\text{OR-Tools（Google）} & \text{供應鏈/車輛路徑最優化，內建 MST 子模組} \\
\text{Gephi} & \text{視覺化骨架；Betweenness Centrality 輔助橋邊確認} \\
\text{Kumu.io} & \text{關係圖精簡；手動 MST 視覺化}
\end{cases}$$

---

## 驗證清單

$$\text{MST 完成判準}: \begin{cases}
\checkmark & |\mathcal{E}^*| = |\mathcal{V}|-1 \\
\checkmark & G(\mathcal{V},\mathcal{E}^*)\text{ 連通（BFS/DFS 確認）} \\
\checkmark & \nexists\;\text{環路（無環樹形結構）} \\
\checkmark & \text{移除任一邊 → 圖不連通} \\
\checkmark & \text{新增任一邊 → 形成環路（無冗餘）}
\end{cases}$$

---

$$\delta(\text{MST}) = \mathcal{E} \xrightarrow{\text{Kruskal/Prim}} \mathcal{E}^* \;\text{s.t.}\; |\mathcal{E}^*|=|\mathcal{V}|-1,\;\text{連通},\;\min\;\sum w(e) \xrightarrow{\text{橋邊驗證}} \text{骨架交付}$$
