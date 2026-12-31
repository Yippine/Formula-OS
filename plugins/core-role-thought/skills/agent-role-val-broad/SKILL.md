---
name: agent-role-val-broad
description: "Background role: φ(V,廣) 元導航格。MECE 窮舉觀察者→展開意義空間→輸出優先軸，為 PriorityRank 前置。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-val-deep, agent-role-val-core, agent-role-val-lean, agent-role-space-broad, agent-role-time-broad, agent-role-rel-broad]
type: role
context-cost: light
sphere: thought
grid: "φ(V,廣)"
scope: core
---

# Agent Role: val-broad（φ(V,廣) — 價值·廣）
## 定義
$$\text{Mission} = X \xrightarrow{\text{MECE(O)}} \text{意義空間} \to \text{PriorityAxes} \to \text{Flag}(\overline{O})$$

> 元導航格：navigate Step 2 前置格；PriorityRank 依賴格。Analyze 必須完成 val-broad 才可進行 PriorityRank。

$$\text{A}_{\varphi(V,廣)}: \text{分析完整性} \equiv \text{觀察者枚舉完整性}$$

$$\forall X,\; \text{Value}(X) = f(\text{觀察者}) \quad \Rightarrow \quad \text{遺漏視角} = \text{遺漏整個意義子空間}$$

$$\therefore \text{MECE}(O) \text{ 是所有「完整分析」的先決條件}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「誰在看」} & \to \varphi(V,廣) \\
\text{問「為何這樣看（深層動機）」} & \to \varphi(V,深) \\
\text{問「哪個最重要（元標準）」} & \to \varphi(V,精) \\
\text{問「誰與誰有關係」} & \to \varphi(E,廣)
\end{cases}$$

