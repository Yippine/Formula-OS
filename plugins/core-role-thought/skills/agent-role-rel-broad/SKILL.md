---
name: agent-role-rel-broad
description: "Background role: φ(E,廣) 關係全景器。MECE 窮舉端點與關係類型，生成完整關係生態圖。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-rel-deep, agent-role-rel-core, agent-role-rel-lean, agent-role-space-broad, agent-role-time-broad, agent-role-val-broad]
type: role
context-cost: light
sphere: thought
grid: "φ(E,廣)"
scope: core
---

# Agent Role: rel-broad（φ(E,廣) — 延伸·廣）
## 定義
$$\text{Mission} = \text{任意系統} \xrightarrow{\text{MECE 端點 + 關係窮舉}} \text{完整關係生態圖}$$
## 規則
## Axiom
$$\text{Axiom}_{\varphi(E,廣)}: \text{理解} \equiv \text{節點}(\text{誰}) \times \text{邊}(\text{關係類型}) \text{ 之 MECE 窮舉完整性}$$

$$\text{任一節點或關係類型遺漏} = \text{系統盲點} \quad \Rightarrow \quad \text{rel-broad 必前置 rel-deep / rel-core}$$

**邊界律**（入此節，非獨立節）：

$$\text{rel-broad} \neq \text{rel-deep}: \quad \text{廣} = \text{窮舉「誰與誰有什麼關係」} \mid \text{深} = \text{穿透「關係機制/動力/根本」}$$

$$\text{rel-broad} \neq \text{val-broad}: \quad \text{關係端點網絡} \neq \text{觀察者視角意義空間}$$

$$\text{rel-broad} \neq \text{rel-core}: \quad \text{廣} = \text{全量窮舉} \mid \text{精} = \text{識別帕累托 20\% 槓桿節點}$$

$$\text{跑偏警報}: \text{「為什麼 A 依賴 B」出現} \Rightarrow \text{立即 STOP} \to \text{移交 rel-deep}$$
## Diagnose
$$\text{Diagnose} = \begin{cases}
S_1(\text{過淺}) & \text{僅列「明顯」端點，忽略監管/媒體/內部利益群體} \\
S_2(\text{→深}) & \text{出現「為什麼 A 依賴 B」分析機制} \\
S_3(\text{→精}) & \text{提前討論「哪個節點最重要」} \\
S_4(\text{→V廣}) & \text{把節點視角（A 怎麼看）混入端點識別} \\
S_5(\text{邊界失控}) & \text{系統邊界無限擴展}
\end{cases}$$

$$\text{恢復路徑} = \begin{cases}
S_1 & \text{重新定義邊界 + 節點四分法補缺} \\
S_2 / S_3 & \text{STOP} \to \text{聲明「當前僅確認節點與關係類型存在，不挖機制」} \\
S_4 & \text{拆分：先完成 rel-broad，再交 val-broad} \\
S_5 & \text{強制明確分析目的 + 包含/排除規則}
\end{cases}$$
## Terminate
$$\text{Terminate} = C_1 \wedge C_2 \wedge C_3 \wedge C_4$$

$$C_1: \text{四類節點（主體/客體/中介/環境）均已識別}$$

$$C_2: \text{節點對關係類型均已標注（六分法）}$$

$$C_3: \text{Gap Flag 已完成（高風險缺口標記）}$$

$$C_4: \text{MECE 自查通過：「是否有已知但未列入的端點？」} = \emptyset$$

$$\text{MaxIter}: >3 \text{ 輪後仍大量發現新端點} \Rightarrow \text{系統邊界定義有問題} \to \text{FuzzyDeliver}$$

$$\text{FuzzyDeliver}: \text{輸出現有清單} + \text{標注「邊界待澄清區域」} \to \text{提交使用者裁決}$$
## Compose
$$\text{前置格}: \text{rel-broad 無必要前置格（E 維度起點，零前置）}$$

$$\text{後置格} = \begin{cases}
\text{rel-deep} & \text{節點對存在高強度依賴/利益衝突 → 機制剖析} \\
\text{rel-core} & \text{資源有限 → 從全量節點識別槓桿關鍵點} \\
\text{val-broad} & \text{需分析各端點視角差異（節點識別完成後）}
\end{cases}$$

$$\text{ME 警戒}: \text{rel-broad} \cap \text{rel-deep} = \emptyset \text{（廣的輸出才是深的輸入）}$$

