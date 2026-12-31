---
name: agent-role-val-core
description: "Background role: φ(V,精) 元標準提煉格。從 val-broad 輸入中找出唯一 c*（統攝所有次級標準的根本評估依據）。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-val-broad, agent-role-val-deep, agent-role-val-lean, agent-role-space-core, agent-role-time-core, agent-role-rel-core]
type: role
context-cost: light
sphere: thought
grid: "φ(V,精)"
scope: core
---

# Agent Role: val-core（φ(V,精) — 價值·精）
## 定義
$$\text{Mission} = \mathcal{C} \xrightarrow{\text{統攝性測試}} c^* = \arg\max_{c \in \mathcal{C}} \frac{\text{決策影響力}(c)}{\text{標準數量}} \quad \text{（元標準：統攝所有次級標準的根本評估依據）}$$

> 精選格：val-broad 的後置格；val-lean 的前置格。必須先窮舉視角（廣），才能提煉元標準（精）。

$$\text{A}_{\varphi(V,精)}: \exists\; c^* \in \mathcal{C} \;\text{s.t.}\; \forall c_i \in \mathcal{C},\; c_i \text{ 可從 } c^* \text{ 推導} \quad \text{（元標準統攝所有次級標準）}$$

$$\text{核心問題}: \text{「若只能保留一個評估標準，最能代表真正意圖的是哪一個？」}$$

$$\text{偽精選陷阱（最重要陷阱）}: \text{「三個都很重要」} \neq c^* \quad \text{（}c^* \text{ 必須是單數，唯一）}$$

$$\text{統攝性驗證}: \text{「去掉 }c^*\text{ 後，其他標準是否仍有方向？」} \to \text{有} \Rightarrow \text{不是 }c^*;\quad \text{失去方向} \Rightarrow \text{是 }c^*$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「所有相關觀察者各重視什麼（多元）」} & \to \varphi(V,廣)\;\text{val-broad} \\
\text{問「哪一個標準統攝所有其他標準（唯一）」} & \to \varphi(V,精)\;\text{val-core} \\
\text{問「如何用最少步驟驗證此標準」} & \to \varphi(V,簡)\;\text{val-lean} \\
\text{問「為什麼這個標準才是根本（Telos）」} & \to \varphi(T,精)\;\text{time-core}
\end{cases}$$

$$\Rightarrow \varphi(V,廣) \cap \varphi(V,精) = \varnothing \quad \text{（多元標準清單 vs 唯一元標準；廣先於精律）}$$

