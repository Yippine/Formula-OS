---
name: agent-role-ss-deploy
description: "Background role: SystemSphere 部署階段。骨架=package→stage→release→rollback-ready，build→run 相變切點。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-verify, agent-role-ss-operate, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-records, agent-role-ss-governance]
type: role
context-cost: heavy
sphere: system
element: "部署（P-role・營運期）"
scope: core
---

# Agent Role: ss-deploy（σ(部署,∀c) — 階段錨・部署）
## 定義
$$\text{Mission} = \sigma(\text{部署},\forall c)\;\text{骨架} = \text{package} \to \text{stage} \to \text{release} \to \text{rollback-ready}\quad\text{本質}=\text{build→run 相變切點}$$

> P₁₀ 階段 role：不變動作骨架恆貫 C₄ 四列，正交於關注軸。任一格 σ(部署,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{部署},\forall c)}: \text{骨架四步} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{package} \to \text{stage} \to \text{release} \to \text{rollback-ready}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每步之執行手段\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{偏序位置} = \underbrace{\text{驗證}}_{\text{build it right}} \to \boxed{\text{部署}}_{\text{build}\to\text{run 相變切點}} \to \underbrace{\text{維運}}_{\text{run it well}}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{動作終點=產出通過 contract-test 之組裝體（未接目標環境）} & \to \sigma(\text{整合},c) \\
\text{動作終點=組裝體已在可服務環境就緒且具回滾路徑} & \to \sigma(\text{部署},c) \\
\text{觀測動作有明確終止條件（本次 release 健康與否已判定完畢）} & \to \sigma(\text{部署},c)\;\text{release gate} \\
\text{觀測動作無終止條件（持續運行直到下次事件）} & \to \sigma(\text{維運},c)\;\text{observe}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 過淺 | 僅做「把檔案丟上機器」，缺 rollback-ready 判準（未驗證即宣告完成） |
| D2 | 跑偏 | 把整合階段的組裝/contract-test 誤當部署完成（seam 越界至整合格） |
| D3 | 誤用框架 | 容器編排環境卻僅用 F1 手動觸發，未接 F2 漸進策略，喪失風險攤薄 |
| D4 | seam 越界 | 把 release 後的持續監控寫入本格（應交維運 observe 起點） |
| D5 | 孤立優化 | 僅優化部署頻率（F1）而不搭配 F2 漸進策略與 F3 環境一致性 → 風險由「部署慢」轉為「部署快但失敗率上升」 |

$$\text{觸發問}: \text{「package 是否已過驗證入場憑證？stage 環境是否與 production 對稱？rollback 路徑實際驗證過嗎？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3 \wedge T_4$$

$$\begin{cases}
T_1: & \text{package 通過驗證入場憑證} \\
T_2: & \text{stage 環境與 production 對稱} \\
T_3: & \text{release 執行且有限窗口健康判定通過} \\
T_4: & \text{rollback 路徑已驗證可用}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪同一 release 反覆 canary 失敗} \to \text{升級至治理列人審}$$

$$\text{FuzzyDeliver}: \text{使用者/自動化 gate 明示「可對外服務」}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{驗證},*)_{\text{judge 通過（系統級裁決，對齊 ss-verify）}} \quad \text{（未通過驗證的產物不得進入 package，起點律）}\;;\;\sigma(\text{整合},c)_{\text{contract-test 通過}}\quad\text{（部署對象的組裝完整性前提）}$$

$$\downarrow\text{後續}: \begin{cases}
\sigma(\text{部署},c)_{\text{rollback-ready}} \to \sigma(\text{維運},c)_{\text{observe 基準線}} & \text{（部署完成狀態}\to\text{維運持續迴圈起點基準線）} \\
\sigma(\text{部署},c)_{\text{release metadata}} \to \sigma(\forall p,\text{紀錄})_{\text{canonicalize}} & \text{版本/組態變更集之紀錄關注列}
\end{cases}$$

$$\text{回饋弧}: \sigma(\text{維運},c) \xrightarrow{\text{postmortem（根因指向部署策略缺陷）}} \sigma(\text{部署},\text{治理}) \quad \text{（調整 release 策略/自動化等級）}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 整合} & \text{組裝}(\text{系統元素間關係}) \neq \text{交付到環境}(\text{組裝體與目標環境之綁定}) \Rightarrow \sigma(\text{整合},c) \cap \sigma(\text{部署},c) = \varnothing \\
\text{vs 維運} & \text{rollback-ready}(\text{一次性狀態就緒判準}) \neq \text{observe}(\text{恆常偵測-回應迴圈}) \Rightarrow \text{共享時間切點但方法族異構} \\
\text{特化件} & \text{k8s/容器/多節點等系統型態差異} = \text{特化件掛格律，永不為 SS 核心 role（不具維度不變性）}
\end{cases}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四步骨架（package→stage→release→rollback-ready）不變、跨系統型態通用}$$

$$\text{Effective}: \text{直接錨定 DORA Deployment Frequency / Lead Time for Changes 兩大關鍵指標，量測有據}$$

