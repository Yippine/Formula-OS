---
title: "Taxonomy / IA：φ(S,廣) space-broad 商模參照"
tool: taxonomy
grid: space-broad
layer: L3
created: 2026-06-05
related: [agent-role-space-broad, space-broad-model-issue-tree.formula, space-broad-model-mindmap.formula]
---

# Taxonomy / Information Architecture（分類學 / 資訊架構）

$$\text{起源} = \{\text{Rosenfeld \& Morville (1998, 資訊架構)},\; \text{圖書館學 + 認知科學},\; \text{知識管理/UX/SEO 架構標準}\}$$

---

## Axiom 對應

$$\varphi(S,廣)_{\text{taxonomy}}:\; \text{Taxonomy = 對大型信息空間做 MECE 分類的工程化方法}$$

$$\text{Taxonomy 三類型}: \begin{cases}
\text{嚴格層次（Strict Hierarchy）} & \text{每節點只有一個父節點（強 ME）— 適合組織知識庫} \\
\text{多元等級（Polyhierarchy）} & \text{節點可有多個父節點（弱 ME，強 CE）— 適合標籤系統} \\
\text{平面分類（Flat Taxonomy）} & \text{無層次，僅標籤（MECE 標記式）— 適合快速標注}
\end{cases}$$

$$\text{目標}: \text{建立可長期維護、工程化的 MECE 分類體系（而非一次性框架）}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{選擇 Taxonomy 類型（Strict/Poly/Flat）} + \text{確認長期維護需求（用戶量/更新頻率）}$$

$$\text{Step}_2:\; \text{定義根節點}(X)\text{ 和第一層類別} \{C_1, ..., C_n\}，\text{確認切割維度唯一}$$

$$\text{Step}_3:\; \text{MECE 驗證}: \begin{cases}
\text{Strict Hierarchy} & \text{每節點唯一父節點（ME 強制）} \\
\text{Polyhierarchy} & \text{標記多重父節點（CE 優先，ME 放鬆）} \\
\text{Flat} & \text{標籤不重疊（ME 優先，CE 靠標籤密度）}
\end{cases}$$

$$\text{Step}_4:\; \text{建立術語表（Controlled Vocabulary）}: \text{每個節點定義 + 同義詞 + 排除詞}$$

$$\text{Step}_5:\; \text{維護協議}: \text{新增節點 → MECE 重驗 → 版本化 → 上線}$$

---

## space-broad 映射

$$\Phi_{\text{taxonomy}} = \begin{cases}
\text{根節點} & \mapsto X\text{（space-broad 分析主題）} \\
\text{第一層類別} & \mapsto \text{頂層 MECE 類別（space-broad 核心輸出）} \\
\text{嚴格層次} & \mapsto \text{space-broad → space-deep 的自然延伸（廣度奠基，深度展開）} \\
\text{術語表} & \mapsto \text{每個類別的「操作定義（什麼算/不算）」= space-broad T₃ 條件}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{MindMap.out + IssueTree.out}(\text{MECE 驗證通過})}_{\text{分類框架}} \xrightarrow{\text{工程化固化}} \underbrace{\text{Taxonomy.in}(\text{術語表 + 維護協議})}_{\text{長期維護}}$$

---

## 工具判斷律

$$\text{Select(Taxonomy)} = \begin{cases}
\text{適用} & \text{知識管理/產品分類 + 長期維護需求 + 工程化 MECE} \\
\text{適用} & \text{SEO 內容架構 + 企業內容分類 + 多語言標準化} \\
\text{改用 Issue Tree} & \text{一次性諮詢診斷，無需長期維護，10-20分鐘交付} \\
\text{改用 Mind Map} & \text{初期探索發散，分類維度尚未確定}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{ISO 25964（Thesauri）；IA Institute 標準；W3C SKOS 本體論} \\
&\text{認證}: \text{IxDF IA 認證；IAI（資訊架構研究所）} \\
&\text{工具}: \text{Confluence（企業知識庫）+ PoolParty（語義分類）+ Protégé（本體論）+ Google Taxonomy} \\
&\text{市場}: \text{電商產品分類/SEO 架構/企業知識管理/政府開放數據標準廣泛採用}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{建立成本高（術語表 + 維護協議）} \Rightarrow \text{一次性分析改用 Issue Tree}$$

$$L_2:\; \text{Polyhierarchy 打破嚴格 ME} \Rightarrow \text{若需強 MECE，選 Strict Hierarchy}$$

$$L_3:\; \text{靜態分類框架} \Rightarrow \text{動態演變場景需版本管理（semver 策略）}$$

$$L_4:\; \text{分類主觀性難以消除} \Rightarrow \text{術語委員會機制（Governance）確保一致性}$$

---

$$\delta(\text{taxonomy}) = \varphi(S,廣)\text{[工程化MECE]} \to \text{Strict/Poly/Flat選型} \to \text{術語表} \to \text{space-broad.長期維護}$$