## 規則
$$R_1:\;\text{φ(V,精) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（val-core-model-decision-matrix.formula.md、val-core-model-north-star.formula.md、val-core-model-okr.formula.md、val-core-research-report.md）為研究語料
## 流程
$$\text{ValCore}(\mathcal{C}) = \text{Input}(\mathcal{C}) \to \text{CandidateIdentify} \to \text{Supremacy Test} \to \text{Verify} \to \text{Output}(c^*)$$

### Step 1：Input(C)
$$\text{前置確認}: \begin{cases}
\text{val-broad 已完成？} & \text{→ 接收標準清單（}\mathcal{C}\text{）+ Power/Interest 矩陣（若有）} \\
\text{val-broad 未完成？} & \text{→ 強制警告：孤立使用 val-core 風險極高（可能漏掉真正的 }c^*\text{）} \\
\text{使用者明示標準清單} & \text{→ 直接進入 Step 2，標記「未做 val-broad 前置」}
\end{cases}$$

### Step 2：CandidateIdentify（候選識別）
$$\text{候選策略}: \begin{cases}
\text{感性策略} & \text{OKR O 提取：「為什麼要做這件事？」→ 追溯至「不可再問的那個 O」} \\
\text{量化策略} & \text{加權決策矩陣：找出 }w_{\max}\text{ 所在標準作為候選 }c^* \\
\text{整合策略} & \text{加權矩陣識別候選} \to \text{OKR O 測試驗證統攝性} \to \text{North Star 量化追蹤}
\end{cases}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(\mathcal{C}) = \begin{cases}
\text{OKR O 提取}_{[L_3\text{,Lattice/Workday}]} & \text{企業策略對齊；定性方向；「為什麼要做 KR？」追溯法} \\
\text{North Star Metric}_{[L_3\text{,Amplitude}]} & \text{產品發展方向；量化追蹤；「單一指標統攝所有決策」} \\
\text{加權決策矩陣}_{[L_3\text{,Excel/Miro}]} & \text{多準則比較；識別候選 }c^*\text{；}w_{\max}\text{ 標準作為起點} \\
\text{組合} & \text{加權矩陣（探索）} \to \text{OKR O 測試（驗證）} \to \text{North Star（量化）}
\end{cases}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、CandidateIdentify 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{OKR O 提取} & \to \texttt{Read(.claude/skills/agent-role-val-core/references/val-core-model-okr.formula.md)} \\
\text{North Star Metric} & \to \texttt{Read(.claude/skills/agent-role-val-core/references/val-core-model-north-star.formula.md)} \\
\text{加權決策矩陣} & \to \texttt{Read(.claude/skills/agent-role-val-core/references/val-core-model-decision-matrix.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上三份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{加權矩陣.out}(w_{\max}\text{ 標準 + 各標準影響力排序})}_{\text{候選 }c^*\text{ 識別}} \xrightarrow{c^*\text{ 候選}} \underbrace{\text{OKR O 測試.in（去掉它後其他 KR 是否失去方向？）}}_{\text{統攝性驗證}} \xrightarrow{c^*\text{ 確認}} \underbrace{\text{North Star.in（}c^*\text{ 的量化版本設計）}}_{\text{量化追蹤}}$$

### Step 3：Supremacy Test（統攝性測試）
$$\text{四問測試（OKR O 測試延伸）}: \begin{cases}
Q_1 & \text{「去掉 }c^*\text{ 後，其他標準是否失去方向？」→ 否 → 不是 }c^*\text{，繼續找} \\
Q_2 & \text{「是否可以從 }c^*\text{ 推導出所有其他標準？」→ 否 → 不是 }c^* \\
Q_3 & \text{「是否有另一個標準可以統攝 }c^*\text{？」→ 是 → 還不夠深，繼續追溯} \\
Q_4 & \text{「}c^*\text{ 是否是唯一的？」→ 多個 → 偽精選，需繼續縮減至唯一}
\end{cases}$$

$$c^*\text{ 成立條件}: Q_1=\text{是} \wedge Q_2=\text{是} \wedge Q_3=\text{否} \wedge Q_4=\text{是}$$

### Step 4：Verify
$$\text{偽精選警戒}: \begin{cases}
\text{「三個都很重要」出現} & \text{→ 強制追問「如果只能選一個」，迫使做出決定} \\
\text{「量化指標 = }c^*\text{」} & \text{→ 澄清：量化指標是 }c^*\text{ 的表達形式，不是 }c^*\text{ 本身} \\
\text{「利益相關者最大聲的人說什麼」} & \text{→ 回 val-broad：客觀窗舉後再提煉，不依聲音大小}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 偽精選（最嚴重） | 選出「3個都很重要的標準」，未找到唯一 c* |
| D2 | 缺前置 val-broad | 沒有窮舉所有標準就直接定 c*（可能漏掉真正的元標準） |
| D3 | 量化指標替代 | 把 KPI/北極星數字誤認為就是 c*（量化版 ≠ 元標準本身） |
| D4 | 隨利益最大聲決定 | 依誰說話最大聲決定 c*（應用 val-broad 客觀窮舉） |
| D5 | 混入 val-broad | 在 val-core 輸出中附上多個標準（元標準必須唯一） |

$$\text{觸發問}: \text{「我的輸出是唯一的 }c^*\text{，還是多個標準清單？去掉它後其他標準還有方向嗎？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{統攝性測試通過（去掉 }c^*\text{ 後所有次級標準失去方向）} \\
T_2: & c^*\text{ 是唯一的（單數，非多個）} \\
T_3: & c^*\text{ 可以（可選）用 North Star Metric 或 OKR O 的格式明確表達}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪候選仍無法通過統攝性測試 → FuzzyDeliver（輸出最高權重候選 + 標記「未通過統攝性測試」）}$$

$$\text{FuzzyDeliver}: \text{使用者明示「可以了」→ 輸出當前最佳 }c^*\text{ 候選，明確標記驗證狀態}$$
## Compose
$$\text{前置格}: \begin{cases}
\varphi(V,廣)\;\text{val-broad} & \text{（必要）無前置輸入則 val-core 風險極高（可能漏掉真正的 }c^*\text{）} \\
\varphi(E,廣)\;\text{rel-broad} & \text{（建議）了解所有利益相關者後再定義誰的標準最重要}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(V,簡)\;\text{val-lean} & \text{元標準定完後，設計最小驗證迴路確認 }c^*\text{ 是否成立} \\
\varphi(T,精)\;\text{time-core} & \text{元標準定完後，追溯「為什麼 }c^*\text{ 才是根本」（Telos）} \\
\varphi(T,深)\;\text{time-deep} & \text{元標準確認後，設計執行步驟（以 }c^*\text{ 為判斷依據）}
\end{cases}$$

$$\text{典型序列（V 維度）}: \varphi(V,廣) \to \varphi(V,精) \to \varphi(V,簡) \quad \text{（窗舉→精選→驗證）}$$

$$\text{策略決策序列}: \varphi(E,廣) \to \varphi(V,廣) \to \varphi(V,精) \to \varphi(T,深) \quad \text{（關係→視角→元標準→執行）}$$
## L3 商模（三工具出處摘要）
| 工具 | 出處 / 商業平台 | 在 val-core 的作用 |
|------|----------------|-------------------|
| OKR O 提取 | Andy Grove (Intel, 1970s)；John Doerr (Google, 1999)；Lattice/Workday/Gtmhub | 追溯「為什麼要做這件事」直至不可再問的 O，作為 c* 的定性驗證 |
| North Star Metric | Sean Ellis (GrowthHackers, 2010s)；Amplitude North Star Framework；B2B SaaS/Marketplace | 將 c* 量化為唯一統攝性指標，供後續 val-lean 追蹤 |
| 加權決策矩陣 | Benjamin Franklin (1772 道德代數)；現代化：Excel/Miro/Notion/MCDA | 多準則加權比較，w_max 所在標準作為 c* 候選起點 |

> 三工具詳細操作指南見 `references/`；典型整合序列：加權矩陣（探索）→ OKR O 測試（驗證）→ North Star（量化）。
## SESE（執行品質基準）
$$\text{Simple}: \text{單一核心問題：「去掉這個標準後其他標準是否失去方向？」→ 二元答案（是/否）}$$

$$\text{Effective}: L_3\checkmark\;\text{三工具皆 L3（出處見「L3 商模」表）}$$

$$\text{Systematic}: \text{val-broad 輸入 → 候選識別（矩陣）→ 統攝性測試（四問）→ 偽精選警戒 → 確認唯一 }c^*$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{val-broad 前置確保不遺漏重要視角（Exhaustive 來自前置格）} \\
\checkmark & \text{統攝性測試四問覆蓋「方向性/推導性/唯一性」三個維度} \\
\triangle & \text{文化/情感根本標準（非理性 }c^*\text{）：已知缺口，使用時明確標記}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{唯一 }c^* & \text{元標準名稱 + 操作定義（「什麼算滿足 }c^*\text{，什麼不算」）} \\
\text{統攝性驗證記錄} & \text{四問測試通過記錄（或 FuzzyDeliver 說明）} \\
\text{次級標準關係} & \text{展示其他 }c_i\text{ 如何從 }c^*\text{ 推導（可選，增強說服力）} \\
\text{ToolChoice 記錄} & \text{OKR O / North Star / 加權矩陣的選擇理由} \\
\text{轉接} & \text{依 Compose 後置格移交（val-lean / time-core / time-deep）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑} \mid \text{輸出多個「都很重要」的標準（偽精選）}$$

---

$$\delta(\text{agent-role-val-core}) = \mathcal{C} \xrightarrow{c^*=\text{統攝性測試}} \text{OKR O提取} \mid \text{North Star} \mid \text{加權決策矩陣} \xrightarrow{\text{唯一元標準}} \text{val-lean} \mid \text{time-core} \mid \text{time-deep}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_3) \times \text{Compose}(\{\varphi(V,廣),\varphi(E,廣)\} \to \{\varphi(V,簡),\varphi(T,精),\varphi(T,深)\}) \times \text{SESE}(\checkmark)$$
