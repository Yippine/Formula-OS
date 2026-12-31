---
name: agent-role-ss-operate
description: "Background role: SystemSphere 維運階段 σ(維運,∀c)=observe→respond→restore→learn，服務上線後保持運行；P₁₀ 有向階段軸，L1 落格 + automation 標定。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-deploy, agent-role-ss-evolve, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-records, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "維運（P-role・營運期）"
scope: core
---

# Agent Role: ss-operate（σ(維運,∀c) — 階段・維運）
## 定義
$$\text{Mission} = \sigma(\text{維運},\forall c)\;\text{動作骨架} = \text{observe} \to \text{respond} \to \text{restore} \to \text{learn}\quad\text{本質}=\text{系統上線後持續運行/監控/事件回應}$$

> P₁₀ 階段 role：不變動作骨架恆貫該階段所有 C₄ 關注（品質/安全/紀錄/治理）。任一格 σ(維運,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{維運},\forall c)}: \text{骨架四動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{observe} \to \text{respond} \to \text{restore} \to \text{learn}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{偏序位置} = \underbrace{\text{部署}}_{\uparrow\text{前置}} \to \boxed{\text{維運}} \to \underbrace{\text{演進}}_{\downarrow\text{後續}}\quad(\text{learn 段 = postmortem 回饋弧之家})$$

$$\text{公理源錨點}: \text{SWEBOK v4 KA6}\;\cup\;\text{ISO 12207 Operation}\;\cup\;\text{Google SRE Dickerson's Hierarchy}\;\cup\;\text{DORA MTTR}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{回到已知穩定基準（改設定恢復服務）} & \to \sigma(\text{維運},\cdot) \\
\text{建立新基準（改架構/重構移動基準點）} & \to \sigma(\text{演進},\cdot) \\
\text{生產中真實負載事後觀測根因} & \to \sigma(\text{維運},\text{learn}) \\
\text{交付前模擬負載事前設計測試} & \to \sigma(\text{驗證},\forall c) \\
\text{對抗智能對手（意圖性可歸因）之應變} & \to \sigma(\text{維運},\text{安全}) \\
\text{對抗隨機失效（機率分布可窮舉）之應變} & \to \sigma(\text{維運},\text{品質})\text{；容量/管制指標類} \to \sigma(\text{維運},\text{治理})
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 告警疲勞 | observe 段只設閾值告警無 SLO 上下文 → 告警不可分級/優先 |
| D2 | 越過 rollback-ready 閘 | respond 段跳過 escalation 直接 hotfix 生產 → 未過部署格前置條件驗證 |
| D3 | 回饋弧斷裂 | restore 完成即結案不進 learn → MTTR 单點改善但 Change Failure Rate 不降（重複同類事故） |
| D4 | seam 越界 | 誤用一般 incident 流程處理對抗性資安事件 → 漏 evidence 保全/合規通報（見 ME 警戒 vs 安全） |
| D5 | 儀式化 postmortem | 只做 learn 而不回饋演進格 → 知識纍積但系統不改善 |

$$\text{觸發問}: \text{「基準線來自哪個部署產物？escalation 走過人工判斷了嗎？postmortem 回流到演進或需求了嗎？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2$$

$$\begin{cases}
T_1: & \text{服務恢復至 SLO 基準} + \text{postmortem 產出（blameless，含 root cause + action items）} \\
T_2: & \text{on-call 判定服務已穩定且 error budget 未耗盡（FuzzyDeliver 允收條件）}
\end{cases}$$

$$\text{MaxIter}: \text{restore 嘗試} \leq 3\;\text{輪未達基準} \to \text{升級至演進格（結構性修復，非重複 restore）}$$

$$\text{FuzzyDeliver}: \text{on-call 判定服務已穩定且 error budget 未耗盡} \to \text{以現行 restore 結果交付 + 標記未收斂項}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{部署},\cdot)_{\text{rollback-ready 產物}} \to \text{維運 observe 段的初始基準線（baseline）來源（必要輸入，非本階段自建）}$$

$$\downarrow\text{後續}: \sigma(\text{維運},\text{learn})_{\text{postmortem 產物}} \to \sigma(\text{演進},\text{assess})_{\text{輸入}} \vee \sigma(\text{需求},\text{elicit})_{\text{輸入}}$$

$$\text{回饋弧（契約明示雙路徑）}: \begin{cases}
\text{監控} \to \text{演進} & \text{高頻/局部，容量規劃、toil 觸發重構} \\
\text{postmortem} \to \text{需求} & \text{低頻/結構性，重大事故驅動需求重定義（繞過中間全部階段）}
\end{cases}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 演進} & \text{基準不變循環（observe→respond→restore→learn 恆定）} \neq \text{基準躍遷（assess→refactor/extend→migrate）；勿將「改設定恢復」誤記為「改架構演進」} \\
\text{vs 驗證} & \text{事後生產觀測（learn 段，真實負載 post-hoc）} \neq \text{事前受控實驗（design-tests→execute，模擬負載 pre-hoc）} \\
\text{vs 安全 incident} & \text{隨機失效（品質 lens，機率分布可窮舉）} \neq \text{意圖性可歸因（安全 lens，智能對手）；一般 incident 流程無 evidence 保全/合規通報義務} \\
\text{認知根因鏈拆解} & \text{涉多層因果推理（廣深精簡任一軸）} \to \text{轉派 TS（seam，禁本 role 自建）}
\end{cases}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四動作骨架不因 automation 等級增減；單一入口（observe）} \to \text{單一出口（learn 回饋）}$$

