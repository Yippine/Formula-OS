---
title: "PDCA：φ(T,簡) time-lean 商模參照"
tool: pdca
grid: time-lean
layer: L3
created: 2026-05-31
related: [agent-role-time-lean, time-lean-model-bml.formula.md, time-lean-model-scrum.formula.md, time-lean-research-report.md]
---

# PDCA（Plan-Do-Check-Act / Deming Wheel）

$$\text{起源} = \begin{cases} \text{Shewhart(1920s):} & \text{Spec→Prod→Inspect 三段閉環，貝爾實驗室} \\ \text{Deming(1950s):} & \text{精化為 P→D→C→A，赴日講學推廣} \\ \text{ISO 9001:2015:} & \text{PDCA 寫入品質管理系統核心架構} \\ \text{TPS:} & \text{豐田實作為 A3思考法 + Kaizen 文化} \end{cases}$$

---

## Axiom 對應

$$\varphi(T,簡)_{\text{PDCA}}: C^*_{\min}(\text{PDCA}) = \underset{\text{s.t. 每圈產生一個學習結論}}{\arg\min}\; [P_t + D_t + C_t + A_t]$$

$$\text{實現機制} = \begin{cases} \text{A3 Report:} & \text{壓縮至單頁，強制精簡問題陳述；}C_t \approx 1\text{-}2\text{ 週} \\ \text{Kaizen Event:} & \text{跨職能密集執行；}C^*_{\min}(\text{Kaizen}) = 3\text{ 天} \end{cases}$$

$$C^*_{\min}(\text{PDCA, Kaizen}) = 3\text{ days} = \text{Day}_1(P) + \text{Day}_2(D) + \text{Day}_3(C+A)$$

> PDCA 的 $C^*_{\min}$ 實現核心：**Check 格是學習發生的地方**，壓縮 Check 時間 = 壓縮學習時間；Act 格強制輸出新標準或新假設，確保每圈閉合。

---

## 操作公式

$$\text{Flow}_{\text{PDCA}} = P \xrightarrow{\text{假設+指標}} D \xrightarrow{\text{Pilot}} C \xrightarrow{\text{差距分析}} A \xrightarrow{\text{標準化/下圈}} \cdots$$

$$P = \{\text{定義問題}(\Delta_{\text{現狀→目標}}),\; \text{根因分析}(\text{魚骨/5Why}),\; \text{對策假設},\; \text{衡量指標}\}$$

$$D = \{\text{Pilot}(\text{最小範圍}),\; \text{記錄偏差},\; \text{嚴守 Plan}\}$$

$$C = \{\text{實測} \leftrightarrow \text{計畫指標},\; \text{偏差分析},\; \text{根因假設驗證}\}$$

$$A = \begin{cases} \text{成功:} & \text{標準化} \to \text{更新 SOP} \to \text{橫向展開} \\ \text{失敗:} & \text{失敗即輸入} \to \text{下一圈 Plan（修正假設）} \end{cases}$$

---

## Cycle Time 優化律

$$\text{CycleTimeOpt}_{\text{PDCA}} = \begin{cases} \text{壓縮 }P: & \text{A3模板降格式摩擦；假設數} \leq 3\text{，選最可能 1 個先測} \\ \text{壓縮 }D: & \text{Pilot} = \min(\text{產線/班次/門市})；\text{資源預備前置} \\ \text{壓縮 }C: & \text{指標自動化收集；Check Meeting 固定節奏} \\ \text{壓縮 }A: & \text{成功} \Rightarrow \text{SOP 模板預備，當場標準化；失敗} \Rightarrow \text{直入下圈 }P \end{cases}$$

---

## Speed Blindness 反模式

$$\text{SpeedBlindness} = \lim_{C \to 0} \text{Learning}(C) = 0 \;\Rightarrow\; \text{違反 } C \supseteq \{P, D, C, A\}$$

$$\text{PDCA 特殊風險}: \text{過度壓縮 }C \Rightarrow \{\text{根因未驗證},\; \text{Act 標準化無效},\; \text{同一問題反覆發生}\}$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(PDCA)} = \begin{cases} \text{適用:} & \exists\; \text{歷史資料}(\text{Check 有基準})\;\wedge\; \text{目標} \in \{\text{品質/效率/錯誤}\}\;\wedge\; \text{跨部門共識需求} \\ \text{不適用} \to \text{BML:} & \text{全新產品/市場假設驗證} \\ \text{不適用} \to \text{Scrum:} & \text{軟體快速迭代需固定交付節奏} \end{cases}$$

---

## L3 市場存活

$$\text{L3}_{\text{PDCA}} = \begin{cases} \text{ISO 9001:2015:} & \text{全球} > 10^6 \text{ 家機構認證，PDCA 為核心架構} \\ \text{TPS:} & \text{全球最高效汽車製造商，Kaizen 文化基礎} \\ \text{Six Sigma(DMAIC):} & \text{PDCA 精化版，GE/摩托羅拉採用} \\ \text{Kaizen Institute:} & \text{全球諮詢機構，覆蓋製造/醫療/服務業} \end{cases}$$

---

## 侷限律

$$\text{Limitation}_{\text{PDCA}} = \begin{cases} L_1: & \text{需要歷史基準資料，新創/新市場無基準可 Check} \\ L_2: & \text{標準化導向，適應快速需求變化能力弱} \\ L_3: & \text{人工收集指標易導致 Check 延遲，破壞 }C^*_{\min} \\ L_4: & \text{跨部門協作成本高（A3 溝通仍需會議）} \end{cases}$$

---

$$\delta(\text{PDCA}) = C^*_{\min}(\text{Kaizen, 3天}) \to \text{CycleTimeOpt}(P+D+C+A) \to \text{L3}(\text{ISO/TPS/6σ}) \to \text{time-lean.ToolRef}$$
