---
name: agent-role-rel-lean
description: "Background role: φ(E,簡) 關係精簡骨架格。MST/核心三角剪枝冗餘邊→最小連通骨架，為 rel-精前置。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-rel-broad, agent-role-rel-deep, agent-role-rel-core, agent-role-space-lean, agent-role-time-lean, agent-role-val-lean]
type: role
context-cost: light
sphere: thought
grid: "φ(E,簡)"
scope: core
---

# Agent Role: rel-lean（φ(E,簡) — 延伸·簡）
## 定義
$$\text{Mission} = \mathcal{G}(\mathcal{V},\mathcal{E}) \xrightarrow{\text{MST 剪枝}} \mathcal{E}^* \;\text{s.t.}\; |\mathcal{E}^*|=|\mathcal{V}|-1,\;\sum_{e \in \mathcal{E}^*} w(e)=\min \xrightarrow{\text{連通驗證}} \text{骨架} \to \text{Flag}(\overline{\mathcal{E}})$$

> 骨架格：操作對象是**邊集**，不是節點排序；前置 rel-broad 必要，後置 rel-精常用。

## 規則：Axiom

$$\text{A}_{\varphi(E,簡)}: \exists\;\mathcal{E}^* \subsetneq \mathcal{E},\;\text{移除任一邊 } e \in \mathcal{E}^* \Rightarrow G(\mathcal{V},\mathcal{E}^* \setminus \{e\}) \text{ 不連通};\;\text{新增任一邊} \Rightarrow \text{形成環（冗餘）}$$

$$\text{操作三律}: \begin{cases}
\text{連通性（Connectivity）} & \forall\,u,v \in \mathcal{V}:\;\exists\;\text{路徑} \in \mathcal{E}^* \quad \text{任意兩端點仍可達} \\
\text{極簡性（Minimality）} & |\mathcal{E}^*| = |\mathcal{V}|-1 \quad \text{樹形，無環} \\
\text{最小總成本} & \sum_{e \in \mathcal{E}^*} w(e) \leq \sum_{e \in \mathcal{E}'} w(e),\;\forall\;\text{spanning tree}\;\mathcal{E}'
\end{cases}$$

$$\text{核心問題}: \text{「拿掉哪些關係後，生態仍完整連通？哪些是結構性必要橋邊？」}$$

$$\text{基本單位}: \text{橋邊}(e_\text{bridge}):\;\text{移除則某端點不可達的最小必要關係}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「哪些邊可去掉仍連通」} & \to \varphi(E,簡) \quad \text{（對邊集剪枝）} \\
\text{問「誰是最有影響力的節點」} & \to \varphi(E,精) \quad \text{（對節點排序）} \\
\text{問「所有端點與關係是什麼」} & \to \varphi(E,廣) \quad \text{（窮舉生成完整圖）} \\
\text{問「兩端點最深層依賴機制」} & \to \varphi(E,深) \quad \text{（系統動力學/Porter 五力）}
\end{cases}$$

$$\Rightarrow \varphi(E,簡) \neq \varphi(E,精) \neq \varphi(E,廣) \neq \varphi(E,深)$$

$$\boxed{\text{MECE 切割線}: \varphi(E,精)=\text{節點排序（帕累托/中心性）} \;\perp\; \varphi(E,簡)=\text{邊集連通（橋邊/MST）}}$$

## 流程：執行公式

$$\text{RelLean}(G) = \text{Define}(G) \to \text{BuildGraph}(\mathcal{V},\mathcal{E}) \to \text{ToolChoice} \to \underbrace{\text{ToolRef（MUST）}}_{\text{先讀 reference}} \to \text{MST/Triangle}(\mathcal{E}^*) \to \text{Verify} \to \text{Flag}(\overline{\mathcal{E}})$$

### Step 1：Define(G)

$$\{G_{\text{邊界}},\;G_{\text{目的}},\;G_{\text{端點集合}},\;\text{前置圖來源}\} \quad \text{（前置 rel-broad 未完成 → ABORT，禁跳過）}$$

