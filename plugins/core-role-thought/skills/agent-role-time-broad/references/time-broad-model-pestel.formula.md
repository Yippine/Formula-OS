---
title: "PESTEL：φ(T,廣) time-broad 商模參照"
tool: pestel
grid: time-broad
layer: L3
created: 2026-06-05
related: [agent-role-time-broad, time-broad-model-three-horizons.formula.md, time-broad-model-life-cycle.formula.md]
---

# PESTEL Analysis（六維外部環境掃描）

$$\text{起源} = \{\text{Francis Aguilar (1967, ETPS)},\; \text{全球策略規劃標準},\; \text{CIPD/SafetyCulture/Deloitte/MBA 必修}\}$$

---

## Axiom 對應

$$\varphi(T,廣)_{\text{pestel}}:\; \text{PESTEL = 為六維外部因素各做「過去軌跡 → 現在快照 → 未來情境」三軸掃描}$$

$$\text{六維}: \begin{cases}
P & \text{政治（Political）：政策、法規、政府態度的時間演變} \\
E & \text{經濟（Economic）：景氣週期、通膨、利率的時間趨勢} \\
S & \text{社會（Social）：人口結構、文化態度的世代演變} \\
T & \text{技術（Technological）：技術週期、中斷性創新時程} \\
E & \text{環境（Environmental）：氣候、永續的長期壓力} \\
L & \text{法律（Legal）：法規變化軌跡（過去修訂 + 未來展望）}
\end{cases}$$

$$\text{時間廣度映射}: \text{PESTEL} = \text{六維} \times \{W_h(\text{過去}) \times W_t(\text{現在}) \times H(\text{未來})\} = 18\text{格全景}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4$$

$$\text{Step}_1:\; \text{確認分析主體}(X)\text{ + 時間解析度對齊（一季/一年/十年）}$$

$$\text{Step}_2:\; \forall D_i \in \{P,E,S,T,E,L\}:\; \text{填入三軸}: \begin{cases}
W_h & \text{過去關鍵事件/趨勢（已發生的形成因素）} \\
W_t & \text{現在快照（當下狀態 + 量化指標）} \\
H & \text{未來情境（預測/趨勢投射 + 不確定性）}
\end{cases}$$

$$\text{Step}_3:\; \text{識別高影響力因素}: \text{Impact}(D_i) \times \text{Probability}(D_i) \to \text{優先序排列}$$

$$\text{Step}_4:\; \text{Output} = \text{外部趨勢清單（高影響力因素）} \to \text{Three Horizons.in / Life Cycle.in}$$

---

## time-broad 映射

$$\Phi_{\text{pestel}} = \begin{cases}
W_h\text{（過去）} & \mapsto \text{六維歷史軌跡（解釋「為什麼現在是這樣」）} \\
W_t\text{（現在）} & \mapsto \text{六維現況快照（time-broad T₁ 現在實質內容）} \\
H\text{（未來）} & \mapsto \text{六維情境投射（time-broad T₁ 未來具體情境）} \\
\text{因緣果} & \mapsto \text{六維間的交叉影響（跨維度因果鏈）}
\end{cases}$$

$$\text{DataFlow}: \underbrace{\text{PESTEL.out}(\text{六維 × 3W 趨勢清單})}_{\text{外部全景}} \xrightarrow{\text{外部趨勢}} \underbrace{\text{Three Horizons.in}(H_1/H_2/H_3\text{ 策略分層})}_{\text{內部應對}} \xrightarrow{H_1/H_2/H_3} \underbrace{\text{Life Cycle.in}(\text{定位})}_{\text{執行}}$$

---

## 工具判斷律

$$\text{Select(PESTEL)} = \begin{cases}
\text{適用} & \text{外部環境掃描} \wedge \text{策略規劃前置分析} \wedge \text{系統覆蓋六維時間因素} \\
\text{適用} & \text{市場進入評估 / 政策影響分析 / ESG 報告框架} \\
\text{改用 Three Horizons} & \text{組織內部創新組合，非外部環境掃描} \\
\text{改用 Life Cycle} & \text{需定位產品/技術在 S 曲線的位置，非宏觀掃描}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{CIPD（英國人力資源標準）；Harvard Business School 案例標準} \\
&\text{認證}: \text{Strategy Tools 平台；SafetyCulture/Deloitte 諮詢工具} \\
&\text{工具}: \text{Miro 模板 + Creately + Strategy Tools（Quantified Strategy）} \\
&\text{市場}: \text{全球 MBA 必修；Fortune 500 策略規劃標準；政府政策評估工具}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{六維各自獨立} \Rightarrow \text{跨維度互動需補充（如 T×S：AI 衝擊社會結構）}$$

$$L_2:\; \text{未來情境主觀性高} \Rightarrow \text{搭配情境規劃（Scenario Planning）降低單點預測偏誤}$$

$$L_3:\; \text{靜態框架} \Rightarrow \text{動態環境需定期重跑（建議季度更新）}$$

$$L_4:\; \text{PESTEL 不含競爭者分析} \Rightarrow \text{搭配 Porter 五力補充產業結構層}$$

---

$$\delta(\text{pestel}) = \varphi(T,廣)\text{[六維×3W]} \to \text{18格掃描} \to \text{高影響因素識別} \to \text{time-broad.外部全景}$$
