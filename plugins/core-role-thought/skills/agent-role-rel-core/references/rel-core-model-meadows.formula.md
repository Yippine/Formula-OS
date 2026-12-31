---
title: "Meadows：φ(E,精) rel-core 商模參照"
tool: meadows
grid: rel-core
layer: L3
created: 2026-05-31
related: [agent-role-rel-core, rel-core-model-pareto.formula.md, rel-core-model-cpm.formula.md]
---

# Meadows Leverage Points（十二槓桿點框架）

$$\text{起源} = \{\text{Donella H. Meadows (1997, MIT)},\; \text{《Thinking in Systems》(2008)},\; \text{IPCC / UN SDGs / OECD 標準工具}\}$$

---

## Axiom 對應

$$\varphi(E,精)_{\text{meadows}}:\; v^* = \arg\max_{v \in G}\; \text{LeverageLevel}(v) \in \{L_1, L_2, L_3, L_4\}$$

$$\text{Meadows框架} = \{L_i\}_{i=1}^{12},\quad L_1 \succ L_2 \succ \cdots \succ L_{12}\;(\text{槓桿力遞減})$$

$$v^* = \arg\max_{L_i \in \{L_1..L_4\}}\;\left[\text{LeverageLevel}(L_i) \times \text{Feasibility}(L_i)\right]$$

$$\text{特性}:\; v^* \;\text{不依賴量化數據} \Rightarrow \text{唯一可處理複雜非量化系統的 rel-core 工具}$$

---

## 十二槓桿點

$$\text{LeveragePoint}_{1..12} = \begin{cases} L_1: & \text{改變典範（系統存在的思維模式）}& \text{最高} \\ L_2: & \text{改變系統目標}& \text{極高} \\ L_3: & \text{改變自我組織能力}& \text{很高} \\ L_4: & \text{改變規則（誰有什麼規則）}& \text{高} \\ \hline L_5: & \text{改變資訊流（誰獲得什麼資訊）}& \text{中高} \\ L_6: & \text{改變強化回饋環增益}& \text{中} \\ L_7: & \text{改變負回饋環強度}& \text{中} \\ L_8: & \text{改變延遲（相對系統變化速率）}& \text{中低} \\ \hline L_9: & \text{改變存量-流量結構}& \text{低中} \\ L_{10}: & \text{改變物質流量大小}& \text{低} \\ L_{11}: & \text{改變緩衝區大小}& \text{很低} \\ L_{12}: & \text{改變常數/參數/數字}& \text{最低} \end{cases}$$

$$\text{rel-core 首選域} = \{L_1, L_2, L_3, L_4\} \quad (\text{高槓桿層，}v^*\text{ 候選集合})$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5 \to \text{Step}_6$$

$$\text{Step}_1:\; \text{System Boundary} = \{\text{Stocks},\; \text{Flows},\; \text{Feedback Loops}\} \quad (\text{來自 rel-broad 輸出})$$

$$\text{Step}_2:\; \text{FeedbackMap} = \{R_i\}_{i=1}^m \cup \{B_j\}_{j=1}^k \quad (R=\text{強化環},\; B=\text{負回饋環})$$

$$\text{Step}_3:\; \text{Classify}(\text{intervention}_k) \in \{L_1, \ldots, L_{12}\}$$

$$\text{Step}_4:\; \text{Priority}(L_i) = \text{LeverageLevel}(L_i) \times \text{Feasibility}(L_i),\quad \text{CandidateSet} = \{L_i \mid i \leq 4\}$$

$$\text{Step}_5:\; v^* = \begin{cases} \arg\max_{L_i \in \{L_1,L_2\}} \text{Feasibility}(L_i) & \text{if}\; \text{Feasibility}(L_1 \vee L_2) > \theta \\ \arg\max_{L_i \in \{L_3,L_4\}} \text{Feasibility}(L_i) & \text{if}\; \text{Feasibility}(L_1 \wedge L_2) \leq \theta \end{cases}$$

$$\text{Step}_6 \;(\text{選做}):\; \text{CLD Simulation} \Rightarrow \text{驗證 }v^*\text{ 介入無意外反作用回饋環}$$

---

## rel-core 映射

$$\Phi_{\text{meadows}} = \begin{cases} G(V,E) & \mapsto \text{系統存量-流量-回饋環結構} \\ v^* & \mapsto \text{最高槓桿且可執行的單一介入點（}L_1\text{-}L_4\text{ 中首要）} \\ \Delta_{\text{system}} & \mapsto \text{介入後系統行為改變幅度（定性）} \\ E & \mapsto \text{回饋環連結（強化/負向）} \\ \text{精選（非廣）} & \mapsto \{L_1..L_4\} \subsetneq \{L_1..L_{12}\} \end{cases}$$

$$\text{AntiPattern} = \text{選擇 }L_{12}\text{ 數字調整} \Rightarrow \text{低槓桿，rel-core 禁止作為 }v^*$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(Meadows)} = \begin{cases} \text{適用} & \text{if}\; \text{複雜自適應系統} \;\wedge\; \nexists\;\text{量化數據} \;\wedge\; \text{結構性根源問題} \\ \text{改用 Pareto} & \text{if}\; \exists\;\text{可排序量化數據}（\text{靜態分布問題}） \\ \text{改用 CPM} & \text{if}\; \exists\;\text{明確任務依賴邊界}（\text{有限系統}） \end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned} &\text{政策框架}: \text{IPCC 氣候政策（L1/L2 典範介入）},\; \text{UN SDGs} \\ &\text{標準}: \text{OECD《Systems Approaches to Public Sector Challenges》(2017)} \\ &\text{學術}: \text{System Dynamics 必讀},\; \text{MIT Sloan Management Review} \\ &\text{認證}: \text{Systems Thinking Alliance},\; \text{Wharton 商學院系統思考模組} \\ &\text{工具}: \text{Kumu.io / Vensim / Stella Architect / Miro / Mural} \\ &\text{案例}: \text{芬蘭教育改革（L2）},\;\text{紐西蘭福祉預算（L2）} \end{aligned} \right\}$$

---

## 侷限律

$$\text{Limitation} = \{L_1,\; L_2,\; L_3,\; L_4,\; L_5,\; L_6\}$$

$$L_1: \text{L1-L4槓桿力評估} \Rightarrow \text{主觀性風險，缺乏客觀判準}$$

$$L_2: \text{高槓桿點}（L_1/L_2）\Rightarrow \text{既得利益阻力最大}$$

$$L_3: \text{L1-L4介入效益} \Rightarrow \text{時間尺度} \in [\text{數年},\; \text{數十年}]$$

$$L_4: \text{複雜系統介入} \Rightarrow \text{非線性效應難預測}，\nexists\;\text{完全涵蓋模型}$$

$$L_5: \{L_i\}_{i=1}^{12} = \text{啟發工具} \neq \text{剛性分類} \Rightarrow \text{生搬硬套遮蔽洞察}$$

$$L_6: \exists\;\text{明確量化數據} \Rightarrow \text{Meadows 屬過度設計，改用 Pareto / CPM}$$

---

$$\delta(\text{meadows}) = \varphi(E,精)\text{[LeverageLevel排序]} \to v^* = \{L_1..L_4\}_{\text{max feasible}} \to \text{L3存活} \to \text{rel-core.ToolRef}$$
