---
title: "North Star Metric：φ(V,精) val-core 商模參照"
tool: north-star
grid: val-core
layer: L3
created: 2026-06-05
related: [agent-role-val-core, val-core-model-okr, val-core-model-decision-matrix]
---

# North Star Metric（北極星指標）

$$\text{起源} = \{\text{Sean Ellis (GrowthHackers, 2010s)},\; \text{Amplitude（North Star Framework）},\; \text{B2B SaaS/消費品/Marketplace 標準}\}$$

---

## Axiom 對應

$$\varphi(V,精)_{\text{north-star}}:\; \text{North Star} = c^*\text{ 的量化版本 — 單一指標統攝產品所有決策}$$

$$\text{North Star 定義}: \begin{cases}
\text{衡量用戶獲得的核心價值} & = \text{產品最終存在目的的量化形式} \\
\text{單一指標（一個）} & = c^*\text{（不可多個，多個 = 偽精選）} \\
\text{所有功能指標服務於它} & = c_i\text{（次級標準）的統攝關係}
\end{cases}$$

$$\text{經典案例}: \begin{cases}
\text{Airbnb} & \text{「訂房夜晚數」→ 統攝 GMV/NPS/供給側增長} \\
\text{Spotify} & \text{「每月收聽分鐘數」→ 統攝 MAU/訂閱率/推薦算法} \\
\text{Slack} & \text{「已發送訊息的工作區數」→ 統攝 DAU/付費轉換率}
\end{cases}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4$$

$$\text{Step}_1:\; \text{確認核心價值主張}: \text{「我們最終為用戶創造的是什麼？」}$$

$$\text{Step}_2:\; \text{候選指標生成}: \text{列出所有可量化的「用戶獲得價值」指標} \{m_1, m_2, ...\}$$

$$\text{Step}_3:\; \text{North Star 篩選律}: \begin{cases}
\text{是否衡量核心價值交付？} & \text{（非虛榮指標）} \\
\text{是否與長期成功相關？} & \text{（非短期活動量）} \\
\text{是否所有功能都能影響它？} & \text{（統攝性測試）} \\
\text{是否唯一？} & \text{（多個候選 → 偽精選 → 繼續縮減）}
\end{cases}$$

$$\text{Step}_4:\; \text{Output} = \text{唯一 North Star Metric} + \text{分解為 Input Metrics（功能指標樹）}$$

---

## val-core 映射

$$\Phi_{\text{north-star}} = \begin{cases}
\text{North Star Metric} & \mapsto c^*\text{（唯一元標準的量化版本）} \\
\text{Input Metrics} & \mapsto c_i\text{（次級標準：服務於 North Star 的功能指標）} \\
\text{「統攝所有功能決策」} & \mapsto \text{val-core Step 3 統攝性測試（Q1-Q4）} \\
\text{「唯一性」} & \mapsto c^*\text{ 唯一律（偽精選警戒）}
\end{cases}$$

$$\text{DataFlow}: \underbrace{\text{OKR O 測試.out}(c^*\text{ 定性確認})}_{\text{方向確認}} \xrightarrow{c^*\text{ = O 確認}} \underbrace{\text{North Star.in（量化版本設計）}}_{\text{量化表達}} \to \text{Amplitude 儀表板追蹤}$$

---

## 工具判斷律

$$\text{Select(North Star)} = \begin{cases}
\text{適用} & \text{產品發展決策} \wedge c^*\text{ 需要量化指標追蹤} \wedge \text{單一指標統攝所有功能} \\
\text{適用} & \text{B2B SaaS/消費品/Marketplace + Amplitude/Mixpanel 數據基礎} \\
\text{改用 OKR O} & c^*\text{ 為定性方向（非量化指標），如「成為行業領導者」} \\
\text{改用 加權矩陣} & \text{需要多標準系統比較，而非最終量化一個指標}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{Amplitude North Star Playbook；Reforge Growth Framework} \\
&\text{認證}: \text{Amplitude Academy；Reforge Growth Series} \\
&\text{工具}: \text{Amplitude（North Star Dashboard）+ Mixpanel + Lenny's Newsletter（框架指引）} \\
&\text{市場}: \text{Silicon Valley 成長型公司標準；Andreessen Horowitz 投資組合廣泛採用}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{量化指標} \neq c^*\text{ 本身} \Rightarrow \text{North Star 是 }c^*\text{ 的表達形式（記錄兩者的對應關係）}$$

$$L_2:\; \text{可能優化指標而失去真實用戶價值（Goodhart 定律）} \Rightarrow \text{定期重評 North Star 是否仍代表真實 }c^*$$

$$L_3:\; \text{初期數據不足難以量化} \Rightarrow \text{早期改用 OKR O（定性），數據成熟後轉 North Star（量化）}$$

$$L_4:\; \text{不同成長階段 North Star 可能改變} \Rightarrow \text{成長期（用戶量）→ 成熟期（商業化指標）的轉換需重跑 val-core}$$

---

$$\delta(\text{north-star}) = \varphi(V,精)\text{[量化版}c^*\text{]} \to \text{唯一統攝指標識別} \to \text{Input Metrics 分解} \to \text{val-core.}c^*\text{量化表達}$$