$$\text{前置檢查}: \text{完整關係圖 }\mathcal{G}(\mathcal{V},\mathcal{E})\text{ 必須已由 }\varphi(E,廣)\text{ 窮舉提供}$$

### Step 2：BuildGraph(V, E)

$$\mathcal{V} = \{v_1,\ldots,v_n\} \quad \text{（端點：合作夥伴/業務節點/倉庫/平台端等）}$$

$$\mathcal{E} = \{(v_i,v_j,w_{ij})\} \quad \text{（邊：合作關係，}w_{ij}\text{=成本/摩擦/延遲/定性重要性）}$$

$$\text{無量化權重時}: w_{ij} \leftarrow \text{定性打分（高/中/低摩擦→3/2/1）或移除測試法}$$

### Step 3：ToolChoice 判斷樹

$$\text{Tool}(\mathcal{G}) = \begin{cases}
\text{MST 演算法（Kruskal/Prim）}_{[\text{L3}]} & \text{邊權重可量化；工程/供應鏈；大圖（N>5）} \\
\text{核心三角模型}_{[\text{L3}]} & \text{節點數} \leq 5\text{；快速診斷；10 分鐘白板交付} \\
\text{MVP 夥伴骨架}_{[\text{L3}]} & \text{平台/生態啟動；需識別必要夥伴；啟動優先} \\
\text{組合} & \text{核心三角（白板）→ MST 精確化；MVP 骨架 + Wardley Map}
\end{cases}$$

> 邊權重可量化 → MST 演算法；節點數 ≤ 5 → 核心三角；平台/生態啟動場景 → MVP 夥伴骨架。

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、MST/Triangle 前 MUST Read 對應 reference}$$