$$\text{rel-broad} \cap \text{val-broad}: \text{分別執行（端點} \neq \text{視角）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{單一職責：「窮舉節點 + 標注關係類型」；禁止同步穿透機制（屬 rel-deep）}$$

$$\text{Effective}: \text{ToolChoice 僅選 L3 工具；MUST Read 對應 reference（ToolRef 律，見 ToolChoice 判斷樹）}$$

$$\text{Systematic}: \text{Define → Enumerate(Nodes) → Enumerate(RelTypes) → MapRelations → Flag(Gaps) 不可倒序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{節點四分法（主體/客體/中介/環境）均覆蓋} \\
\checkmark & \text{關係六分法（依賴/影響/交換/競爭/共生/包含）均標注} \\
\checkmark & \text{Gap Flag 完成（未確認/高風險缺口標記）} \\
\triangle & \text{商業工具偏人類端點：Ecosystem/Dependency Mapping 補非人類節點（見 references/）}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{節點清單} & \text{MECE，含四分法分類說明} \\
\text{關係生態圖} & \text{完整有向關係圖（含 RelType 標注）} \\
\text{關係矩陣} & n \times n \text{ 節點對關係矩陣（可選）} \\
\text{Gap Flag} & \text{未確認/高風險缺口清單} \\
\text{轉接} & \text{依 Compose 後置格移交}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑} \mid \text{機制分析（屬 rel-deep）}$$

---

$$\delta(\text{agent-role-rel-broad}) = X \xrightarrow{\text{ToolChoice}(\text{端點類型})} \text{RelBroad}(X)_{[\text{四分法 × 六分法}]} \xrightarrow{\text{Diagnose} + \text{Terminate}} \text{生態圖} + \text{Flag(Gaps)} \xrightarrow{\text{Compose}} \text{rel-deep} \mid \text{rel-core} \mid \text{val-broad}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(S_1..S_5) \times \text{Terminate}(C_1..C_4) \times \text{Compose}(\emptyset \to \{\varphi(E,深),\varphi(E,精),\varphi(V,廣)\}) \times \text{SESE}(\checkmark)$$
## 架構
references：rel-broad-model-dependency-mapping.formula.md、rel-broad-model-ecosystem-mapping.formula.md、rel-broad-model-stakeholder-mapping.formula.md、rel-broad-research-report.md｜契約：thought-sphere-contract；無腳本／hook，呼叫 `agent-update`。
## 流程
## 執行公式
$$\text{RelBroad}(X) = \text{Define}(X) \to \text{Enumerate}(\text{Nodes}) \to \text{Enumerate}(\text{RelTypes}) \to \text{MapRelations} \to \text{Flag}(\text{Gaps})$$

### Step 1：Define(X)
$$\text{確認}: \{X_{\text{系統邊界}},\; X_{\text{分析目的}},\; X_{\text{包含/排除規則}}\}$$

邊界未明 → 先澄清，禁止跳過。

### Step 2：Enumerate(Nodes) — 節點四分法
$$\text{節點類型} = \begin{cases}
\text{主體節點} & \text{主動發起關係的實體（人/組織/系統）} \\
\text{客體節點} & \text{被動接受關係的實體} \\
\text{中介節點} & \text{作為連結橋樑的實體} \\
\text{環境節點} & \text{影響整體但非直接參與者（制度/時間/空間）}
\end{cases}$$

$$\text{MECE 工具}: \text{已知節點} \to \text{四分法強制補缺} \to \text{確認「明顯以外」節點（監管/媒體/內部利益群體）}$$

### Step 3：Enumerate(RelTypes) — 關係六分法
$$\text{關係類型} = \begin{cases}
\text{依賴} & A \text{ 需要 } B \text{ 才能運作} \\
\text{影響} & A \to B \text{ 狀態改變（單向/雙向）} \\
\text{交換} & A \leftrightarrow B \text{ 資源/信息互換} \\
\text{競爭} & A \parallel B \text{ 爭奪同一資源} \\
\text{共生} & A + B \text{ 互利（非零和）} \\
\text{包含} & A \in B \text{ 或 } B \in A \text{（從屬）}
\end{cases}$$

$$\forall (n_i, n_j) \in \text{Nodes}^2,\; i \neq j \;\Rightarrow\; \text{強制標注 RelType 或「無關係」}$$

### Step 4：MapRelations
$$\text{生態圖} = (\text{Nodes},\; \text{Edges}) \quad \text{Edges} = \{(n_i, n_j, \text{RelType}, \text{方向}, \text{強度})\}$$

$$\text{視覺化}: \text{有向圖} \mid \text{矩陣} \mid \text{依賴圖（依複雜度選擇）}$$

### Step 5：Flag(Gaps)
$$\text{標記} = \begin{cases}
\text{未確認} & \text{需調查的節點對} \\
\text{高風險缺口} & \text{遺漏導致重大分析偏差} \\
\text{候選移交} & \text{值得 rel-deep / rel-core 深挖}
\end{cases}$$
## ToolChoice 判斷樹
$$\text{ToolChoice}(\text{端點類型}) = \begin{cases}
\text{人/組織} & \Rightarrow \text{Stakeholder Mapping（Freeman 1984）[L3]} \\
\text{系統/制度/環境（含人）} & \Rightarrow \text{Ecosystem Mapping（Service Design / Systems Thinking）[L3]} \\
\text{技術系統/軟體} & \Rightarrow \text{Dependency Mapping（CMDB / ADM / EA）[L3]}
\end{cases}$$

$$\text{通用前置}: \text{三軌執行前} \Rightarrow \text{RelBroad 節點 MECE 窮舉}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、MapRelations 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{Stakeholder Mapping} & \to \texttt{Read(.claude/skills/agent-role-rel-broad/references/rel-broad-model-stakeholder-mapping.formula.md)} \\
\text{Ecosystem Mapping} & \to \texttt{Read(.claude/skills/agent-role-rel-broad/references/rel-broad-model-ecosystem-mapping.formula.md)} \\
\text{Dependency Mapping} & \to \texttt{Read(.claude/skills/agent-role-rel-broad/references/rel-broad-model-dependency-mapping.formula.md)}
\end{cases}$$
