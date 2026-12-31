---
title: "OKR O 提取：φ(V,精) val-core 商模參照"
tool: okr
grid: val-core
layer: L3
created: 2026-06-05
related: [agent-role-val-core, val-core-model-north-star, val-core-model-decision-matrix]
---

# OKR — Objective 提取法（元標準識別）

$$\text{起源} = \{\text{Andy Grove (Intel, 1970s)},\; \text{John Doerr (Google, 1999)},\; \text{Fortune 500 標配 + Lattice/Workday/Gtmhub 商業平台}\}$$

---

## Axiom 對應

$$\varphi(V,精)_{\text{okr}}:\; O\text{（Objective）} = c^*\text{（元標準）— 方向性、定性、激勵人心的唯一目標}$$

$$\text{val-core 核心}: \begin{cases}
O\text{（Objective）} & = c^*\text{：去掉它後所有 KR 失去方向的根本目標} \\
KR\text{（Key Results）} & = c_i\text{（次級標準）：可量化，服務於 O} \\
\text{O 提取律} & \text{：問「為什麼要做 KR？」→ 追溯至「不可再問的那個 O」}
\end{cases}$$

$$\text{O 測試（四問）}: \begin{cases}
Q_1 & \text{是否鼓舞人心（定性方向）？} \\
Q_2 & \text{是否在一個週期內可影響？} \\
Q_3 & \text{是否從所有 KR 往上追溯可到達？} \\
Q_4 & \text{去掉它後所有 KR 是否失去意義？（若是，確認為 }c^*\text{）}
\end{cases}$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4$$

$$\text{Step}_1:\; \text{Input}(\mathcal{C})\text{ 標準清單（來自 val-broad）} + \text{現有 KR 清單（若有）}$$

$$\text{Step}_2:\; \text{逐一問「為什麼要達成這個 KR？」} \to \text{ChainAscent}: KR \to \text{中間目標} \to O$$

$$\text{Step}_3:\; \text{O 候選驗證（四問 Q1-Q4 全部通過）}: \begin{cases}
Q_1 \text{ Fail} & \text{→ 太具體（是 KR，不是 O）} \\
Q_4 \text{ Fail} & \text{→ 不是 }c^*\text{（其他 KR 還有獨立方向）} \\
\text{全 Pass} & \text{→ 確認 }O = c^*
\end{cases}$$

$$\text{Step}_4:\; \text{Output}(O = c^*)\text{ + 次級 KR 的統攝關係圖（說服力展示）}$$

---

## val-core 映射

$$\Phi_{\text{okr}} = \begin{cases}
O\text{（Objective）} & \mapsto c^*\text{（唯一元標準）} \\
KR\text{（Key Results）} & \mapsto c_i\text{（次級標準，服務於 }c^*\text{）} \\
\text{ChainAscent} & \mapsto \text{val-core Step 2 候選識別（感性策略）} \\
\text{四問 O 測試} & \mapsto \text{val-core Step 3 統攝性測試（部分對應）}
\end{cases}$$

$$\text{DataFlow}: \underbrace{\text{加權矩陣.out}(w_{\max}\text{ 候選 }c^*)}_{\text{量化識別}} \xrightarrow{c^*\text{ 候選}} \underbrace{\text{OKR O 測試.in（四問驗證）}}_{\text{統攝性確認}} \xrightarrow{O=c^*} \underbrace{\text{North Star.in（量化追蹤版本）}}_{\text{量化}}$$

---

## 工具判斷律

$$\text{Select(OKR O 提取)} = \begin{cases}
\text{適用} & \text{企業策略對齊} \wedge c^*\text{ 需要定性方向（非量化數字）} \\
\text{適用} & \text{現有 KR 清單可追溯，「為什麼要做 KR？」問題有答案} \\
\text{改用 North Star} & c^*\text{ 需要量化指標形式（產品 DAU/GMV 類型）} \\
\text{改用 加權矩陣} & \text{多標準無法感性追溯，需量化比較識別 }w_{\max}
\end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned}
&\text{標準}: \text{Google/LinkedIn/Spotify 標配；John Doerr「Measure What Matters (2018)」} \\
&\text{認證}: \text{What Matters Foundation；OKR Certified Professional} \\
&\text{工具}: \text{Lattice（OKR+績效）+ Workday（企業級）+ Gtmhub（OKR 專屬）+ IdeaPlan} \\
&\text{市場}: \text{Fortune 500 廣泛採用；新創公司標準框架；政府/NGO 普及中}
\end{aligned} \right\}$$

---

## 侷限律

$$L_1:\; \text{O 感性化可能導致定義模糊} \Rightarrow \text{補充「可觀察成功指標」避免空洞（KR 量化補足）}$$

$$L_2:\; \text{追溯法依賴現有 KR 完整性} \Rightarrow \text{KR 不完整時，改用加權矩陣先識別候選 }c^*$$

$$L_3:\; \text{OKR 週期（季度）vs 元標準（長期）} \Rightarrow c^*\text{ 應超越單季 OKR（North Star 更持久）}$$

$$L_4:\; \text{組織政治影響 O 定義} \Rightarrow \text{回 val-broad：客觀窮舉後再提煉，不依聲音大小}$$

---

$$\delta(\text{okr}) = \varphi(V,精)\text{[ChainAscent]} \to KR \xrightarrow{\text{為什麼}} O\text{候選} \xrightarrow{\text{四問測試}} c^* = O \to \text{val-core.統攝性確認}$$