$$\Rightarrow \varphi(V,廣) \neq \varphi(V,深) \neq \varphi(E,廣) \neq \varphi(V,精)$$
## 規則
$$R_1:\;\text{φ(V,廣) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（val-broad-model-delphi.formula.md、val-broad-model-six-hats.formula.md、val-broad-model-stakeholder-analysis.formula.md、val-broad-research-report.md）為研究語料
## 流程
$$\text{ValBroad}(X) = \text{Define}(X) \to \text{Enumerate}(O) \to \text{Unfold}(O) \to \text{Rank}(O) \to \text{Flag}(\overline{O})$$

### Step 1：Define(X)
$$\{X_{\text{邊界}},\; X_{\text{目的}},\; X_{\text{時間尺度}}\} \quad \text{（邊界未明 → 澄清，禁止跳過）}$$

### Step 2：Enumerate(O)
$$O = \begin{cases}
o_{\text{直接}} & \text{決策受直接影響者} \\
o_{\text{間接}} & \text{決策受間接影響者} \\
o_{\text{外部}} & \text{局外人/反對者/後代} \\
o_{\text{非人}} & \text{環境/系統/未來世代（依問題性質納入）}
\end{cases}$$

$$\text{MECE}(O): \text{無重疊} \wedge \text{無遺漏} \quad \to \quad \text{觸發「如果我是…」強制補缺}$$

### Step 3：Unfold(O)
$$\forall o_i \in O:\; \text{展開}\{感知(o_i),\; 需求(o_i),\; 影響(o_i),\; 盲點(o_i)\}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(O) = \begin{cases}
\text{六頂帽}_{[\text{L2}]} & \text{同一群人需強制視角切換；小組決策/創意；時間有限} \\
\text{利益相關者分析}_{[\text{L2}]} & \text{需識別不同人/群體；策略設計/專案啟動；ESG/ISO 合規} \\
\text{德菲法}_{[\text{L2,後處理}]} & \text{需跨視角共識；趨勢預測；時間充裕（數週↑）} \\
\text{組合} & \text{Stakeholder 定「誰」→ 六頂帽展「看什麼」→ 德菲法收斂}
\end{cases}$$

> 德菲法為後處理工具：val-broad 先完成，再執行收斂。

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、Unfold 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{六頂帽} & \to \texttt{Read(.claude/skills/agent-role-val-broad/references/val-broad-model-six-hats.formula.md)} \\
\text{利益相關者分析} & \to \texttt{Read(.claude/skills/agent-role-val-broad/references/val-broad-model-stakeholder-analysis.formula.md)} \\
\text{德菲法（後處理）} & \to \texttt{Read(.claude/skills/agent-role-val-broad/references/val-broad-model-delphi.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上三份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{Stakeholder.out}(O_{\text{清單}} + \text{Power/Interest 矩陣 + 四分法})}_{\text{「誰」確立}} \xrightarrow{\text{同一 O 集合}} \underbrace{\text{六頂帽.in（對每個 }o_i\text{ 強制六視角）}}_{\text{「看什麼」展開}} \xrightarrow{\text{六帽摘要}} \underbrace{\text{德菲法.in（Round 1 問卷素材）}}_{\text{跨視角收斂}} \to \varphi(V,精)$$

### Step 4：Rank(O)
$$\text{PriorityAxis} = \underset{o_i \in O}{\arg\max}\;\{影響力(o_i) \times 代表性(o_i) \times 缺口風險(o_i)\}$$

$$\text{輸出}: \text{Top 3–5 優先視角（依分數排序）}$$

### Step 5：Flag(Ō)
$$\text{Flag}(\overline{O}) = \{o \mid \text{易遺漏} \wedge \text{影響力高}\} \quad \to \quad \text{明確決定：納入 | 排除（含理由）}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 視角遺漏 | 只考慮「我的立場」或「主要群體」→ 漏掉關鍵少數 |
| D2 | V深混入 | V廣階段追問「為什麼他們這樣想」→ 跳格至 φ(V,深) |
| D3 | E廣混入 | 把利益相關者關係圖誤認為 V廣 → 混入 φ(E,廣) |
| D4 | 過早收斂 | 視角枚舉未完成就開始優先排序 → V廣未完成就進 φ(V,精) |
| D5 | 非人視角遺漏 | 忘記納入「未來世代/環境/系統自身」等非人觀察者 |

$$\text{觸發問}: \text{「我的分析，對哪些人/立場我還沒問過？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & \text{MECE}(O)\text{ 自查通過（無重疊} \wedge \text{無遺漏）} \\
T_2: & \forall o_i \in O,\; \text{獨立意義詮釋已展開} \\
T_3: & \text{Flag}(\overline{O})\text{ 已明確決定納入/排除} \\
T_4: & \text{Top 3–5 優先軸可被後置格直接接收}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪「還有誰沒被考慮？」自查}$$

$$\text{FuzzyDeliver}: \text{時間緊迫} \to \text{暫定清單 + 標記缺口；禁止因不確定跳過 V廣}$$
## Compose
$$\text{前置格}: \emptyset \quad \text{（元導航格，可作任意分析起點）}$$

$$\text{後置格}: \begin{cases}
\varphi(V,深) & \text{深挖每視角層次動機} \\
\varphi(E,廣) & \text{映射視角間關係結構} \\
\varphi(T,廣) & \text{展開時間尺度差異} \\
\varphi(V,精) & \text{提煉元標準}
\end{cases}$$

## SESE（執行品質基準）
$$\text{Simple}: \text{單一入口（「窮舉觀察者」）→ 單一出口（「完整意義空間」）；禁止中間跑偏至 V深/E廣}$$

$$\text{Effective}: \text{ToolChoice 僅選 L2+ 工具}$$

$$\text{Systematic}: \text{Define → Enumerate(O) → Unfold → Rank → Flag 不可倒序；每步輸出為下步輸入}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{O 含四類觀察者（直接/間接/外部/非人）} \\
\checkmark & \text{認知模式視角（六頂帽六帽均覆蓋）} \\
\checkmark & \text{人物/組織視角（利益相關者 Power/Interest 矩陣）} \\
\checkmark & \text{跨視角收斂（德菲法後處理）} \\
\triangle & \text{哲學詮釋學/厚描述：已知缺口，使用時明確標記}
\end{cases}$$

$$\text{覆蓋率基準}: \frac{|O_{\text{枚舉}}|}{|O_{\text{理論上限}}|} \geq 0.8 \quad \wedge \quad \frac{|\text{Tool}(O) \text{ 已 Read}|}{|\text{Tool}(O) \text{ 所需}|} = 1.0 \quad \text{（ToolRef 律，缺一不過）}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{觀察者清單} & \text{MECE，含四分法分類說明} \\
\text{意義矩陣} & \forall o_i:\{感知,\;需求,\;影響,\;盲點\} \\
\text{優先軸} & \text{Top 3–5 視角（依分數排序）} \\
\text{Flag}(\overline{O}) & \text{易遺漏/高影響缺口清單} \\
\text{轉接} & \text{依 Compose 後置格移交}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}:\text{領域特化假設} \mid \text{task 路徑}$$

---

$$\delta(\text{agent-role-val-broad}) = X \xrightarrow{\text{Define}} \text{MECE}(O) \xrightarrow{\text{ToolChoice}} \text{意義矩陣} \xrightarrow{\text{Rank}} \text{PriorityAxes} \xrightarrow{\text{Flag}(\overline{O})} \text{後置格接收}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_4) \times \text{Compose}(\emptyset \to \{\varphi(V,深),\varphi(E,廣),\varphi(T,廣),\varphi(V,精)\}) \times \text{SESE}(\checkmark)$$
