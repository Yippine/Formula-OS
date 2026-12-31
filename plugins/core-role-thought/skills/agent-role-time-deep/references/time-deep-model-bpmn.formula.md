---
title: "BPMN：φ(T,深) time-deep 商模參照"
tool: BPMN
grid: time-deep
layer: L3
created: 2026-05-31
related: [agent-role-time-deep, time-deep-model-gtd, time-deep-model-sop]
---

# BPMN（Business Process Model and Notation，業務流程模型與標記法）

$$\text{起源} = \{\text{BPMI (2004, BPMN 1.0)},\; \text{OMG (2011, BPMN 2.0)},\; \text{ISO/IEC 19510:2013},\; \text{Camunda} \cdot \text{Bizagi} \cdot \text{Activiti} \cdot \text{Flowable}\}$$

## Axiom 對應

$$\varphi(T,深)_{\text{BPMN}} : \text{Start Event（Goal）} \xrightarrow{\text{Sequence Flow}} \{s_1 \to s_2 \to \cdots \to s_n\} \to \text{End Event}$$

$$s_i \in \{\text{Task}_{\text{User}},\; \text{Task}_{\text{Service}},\; \text{Sub-Process}\} \Rightarrow T_{\text{pass}} = \text{End Event}$$

$$\text{符號映射} : \begin{cases} \text{Start Event} & \leftrightarrow \text{Goal 觸發} \\ \text{Task/Activity} & \leftrightarrow s_i\;\text{葉節點} \\ \text{Gateway (XOR/AND/OR)} & \leftrightarrow \text{條件依賴} \\ \text{Sequence Flow} & \leftrightarrow s_i \to s_{i+1} \\ \text{End Event} & \leftrightarrow T_{\text{pass}} \\ \text{Lane/Pool} & \leftrightarrow Who_i\;\text{責任邊界} \end{cases}$$

$$\text{覆蓋保證} = \forall\;\text{路徑} \in \text{BPMN 圖},\; \exists\;\text{End Event} \Rightarrow \nexists\;\text{懸空流程}$$

> BPMN 特色：系統層 × 機器可執行 × 業務-IT 橋接語言。Sub-Process（折疊）對應 $\varphi(T,深)$ 的「待展開節點 TBD（FuzzyDeliver）」，引擎確保時序依賴嚴格執行。

## 操作公式

$$\text{Flow}_{\text{BPMN}} = \text{定義範疇} \to \text{識別 Lanes} \to \text{繪製主幹} \to \text{加入 Gateways} \to \text{定義 I/O} \to \text{加入例外流} \to \text{驗證可執行性}$$

$$\text{Gateway}(G) = \begin{cases} \text{XOR} & \text{互斥分支，唯一路徑} \\ \text{AND} & \text{並行分叉/合流} \\ \text{OR} & \text{複數條件，多路徑} \end{cases}$$

$$\text{深度律}(s_i) = \begin{cases} \text{Sub-Process（折疊展開）} & s_i\;\text{仍需子流程說明} \\ \text{葉 Task} & s_i\;\text{可由人/系統直接執行} \end{cases}$$

## 工具判斷律（ToolChoice）

$$\text{Select}(\text{BPMN}) = \begin{cases} \text{業務流程需流程引擎自動執行} & \to \text{適用} \\ \text{業務人員 + IT 需共同設計流程} & \to \text{適用} \\ \text{跨系統整合（ERP/CRM/API）} & \to \text{適用} \\ \text{需執行日誌/稽核追蹤/SLA 監控} & \to \text{適用} \\ \text{個人任務管理，無 IT 自動化需求} & \to \text{改用 GTD} \\ \text{組織重複流程，人工執行，合規文件} & \to \text{改用 SOP} \end{cases}$$

## L3 市場存活

$$\text{L3}_{\text{BPMN}} = \{\text{ISO/IEC 19510:2013},\; \text{Camunda 10 億 USD+ (2022)},\; \text{BPM 市場 140 億 USD (2023)} \to 360\text{億 (2030, CAGR 14\%)},\; \text{500 強採用}\}$$

| 指標 | 數據 |
|---|---|
| 國際標準 | ISO/IEC 19510:2013，OMG 標準，全球通用 |
| 工具估值 | Camunda 2022 D 輪估值 10 億 USD+；Bizagi 被 Bain Capital 收購 |
| 市場規模 | BPM 軟體 2023 年 140 億 USD，2030 年 360 億 USD（CAGR 14%） |
| 標準壽命 | BPMN 1.0（2004）→ 2.0（2011），20 年以上持續演進 |

## 侷限律

$$\text{Limitation}_{\text{BPMN}} = \{L_{\text{學習曲線高（符號系統複雜）}},\; L_{\text{非個人任務管理}},\; L_{\text{需流程引擎基礎設施}},\; L_{\text{靜態流程設計，動態任務難適應}}\}$$

---

$$\delta(\text{BPMN}) = \text{Axiom對應}_{系統層} \to \text{Sequence Flow}_{機器可執行} \to \text{L3存活}_{ISO+10億USD} \to \text{time-deep.ToolRef}$$
