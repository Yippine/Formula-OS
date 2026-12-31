---
name: agent-role-ss-security
description: "Background role: SystemSphere 安全關注 σ(∀p,安全)=threat-model→harden→verify→respond，對抗智能對手；C₄ 恆貫十階段，L1 落格 + automation 標定。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-quality, agent-role-ss-records, agent-role-ss-governance, agent-role-ss-architecture, agent-role-ss-deploy, agent-role-ss-operate]
type: role
context-cost: heavy
sphere: system
element: "安全（C-role）"
scope: core
---

# Agent Role: ss-security（σ(∀p,安全) — 橫切關注·安全）
## 定義
$$\text{Mission} = \sigma(\forall p,\;\text{安全})\;\text{lens} = \text{threat-model} \to \text{harden} \to \text{verify} \to \text{respond}\quad\text{本質}=\text{對抗\textbf{智能對手}}(\text{adversarial})$$

> C₄ 關注 role：恆貫 P₁₀ 十階段，正交於時間軸。任一格 σ(p,安全) 之方法 = 階段動作骨架(p) ∘ 本 lens（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\forall p,\text{安全})}: \text{lens 四動作} \equiv \text{system-sphere-contract §二表（SSOT）}$$

$$\boxed{\text{threat-model} \to \text{harden} \to \text{verify} \to \text{respond}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{對抗對象} = \text{智能對手}\;A(\cdot)(\text{具意圖、會適應防禦動作}) \neq \text{隨機失效}\;R(\cdot)(\text{機率獨立於防禦者行為}) \Rightarrow \text{與品質 lens 方法族異構，禁併}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「攻擊者能否得逞（It depends，會適應防禦）」} & \to \sigma(\forall p,\text{安全}) \\
\text{問「穩不穩定（Yes/No 可窮舉，機率獨立）」} & \to \sigma(\forall p,\text{品質}) \\
\text{問「根因是否具意圖性利用（IOC/攻擊路徑可歸因）」} & \to \sigma(\text{維運},\text{安全})_{\text{respond 步}} \\
\text{問「根因是隨機故障/邏輯缺陷」} & \to \sigma(\text{維運},\text{品質})\text{（learn 段追根）；容量/管制指標偏離} \to \sigma(\text{維運},\text{治理})
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | threat-model 缺席 | 僅在驗證期加 SAST/DAST（單格 harden）→ 掃描工具只能查已知模式，無法補結構性設計缺陷（如信任邊界誤置），見契約孤立風險 |
| D2 | 品質混併 | 誤把安全測試等同品質測試，套用統計覆蓋率邏輯 → seam 越界（對抗對象異構，見邊界律 A） |
| D3 | 根因未鑑識即歸格 | 維運告警未鑑識根因即分類為安全/治理事件 → 跨格誤歸（見邊界律 B） |
| D4 | seam 越界 | 把純技術棧漏洞資料庫（CVE 清單）當作 SS 核心 role 內容而非特化件掛格 |
| D5 | respond 不可歸因 | 應變產物無法追溯至具體 threat-model 項 → 假應變（非真閉環） |

$$\text{觸發問}: \text{「威脅清單寫在哪？這次掃描能追溯到哪個信任邊界？respond 是否可歸因到具體威脅項？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{threat-model→harden→verify→respond 四步在目標格皆有具體產物（CFDS 任一類）} \\
T_2: & \text{respond 可歸因（每筆應變可回指其 threat-model 來源）} \\
T_3: & \text{回饋弧至少一輪落地（postmortem} \to \text{threat-model/harden 修訂已發生，非僅計畫）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪威脅建模無法收斂} \to \text{標記為工程創新任務（無框架律），不中止}$$

$$\text{FuzzyDeliver}: \text{使用者明示可交付（如「威脅清單先這樣，之後補」）}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{需求},\text{安全})_{\text{安全需求擷取}} \to \sigma(\text{架構},\text{安全})_{\text{威脅建模於架構決策}} \to \sigma(\text{設計},\text{安全})_{\text{介面/資料安全設計}} \to \sigma(\text{實作},\text{安全})_{\text{安全編碼}} \to \sigma(\text{驗證},\text{安全})_{\text{SAST/DAST/滲透測試}}$$

$$\downarrow\text{後續}: \sigma(\text{部署},\text{安全})_{\text{供應鏈簽章/SBOM 校驗}} \to \sigma(\text{維運},\text{安全})_{\text{監控/respond}} \to \sigma(\text{演進},\text{安全})_{\text{postmortem 驅動 harden 升級}}$$