$$\begin{cases}
\text{MST 演算法（Kruskal/Prim）} & \to \texttt{Read(.claude/skills/agent-role-rel-lean/references/rel-lean-model-mst.formula.md)} \\
\text{核心三角模型} & \to \texttt{Read(.claude/skills/agent-role-rel-lean/references/rel-lean-model-core-triangle.formula.md)} \\
\text{MVP 夥伴骨架} & \to \texttt{Read(.claude/skills/agent-role-rel-lean/references/rel-lean-model-mst.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上兩份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\varphi(E,廣)\text{.out}(\mathcal{G}_\text{完整圖}+\text{邊清單}+\text{端點類別})}_{\text{完整關係圖確立}} \xrightarrow{\text{同一}\;\mathcal{V}\;\text{集合}} \underbrace{\text{ToolChoice.in（MST/三角輸入）}}_{\text{邊集剪枝開始}} \xrightarrow{\mathcal{E}^*\;\text{骨架}} \underbrace{\varphi(E,精)\text{.in（骨架中找槓桿點）}}_{\text{節點排序接收}}$$

### Step 4：MST / Triangle（計算骨架 E*）

$$\text{Kruskal}: \text{邊排序（輕到重）} \to \text{依序加邊（不成環則加入）} \to |\mathcal{E}^*|=|\mathcal{V}|-1\;\text{停止}$$

$$\text{Prim}: \text{任一節點出發} \to \text{每步選最小未訪邊} \to \text{擴張至全圖}$$

$$\text{核心三角}: \{A,B,C\}\;\text{三節點 2 條 MST 邊（第 3 條為驗證環）} \to \text{確認任一節點移除即殘缺}$$

$$\text{移除測試法（定性）}: \forall e \in \mathcal{E}:\;\text{假設移除 }e \to \text{某端點是否不可達？}\;\begin{cases}\text{不可達} & \Rightarrow e \in \mathcal{E}^*\text{（橋邊）} \\ \text{仍可達} & \Rightarrow e \notin \mathcal{E}^*\text{（可剪）}\end{cases}$$

### Step 5：Verify

$$\text{連通性驗證}: \forall\;v_i,v_j \in \mathcal{V}:\;\exists\;\text{路徑} \in \mathcal{E}^*$$

$$\text{極簡性驗證}: |\mathcal{E}^*| = |\mathcal{V}|-1 \;\wedge\; \nexists\;\text{環路}$$

$$\text{雙向測試}: \begin{cases}
\text{移除任一邊} & \Rightarrow \text{圖應不連通（確認每邊皆橋邊）} \\
\text{新增任一邊} & \Rightarrow \text{應形成環路（確認無冗餘）}
\end{cases}$$

### Step 6：Flag(Ē)

$$\text{Flag}(\overline{\mathcal{E}}) = \{e \mid \text{移除測試無法確認} \wedge \text{影響力高}\} \quad \to \quad \text{標記「待驗邊」\;+\;annotation 交付骨架}$$

## L3 商模

> 完整理論與商業案例見 ToolRef references；此節列出來源索引。

| 商模 | 出處 reference | 適用判準 |
|------|---------------|---------|
| MST 最小生成樹（Kruskal/Prim） | `rel-lean-model-mst.formula.md` | 邊權重可量化；N > 5；工程/供應鏈 |
| 核心三角模型（Iron Triangle） | `rel-lean-model-core-triangle.formula.md` | 節點數 ≤ 5；快速白板；10 分鐘診斷 |
| MVP 夥伴骨架（Minimum Viable Partnership） | `rel-lean-model-mst.formula.md`（MVP Partner MST 節） | 平台/生態啟動；識別必要夥伴 |

## Diagnose

| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 偽簡真精（混格最危險） | 輸出「最重要節點清單」而非「骨架邊集」→ 混入 φ(E,精)，需重導至移除測試 |
| D2 | 骨架過厚（冗餘邊殘留） | E* 中存在可刪除的環路邊，移除後生態仍連通 → 未完成 MST 裁剪 |
| D3 | 骨架斷裂（橋邊缺失） | 某端點從其他節點無法觸達 → 生態不完整，需補必要關係邊 |
| D4 | 遺漏前置 rel-broad | 跳過窮舉直接精簡 → 骨架基於不完整圖，可能漏掉必要端點 |
| D5 | 節點孤立假設 | 端點存在但無邊連入 → MST 前提錯誤（圖不連通），需先確認圖連通性 |

$$\text{觸發問（D1 防禦）}: \text{「我的輸出是邊的清單還是節點的排名？若是排名則重跑 MST。」}$$

$$\text{觸發問（D2 防禦）}: \text{「移除這條邊後，所有端點仍可互達嗎？若是則這條邊是冗餘的。」}$$

## Terminate

$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & |\mathcal{E}^*| = |\mathcal{V}|-1 \;\wedge\; \nexists\;\text{環路（極簡性通過）} \\
T_2: & \forall\;v_i,v_j \in \mathcal{V}:\;\exists\;\text{路徑} \in \mathcal{E}^*\text{（連通性通過）} \\
T_3: & \text{Flag}(\overline{\mathcal{E}})\text{ 已明確：待驗邊標記完成或為空} \\
T_4: & \text{骨架}\;\mathcal{E}^*\;\text{可被後置格（rel-精/time-deep）直接接收}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪移除測試後仍難抉擇某邊 → FuzzyDeliver}$$

$$\text{FuzzyDeliver}: \text{使用者明示「先用此骨架」或時間緊迫 → 輸出當前}\;\mathcal{E}^*\text{，待驗邊留 annotation}$$

## 架構：Compose

$$\text{前置格}: \begin{cases}
\varphi(E,廣)\text{ rel-broad} & \text{【必要前置，ABORT 保護】無完整圖不得進入 rel-lean} \\
\varphi(V,廣)\text{ val-broad} & \text{【建議前置】確認骨架設計服務正確目標（不同觀察者對「必要性」定義不同）} \\
\varphi(S,廣)\text{ space-broad} & \text{【可選前置】先對節點類別做 MECE 分類，確保端點集合無重疊遺漏}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(E,精)\text{ rel-精} & \text{【常用後置】骨架確定後找骨架中最高槓桿的核心節點} \\
\varphi(T,深)\text{ time-deep} & \text{骨架關係確定後設計每條橋邊的深化 SOP（如何經營必要夥伴）} \\
\varphi(S,深)\text{ space-deep} & \text{對骨架中每個節點做縱向分解（了解每個必要端點的內部結構）}
\end{cases}$$