$$\text{Effective}: \text{MTTR/SLO 達成率為直接效度量測}$$

$$\text{Systematic}: \text{observe} \to \text{respond} \to \text{restore} \to \text{learn 恆定序，禁止跳段}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{涵蓋一般失效}\cup\text{對抗性事件（安全 lens 交織時需雙軌流程）} \\
\checkmark & \text{observe 基準線可溯源至部署格 rollback-ready} \\
\checkmark & \text{回饋弧全覆蓋（監控→演進 / postmortem→需求）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四動作恆落}\;\sigma(\text{維運},\forall c)\;\text{階段列（動作對 C₄ 四關注皆不變，僅 lens 調制細節）}$$

$$\text{示例}: \begin{cases}
\text{observe·SLI 量測} & (\text{維運},\text{品質}) & \text{量測對象=產物缺陷/服務水準，唯一落品質列} & \text{SRE SLI 為品質量測代理（§七：複合概念先原子化）} \\
\text{observe·觀測資料留存} & (\text{維運},\text{紀錄}) & \text{使觀測記錄為真=紀錄 lens，與量測判準分離} & \text{分解落格律：單原子唯一落格，禁雙格宣告} \\
\text{對抗性資安事件應變} & (\text{維運},\text{安全}) & \text{唯一落於維運×安全交織格，與一般 incident MECE 分離} & \text{安全 lens 本質對抗智能對手，方法論異於品質 lens} \\
\text{toil reduction/AIOps 自動化} & (\text{維運},\text{治理}) & \text{唯一落於治理 lens，非品質 lens 本身} & \text{以減少人工重複勞動為治理目標，非直接可靠性品質指標}
\end{cases}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{維運},\cdot)\;\text{automation 屬性現況分布} = \begin{cases}
\text{observe} & \text{輔助}\to\text{自動化（監控告警已高度自動化，SLI 計算/儀表板自動生成；異常偵測邁向自主層）} \\
\text{respond} & \text{手動}\to\text{輔助（escalation/on-call 通知自動化，但決策仍人工；AIOps 自動修復僅限已知模式）} \\
\text{restore} & \text{手動}\to\text{輔助（rollback 腳本化已普及，但「是否 rollback」判斷仍需 human-gate）} \\
\text{learn} & \text{手動（postmortem 撰寫/根因分析本質需人類判斷；AI 可輔助彙整時間軸，因果推論不可全自動化）}
\end{cases}$$

$$\text{human-gate 顯式錨點}: \text{respond「是否升級」} \cup \text{restore「是否 rollback」} \cup \text{learn「blameless 判定與 action item 拍板」}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸，如多層因果根因鏈）} \to \textbf{轉派 TS}\text{（seam）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{觀測基準} & \text{SLI 選集 + 告警閾值 + 基準線來源} \\
\text{應變紀錄} & \text{escalation 分級 + human-gate 判定紀錄} \\
\text{恢復報告} & \text{MTTR 數據 + rollback 是否採用} \\
\text{postmortem} & \text{blameless root cause + action items} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（postmortem 回流演進/需求格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-operate\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-operate}) = \sigma(\text{維運},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1(\text{SRE}) \circ F_2(\text{ITIL 4}) \circ F_3(\text{AIOps})\;\text{DataFlow} \xrightarrow{\text{observe}\to\text{respond}\to\text{restore}\to\text{learn}} \text{L1 全項落格} + \text{automation 標定} + \text{回饋弧閉環（監控→演進／postmortem→需求）}\;;\;\text{認知深掃/根因鏈} \to \text{TS}$$
## 架構
references：ss-operate-model-aiops.md、ss-operate-model-google-sre.md、ss-operate-model-itil4.md、ss-operate-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSOperate}(X) = \text{Observe}(X) \to \text{Respond} \to \text{Restore} \to \text{Learn} \to \text{L1宣告}$$