$$\text{回饋弧}: \sigma(\text{維運},\text{安全}) \xrightarrow{\text{postmortem}} \sigma(\text{需求},\text{安全})\;(\text{新威脅情資回饋安全需求}) \;\lor\; \sigma(\text{架構},\text{安全})\;(\text{結構性弱點回饋架構決策})$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 品質} & \text{對抗對象異構（智能對手 } A(\cdot) \text{ vs 隨機失效 } R(\cdot)\text{）} \Rightarrow \text{禁共用方法族：品質=量測—改善統計迴圈，安全=建模—強化—驗證—應變賽局迴圈；SAST/DAST 是模擬攻擊者視角非統計抽樣覆蓋（C₄ 不併之憲法理由）} \\
\text{vs 維運治理} & \text{根因具意圖性可歸因（IOC/攻擊路徑）} \to \text{安全格 respond 步；隨機故障/邏輯缺陷} \to \text{品質格 learn 段；容量/管制偏離} \to \text{治理格；灰區時觀測先行，鑑識確認後轉移責任格，不可事後回溯改標}
\end{cases}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{lens 四步固定，不因系統型態增減步驟；單一入口（threat-model）} \to \text{單一出口（respond 閉環）}$$

$$\text{Effective}: \text{respond 步須可追溯至具體 threat-model 項（可歸因）；判定必附威脅清單來源，禁憑印象放行}$$

