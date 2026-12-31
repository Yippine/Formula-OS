---
title: "P4-A ts-research 調研報告：φ(V,精) val-core"
task: 260101-demo-e86493
item_id: P4-A
grid: val-core
phi: "φ(V,精)"
agent_role: agent-role-ts-research
created: 2026-06-01
status: published
type: research-report
related: [agent-role-val-core]
---

# P4-A 調研報告：φ(V,精) val-core（價值精選 / 元標準）

$$\varphi(V,精) = c^* = \arg\max_{c \in \mathcal{C}} \frac{\text{決策影響力}(c)}{\text{標準數量}} \quad \text{（元標準：統攝所有次級標準的最核心判斷依據）}$$

---

## 1. Axiom 確認

$$\text{Axiom}: \exists\; c^* \in \mathcal{C} \;\text{s.t.}\; \forall c_i \in \mathcal{C},\; c_i \text{ 可從 } c^* \text{ 推導} \quad \text{（元標準統攝所有次級標準）}$$

$$\text{操作定義}: \begin{cases}
c^* & \text{元標準：去掉它後所有次級標準失去方向} \\
c_i \neq c^* & \text{次級標準：服務於 } c^*,\text{ 或由 } c^* \text{ 推導} \\
\mathcal{C} & \text{全部評估標準集合（由 val-broad 輸入）}
\end{cases}$$

$$\text{核心問題}: \text{「若只能保留一個評估標準，最能代表真正意圖的是哪一個？」}$$

$$\text{基本單位}: c^* = \text{元標準（能統攝所有次級標準的最核心判斷依據）}$$

$$\text{偽精選症狀（最重要陷阱）}: \text{選出「多個都很重要的標準」} \neq \text{找到那個唯一 } c^*\text{（} c^* \text{ 必須是單數）}$$

$$\text{驗證方式}: \text{問「去掉這個標準後，其他標準是否仍有意義？」→ 都有 → 不是 } c^*;\text{ 都失去方向 → 是 } c^*$$

---

## 2. Top 3 商模

### M₁：OKR 的 O 提取（John Doerr / Google / Intel）

$$\text{理論}: A.Grove(Intel,1970s) + J.Doerr(Google,1999) \to \text{Objective（定性方向）是組織真正的元標準}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{Google/LinkedIn/Spotify 標配；Lattice/Workday/Gtmhub 商業平台；Fortune 500 廣泛採用}$$

$$\text{val-core 核心}: \begin{cases}
O\text{（Objective）} & = c^*\text{（元標準）：方向性、定性、激勵人心的單一目標} \\
KR\text{（Key Results）} & = c_i\text{（次級標準）：可量化的結果，服務於 O} \\
\text{O 提取律} & \text{：問「為什麼要做 KR？」→ 追溯至「不可再問的那個 O」}
\end{cases}$$

$$\text{val-core 映射}: \text{OKR 的 O = 一種 } c^*\text{ 的商業操作格式（定性方向 = 元標準）}$$

$$\text{O 測試（四問）}: \begin{cases}
1 & \text{是否鼓舞人心？} \\
2 & \text{是否在一個季度內可影響？} \\
3 & \text{是否從 KR 往上追溯可到達這裡？} \\
4 & \text{是否去掉它後所有 KR 失去意義？（若是，則是 }c^*\text{）}
\end{cases}$$

$$\text{代表工具}: \text{Lattice（OKR + 績效管理）+ Workday（企業級）+ IdeaPlan + Gtmhub}$$

### M₂：North Star Metric（Sean Ellis / Amplitude, 2010s）

$$\text{理論}: S.Ellis(GrowthHackers) + A.Cagan(Amplitude) \to \text{單一核心指標統攝產品所有決策}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{Amplitude/Mixpanel 原生支援；B2B SaaS/消費品/Marketplace 標準}$$

$$\text{North Star = 以指標形式呈現的 }c^*: \begin{cases}
\text{衡量用戶獲得的核心價值} & = \text{產品最終存在目的的量化版本} \\
\text{單一指標（一個）} & = c^*\text{ 的量化形式} \\
\text{一切功能指標都服務於它} & = \text{次級標準（} c_i\text{）的關係}
\end{cases}$$

$$\text{North Star 案例}: \begin{cases}
\text{Airbnb} & \text{「訂房夜晚數」→ 統攝 GMV/NPS/供給側增長等所有指標} \\
\text{Spotify} & \text{「每月收聽分鐘數」→ 統攝 MAU/訂閱率/推薦算法等} \\
\text{Slack} & \text{「已發送訊息的工作區數」→ 統攝 DAU/付費轉換率等}
\end{cases}$$

$$\text{val-core 映射}: \text{North Star = val-core 的量化版，} c^* \text{ 找到後可量化為 North Star Metric}$$

