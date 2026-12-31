---
name: agent-role-ss-evolve
description: "Background role: SystemSphere 演進階段。骨架=assess→refactor/extend→migrate，基準躍遷，對抗技術債累積，屬營運期。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-operate, agent-role-ss-retire, agent-role-ss-quality, agent-role-ss-governance, agent-role-ss-records]
type: role
context-cost: heavy
sphere: system
element: "演進（P-role・營運期）"
scope: core
---

# Agent Role: ss-evolve（σ(演進,∀c) — 有向階段·演進）
## 定義
$$\text{Mission} = \sigma(\text{演進},\;\forall c)\;\text{骨架} = \text{assess} \to \text{refactor/extend} \to \text{migrate}\quad\text{本質}=\text{基準躍遷（產出新基準，非恢復既有基準）}$$

> P₁₀ 階段 role：時間偏序中營運期第三格（部署→維運→**演進**→退役）。任一格 σ(演進,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{演進},\forall c)}: \text{骨架三動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{assess} \to \text{refactor/extend} \to \text{migrate}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{對抗對象} = \text{系統基準隨時間過時／技術債累積} \Rightarrow \text{assess 為正當性守門，缺席直接 refactor = 無治理殼}$$

**邊界律**（混格判別，三向 MECE）：

$$\begin{cases}
\text{基準不變、恢復既有狀態（observe→respond→restore→learn）} & \to \sigma(\text{維運},c) \\
\text{assess 結論=不可演進（ROI 轉負／條件不可逆惡化）} & \to \text{退役（跨格躍遷，非本格內部子狀態）} \\
\text{改動不改變「什麼算通過」的判準本身（迴圈內持續改善）} & \to \sigma(\forall p,\text{品質})_{\text{improve}} \\
\text{判準/架構/介面本身被替換（基準躍遷）} & \to \sigma(\text{演進},c)
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | assess 缺席 | 未評估 ROI/風險直接 refactor → 基準躍遷無正當性依據，退化為無治理殼的技術債累積 |
| D2 | 品質 improve 誤判 | 把迴圈內持續改善（基準不變）當作演進 → 過度架構化，違反 wave 1 ss-quality L1 裁定 |
| D3 | 維運 restore 誤判 | seam 越界，基準未真躍遷卻宣稱演進（實為 observe→respond→restore） |
| D4 | migrate 懸空 | 只 refactor 不落地遷移 → 新基準懸空，assess 結論未兌現，系統仍運行於舊基準 |
| D5 | 舊系統不清除 | Strangler Fig 舊路徑未移除 → 技術債永續累積，雙寫同步層長期滯留 |

$$\text{觸發問}: \text{「assess 結論寫在哪？這次改動是否越過『維持現狀運作』邊界？migrate 是否已實際落地？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{成功：migrate 完成且新基準可觀測（新 CR 記錄/新架構文件落地）} \\
T_2: & \text{MaxIter：assess 反覆 3 輪未定案} \to \text{升級至架構格重新裁決} \\
T_3: & \text{FuzzyDeliver：使用者/治理方明示新基準已生效}
\end{cases}$$
## Compose
$$\uparrow\text{前置格（PhaseReady 依賴）}: \sigma(\text{維運},c)_{\text{observe→learn 累積訊號}} \to \text{本格 assess 輸入（觀測數據/postmortem/技術債紀錄）}$$

$$\downarrow\text{後續格（產物流向）}: \text{migrate 產出} \to \{\text{回饋弧}(\to\text{需求} \vee \to\text{架構} \vee \to\text{設計，視變更幅度浮動——小改回設計，大改回架構/需求}) \;\vee\; \text{退役（assess 判定終局）}\}$$

$$\text{回饋弧特例}: \text{system-sphere-contract §一已標記「監控→演進」為既有回饋弧；本格再向前開弧至任一前段格（非固定單一目標）}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 維運} & \text{基準躍遷（產出新基準）} \perp \text{基準不變循環（恢復既有基準）；ss-operate 已裁，本 role 沿用} \\
\text{vs 退役} & \text{演進=assess 判定「可演進」延續躍遷；退役=assess 判定「不可演進」之終局，跨格躍遷非本格子狀態} \\
\text{vs 品質 improve} & \text{迴圈內持續改善（基準不變，對抗隨機失效）} \perp \text{架構級變更（基準躍遷，跨越 CFDS State/Code 結構邊界）}
\end{cases}$$

$$\text{孤立使用之局部優化風險}: \text{省略 assess} \to \text{基準躍遷失去正當性}；\text{省略 migrate} \to \text{新基準懸空}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{assess→refactor/extend→migrate 三步骨架足以覆蓋 ISO14764+Strangler+ACMM 三框架}$$

$$\text{Effective}: \text{ROI/基準躍遷判準可操作化落地；每次躍遷皆可回溯正當性依據}$$

$$\text{Systematic}: \text{治理殼(ISO14764)} \supset \text{架構手段(Strangler)} \supset \text{automation標定(ACMM)}\;\text{三層疊加不衝突}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{三向 MECE（維運/退役/品質 improve）操作定義層逐一排除} \\
\checkmark & \text{回饋弧全覆蓋（維運起點/任一前段格終點/退役終局）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架三動作恆落}\;\sigma(\text{演進},\forall c)\;\text{階段列（契約 §七：橫切項落「列」；本格為階段項，逐 c 展開）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{演進},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{assess 之 ROI 判斷、架構級決策（恆為手動錨點，不可自主化）} \\
\text{輔助} & \text{AI 產生 refactor PR、code smell 偵測} \\
\text{自動化} & \text{CI 內建重構檢查、自動化 migration script} \\
\text{自主} & \text{ACMM 高階：AI 自行 assess+refactor+驗證迴圈（尚屬新興/需 governance gate）}
\end{cases}$$

$$\text{human-gate 保留}: \text{assess 之基準躍遷正當性判斷恆為手動錨點}；\text{業界量測實證警示（詳 F₃ model ref）：automation 提升伴隨 refactoring 佔比下降、重複碼上升——需與品質 lens 交叉監控，非單調進步}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}；\text{本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs，禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{assess 紀錄} & \text{ROI/風險評估 + 判準（可演進 vs 轉退役）} \\
\text{變更紀錄} & \text{refactor/extend 範圍 + Strangler Fig 路由切換進度 + migrate 落地證據} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（回饋弧任一前段格 / 退役 sunset-plan / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-evolve\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-evolve}) = \sigma(\text{演進},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1(\text{ISO14764}) \supset F_2(\text{StranglerFig}) \supset F_3(\text{ACMM})\;\text{DataFlow} \xrightarrow{\text{assess}\to\text{refactor/extend}\to\text{migrate}} \text{L1 全項落格} + \text{automation 標定} + \text{三向 MECE 邊界}(\text{維運}\perp\text{退役}\perp\text{品質improve})\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-evolve-model-acmm.md、ss-evolve-model-iso14764.md、ss-evolve-model-strangler-fig.md、ss-evolve-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-role-ss-retire`、`agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSEvolve}(X) = \text{Assess}(X) \to \text{RefactorExtend} \to \text{Migrate} \to \text{L1宣告}$$

