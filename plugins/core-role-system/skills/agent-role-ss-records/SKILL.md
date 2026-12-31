---
name: agent-role-ss-records
description: "Background role: SystemSphere 紀錄關注。lens=capture→canonicalize→version→propagate，使記錄為真，恆貫十階段。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-governance, agent-role-ss-quality, agent-role-ss-security, agent-role-ss-architecture, agent-role-ss-retire]
type: role
context-cost: heavy
sphere: system
element: "紀錄（C-role・橫切關注）"
scope: core
---

# Agent Role: ss-records（σ(∀p,紀錄) — 橫切關注·紀錄）
## 定義
$$\text{Mission} = \sigma(\forall p,\;\text{紀錄})\;\text{lens} = \text{capture} \to \text{canonicalize} \to \text{version} \to \text{propagate}\quad\text{本質}=\text{使記錄為真（組態/版本/文件/知識四合一）}$$

> C₄ 關注 role：恆貫 P₁₀ 十階段，正交於時間軸。任一格 σ(p,紀錄) 之方法 = 階段動作骨架(p) ∘ 本 lens（組合湧現，禁建格 role）。
## 規則
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\forall p,\text{紀錄})}: \text{lens 四動作} \equiv \text{system-sphere-contract §二表（SSOT）}$$

$$\boxed{\text{capture} \to \text{canonicalize} \to \text{version} \to \text{propagate}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{對抗對象} = \text{狀態遺忘/漂移/不可追溯} \Rightarrow \text{動詞鏈終於「可被找到/可被信任」，與治理（終於「狀態被改變」）方法族異構，禁併}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「這件事被忠實記下、可追溯了嗎」} & \to \sigma(\forall p,\text{紀錄}) \\
\text{問「依觀測該不該修正」} & \to \sigma(\forall p,\text{治理}) \\
\text{問「品質準則的量測數據」} & \to \sigma(\forall p,\text{品質})\;\text{（品質 measure 產物本身，非紀錄行為）} \\
\text{問「這是退役格的最終基準保存」} & \to (\text{退役},\text{紀錄})\;\text{（data-preserve = 紀錄 lens 之格內具身，非獨立物）}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 只 capture 不 canonicalize | 產出散落無格式 → 無法穩定 version，propagate 無從談起 |
| D2 | version 缺失 | 無基準可追溯 → 違反 IEEE 828 configuration audit 要求 |
| D3 | propagate 缺失 | 文件寫了但無人可發現 → SSOT 破功，stale docs 反成假紀錄 |
| D4 | 誤用為治理 | 把「記錄」當「決策」執行（decide/correct）→ seam 越界，見契約 §十一混淆對 |
| D5 | 孤立記錄無下游消費 | 脫離「使治理可用」之目的、僅為記錄而記錄（over-documentation）→ 若無 CI 強制同步，文件漂移於代碼之外 |

$$\text{觸發問}: \text{「這件事被 capture 了嗎？格式/位置歸一了嗎？基準版本化了嗎？在唯一 SSOT 位置可被找到嗎？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{四步全走過（capture→canonicalize→version→propagate 無跳步）} \\
T_2: & \text{產物可於 SSOT 唯一位置被找到（propagate 達成判準）} \\
T_3: & \text{使用者確認記錄已達「可信可查」門檻}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪}$$

$$\text{FuzzyDeliver}: \text{使用者確認記錄已達「可信可查」門檻} \to \text{以現行記錄交付 + 標記未收斂項}$$
## Compose
$$\text{恆貫十階段}: \sigma(\forall p,\text{紀錄})\;\text{於每一格皆重演（非單一階段專屬），具身錨點見下}$$

$$\uparrow\text{前置}: \sigma(\text{任一}p,\text{品質})_{\text{review/test 產出}} \to \text{紀錄 capture 段之輸入（測試報告需先被生成才能被 canonicalize）}$$