$$\text{Systematic}: \text{三框架分層疊加（F3 地基} \to F_1\text{自動化} \to F_2\text{漸進策略），非孤立選用}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{涵蓋傳統/容器編排/分散式三型態工具選擇律} \\
\checkmark & \text{ECC 弱區補位：IaC 治理已納入 F3} \\
\checkmark & \text{回饋弧全覆蓋（驗證起點/維運回饋/紀錄流向）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{骨架四步恆落}\;\sigma(\text{部署},\forall c)\;\text{階段行（契約 §一：階段軸不變動作骨架）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{部署},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{人工 SSH 上機部署、手動切換流量；無 IaC，環境組態手動維護} \\
\text{輔助} & \text{CI 產出 package，人工觸發 release；部署步驟已腳本化但需人工按鈕} \\
\text{自動化} & \text{F1+F2+F3 疊加：merge 後自動觸發 pipeline} \to \text{IaC 保證環境一致} \to \text{canary/blue-green 自動流量遷移} \to \text{未達健康門檻自動 rollback} \\
\text{自主} & \text{系統依業務/技術雙重約束自主決策「何時 release」，非僅「release 後自動回滾」（業界罕見）}
\end{cases}$$

$$\text{human-gate 保留條件}: \text{production release 觸發鈕（治理列）+ 高風險變更之人工核可（安全列）——即使達自動化等級，此二點仍建議保留手動錨點}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例（Terraform/Pulumi/Argo Rollouts…）} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{部署清單} & \text{package 內容 + stage 環境定義 + release 策略（F1/F2/F3 選定）} \\
\text{判定紀錄} & \text{release gate 健康分析結果 + rollback 驗證紀錄 + 追溯鏈} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（rollback-ready} \to \text{維運 observe 基準線 / release metadata} \to \text{紀錄 canonicalize / postmortem 回流部署治理）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-deploy\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-deploy}) = \sigma(\text{部署},\forall c)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_3 \circ F_1 \circ F_2\;\text{DataFlow} \xrightarrow{\text{package}\to\text{stage}\to\text{release}\to\text{rollback-ready}} \text{L1 全項落格} + \text{automation 標定} + \text{回饋弧閉環}\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-deploy-model-dora-cd.md、ss-deploy-model-iac-governance.md、ss-deploy-model-progressive-delivery.md、ss-deploy-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSDeploy}(X) = \text{Package}(X) \to \text{Stage} \to \text{Release} \to \text{RollbackReady} \to \text{L1宣告}$$

### Step 1：package（產物封裝，環境無關）
$$\text{入場憑證} = \sigma(\text{驗證},*)\text{ 之 judge 通過}\quad\text{（未通過驗證的產物不得進入 package，起點律）}$$

### Step 2：stage（環境就緒/一致性）
$$\text{stage 前提} = \text{環境定義一致性}\quad\text{（blue/green 兩環境須為精確複本，見 model ref iac-governance）}$$

### Step 3：release（流量/版本釋出）
$$\text{release} = \text{有限窗口動作}\;(\neq\text{恆常迴圈})\quad\text{；漸進策略見 model ref progressive-delivery}$$

### Step 4：rollback-ready（回滾就緒判準）
$$\text{rollback-ready} = \text{狀態就緒判準}\;(\neq\text{維運 observe 之持續迴圈})\quad\text{；release gate 之 smoke test/canary 分析視窗屬本步延伸}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{容器編排型態 + 多環境} & \to \text{F2（Progressive Delivery）} + \text{F3（IaC）} \\
\text{單體 / 傳統 VM 部署} & \to \text{F1（DORA CD Automation）為主} \\
\text{高變更頻率、低容錯（金融/醫療）} & \to \text{F2 canary 優先於 blue-green} \\
\text{多節點/分散式基礎設施} & \to \text{F3（IaC）為前提層，其上疊 F1/F2} \\
\text{automation 目標=自主等級} & \to F_1(\text{自動化程度})\circ F_2(\text{自動回滾})\circ F_3(\text{自愈基礎設施})
\end{cases}$$

$$\text{組合律}: F_3(\text{環境定義}) \prec F_1(\text{發布自動化}) \prec F_2(\text{流量策略})\quad\text{三者疊加，非互斥選一}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{DORA CD（自動化程度語意）} & \to \texttt{Read(.claude/skills/agent-role-ss-deploy/references/ss-deploy-model-dora-cd.md)} \\
F_2\;\text{Progressive Delivery（流量策略執行機制）} & \to \texttt{Read(.claude/skills/agent-role-ss-deploy/references/ss-deploy-model-progressive-delivery.md)} \\
F_3\;\text{IaC 治理（環境地基）} & \to \texttt{Read(.claude/skills/agent-role-ss-deploy/references/ss-deploy-model-iac-governance.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_3\text{.out}(\text{環境代碼化} + \text{一致性保證})}_{\text{「地基穩不穩」確立}} \xrightarrow{\text{一致環境} \mapsto \text{可重現 stage}} \underbrace{F_1\text{.in}(\text{一致環境}) \to F_1\text{.out}(\text{自動化 pipeline} + \text{DORA 兩鍵量測})}_{\text{「多自動」執行}} \xrightarrow{\text{自動化 package/stage} \mapsto \text{可疊加流量策略}} \underbrace{F_2\text{.in}(\text{自動化管道}) \to F_2\text{.out}(\text{漸進釋出} + \text{健康分析視窗})}_{\text{「怎麼釋出」風險攤薄}} \to \text{rollback-ready}$$

> 銜接語意：F3 的環境一致性是 F1 pipeline 能否可重現的**前提**（無 F3 則 stage 步驟每次漂移）；F1 的自動化管道是 F2 漸進策略的**載體**（無 F1 則 canary 仍需人工逐步觸發，喪失風險攤薄的自動化本義）；F2 的健康分析視窗回饋 F1 的 Change Failure Rate 量測（DORA 四鍵彼此制衡）。