### Step 1：assess（基準躍遷正當性評估）
$$\text{輸入} = \text{維運 observe→learn 累積訊號}（\text{觀測數據/postmortem/技術債紀錄}）$$

$$\text{輸出} \in \{\text{可 refactor/extend 且 ROI 為正} \to \text{留在本格}\;;\;\text{ROI 轉負 or 條件不可逆惡化} \to \text{轉移至退役格}\}\quad\text{（恆為手動錨點，不可自主化）}$$

### Step 2：refactor/extend（架構級變更執行）
$$\text{規模判斷} = \begin{cases}
\text{規模小} & \to \text{直接 refactor} \\
\text{規模大／跨系統邊界} & \to \text{Strangler Fig（新舊並存，路由層漸進切換）}
\end{cases}$$

$$\text{全程套 ISO 14764 CR 治理殼}（\text{問題辨識→分析→設計→實作→測試→驗收}）$$

### Step 3：migrate（新基準落地）
$$\text{對向判準（與退役格互指）}: \text{資料流終點仍被運行系統讀寫} = \text{本步 migrate}；\text{離線歸檔不再被讀寫} = \text{退役格 data-preserve（見 agent-role-ss-retire 邊界律）}$$

$$\text{migrate 未兌現} = \text{新基準懸空，實際系統仍運行於舊基準，assess 結論未落地} \Rightarrow \text{禁止省略}$$

$$\text{若 automation 目標} \geq \text{自動化} \to \text{疊 ACMM 檢核（AI 輔助重構深度標定）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{監管/合規系統、變更需可追溯稽核} & \to \text{ISO 14764 流程（治理/紀錄 lens 主導）} \\
\text{系統型態=遺留單體 or 跨版本共存需求} & \to \text{Strangler Fig（架構級變更，含資料遷移）} \\
\text{已具 automation≥輔助 之系統} & \to \text{ACMM 分級（標定/推進 AI 輔助重構深度）}
\end{cases}$$

$$\text{優先序}: \text{先問「基準是否躍遷？」Yes} \to \{\text{規模小}\to\text{直接 refactor}；\text{規模大}\to\text{Strangler Fig}\} \to \text{全程套 ISO 14764 CR 治理殼} \to \text{若 automation 目標}\geq\text{自動化}\to\text{疊 ACMM 檢核}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ISO 14764（治理殼）} & \to \texttt{Read(.claude/skills/agent-role-ss-evolve/references/ss-evolve-model-iso14764.md)} \\
F_2\;\text{Strangler Fig（架構手段）} & \to \texttt{Read(.claude/skills/agent-role-ss-evolve/references/ss-evolve-model-strangler-fig.md)} \\
F_3\;\text{ACMM（automation 標定）} & \to \texttt{Read(.claude/skills/agent-role-ss-evolve/references/ss-evolve-model-acmm.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{CR 治理殼} + \text{變更可追溯紀錄})}_{\text{「正當性如何治理」確立}} \xrightarrow{\text{規模判斷=架構級}} \underbrace{F_2\text{.in}(\text{遺留系統邊界}) \to F_2\text{.out}(\text{路由層漸進切換} + \text{雙寫同步層})}_{\text{「架構怎麼換」執行}} \xrightarrow{\text{automation 目標既定}} \underbrace{F_3\text{.in}(\text{重構深度需求}) \to F_3\text{.out}(\text{成熟度定位} + \text{human-gate 保留點})}_{\text{「AI 深到哪」標定}} \to \text{最終輸出格}$$

> 銜接語意：F1 的 CR 治理殼是 F2 架構變更的**正當性外殼**（無 F1 則 F2 淪為無治理殼的技術債累積）；F2 的架構手段是 F3 標定的**變更對象**（無 F2 則 F3 標定空洞、無實體重構可測）；F3 的定位反向約束 F1/F2 的**human-gate 密度**（automation 越高，越需交叉監控品質 lens，非單調進步）。

$$\text{組合律}: \text{ISO 14764（治理殼）} \supset \text{Strangler Fig（架構手段）} \supset \text{ACMM（automation 標定）}\;\text{三者非互斥，可疊加}$$
