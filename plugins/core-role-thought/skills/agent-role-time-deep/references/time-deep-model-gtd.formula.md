---
title: "GTD：φ(T,深) time-deep 商模參照"
tool: GTD
grid: time-deep
layer: L3
created: 2026-05-31
related: [agent-role-time-deep, time-deep-model-sop, time-deep-model-bpmn]
---

# GTD（Getting Things Done）

$$\text{起源} = \{\text{David Allen (2001)},\; \text{David Allen Company},\; \text{Todoist} \cdot \text{OmniFocus} \cdot \text{Notion} \cdot \text{Asana}\}$$

## Axiom 對應

$$\varphi(T,深)_{\text{GTD}} : \text{Goal} \xrightarrow{\text{Clarify}} \{s_1 \to s_2 \to \cdots \to s_n\}$$

$$s_n = \text{Next Action} \stackrel{\text{def}}{=} \begin{cases} \text{動詞開頭} \\ \text{明確完成標準} \\ \nexists\;\text{再切割空間} \end{cases} \Rightarrow T_{\text{pass}}$$

$$\text{覆蓋保證} = \text{Weekly Review} \Rightarrow \forall\, s_i \in \text{清單},\; \nexists\;\text{遺漏}$$

> GTD 特色：個人層 × 動態非重複任務 × 情境感知（@電話 / @電腦）。Clarify 強制縱向追問直到葉節點，與 $\varphi(T,深)$ 100% 覆蓋律一致。

## 操作公式

$$\text{Flow}_{\text{GTD}} = \text{Capture} \to \text{Clarify} \to \text{Organize} \to \text{Reflect} \to \text{Engage}$$

$$\text{Clarify}(x) = \begin{cases} \text{丟棄} \mid \text{參考} \mid \text{孵化} & x \notin \text{可執行} \\ \text{Next Action} & x \in \text{可執行} \wedge \nexists\;\text{再分解} \\ \text{繼續分解}(x) & x \in \text{可執行} \wedge \text{含「計劃/安排/思考」} \end{cases}$$

$$\text{Organize}(\text{Next Action}) = \bigcup_{\text{context}} \{@\text{電話},\; @\text{電腦},\; @\text{會議}, \ldots\}$$

## 工具判斷律（ToolChoice）

$$\text{Select}(\text{GTD}) = \begin{cases} \text{個人知識工作者，任務多樣動態} & \to \text{適用} \\ \text{腦中有「知道有事但不知從何始」} & \to \text{適用} \\ \text{組織多人協作，需角色責任分配} & \to \text{改用 SOP} \\ \text{系統自動化，跨平台執行} & \to \text{改用 BPMN} \end{cases}$$

## L3 市場存活

$$\text{L3}_{\text{GTD}} = \{\text{David Allen Company 25yr+},\; 300\text{萬冊}_{40\text{語言}},\; \text{Todoist }3\text{千萬用戶},\; \text{NASA/Google/LinkedIn 企業培訓}\}$$

| 指標 | 數據 |
|---|---|
| 書籍 | 300 萬冊，40+ 語言 |
| 工具採用 | Todoist 3,000 萬用戶；OmniFocus GTD 核心架構 |
| 企業培訓 | NASA、Google、LinkedIn |
| 商業壽命 | David Allen Company 25 年持續營運 |

## 侷限律

$$\text{Limitation}_{\text{GTD}} = \{L_{\text{個人only}},\; L_{\text{無角色分工}},\; L_{\text{無稽核軌跡}},\; L_{\text{非重複任務優化（重複任務應用 SOP）}}\}$$

---

$$\delta(\text{GTD}) = \text{Axiom對應}_{個人層} \to \text{Clarify}_{\text{縱向追問}} \to \text{L3存活}_{25yr} \to \text{time-deep.ToolRef}$$