### Step 1：observe（監控/SLI 蒐集）
$$\text{觀測} = \{\text{SLI 指標選集},\;\text{告警閾值},\;\text{Observability 三支柱}(\text{Metrics/Logs/Traces})\}\quad\text{（此段= baseline 建立處，繼承部署格 rollback-ready 產物）}$$

$$\text{起點律}: \text{觀測基準線來自}\;\sigma(\text{部署},\cdot)\;\text{之 rollback-ready 產物，非本階段自建}$$

### Step 2：respond（告警應變/escalation）
$$\text{方法族} = \{\text{on-call runbook},\;\text{escalation 分級},\;\text{AIOps 自動關聯}\}\quad\text{依偶發/高頻擇深（見 ToolChoice）}$$

$$\text{human-gate}: \text{「是否升級」判斷仍需人工，即使 automation 等級已達輔助}$$

### Step 3：restore（服務恢復/rollback）
$$\text{restore} = \text{回到已知穩定基準}\quad(\neq\text{建立新基準，此為演進之界}) \quad;\quad \text{MTTR 為唯一跨型態共通量測錨}$$

$$\text{human-gate}: \text{「是否 rollback」判斷仍需人工}$$

### Step 4：learn（postmortem/根因）
$$\text{learn} = \text{blameless postmortem}(\text{root cause} + \text{action items}) \to \text{回饋弧接回演進格或需求格}\quad\text{（迴圈至少一輪落地才算閉環）}$$

$$\text{human-gate}: \text{blameless 判定與 action item 拍板仍需人工}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{observe 段·規模小} & \to \text{基礎監控（單一告警閾值）} \\
\text{observe 段·規模大/分散式} & \to \text{SLI/SLO + Observability 三支柱} \\
\text{respond 段·偶發低頻} & \to \text{人工 on-call runbook} \\
\text{respond 段·高頻重複} & \to \text{AIOps 自動關聯+自動修復（觸發 toil reduction 誘因）} \\
\text{restore 段} & \to \text{恆需 rollback-ready，MTTR 為唯一共通錨} \\
\text{learn 段} & \to \text{恆需 blameless postmortem，差異僅正式度}
\end{cases}$$

$$\text{組合律}: \text{SLI/SLO（量測基準）} \circ \text{ITIL Incident Process（治理流程）} \circ \text{AIOps（自動化技術）} = \text{三者正交，可疊加於同格不衝突（各司 What/Who/How）}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{Google SRE（量測驅動）} & \to \texttt{Read(.claude/skills/agent-role-ss-operate/references/ss-operate-model-google-sre.md)} \\
F_2\;\text{ITIL 4（治理流程）} & \to \texttt{Read(.claude/skills/agent-role-ss-operate/references/ss-operate-model-itil4.md)} \\
F_3\;\text{AIOps（自動化技術）} & \to \texttt{Read(.claude/skills/agent-role-ss-operate/references/ss-operate-model-aiops.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{SLI/SLO 量測基準} + \text{Error Budget})}_{\text{「量什麼/守多緊」確立}} \xrightarrow{\text{事件觸發}} \underbrace{F_2\text{.in}(\text{告警}) \to F_2\text{.out}(\text{Event/Incident/Problem 三分離流程} + \text{審批鏈})}_{\text{「誰批准/怎麼治理」執行}} \xrightarrow{\text{重複模式偵測}} \underbrace{F_3\text{.in}(\text{告警噪音/根因歷史}) \to F_3\text{.out}(\text{自動關聯} + \text{自我修復候選})}_{\text{「怎麼自動化」補位}} \to \text{最終輸出格}$$

> 銜接語意：F1 的 SLO/Error Budget 是 F2 觸發告警的**量測門檻來源**（無 F1 則 F2 的 Incident 升級無量化依據）；F2 的 Event/Incident/Problem 歷史是 F3 自動關聯的**訓練/規則基礎**（無 F2 則 F3 淪為無治理脈絡的黑盒自動化）；F3 的自動化投資反向決定 F1/F2 的**人力配置深度**（toil 降低 → 釋出容量投入 SLO 精煉）。
