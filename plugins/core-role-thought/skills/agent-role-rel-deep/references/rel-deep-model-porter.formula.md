---
title: "Porter 五力：φ(E,深) rel-deep 商模參照"
tool: porter
grid: rel-deep
layer: L3
created: 2026-06-05
related: [agent-role-rel-deep, rel-deep-model-sd.formula, rel-deep-model-toc.formula]
---

# Porter's Five Forces（五力分析）

$$\text{起源} = \{\text{Michael Porter (1979, Harvard Business Review)},\; \text{McKinsey/BCG/Bain 標配},\; \text{策略管理 30+ 年標準}\}$$

---

## Axiom 對應

$$\varphi(E,深)_{\text{porter}}:\; \text{五力} = \text{產業結構深層機制的可操作映射}$$

$$\text{Porter原則} = \text{產業獲利能力} \leftarrow \text{結構決定論（五條深層力量決定關係性質）}$$

$$\text{五力}: \begin{cases}
F_1 & \text{現有競爭者對抗（Rivalry）— 利益互動的核心戰場} \\
F_2 & \text{新進入者威脅（New Entrants）— 結構壁壘的動態壓力} \\
F_3 & \text{替代品威脅（Substitutes）— 根本依賴的替換可能} \\
F_4 & \text{買方議價力（Buyer Power）— 資訊與轉換成本的根本依賴} \\
F_5 & \text{供應商議價力（Supplier Power）— 資源控制的根本依賴}
\end{cases}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{Define}(A \leftrightarrow B)\text{關係目標，確認分析的「關係對」}$$

$$\text{Step}_2:\; \forall F_i \in \{F_1..F_5\},\; \text{Assess}(F_i) \in \{\text{高}/\text{中}/\text{低}\} + \text{機制描述}$$

$$\text{Step}_3:\; \text{PenetrateLayer}_3:\; \text{問「五力背後是什麼讓它如此強/弱？」} \to \text{識別結構機制}$$

$$\text{Step}_4:\; \text{PenetrateLayer}_4:\; \text{問「這個結構背後的根本依賴是？」} \to \begin{cases}
\text{轉換成本（Switching Cost）} \\
\text{規模經濟（Scale Economics）} \\
\text{資訊不對稱（Information Asymmetry）} \\
\text{網絡效應（Network Effects）}
\end{cases}$$

$$\text{Step}_5:\; \text{Output} = \text{五力結構圖} + \text{根本機制候選列表（供 SD/TOC 深化）}$$

---

## rel-deep 映射

$$\Phi_{\text{porter}} = \begin{cases}
F_1\text{（競爭）} & \mapsto \text{Layer}_2\text{（結構互動）：制度/市場規則層} \\
F_2/F_3\text{（威脅）} & \mapsto \text{Layer}_3\text{（利益互動）：誘因結構} \\
F_4/F_5\text{（議價力）} & \mapsto \text{Layer}_4\text{（根本依賴）：資源控制/資訊不對稱} \\
\text{五力背後} & \mapsto \text{技術壁壘/轉換成本/網絡效應（不可再問）}
\end{cases}$$

$$\text{深穿律}:\; \text{五力值（高/低）} \neq \text{rel-deep 輸出；五力的根本機制才是 Layer}_4$$

$$\text{DataFlow}:\; \text{Porter.out}(\text{五力結構圖 + 根本機制候選}) \xrightarrow{\text{結構機制列表}} \text{SD.in 或 TOC CRT.in}$$

---

## 工具判斷律

$$\text{Select(Porter)} = \begin{cases}
\text{適用} & \text{策略/競爭場景} \wedge \text{需識別產業結構深層機制} \wedge \text{30分鐘快速框架需求} \\
\text{改用 SD} & \text{需要動態模擬反饋迴路，Porter 無時間維度} \\
\text{改用 TOC} & \text{流程優化場景，關注最關鍵約束點（非產業結構）} \\
\text{組合} & \text{Porter 識別結構} \to \text{SD 建模動態機制} \to \text{TOC 定位根本約束}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{Harvard Business School 必修；MBA 策略課核心} \\
&\text{認證}: \text{McKinsey/BCG/Bain 全球諮詢業標配（30+ 年）} \\
&\text{工具}: \text{Miro 模板 + Creately + Strategyzer + 諮詢業內部模板} \\
&\text{市場}: \text{全球策略規劃/競爭分析/M\&A 盡職調查標準框架} \\
&\text{ROI 案例}: \text{Intel 用五力識別 CPU 製造壁壘，維持 10+ 年供應商議價優勢；Apple App Store 五力重構買方/供應商關係，平台 GMV 超 \$1T}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{靜態快照（Porter）} \Rightarrow \text{無法捕捉動態反饋機制 → 補 SD}$$

$$L_2:\; \text{Porter 假設產業邊界清晰} \Rightarrow \text{平台/生態系場景邊界模糊時適用性下降}$$

$$L_3:\; \text{五力評估主觀性高} \Rightarrow \text{需 Layer}_4\text{ 根本機制佐證，避免「現象描述即分析」}$$

$$L_4:\; \text{不含供應鏈外部衝擊（地緣政治/氣候）} \Rightarrow \text{搭配 PESTEL 補充宏觀因素}$$

---

$$\delta(\text{porter}) = \varphi(E,深)\text{[五力掃描]} \to F_1..F_5\text{機制識別} \to \text{Layer}_4\text{根本依賴} \to \text{rel-deep.ToolRef}$$
