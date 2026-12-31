---
title: "系統動力學 SD：φ(E,深) rel-deep 商模參照"
tool: sd
grid: rel-deep
layer: L3
created: 2026-06-05
related: [agent-role-rel-deep, rel-deep-model-porter.formula, rel-deep-model-toc.formula]
---

# System Dynamics（系統動力學）

$$\text{起源} = \{\text{Jay Forrester (1956, MIT)},\; \text{Vensim/Stella 工具生態},\; \text{存量-流量-反饋迴路建模標準}\}$$

---

## Axiom 對應

$$\varphi(E,深)_{\text{sd}}:\; \text{關係機制} = \text{看不見的反饋迴路} \to \text{SD 讓其可見、可模擬、可介入}$$

$$\text{SD核心}: \begin{cases}
\text{Stock（存量）} & \text{系統中累積的狀態（節點的「蓄水池」）} \\
\text{Flow（流量）} & \text{存量的變化速率（影響關係的強度）} \\
\text{Feedback Loop（反饋迴路）} & \text{關係機制的深層動力（R 增強 / B 調節）} \\
\text{Time Delay（時間延遲）} & \text{原因-效果間的延遲（隱性根本依賴）}
\end{cases}$$

$$\text{Layer}_4\text{映射}: \text{反饋迴路結構} = \text{關係的根本依賴（不可再問的機制）}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5$$

$$\text{Step}_1:\; \text{識別存量}\, S = \{s_1, s_2, ...\} \quad \text{（關係中各方的「狀態積累量」）}$$

$$\text{Step}_2:\; \text{識別流量}\, F = \{f_{ij}\} \quad \text{（流量決定存量的增減速率）}$$

$$\text{Step}_3:\; \text{繪製因果關係圖 CLD}: \begin{cases}
\text{正號（+）} & A \uparrow \Rightarrow B \uparrow \quad \text{（同向影響）} \\
\text{負號（-）} & A \uparrow \Rightarrow B \downarrow \quad \text{（反向影響）}
\end{cases}$$

$$\text{Step}_4:\; \text{識別迴路類型}: \begin{cases}
R\text{（增強迴路）} & \text{所有箭頭正號之積為正 → 加速增長/崩潰} \\
B\text{（調節迴路）} & \text{包含奇數個負號 → 趨向平衡/振盪}
\end{cases}$$

$$\text{Step}_5:\; \text{RootCause} = \text{主導迴路識別} + \text{時間延遲位置} \to \text{Layer}_4\text{根本依賴}$$

---

## rel-deep 映射

$$\Phi_{\text{sd}} = \begin{cases}
R\text{迴路} & \mapsto \text{關係中的正向強化機制（網絡效應/規模效應）} \\
B\text{迴路} & \mapsto \text{關係中的負向制約機制（資源稀缺/市場飽和）} \\
\text{時間延遲} & \mapsto \text{隱性根本依賴（政策延遲/技術採用週期）} \\
\text{CLD} & \mapsto \text{Layer}_1\text{→Layer}_4\text{ 的完整因果結構可視化}
\end{cases}$$

$$\text{DataFlow}:\; \text{Porter.out}(\text{根本機制候選}) \xrightarrow{\text{結構機制列表}} \text{SD.in}(\text{建模並模擬}) \xrightarrow{\text{反饋迴路圖}} \text{TOC.in}$$

---

## 工具判斷律

$$\text{Select(SD)} = \begin{cases}
\text{適用} & \text{複雜系統動態} \wedge \text{存在反饋迴路} \wedge \text{時間延遲關鍵} \\
\text{適用} & \text{政策評估（介入點效果需模擬）} \wedge \text{長期預測需求} \\
\text{改用 Porter} & \text{需快速識別結構，不需動態建模，30分鐘交付} \\
\text{改用 TOC} & \text{流程線性約束場景，非複雜自適應系統}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{MIT Sloan 決策實驗室；System Dynamics Society（1976-）} \\
&\text{認證}: \text{MIT SD 訓練；Vensim Professional 認證課程} \\
&\text{工具}: \text{Vensim（Ventana Systems, 1988）+ Stella Architect（isee Systems）+ Kumu} \\
&\text{市場}: \text{公共政策/國防/醫療供應鏈/製造業/金融系統廣泛採用} \\
&\text{ROI 案例}: \text{Shell 1970s「情境規劃」SD 模型預測石油危機，提前佈局節省數十億；CDC COVID-19 SD 模型指導疫苗分發優先序；波音 787 供應鏈 SD 建模發現 Tier-2 延遲根因，縮短交付週期 18\%}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{建模時間長（數小時至數天）} \Rightarrow \text{快速診斷場景改用 Porter}$$

$$L_2:\; \text{數據需求高（流量速率需量化）} \Rightarrow \text{缺數據時改用定性 CLD + TOC}$$

$$L_3:\; \text{模型正確性依賴邊界假設} \Rightarrow \text{GIGO（垃圾進垃圾出），需 Layer}_1\text{ 觀察驗證}$$

$$L_4:\; \text{複雜模型難溝通} \Rightarrow \text{交付 CLD（因果圖）而非完整 SFD（存量流量圖）}$$

---

$$\delta(\text{sd}) = \varphi(E,深)\text{[CLD+反饋迴路]} \to R/B\text{迴路識別} \to \text{時間延遲定位} \to \text{rel-deep Layer}_4$$
