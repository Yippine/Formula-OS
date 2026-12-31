---
title: "BML：φ(T,簡) time-lean 商模參照"
tool: bml
grid: time-lean
layer: L3
created: 2026-05-31
related: [agent-role-time-lean, time-lean-model-pdca.formula.md, time-lean-model-scrum.formula.md, time-lean-research-report.md]
---

# BML（Build-Measure-Learn / Lean Startup Loop）

$$\text{起源} = \begin{cases} \text{Eric Ries(2011):} & \text{《The Lean Startup》，豐田精實 → 新創移植} \\ \text{Steve Blank(2012):} & \text{Customer Development + BML 整合} \\ \text{Y Combinator(2005-):} & \text{矽谷頂尖加速器標準孵化方法論} \\ \text{IDEO/Design Thinking:} & \text{Prototype→Test 節奏與 B→M 高度重疊} \end{cases}$$

---

## Axiom 對應

$$\varphi(T,簡)_{\text{BML}}: C^*_{\min}(\text{BML}) = \min[B_t + M_t + L_t] \;\text{s.t.}\; \text{完整假設驗證} \wedge \text{Pivot/Persevere 決策輸出}$$

$$\text{實現機制} = \begin{cases} \text{Smoke Test:} & C^*_{\min}(\text{BML, Smoke}) = 24\text{-}48\text{ h} = B(\text{登陸頁}) + M(\text{轉換率}) + L(\text{繼續/停止}) \\ \text{Concierge MVP:} & \text{手動服務代替自動化；Build} \approx \text{數小時} \\ \text{Wizard of Oz:} & \text{前端自動化外觀，後端人工；隱藏建構成本} \end{cases}$$

> BML 的 $C^*_{\min}$ 實現核心：**Build 格天然包含 Plan（假設設計）與 Act（建構行動）**，Measure 對應 Observe，Learn = Check+Act 的決策輸出，形成最緊密的三格閉環。

---

## 操作公式

$$\text{Flow}_{\text{BML}} = \text{Idea} \xrightarrow{\text{假設設計}} B \xrightarrow{\text{MVP}} M \xrightarrow{\text{行為數據}} L \xrightarrow{\text{Pivot/Persevere}} \cdots$$

$$\text{Idea→Plan} = \{\text{核心假設}(\text{族群}\times\text{動機}\times\text{行為}),\; \text{最小測試設計},\; \text{成立標準}(\delta_{\text{threshold}})\}$$

$$B = \text{MVP Type} \in \{\text{Smoke Test, Concierge, WizardOfOz, Prototype}\} \;\text{s.t.}\; B_t = \min$$

$$M = \{\text{行為數據}(\text{點擊} \succ \text{問卷}),\; \text{Cohort Analysis},\; M_t \leq 48\text{ h window}\}$$

$$L = \begin{cases} \text{假設成立:} & \text{Persevere} \to \text{擴大} \\ \text{假設不成立:} & \text{Pivot} \to \text{修正假設} \to \text{下圈 Plan} \\ \text{數據不足:} & \text{調整 M 方法} \to \text{重跑 M 格} \end{cases}$$

---

## BML × val-lean DataFlow

$$\text{val-lean.out}(\text{Test Card}) \xrightarrow{\text{嵌入 Plan}} B \to M \to L \xrightarrow{\text{結論}} \text{val-lean.in}(\text{假設真偽驗證})$$

$$\text{DataFlow語意} = \begin{cases} \text{val-lean → time-lean:} & \text{確保每圈學習有明確目標（假設品質）} \\ \text{time-lean → val-lean:} & \text{確保假設跑得夠快（速度控制）} \\ \text{互補律:} & \text{假設量多} \Rightarrow \text{val-lean 先篩選最值得測試者} \to \text{BML 執行} \end{cases}$$

---

## Cycle Time 優化律

$$\text{CycleTimeOpt}_{\text{BML}} = \begin{cases} \text{壓縮 }B: & \text{No-Code First（Typeform+Stripe+Notion）；借用現有平台；}B_t \leq 2\times B_{t-1} \\ \text{壓縮 }M: & n_{\min} = 50\text{ 行為數據；}M_t \leq 48\text{ h window（樣本不足亦強制截止）} \\ \text{壓縮 }L: & \text{電梯決策（30min）；決策樹預設：}\delta_{\text{low}} \Rightarrow \text{auto-Pivot},\; \delta_{\text{high}} \Rightarrow \text{auto-Persevere} \end{cases}$$

---

## Speed Blindness 反模式

$$\text{SpeedBlindness} = \lim_{C \to 0} \text{Learning}(C) = 0 \;\Rightarrow\; \text{違反 } C \supseteq \{B, M, L\}$$

$$\text{BML 特殊風險}: \begin{cases} \text{Measure 窗口無限等待} \Rightarrow M_t \to \infty \Rightarrow \text{破壞 }C^*_{\min} \\ \text{Learn 淪為觀察（非決策）} \Rightarrow L \not\ni \text{Pivot/Persevere} \Rightarrow \text{無閉環} \\ \text{Build 過度工程化} \Rightarrow B_t \uparrow\uparrow \Rightarrow \text{違反 MVP 原則} \end{cases}$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(BML)} = \begin{cases} \text{適用:} & \text{假設多} \wedge \text{資源少} \wedge \text{市場需求不確定} \wedge \text{能設計驗證實驗} \wedge \text{接受 Pivot} \\ \text{不適用} \to \text{PDCA:} & \text{成熟流程改善，有歷史基準} \\ \text{不適用} \to \text{Scrum:} & \text{軟體開發需固定交付節奏} \end{cases}$$

---

## L3 市場存活

$$\text{L3}_{\text{BML}} = \begin{cases} \text{YC/500 Startups:} & \text{孵化 Airbnb/Dropbox/Stripe，頂尖加速器標準方法} \\ \text{GE FastWorks(2013):} & \text{傳統製造業導入，產品開發週期縮短 } \geq 50\% \\ \text{Intuit(2012):} & \text{全公司導入，迭代速度提升 3-5 倍} \\ \text{Amazon Working Backwards:} & \text{PressRelease(假設)} \to \text{FAQ(M標準)} \to \text{Build} \\ \text{Dropbox:} & \text{Demo影片 Smoke Test，48h 驗證假設（經典案例）} \end{cases}$$

---

## 侷限律

$$\text{Limitation}_{\text{BML}} = \begin{cases} L_1: & \text{需能設計有效驗證實驗，實驗設計能力門檻高} \\ L_2: & \text{Measure 需行為數據，部分市場難以快速取得} \\ L_3: & \text{Pivot 文化需組織接受，傳統組織抵制} \\ L_4: & \text{成熟產品/流程改善場景效用低（改用 PDCA）} \end{cases}$$

---

$$\delta(\text{BML}) = C^*_{\min}(\text{Smoke, 24-48h}) \to \text{CycleTimeOpt}(B+M+L) \to \text{val-lean DataFlow} \to \text{L3}(\text{YC/GE/Dropbox}) \to \text{time-lean.ToolRef}$$