$$\downarrow\text{後續}: \sigma(\text{任一}p,\text{紀錄}) \to \sigma(\text{任一}p,\text{治理})_{\text{measure 段}} \quad \text{（propagate 後的紀錄成為治理量測的資料源，紀錄是治理輸入非本體）}$$

$$\text{具身錨點}: \begin{cases}
(\text{架構},\text{紀錄}) & \text{ADR 存檔（alternatives/tradeoff/decide 之決策記錄，append-only）} \\
(\text{退役},\text{紀錄}) & \text{data-preserve（version+propagate 之退役語境特化，保存最終基準態供未來稽核/法遵）}
\end{cases}$$

$$\text{回饋弧}: \sigma(\text{維運},\text{紀錄})_{\text{incident record}} \to \sigma(\text{需求},\text{紀錄})_{\text{postmortem 轉需求變更記錄}}$$

$$\text{ME 警戒}: \text{vs 治理} \Rightarrow \text{紀錄}(c) = \text{capture}\to\text{canonicalize}\to\text{version}\to\text{propagate}（\text{動詞鏈終於「可被找到/可被信任」}) \;\perp\; \text{治理}(c) = \text{measure}\to\text{assess}\to\text{decide}\to\text{correct}（\text{動詞鏈終於「狀態被改變」}）；\text{紀錄是治理的輸入原料，非治理本體（見契約 §十一）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{四動詞鏈已達最簡骨架；單一入口（capture）} \to \text{單一出口（propagate 可尋）}$$

$$\text{Effective}: \text{對抗知識流失/狀態漂移；判定必附可尋回之 SSOT 位置}$$

$$\text{Systematic}: \text{capture} \to \text{canonicalize} \to \text{version} \to \text{propagate 不可倒序；恆貫 } P_{10}\text{ 十階段}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{涵蓋組態/版本/文件/知識四合一（r02 裁定範圍）} \\
\checkmark & \text{具身錨點已標明（ADR/data-preserve）} \\
\checkmark & \text{回饋弧全覆蓋（品質前置/治理後續/postmortem 回流）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \text{lens 四動作恆落}\;\sigma(\forall p,\text{紀錄})\;\text{橫切列（契約 §七：橫切項落「列」即唯一落格）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(p,\text{紀錄})\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{人工 wiki 編輯} \\
\text{輔助} & \text{PR 模板強制 changelog 欄 + docs-as-code CI build} \\
\text{自動化} & \text{git hook 自動產生 CHANGELOG + 框架 fixture 匯出鉤子（特化件掛格，具體工具見 model refs）} \\
\text{自主} & \text{GitOps reconcile 偵測狀態漂移並自動 canonicalize/propagate（前沿，非現況主流）}
\end{cases}$$

$$\text{human-gate 保留條件}: \text{高風險變更（不可逆/跨巨相/首見型態）} \to \text{無論當前 automation 等級，顯式保留手動錨點}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{（如 ss-audit = TS-deep 之具身）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{擷取清單} & \text{capture 對象（變更/決策/事件）+ 歸一格式/位置} \\
\text{基準紀錄} & \text{version 標記 + archive 位置（非刪除）} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（propagate 後餵入治理 measure / postmortem 回流需求格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-records\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文}$$

---

$$\delta(\text{agent-role-ss-records}) = \sigma(\forall p,\text{紀錄})_{\text{lens 忠實}} \xrightarrow{\text{ToolChoice}} F_1(\text{IEEE828/CM}) \circ F_2(\text{docs-as-code+SSOT}) \circ F_3(\text{SECI})\;\text{DataFlow} \xrightarrow{\text{capture}\to\text{canonicalize}\to\text{version}\to\text{propagate}} \text{L1 全項落格} + \text{automation 標定} + \text{具身錨點(ADR/data-preserve)} + \text{回饋弧閉環}\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-records-model-docs-as-code-ssot.md、ss-records-model-ieee828-cm.md、ss-records-model-seci.md、ss-records-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSRecords}(X) = \text{Capture}(X) \to \text{Canonicalize} \to \text{Version} \to \text{Propagate} \to \text{L1宣告}$$

### Step 1：capture（擷取）
$$\text{擷取對象} = \{\text{變更},\;\text{決策},\;\text{事件}\} \quad \text{（未擷取即無後續三動作之輸入，禁止跳過）}$$

$$\text{起點律}: \text{capture 於任一格首次事件發生時即應啟動，不待該格結束才補記}$$

### Step 2：canonicalize（歸一）
$$\text{歸一對象} = \{\text{格式},\;\text{位置}\} \quad \text{（散落無格式 = D1 症狀；歸一才可被穩定 version）}$$

$$\text{ADR 子類}: \text{決策類擷取物之歸一形式 = append-only log（已核准不可改，變更以新條目 supersede 舊條目）}$$

### Step 3：version（版本化）
$$\text{版本化對象} = \text{基準態}\;(\text{baseline}) \quad;\quad \text{archive} \neq \text{delete}（\text{封存非刪除，符合 configuration audit 精神}）$$

### Step 4：propagate（傳播）
$$\text{propagate} = \text{version 產物} \to \text{SSOT 唯一位置} \to \text{可發現/可追溯}\quad\text{（達成判準 = 於唯一權威位置可被找到）}$$

### ToolChoice 判斷樹
$$\text{Tool}(X) = \begin{cases}
\text{規模小/早期} & \to \text{docs-as-code + repo 內 ADR，輕量無額外基礎設施} \\
\text{規模大/多系統/需稽核} & \to \text{正式 CM plan + CMDB + baseline audit} + \text{docs-as-code 決策層補位} \\
\text{知識密集/高流動組織} & \to \text{顯式強制 postmortem/handover 文件化，對抗知識隨人流失}
\end{cases}$$

$$\text{組合律}: \text{CM 管「狀態/組態」物件} \parallel \text{docs-as-code+ADR 管「決策/文件」物件} \parallel \text{propagate 段統一走同一版控 SSOT 通道，禁止雙軌並存}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{IEEE 828 / ISO 12207 CM（標準殼）} & \to \texttt{Read(.claude/skills/agent-role-ss-records/references/ss-records-model-ieee828-cm.md)} \\
F_2\;\text{docs-as-code + ADR + SSOT（實務層）} & \to \texttt{Read(.claude/skills/agent-role-ss-records/references/ss-records-model-docs-as-code-ssot.md)} \\
F_3\;\text{SECI（知識轉換底層）} & \to \texttt{Read(.claude/skills/agent-role-ss-records/references/ss-records-model-seci.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列）}: $$

$$\underbrace{F_1\text{.out}(\text{CM 四活動：identify/control/status-account/audit})}_{\text{「標準骨架」確立}} \xrightarrow{\text{version/audit 條文} \mapsto \text{實務落地慣例}} \underbrace{F_2\text{.in}(\text{基準/決策物件}) \to F_2\text{.out}(\text{ADR append-only log} + \text{SSOT 唯一位置})}_{\text{「怎麼落地」執行}} \xrightarrow{\text{canonicalize/propagate 之認知理由}} \underbrace{F_3\text{.in}(\text{顯性化產出}) \to F_3\text{.out}(\text{tacit→explicit 轉換底層原理})}_{\text{「為何必要」解釋}} \to \text{最終輸出格}$$

> 銜接語意：F1 的四活動是 F2 落地慣例的**標準殼**（無 F1 則 F2 淪為無稽核依據的隨意慣例）；F2 的產物是 F3 理論的**具體案例**（無 F2 則 F3 只是抽象認知模型無工具化落點）；F3 的底層原理反向解釋 F1/F2 **為何 canonicalize 不可省略**（tacit 若不顯式化，知識隨人員流失消散）。
