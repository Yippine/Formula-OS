---
title: "Mind Map：φ(S,廣) space-broad 商模參照"
tool: mindmap
grid: space-broad
layer: L3
created: 2026-06-05
related: [agent-role-space-broad, space-broad-model-issue-tree.formula, space-broad-model-taxonomy.formula]
---

# Mind Map（心智圖）

$$\text{起源} = \{\text{Tony Buzan (1974)},\; \text{XMind（台灣，500萬+ 用戶）},\; \text{MindManager（Corel）+ Miro 協作生態}\}$$

---

## Axiom 對應

$$\varphi(S,廣)_{\text{mindmap}}:\; \text{心智圖 = 視覺化的廣度優先橫向發散工具，MECE 的視覺呈現層}$$

$$\text{核心結構}: \begin{cases}
\text{中心主題} & X\text{（要分類的主題）} \\
\text{主分支} & \text{MECE 頂層類別（理想情況互斥）} \\
\text{子分支} & \text{每個類別的下層展開（縱向，屬 space-deep）} \\
\text{連接線} & \text{跨分支關係（補充 MECE 的非層次關係）}
\end{cases}$$

$$\text{發散策略}: \text{先不管 ME/CE，先求覆蓋（Brainstorm First）} \to \text{後收斂為 MECE（Issue Tree 驗證）}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4$$

$$\text{Step}_1:\; \text{中心主題}(X)\text{ 置中，啟動 Brainstorm Mode（禁止自我審查）}$$

$$\text{Step}_2:\; \text{橫向發散主分支}: \text{從中心發散所有可能類別} \{B_1, B_2, ...\}，\text{先求覆蓋（CE 優先）}$$

$$\text{Step}_3:\; \text{整理主分支}: \text{合併重疊分支（ME 優化）} + \text{確認切割維度一致（同層單一維度律）}$$

$$\text{Step}_4:\; \text{輸出 MECE 主分支清單} \to \text{交 Issue Tree 做 ME+CE 正式驗證}$$

---

## space-broad 映射

$$\Phi_{\text{mindmap}} = \begin{cases}
\text{中心主題} & \mapsto X\text{（space-broad 分析主題）} \\
\text{主分支} & \mapsto \text{頂層分類候選（未驗證的 MECE 草稿）} \\
\text{發散優先} & \mapsto \text{space-broad Step 2：DraftCategories（腦力激盪型）} \\
\text{子分支} & \mapsto \text{注意：子分支屬 space-deep，space-broad 僅做主分支}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{MindMap.out}(\text{橫向分支清單，覆蓋優先})}_{\text{發散}} \xrightarrow{\text{類別候選列表}} \underbrace{\text{IssueTree.in}(\text{ME+CE 驗證})}_{\text{收斂}} \xrightarrow{\text{通過 MECE}} \underbrace{\text{Taxonomy.in}(\text{固化})}_{\text{長期維護}}$$

---

## 工具判斷律

$$\text{Select(Mind Map)} = \begin{cases}
\text{適用} & \text{腦力激盪/創意發散場景} \wedge \text{不確定分類維度時先探索} \\
\text{適用} & \text{協作場景（群組便利貼 → MECE 分類）} \\
\text{改用 Issue Tree} & \text{已知切割維度，需要邏輯嚴謹性，直接結構化} \\
\text{改用 Taxonomy} & \text{知識管理/產品分類，需長期工程化維護}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{Tony Buzan Institute；全球教育/企業培訓標準工具} \\
&\text{認證}: \text{XMind Certified；Buzan Licensed Instructor（BLI）} \\
&\text{工具}: \text{XMind（500萬+ 用戶）+ MindManager（Corel, \$349/年）+ Miro + Coggle} \\
&\text{市場}: \text{產品設計/專案管理/教學/顧問簡報廣泛採用；XMind Copilot AI 自動生成}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{心智圖天然放棄嚴格 ME} \Rightarrow \text{輸出後必須 Issue Tree 驗證，不可直接使用}$$

$$L_2:\; \text{自由格式易失焦} \Rightarrow \text{限制主分支數量（建議 5-9 個），避免過度發散}$$

$$L_3:\; \text{視覺工具難以版本控制} \Rightarrow \text{協作後需文字化輸出（轉 Issue Tree 或 Taxonomy）}$$

$$L_4:\; \text{子分支易混入 space-deep 工作} \Rightarrow \text{空間廣度（廣）只做主分支層，止步於此}$$

---

$$\delta(\text{mindmap}) = \varphi(S,廣)\text{[發散優先]} \to \text{橫向主分支（CE 優先）} \to \text{ME 整理} \to \text{IssueTree 驗證入口}$$