$$\text{代表工具}: \text{Amplitude（North Star Framework）+ Mixpanel + Lenny's Newsletter（框架指引）}$$

### M₃：加權決策矩陣 Weighted Decision Matrix（Benjamin Franklin, 1772；現代化）

$$\text{理論}: B.Franklin(1772,\text{道德代數}) \to \text{量化多準則決策，找出統攝性的最高權重標準}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{產品優先序、採購評估、策略選擇的標配工具；Excel/Miro/Notion 廣泛實作}$$

$$\text{矩陣結構}: \begin{cases}
\text{標準列 }c_i & \text{所有評估維度} \\
\text{權重 }w_i & \text{每個標準的相對重要性（} \sum w_i = 1\text{）} \\
\text{選項行 }o_j & \text{待評估的所有選項} \\
\text{得分 }s_{ij} & \text{選項 j 在標準 i 的表現}
\end{cases}$$

$$\text{val-core 映射}: \text{矩陣最高權重的標準} w_{\max} = c^*\text{（但還需驗證「去掉 }w_{\max}\text{ 後其他標準是否失去方向」）}$$

$$\text{val-core 升階律}: \text{加權矩陣 → 識別候選 }c^* \to \text{val-core Axiom 測試（統攝性驗證）→ 確認唯一 }c^*$$

---

## 3. 工具選擇律

$$\text{ToolChoice}: \begin{cases}
\text{企業策略對齊場景} & \text{OKR O 提取：季度方向對齊，Lattice 支援 cascading alignment} \\
\text{產品發展方向場景} & \text{North Star Metric：單一量化指標統攝所有產品決策} \\
\text{多準則決策場景} & \text{加權決策矩陣：量化比較後識別統攝標準} \\
\text{個人目標場景} & \text{OKR O 提取（個人版）→ 問「去掉這個目標後其他目標還有意義嗎？」}
\end{cases}$$

$$\text{選擇判斷樹}: \begin{cases}
\text{需要方向感（定性）} & \to \text{OKR O 提取（激勵人心的元標準）} \\
\text{需要量化追蹤} & \to \text{North Star Metric（} c^* \text{ 的量化版）} \\
\text{需要比較多個選項} & \to \text{加權決策矩陣（識別候選 } c^* \text{）} \\
\text{不確定 } c^* \text{ 是什麼} & \to \text{先加權矩陣（探索）→ 再 OKR O 測試（驗證）}
\end{cases}$$

$$\text{組合律}: \text{加權矩陣（識別）} \xrightarrow{c^*\text{ 候選}} \text{OKR O 測試（驗證統攝性）} \xrightarrow{\text{確認}} \text{North Star（量化追蹤）}$$

---

## 4. 跨格邊界律（MECE）

### 最危險混淆：val-core ∩ val-broad

$$\text{混淆場景}: \text{「評估這件事要看哪些標準」→ 是多視角窮舉（廣）還是找元標準（精）？}$$

$$\text{判別（操作定義）}: \begin{cases}
\text{val-broad } \varphi(V,廣) & \text{問「所有相關觀察者各重視什麼？」→ MECE 視角窮舉，輸出是標準清單} \\
\text{val-core } \varphi(V,精) & \text{問「哪一個標準統攝所有其他標準？」→ 提煉元標準，輸出是唯一 }c^*
\end{cases}$$

$$\text{MECE 切割線}: \begin{cases}
\varphi(V,廣) & \text{輸出：多元標準清單（允許多個，允許衝突）} \\
\varphi(V,精) & \text{輸出：唯一元標準 } c^* \text{（單數，統攝所有）}
\end{cases}$$

$$\text{廣先於精律}: \text{必須先從 val-broad 窮舉所有標準，才能從中提煉出唯一 } c^*$$

$$\text{反混淆判別}: \text{結果是「標準A重視使用者/標準B重視成本/...（多個）」→ val-broad；結果是「唯一的 } c^*\text{」→ val-core}$$

### 次危險混淆：val-core ∩ val-lean

$$\text{混淆場景}: \text{「精簡評估」→ 是找元標準（精）還是最小驗證迴路（簡）？}$$

$$\text{判別}: \begin{cases}
\text{val-core } \varphi(V,精) & \text{問「最核心的評估標準是什麼？」→ 定義 } c^* \\
\text{val-lean } \varphi(V,簡) & \text{問「如何用最少步驟驗證這個標準？」→ 設計最小驗證迴路}
\end{cases}$$

$$\text{組合律}: \text{val-core（定義 }c^*\text{）} \to \text{val-lean（用最小迴路驗證 }c^*\text{是否成立）}$$

---

## 5. 組合可能性分析

$$\text{前置格}: \begin{cases}
\varphi(V,廣) \text{ val-broad} & \text{（必須）先窮舉所有觀察者視角的標準，才能從中提煉 }c^* \\
\varphi(E,廣) \text{ rel-broad} & \text{（建議）了解所有利益相關者後再定義誰的標準最重要}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(V,簡) \text{ val-lean} & \text{元標準定完後，設計最小驗證迴路確認 }c^*\text{ 是否成立} \\
\varphi(T,精) \text{ time-core} & \text{元標準定完後，追溯「為什麼 }c^*\text{ 才是根本」（Telos）} \\
\varphi(T,深) \text{ time-deep} & \text{元標準確認後，設計執行步驟（以 }c^*\text{ 為判斷依據）}
\end{cases}$$

$$\text{局部優化風險}: \text{孤立使用 val-core 可能在沒有 val-broad 前置下} \to \text{誤選 }c^*\text{（從片面視角推出錯誤元標準）}$$

$$\text{典型序列}: \varphi(V,廣)_{\text{val-broad}} \to \varphi(V,精)_{\text{val-core}} \to \varphi(V,簡)_{\text{val-lean}} \quad \text{（V 維度完整流）}$$

$$\text{策略決策序列}: \varphi(E,廣) \to \varphi(V,廣) \to \varphi(V,精) \to \varphi(T,深) \quad \text{（關係→視角→元標準→執行）}$$

---

## 6. 四欄位草案（SKILL.md v2）

$$\text{Diagnose}: \begin{cases}
\text{偽精選（最嚴重）} & \text{→ 選出「3個都很重要的標準」，沒有找到唯一 }c^*\text{（}c^*\text{ 必須是單數）} \\
\text{缺前置 val-broad} & \text{→ 沒有先窮舉所有標準就直接定 }c^*\text{（可能漏掉真正的元標準）} \\
\text{量化指標替代} & \text{→ 把 KPI/北極星指標誤認為就是 }c^*\text{（量化版 }\neq\text{ 元標準本身）} \\
\text{隨利益相關者偏好} & \text{→ 依誰說話最大聲決定 }c^*\text{（需要 val-broad 客觀窮舉後再提煉）}
\end{cases}$$

$$\text{Terminate}: \begin{cases}
\text{成功判準} & \text{「去掉 }c^*\text{ 後所有次級標準失去方向」驗證通過（統攝性測試）} \\
\text{MaxIter} & \text{3輪候選 }c^*\text{ 仍無法通過統攝性測試 → FuzzyDeliver（輸出最高權重候選）} \\
\text{FuzzyDeliver} & \text{使用者明示「可以了」→ 輸出當前最佳 }c^*\text{ 候選}
\end{cases}$$

$$\text{Compose}: \begin{cases}
\text{前置} & \varphi(V,廣)\text{（必要）：無 val-broad 輸入則 val-core 風險極高} \\
\text{後置} & \varphi(V,簡)\text{（常用）} + \varphi(T,深)\text{（執行場景）} \\
\text{ME 警戒} & \text{val-broad（多標準）禁止在 val-core 輸出中混入（元標準必須是單一 }c^*\text{）}
\end{cases}$$

$$\text{SESE}: \begin{cases}
\text{Simple} & \text{單一核心問題：「去掉這個標準後其他標準是否失去方向？」} \\
\text{Effective} & L_3\checkmark\text{：OKR/North Star/加權矩陣 均為全球廣泛商業採用} \\
\text{Systematic} & \text{val-broad 輸入 → 候選識別（矩陣）→ 統攝性測試 → 確認 }c^* \\
\text{Exhaustive} & \text{val-broad 前置確保不遺漏重要視角，Exhaustive 來自前置格}
\end{cases}$$

---

## 7. L3 商業存活確認

| 商模 | 創始/機構 | 商業工具 | 市場存活 |
|------|----------|----------|----------|
| OKR / O 提取 | Andy Grove (Intel), John Doerr (Google), 1999 | Lattice, Workday, Gtmhub, IdeaPlan | $L_3 \checkmark$ |
| North Star Metric | Sean Ellis, Amplitude, 2010s | Amplitude, Mixpanel, Lenny's Newsletter | $L_3 \checkmark$ |
| 加權決策矩陣 | Benjamin Franklin, 1772；現代化 | Excel, Miro, Notion 廣泛實作 | $L_3 \checkmark$ |

---

$$\delta(\text{val-core}) = \varphi(V,精) \xrightarrow{c^* = \arg\max(\text{統攝性})} \text{OKR O提取} \mid \text{North Star} \mid \text{加權矩陣} \xrightarrow{\text{前置 val-broad}} \text{後置 val-lean / time-core}$$
