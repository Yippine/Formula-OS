---
title: "Dependency Mapping 操作指南"
grid: rel-broad
model: dependency-mapping
level: L3
origin: "軟體工程 1970s-1990s 模組耦合分析; TOGAF/Archimate（EA 框架）; ITIL/CMDB"
related: [agent-role-rel-broad, rel-broad-model-stakeholder-mapping.formula, rel-broad-model-ecosystem-mapping.formula]
---

# Dependency Mapping（依賴關係圖）

## 核心主張

$$\text{DependencyFirstLaw}: \text{IT/工程領域做影響分析／遷移規劃／事故回應} \to \text{先識別系統、應用、服務之間所有依賴}；\because \varphi(E,廣)_{\text{工程版}}=\text{「隱藏依賴 = 系統風險最大來源」} \Rightarrow \text{完整依賴圖 = 分析前置條件}；\text{執行者}=\text{自律}$$

## 四類依賴圖

$$\begin{cases}
\text{應用依賴圖（ADM）} & \text{應用程式間的調用/資料/服務依賴} \\
\text{網絡依賴圖} & \text{網路組件間的連接關係} \\
\text{服務依賴圖} & \text{微服務/API 間的依賴鏈} \\
\text{基礎設施依賴圖} & \text{硬體/雲端資源依賴}
\end{cases}$$

## ToolChoice 啟動條件

$$\begin{cases}
\text{端點主要是「技術系統/軟體/基礎設施」} \\
\text{核心問題：「哪個組件依賴哪個」} \\
\text{分析目的：影響分析/遷移規劃/事故回應} \\
\text{輸出需要：完整依賴圖 → 影響分析矩陣}
\end{cases}$$

## 操作步驟

$$\text{Pipeline}: \underbrace{\text{確定邊界}}_{\text{哪些系統/應用在範圍內}} \to \underbrace{\text{自動發現}}_{\text{若可：ADM 工具掃描現有依賴}} \to \underbrace{\text{手動補充}}_{\text{訪談關鍵人員，挖掘「隱藏依賴」}} \to \underbrace{\text{四分法覆蓋}}_{\text{主系統（發起調用）}\sqcup\text{依賴系統（被調用）}\sqcup\text{中介（API Gateway/Message Bus）}\sqcup\text{環境（資料庫/雲平台/外部服務）}} \to \underbrace{\text{關係標注}}_{\forall\text{邊}:\;\text{依賴類型}+\text{方向}+\text{強度（鬆/緊耦合）}} \to \underbrace{\text{Gap Flag}}_{\text{隱藏依賴（只有觀察行為或深度訪談才能發現）}}$$

## 代表工具

- CMDB（Configuration Management Database）
- Enterprise Architect（Sparx Systems）
- CloudAware / Faddom（雲端自動化依賴發現）

## 已知邊界

$$\text{依賴映射（E廣）} \neq \text{依賴機制分析（E深）}: \text{E廣確認「依賴存在及類型」，E深追究「依賴的根本原因/耦合機制」}$$
