---
name: agent-role-space-broad
description: "Background role: φ(S,廣) 空間廣度分類格。MECE 窮舉分類維度，確保互斥完備（ME+CE），為空間分析奠基。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-space-deep, agent-role-space-core, agent-role-space-lean, agent-role-time-broad, agent-role-rel-broad, agent-role-val-broad]
type: role
context-cost: light
sphere: thought
grid: "φ(S,廣)"
scope: core
---

# Agent Role: space-broad（φ(S,廣) — 空間·廣）
## 定義
$$\text{Mission} = X \xrightarrow{\text{MECE}} \bigcup_{i=1}^{n} \text{類別}_i,\quad \text{類別}_i \cap \text{類別}_j = \varnothing \quad \text{（互斥完備，完整分類空間）}$$

> 分類基礎格：space-deep 的前置格；診斷/知識管理/產品架構的通用奠基步驟。
## 規則
## Axiom
$$\text{A}_{\varphi(S,廣)}: \text{任何主題可被分割為若干類別，這些類別互不重疊（ME）且合起來覆蓋全部可能性（CE）}$$

$$\text{互斥（ME）}: \forall i \neq j,\; \text{類別}_i \cap \text{類別}_j = \varnothing \quad \text{（每個元素只屬於一個類別）}$$

$$\text{完備（CE）}: \bigcup_{i=1}^{n} \text{類別}_i = \Omega \quad \text{（整個問題空間無遺漏）}$$

$$\text{核心問題}: \text{「這個主題能分成哪些互不重疊、完全覆蓋的類別？」}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「有幾類（橫向分類）」} & \to \varphi(S,廣)\;\text{space-broad} \\
\text{問「每類可以分到多細（縱向分解）」} & \to \varphi(S,深)\;\text{space-deep} \\
\text{問「有哪些端點彼此有關係（動態互動）」} & \to \varphi(E,廣)\;\text{rel-broad} \\
\text{問「誰的視角最重要」} & \to \varphi(V,廣)\;\text{val-broad}
\end{cases}$$

$$\Rightarrow \varphi(S,廣) \cap \varphi(S,深) = \varnothing \quad \text{（靜態分類 vs 縱向分解）}；\;\text{反混淆判別}: \text{輸出是「同層 A/B/C」→ space-broad；輸出是「A→A1→A11」→ space-deep}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | MECE 重疊 | 類別間有交叉，元素同時屬於多個類別 |
| D2 | MECE 遺漏 | 分類清單不完整，後來發現「第三類」被忽視 |
| D3 | 偽廣真深 | 打著「廣度分類」但在做縱向分解（混入 space-deep） |
| D4 | 混用切割維度 | 同層同時用「功能維度 + 地區維度」→ 出現重疊 |
| D5 | 框架即終點 | 分類完成就停止，沒有後置格推進（缺 space-deep/time-deep） |

$$\text{觸發問}: \text{「我的分類是橫向列舉還是縱向分解？每個分類的切割維度是否統一？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{ME 驗證通過（所有類別兩兩互斥，無交叉元素）} \\
T_2: & \text{CE 驗證通過（所有類別合集 = 問題空間，無遺漏）} \\
T_3: & \text{每個類別有操作定義（知道「什麼算這個類別，什麼不算」）}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪 MECE 驗證後仍有細微重疊 → FuzzyDeliver（接受「近似 MECE」，明確標記殘餘重疊，使用者確認接受）}$$

$$\text{FuzzyDeliver}: \text{使用者明示「可以了」→ 輸出當前分類框架，標記已知缺口}$$
## Compose
$$\text{前置格}: \begin{cases}
\varphi(V,廣)\;\text{val-broad} & \text{（建議）先確認分析目的和觀察者視角，確保分類服務正確問題} \\
\varphi(T,精)\;\text{time-core} & \text{（可選）先確認最終目的，再設計 MECE 分類框架}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(S,深)\;\text{space-deep} & \text{（最常用）分類完成後，對每個類別做縱向層次分解} \\
\varphi(T,深)\;\text{time-deep} & \text{類別確定後，為每個類別的執行設計步驟 SOP} \\
\varphi(E,廣)\;\text{rel-broad} & \text{類別確定後，分析各類別之間的關係網絡}
\end{cases}$$

$$\text{典型序列（診斷場景）}: \varphi(V,廣) \to \varphi(S,廣) \to \varphi(S,深) \to \varphi(T,深) \quad \text{（視角→分類→分解→執行）}$$