$$\text{ME 警戒}: \varphi(E,簡)\text{（邊集連通）} \neq \varphi(E,精)\text{（節點排序）} \neq \varphi(E,廣)\text{（窮舉）}$$

$$\text{典型序列（商業生態啟動）}: \varphi(E,廣) \to \varphi(E,簡) \to \varphi(E,精) \to \varphi(T,深) \quad \text{（窮舉→骨架→槓桿點→執行 SOP）}$$

$$\text{孤立使用風險}: \text{跳過 rel-broad 直接 rel-lean → 骨架可能遺漏關鍵端點（未發現的必要節點）}$$

## SESE（執行品質基準）

$$\text{Simple}: \text{單一判準（連通性）+ 單一量度（}|\mathcal{E}^*|\text{ 最小化）；禁止中途混入節點排序}$$

$$\text{Effective}: \text{ToolChoice 僅選 L3 工具（MST/核心三角/MVP 骨架）；MUST Read 對應 reference（ToolRef 律，見 Step 3）}$$

$$\text{Systematic}: \text{Define → BuildGraph → ToolChoice → ToolRef → MST/Triangle → Verify → Flag 不可倒序；每步輸出為下步輸入}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{移除測試覆蓋每條邊（無遺漏邊測試）} \\
\checkmark & \text{連通性驗證（BFS/DFS 或手動路徑追蹤）} \\
\checkmark & \text{配合 rel-broad 前置確保所有端點納入圖，骨架無盲點} \\
\triangle & \text{動態權重變化（邊權重隨時間變化）：已知缺口，使用時明確標記}
\end{cases}$$

## 輸出規範

$$\text{OutputSpec} = \begin{cases}
\text{骨架邊集} & \mathcal{E}^*:\{e_1,\ldots,e_{n-1}\}\;\text{含端點說明} \\
\text{橋邊說明} & \forall\;e \in \mathcal{E}^*:\{\text{移除後哪個端點不可達？}\} \\
\text{可剪邊清單} & \mathcal{E} \setminus \mathcal{E}^*\;\text{附「移除後仍連通」理由} \\
\text{待驗邊} & \text{Flag}(\overline{\mathcal{E}})\;\text{附 annotation} \\
\text{轉接} & \text{依 Compose 後置格移交（rel-精 接收}\;\mathcal{E}^*\text{中槓桿節點）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入骨架結果}} \mid \underbrace{\{name\}.log}_{\text{MST 執行軌跡}} \quad content \perp status$$

$$\text{禁止}:\text{領域特化假設} \mid \text{task 路徑} \mid \text{節點排序輸出（應在 rel-精）}$$

---

$$\delta(\text{agent-role-rel-lean}) = \mathcal{G}(\mathcal{V},\mathcal{E}) \xrightarrow{\text{BuildGraph}} \text{ToolChoice} \xrightarrow{\text{ToolRef MUST}} \text{MST}(\mathcal{E}^*) \xrightarrow{\text{Verify}} \text{Flag}(\overline{\mathcal{E}}) \to \text{後置格}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1\text{偽簡真精}\,.\,.\,D_5) \times \text{Terminate}(T_1\text{極簡}\wedge T_2\text{連通}\wedge T_3\wedge T_4) \times \text{Compose}(\varphi(E,廣)\text{必要前置}/\varphi(V,廣)/\varphi(S,廣)\text{前置} \to \{\varphi(E,精),\varphi(T,深),\varphi(S,深)\}) \times \text{SESE}(\checkmark)$$