$$\text{Systematic}: \text{STRIDE/SSDF/SAMM 三源疊加而非各自孤立套用；threat-model} \to \text{harden} \to \text{verify} \to \text{respond 不可倒序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & P_{10}\;\text{十階段皆需至少一次安全 lens 掃描，不可只做驗證期} \\
\checkmark & \text{respond 步之最終應變決策恆為手動錨點（human-gate 保留）} \\
\checkmark & \text{回饋弧全覆蓋（威脅情資回流需求/架構格，postmortem 驅動 harden 升級）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{lens 四動作恆落}\;\sigma(\forall p,\text{安全})\;\text{橫切列（契約 §七：橫切項落「列」即唯一落格）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(p,\text{安全})\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{threat-model（需求/架構期）：STRIDE 建模仍以人工設計會議為主，工具僅輔助結構化記錄} \\
\text{輔助} & \text{harden（設計/實作期）：secure coding lint/rule pack 可自動化，架構級 hardening 仍需人工決策} \\
\text{自動化} & \text{verify（驗證期）：SAST/DAST/SCA 為 CI/CD 標配自動掃描（DSOMM 五階段以此為主軸）} \\
\text{輔助-自動化} & \text{respond（維運期）：告警自動觸發，根因鑑識與最終應變決策仍需 human-gate（不可全自主）}
\end{cases}$$

$$\text{DSOMM 對照}: \text{Initial}\to\text{Managed} \approx \text{手動};\;\text{Defined} \approx \text{輔助};\;\text{Automated} \approx \text{自動化};\;\text{Optimized} \approx \text{自主}\quad\text{（細節見 F3 model ref）}$$

$$\text{human-gate 保留條件}: \text{respond 步之最終應變決策（如是否對外揭露、是否停機）恆為手動錨點，不因 automation 等級提升而移除}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{（如 ss-audit = TS-deep 之具身）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{威脅清單} & \text{信任邊界圖 + STRIDE 分類 + 風險排序（F3 詞彙）} \\
\text{判定紀錄} & \text{harden/verify 結果 + 掃描數據 + 可歸因鏈} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（威脅清單繼承下一格 / postmortem 回流需求/架構格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-security\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-security}) = \sigma(\forall p,\text{安全})_{\text{lens 忠實}} \xrightarrow{\text{ToolChoice}} F_2 \circ F_1 \circ F_3\;\text{DataFlow} \xrightarrow{\text{threat-model}\to\text{harden}\to\text{verify}\to\text{respond}} \text{L1 全項落格} + \text{automation 標定}(\text{human-gate 恆錨 respond}) + \text{回饋弧閉環}\;;\;\text{認知深掃} \to \text{TS}\;;\;\text{對抗} A(\cdot) \neq R(\cdot) \Rightarrow \text{禁併品質}$$
## 架構
references：ss-security-model-samm.md、ss-security-model-ssdf.md、ss-security-model-stride-toolchain.md、ss-security-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSSecurity}(X) = \text{ThreatModel}(X) \to \text{Harden} \to \text{Verify} \to \text{Respond} \to \text{L1宣告}$$

### Step 1：threat-model（威脅建模）
$$\text{產物} = \{\text{信任邊界圖},\;\text{威脅清單}(\text{STRIDE 分類}),\;\text{風險排序}\} \quad \text{（缺席} \to \text{後續 harden/verify 只能查已知模式，無法補結構性設計缺陷，見孤立風險）}$$

$$\text{起點律}: \text{threat-model 必須在需求/架構格首次落地}\;\sigma(\text{需求},\text{安全}) \sim \sigma(\text{架構},\text{安全})\text{，後續各格繼承並細化}$$

### Step 2：harden（強化）
$$\text{方法族} = \{\text{安全編碼規範},\;\text{最小權限設計},\;\text{secure coding lint/rule pack}\} \quad \text{依系統型態與威脅清單擇深}$$

$$\text{與品質 review 之別}: \text{此動作以\textbf{對手視角}消除攻擊面，非以統計覆蓋率消除隨機缺陷}$$

### Step 3：verify（驗證）
$$\text{驗證對象} = \text{威脅清單項是否已被消解}\;(\neq\text{品質 measure 之缺陷率})\quad;\quad\text{工具鏈落地見 model refs}$$

$$\text{層次}: \text{SAST（靜態）} \perp \text{DAST（動態黑箱）} \perp \text{SCA（供應鏈依賴）}\quad\text{三者對手模擬層次不同，非互斥}$$

### Step 4：respond（應變）
$$\text{respond} = \text{監控告警} \to \text{根因鑑識}(\text{意圖性判別}) \to \text{應變決策}(\text{human-gate 恆錨}) \to \text{回饋弧接回 threat-model}\quad\text{（可歸因至具體威脅項，非泛泛應對）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{需合規採購/供應鏈交付}(\text{政府/醫療/金融}) & \to \text{SSDF 為底線基準}(\text{MUST}) \to \text{疊 SAMM 做成熟度光譜規劃} \\
\text{組織欲自評/漸進提升安全治理} & \to \text{SAMM 五功能自評} \to \text{依分數選 wave}(\text{Governance 先於 Implementation}) \\
\text{單一系統/專案落地威脅建模} & \to \text{STRIDE}(\text{設計期}) \to \text{依系統型態選 SAST/DAST/SCA} \\
\text{CI/CD 已具 automation 基礎} & \to \text{DSOMM 分級落地 SAST/SCA gate} \to \text{逐步加 DAST/供應鏈簽章} \\
\text{分散式/多節點系統} & \to \text{STRIDE 擴充至 pipeline 元件間信任邊界}(\text{非僅應用層資料流})
\end{cases}$$

$$\text{組合律}: \text{SSDF}(\text{合規底線}) \perp \text{SAMM}(\text{成熟度光譜}) \perp \text{STRIDE+SAST/DAST/SCA}(\text{方法+工具落地層}) \Rightarrow \text{三者非互斥，可疊加：SSDF 定門檻、SAMM 定路徑、STRIDE 鏈定執行}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{OWASP SAMM（成熟度光譜）} & \to \texttt{Read(.claude/skills/agent-role-ss-security/references/ss-security-model-samm.md)} \\
F_2\;\text{NIST SSDF（合規底線）} & \to \texttt{Read(.claude/skills/agent-role-ss-security/references/ss-security-model-ssdf.md)} \\
F_3\;\text{STRIDE+SAST/DAST/SCA（方法+工具落地）} & \to \texttt{Read(.claude/skills/agent-role-ss-security/references/ss-security-model-stride-toolchain.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_2\text{.out}(\text{合規底線功能}(\text{Prepare/Protect/Produce/Respond}) + \text{最小安全實務清單})}_{\text{「門檻在哪」確立}} \xrightarrow{\text{底線功能} \mapsto \text{成熟度光譜錨點}} \underbrace{F_1\text{.in}(\text{底線清單}) \to F_1\text{.out}(\text{五功能自評分數} + \text{wave 路線})}_{\text{「多成熟/走哪條路」規劃}} \xrightarrow{\text{wave 落地順序} \mapsto \text{威脅建模+工具鏈執行}} \underbrace{F_3\text{.in}(\text{wave 範圍}) \to F_3\text{.out}(\text{威脅清單} + \text{掃描/簽章產物})}_{\text{「怎麼做」具身}} \to \text{最終輸出格}$$

> 銜接語意：F2 的合規功能清單是 F1 自評的**底線錨點**（無 F2 則 F1 分數缺乏硬門檻對照）；F1 的 wave 路線是 F3 落地順序的**優先序依據**（無 F1 則 F3 各威脅/工具孤立無序）；F3 的威脅建模產物反向回饋 F1/F2（新威脅情資 → 修訂底線清單與自評項）。