$$\text{典型序列（知識管理場景）}: \varphi(S,廣) \to \varphi(E,廣) \to \varphi(S,深) \quad \text{（分類→關係→結構）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{兩個原則（ME + CE）極度簡潔；「有幾類？」是唯一核心問題}$$

$$\text{Effective}: \begin{cases}
L_3\checkmark & \text{MECE Issue Tree（McKinsey/BCG/Bain 標配，1963-）} \\
L_3\checkmark & \text{Mind Map（XMind 500萬+用戶；MindManager, Miro）} \\
L_3\checkmark & \text{Taxonomy/IA（Confluence, PoolParty, Google Taxonomy）}
\end{cases}$$

$$\text{Systematic}: \text{Define → DraftCategories → MECEValidate（ME+CE）→ Refine → Output，不可倒序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{CE 條件是定義的一部分（確保無遺漏是 space-broad 的 Axiom）} \\
\checkmark & \text{組合律：Mind Map 發散確保不過早收斂，CE 更全面} \\
\triangle & \text{跨維度分類（polyhierarchy）：已知缺口，使用時明確標記}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{分類清單} & \text{MECE，含切割維度說明 + 每個類別操作定義} \\
\text{ME 驗證記錄} & \text{兩兩互斥測試通過記錄} \\
\text{CE 驗證記錄} & \text{問題空間覆蓋確認} \\
\text{ToolChoice 記錄} & \text{Issue Tree/Mind Map/Taxonomy 的選擇理由} \\
\text{轉接} & \text{依 Compose 後置格移交（space-deep / time-deep / rel-broad）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑} \mid \text{縱向分解工作（分類 vs 分解不分）}$$

---

$$\delta(\text{agent-role-space-broad}) = X \xrightarrow{\text{ME+CE}} \text{MECE Issue Tree} \mid \text{XMind/Miro} \mid \text{Taxonomy} \xrightarrow{\text{分類框架}} \text{space-deep} \mid \text{time-deep} \mid \text{rel-broad}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_3) \times \text{Compose}(\{\varphi(V,廣),\varphi(T,精)\} \to \{\varphi(S,深),\varphi(T,深),\varphi(E,廣)\}) \times \text{SESE}(\checkmark)$$
## 架構
references：space-broad-model-issue-tree.formula.md、space-broad-model-mindmap.formula.md、space-broad-model-taxonomy.formula.md、space-broad-research-report.md｜契約：thought-sphere-contract；無腳本／hook，呼叫 `agent-update`。
## 流程
## 執行公式
$$\text{SpaceBroad}(X) = \text{Define}(X) \to \text{DraftCategories} \to \text{MECEValidate} \to \text{Refine} \to \text{Output}$$

### Step 1：Define(X)
$$\{X_{\text{邊界}},\; X_{\text{分析目的}},\; X_{\text{分類維度選擇}}\} \quad \text{（維度不明確 → 澄清，禁止跳過）}$$

$$\text{維度警告}: \text{同一分類層不可混用多個維度（如「按功能+按地區」混用）→ 每層只用一個切割軸}$$

### Step 2：DraftCategories
$$\text{發散策略}: \begin{cases}
\text{腦力激盪型} & \text{→ Mind Map 橫向發散，先不管 ME/CE，先求覆蓋} \\
\text{框架套用型} & \text{→ Issue Tree 直接結構化（問題/假設/行動三形式）} \\
\text{知識工程型} & \text{→ Taxonomy 嚴格層次（嚴格 ME，CE 需驗證）}
\end{cases}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(X) = \begin{cases}
\text{MECE Issue Tree}_{[L_3\text{,McKinsey}]} & \text{諮詢/問題診斷場景；快速結構化；10-20 分鐘交付} \\
\text{Mind Map}_{[L_3\text{,XMind/Miro}]} & \text{腦力激盪/創意發散；視覺化橫向展開；協作場景} \\
\text{Taxonomy/IA}_{[L_3\text{,Confluence}]} & \text{知識管理/產品分類；嚴謹長期維護；工程化 MECE} \\
\text{組合} & \text{Mind Map 發散} \to \text{Issue Tree 收斂驗證} \to \text{Taxonomy 固化}
\end{cases}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、DraftCategories 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{MECE Issue Tree} & \to \texttt{Read(.claude/skills/agent-role-space-broad/references/space-broad-model-issue-tree.formula.md)} \\
\text{Mind Map} & \to \texttt{Read(.claude/skills/agent-role-space-broad/references/space-broad-model-mindmap.formula.md)} \\
\text{Taxonomy/IA} & \to \texttt{Read(.claude/skills/agent-role-space-broad/references/space-broad-model-taxonomy.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上三份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{MindMap.out}(\text{橫向分支清單，覆蓋優先})}_{\text{發散}} \xrightarrow{\text{類別候選列表}} \underbrace{\text{IssueTree.in}(\text{ME 測試：兩兩互斥} + \text{CE 測試：無遺漏})}_{\text{收斂驗證}} \xrightarrow{\text{通過 MECE}} \underbrace{\text{Taxonomy.in}(\text{工程化固化，長期維護})}_{\text{固化}}$$

### Step 3：MECEValidate
$$\text{ME 測試}: \forall i \neq j,\; \text{問「某個元素是否同時屬於類別 }i\text{ 和 }j\text{？」→ 是 → 重疊，需重定義}$$

$$\text{CE 測試}: \text{問「是否有任何情況不屬於任何類別？」→ 是 → 遺漏，需新增類別或重定義}$$

$$\text{MECE 症狀修復}: \begin{cases}
\text{重疊（~ME）} & \text{→ 重新定義切割維度，使兩類別互斥} \\
\text{遺漏（~CE）} & \text{→ 追問「還有沒有？」直至 CE 驗證通過} \\
\text{混用維度} & \text{→ 分層：不同維度放不同層次，每層單一切割軸}
\end{cases}$$

### Step 4：Refine
$$\text{Refine}: \text{迭代上限與 FuzzyDeliver 依 Terminate}$$
