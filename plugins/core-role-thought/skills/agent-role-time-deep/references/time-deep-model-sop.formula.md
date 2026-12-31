---
title: "SOP：φ(T,深) time-deep 商模參照"
tool: SOP
grid: time-deep
layer: L3
created: 2026-05-31
related: [agent-role-time-deep, time-deep-model-gtd, time-deep-model-bpmn]
---

# SOP（Standard Operating Procedure，標準作業程序）

$$\text{起源} = \{\text{美軍訓練體系 (1940s)},\; \text{ISO 9001} \cdot \text{FDA 21 CFR} \cdot \text{JCI},\; \text{Trainual} \cdot \text{Process Street} \cdot \text{Confluence}\}$$

## Axiom 對應

$$\varphi(T,深)_{\text{SOP}} : \text{Goal（流程目標）} \xrightarrow{\text{SOP 拆解}} \{s_1 \to s_2 \to \cdots \to s_n\} \;\text{s.t.}\; s_i \xrightarrow{\text{InputOutput}} s_{i+1}$$

$$s_i = (Who_i,\; What_i,\; When_i,\; How_i,\; \text{Done Criteria}_i)$$

$$s_n = \text{最細步驟} \stackrel{\text{def}}{=} \begin{cases} \text{受訓人員可直接執行} \\ \nexists\;\text{現場判斷需求} \end{cases} \Rightarrow T_{\text{pass}}$$

$$\text{覆蓋保證} = \text{ISO 9001 Gap Analysis} \Rightarrow \forall\, s_i,\; \nexists\;\text{流程遺漏}$$

> SOP 特色：組織層 × 重複性任務 × 角色責任明確（Who）。前步驟輸出 = 後步驟輸入，InputOutput 鏈與 $\varphi(T,深)$ 時序依賴律一致。

## 操作公式

$$\text{Flow}_{\text{SOP}} = \text{識別範疇} \to \text{列出角色} \to \text{拆解步驟} \to \text{SME 審核} \to \text{版本控制} \to \text{培訓執行}$$

$$\text{Step}_i = \begin{cases} \text{步驟編號} & 1.1,\; 1.2,\; \ldots \\ \text{執行角色} & Who_i \in \text{Roles} \\ \text{動作描述} & \text{動詞開頭} \\ \text{輸入條件} & \text{Output}(s_{i-1}) \\ \text{完成標準} & \text{Done Criteria}_i \\ \text{異常處理} & \text{Exception}_i \end{cases}$$

$$\text{深度律}(s_i) = \begin{cases} \text{繼續分解} & s_i \;\text{含「判斷如何執行」} \\ \text{葉節點} & s_i \;\text{受訓人員可直接執行} \end{cases}$$

## 工具判斷律（ToolChoice）

$$\text{Select}(\text{SOP}) = \begin{cases} \text{重複性組織流程，需不同人結果一致} & \to \text{適用} \\ \text{ISO/FDA/JCI 合規要求書面化} & \to \text{適用} \\ \text{新人培訓 / 知識傳承場景} & \to \text{適用} \\ \text{個人動態非重複任務} & \to \text{改用 GTD} \\ \text{需流程引擎自動執行 / IT 整合} & \to \text{改用 BPMN} \end{cases}$$

## L3 市場存活

$$\text{L3}_{\text{SOP}} = \{\text{ISO 9001 (1987→2015) 35yr+},\; 100\text{萬家認證企業},\; \text{Process Street 億 USD 估值},\; \text{製藥/航空/醫療強制合規}\}$$

| 指標 | 數據 |
|---|---|
| 法規強制 | ISO 9001 認證企業 100 萬家+（全球）；FDA/JCI 市場准入前提 |
| 工具市場 | Process Street 億 USD 估值；Trainual ARR 1,000 萬 USD+（2023） |
| 標準壽命 | ISO 9001 首版 1987，持續更新（2015 版），35 年以上 |
| 採用行業 | 製藥、航空、醫療、食品、金融強監管行業全面採用 |

## 侷限律

$$\text{Limitation}_{\text{SOP}} = \{L_{\text{靜態文件難維護}},\; L_{\text{無機器執行能力}},\; L_{\text{不適動態非重複流程}},\; L_{\text{稽核靠人工，非自動日誌}}\}$$

---

$$\delta(\text{SOP}) = \text{Axiom對應}_{組織層} \to (Who \times What \times When \times How)_{\text{InputOutput鏈}} \to \text{L3存活}_{35yr} \to \text{time-deep.ToolRef}$$
