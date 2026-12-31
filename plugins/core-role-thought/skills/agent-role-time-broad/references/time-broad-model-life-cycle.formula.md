---
title: "Life Cycle Model：φ(T,廣) time-broad 商模參照"
tool: life-cycle
grid: time-broad
layer: L3
created: 2026-06-05
related: [agent-role-time-broad, time-broad-model-pestel.formula.md, time-broad-model-three-horizons.formula.md]
---

# Product / Technology Life Cycle（生命週期模型）

$$\text{起源} = \{\text{Raymond Vernon (1966)},\; \text{BCG 成長-份額矩陣（1970）基礎},\; \text{Gartner Hype Cycle + Rogers 技術採用曲線}\}$$

---

## Axiom 對應

$$\varphi(T,廣)_{\text{life-cycle}}:\; \text{Life Cycle = 當下位置識別（現在）+ 過去演化路徑 + 未來走勢預測}$$

$$\text{四階段 S 曲線}: \begin{cases}
\text{導入期（Introduction）} & \text{慢成長，高虧損，早期採用者 → 策略：建立基礎} \\
\text{成長期（Growth）} & \text{快速擴張，競爭者進入，份額爭奪 → 策略：搶份額} \\
\text{成熟期（Maturity）} & \text{增速放緩，利潤最大，成本競爭 → 策略：差異化/成本優化} \\
\text{衰退期（Decline）} & \text{市場縮減 → 策略：退出決策 or 轉型（開啟新 S 曲線）}
\end{cases}$$

$$\text{定位問}: \text{「X 現在在哪個階段？判斷依據是什麼（成長率/利潤/競爭密度）？」}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4$$

$$\text{Step}_1:\; \text{確認分析主體}(X)\text{（產品/技術/產業）} + \text{選擇生命週期模型（Vernon/Gartner/Rogers）}$$

$$\text{Step}_2:\; \text{定位指標}:\; \begin{cases}
\text{成長率} & \text{高（導入/成長）vs 低（成熟/衰退）} \\
\text{利潤率} & \text{負/低（導入）→ 高（成熟）→ 降（衰退）} \\
\text{競爭密度} & \text{低（導入）→ 高（成長/成熟）→ 淘汰後低（衰退）} \\
\text{採用者類型} & \text{Rogers 曲線：創新者/早期採用/早期大眾/晚期大眾/落後者}
\end{cases}$$

$$\text{Step}_3:\; \text{延伸分析}: \begin{cases}
\text{Gartner Hype Cycle} & \text{技術期望曲線：觸發→峰值→谷底→爬升→高原} \\
\text{Rogers 採用曲線} & \text{創新者（2.5\%）→ 早期採用（13.5\%）→ 早期大眾→ 晚期大眾→ 落後}
\end{cases}$$

$$\text{Step}_4:\; \text{Output} = \text{當前階段識別 + 判斷依據 + 下一階段預測（因緣果）}$$

---

## time-broad 映射

$$\Phi_{\text{life-cycle}} = \begin{cases}
\text{過去演化路徑} & \mapsto W_h\text{（四階段的歷史軌跡：從哪個階段走到現在）} \\
\text{當前位置} & \mapsto W_t\text{（現在快照：明確定位在四階段之一）} \\
\text{下一階段預測} & \mapsto H\text{（未來情境：轉型 or 繼續延伸 or 進入衰退）} \\
\text{S 曲線轉換} & \mapsto \text{因緣果（什麼「緣」觸發進入下一階段？）}
\end{cases}$$

$$\text{DataFlow}: \underbrace{\text{Three Horizons.out}(H_1/H_2/H_3)}_{\text{策略層}} \xrightarrow{H_1\text{定位需求}} \underbrace{\text{Life Cycle.in}(\text{S 曲線當前位置})}_{\text{執行定位}} \to \text{差異化策略選擇}$$

---

## 工具判斷律

$$\text{Select(Life Cycle)} = \begin{cases}
\text{適用} & \text{產品/技術/市場定位} \wedge \text{S 曲線識別當前位置} \wedge \text{策略選擇前置分析} \\
\text{適用} & \text{BCG 矩陣輸入（Stars/Cash Cows/Dogs/Question Marks）} \\
\text{改用 Gartner Hype Cycle} & \text{技術早期採用決策（是否已過峰值期望期？）} \\
\text{改用 Three Horizons} & \text{需要 H1/H2/H3 全局創新組合，而非單一 S 曲線定位}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{BCG 成長-份額矩陣（1970）基礎；Porter 競爭策略核心組件} \\
&\text{認證}: \text{Gartner Research 訂閱；McKinsey 策略框架} \\
&\text{工具}: \text{Strategyzer + Miro 生命週期模板 + Gartner Hype Cycle（年度報告）} \\
&\text{市場}: \text{產品管理/策略規劃/投資決策/行銷策略全球標準框架}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{線性 S 曲線假設} \Rightarrow \text{顛覆性創新可跳過階段（補 Gartner Hype Cycle）}$$

$$L_2:\; \text{階段邊界難以精確判定} \Rightarrow \text{多指標交叉驗證（成長率 + 利潤 + 競爭密度三指標同向）}$$

$$L_3:\; \text{不同區域市場可能在不同階段} \Rightarrow \text{需分地區建立不同 S 曲線（全球化場景）}$$

$$L_4:\; \text{衰退} \neq \text{死亡} \Rightarrow \text{轉型啟動新 S 曲線（Three Horizons H3 銜接）}$$

---

$$\delta(\text{life-cycle}) = \varphi(T,廣)\text{[S曲線定位]} \to \text{四階段識別（導入/成長/成熟/衰退）} \to \text{time-broad.現在快照 + 未來情境}$$
