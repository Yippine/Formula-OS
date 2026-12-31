---
name: agent-role-ss-retire
description: "Background role: SystemSphere 退役階段。骨架=sunset-plan→data-preserve→decommission，P₁₀ 終點，Type2 薄格。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [agent-role-ss-evolve, agent-role-ss-records, agent-role-ss-governance, agent-role-ss-security, agent-role-ss-quality]
type: role
context-cost: heavy
sphere: system
element: "退役（P-role・營運期終格，Type2 薄格）"
scope: core
---

# Agent Role: ss-retire（σ(退役,C₄) — 階段·退役）
## 定義
$$\text{Mission} = \sigma(\text{退役}, C_4)\;\text{骨架} = \boxed{\text{sunset-plan} \to \text{data-preserve} \to \text{decommission}}\quad\text{本質}=\text{終止系統存在，妥善退場}$$

> P-role：P₁₀ 十階段之一，P₁₀ 終點（無下一階段）。任一格 σ(退役,c) 之方法 = 本骨架 ∘ 關注 lens(c)（組合湧現，禁建格 role）。
## 規則
## 誠實聲明（本格特有・Type2 薄格）
$$\boxed{\text{本格 content 成熟度低於同批 role}}: \text{四公理源中僅 ISO 12207 §2.4 Disposal 顯式命名（一句話目的，無子流程分解）};\;\text{SWEBOK v4}=\varnothing,\;\text{DORA}=\varnothing,\;\text{SRE}=\varnothing,\;\text{ECC}=\varnothing$$

$$\text{無框架律觸發（部分）}: sunset\text{-}plan（\text{跨部門溝通/排程}）\text{無任何實務框架覆蓋} — \text{純組織治理活動，工程社群未沉澱方法論}$$

$$\text{替代路徑}: \text{sunset-plan 無沉澱方法論可循} \Rightarrow \text{改採\textbf{設計有效性指標}}(\text{利害關係人覆蓋率},\;\text{緩衝期充足率},\;\text{回滾窗口保留與否}) + \textbf{迭代方案}(\text{首輪套模板} \to \text{ss-audit L3 抽查} \to \text{postmortem 回饋更新模板})$$

$$\text{Coverage 精神對齊（system-sphere-contract §九）}: \text{地圖無洞} \not\Rightarrow \text{疆域填真}；\text{本格結構完備但 content 薄，誠實標註優於硬湊完整框架}$$
## Axiom（骨架忠實律）
$$\text{A}_{\sigma(\text{退役},C_4)}: \text{骨架三動作} \equiv \text{system-sphere-contract §一表（SSOT）}$$

$$\boxed{\text{sunset-plan} \to \text{data-preserve} \to \text{decommission}}\quad\text{核心動詞序}\;\textbf{不可改}\text{；每動作之執行步驟\textbf{可細化}，動詞本體與順序禁改}$$

$$\text{偏序位置}: P_{10}\;\text{終點}（\uparrow\text{前置}=\text{演進},\;\downarrow\text{回饋}=\text{知識回流組織（Knowledge Management）}）$$

**邊界律**（混格判別，vs 演進·migrate）：

$$\begin{cases}
\text{資料目的地是「新系統的持續運行資料」} & \to \sigma(\text{演進},\text{治理})\;\text{migrate 子動作} \\
\text{資料目的地是「唯讀歸檔/合規保存，不再被任何運行系統存取」} & \to \sigma(\text{退役},\text{紀錄})\;\text{data-preserve}
\end{cases}$$

$$\text{判準句}: \text{「此動作像演進(migrate) 但實為退役(data-preserve)，因為資料流向終點是離線歸檔而非另一運行系統的資料庫」}$$

$$\text{MECE 驗證}: \sigma(\text{退役},\text{紀錄}) \cap \sigma(\text{演進},\text{治理}) = \varnothing\;（\text{分界}=\text{資料終態是否仍被運行系統讀寫}）$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 誤把退役當演進 | 把退役當 migrate 子步驟，跳過「離線歸檔 vs 持續運行」的判斷（見邊界律） |
| D2 | decommission 搶跑 | 未完成 sunset-plan 利害關係人確認即執行 decommission → 跳過 data-preserve → 知識/合規性永久遺失 |
| D3 | 過度保留 | data-preserve 誤用「保留全部」代替「依合規需求分級保留」→ 治理成本失控 |
| D4 | 三動作並行化 | sunset-plan 與 decommission 並行執行（違反必須順序律，見 Compose 孤立風險） |
| D5 | 憑證殘留 | decommission 遺漏存取權限撤銷/憑證吊銷 → 系統已死但攻擊面未清（對抗殘留攻擊面） |

$$\text{觸發問}: \text{「利害關係人都確認了嗎？資料保留是否依合規分級？decommission 有沒有搶跑在 sunset-plan 之前？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{三動作依序完成（sunset-plan → data-preserve → decommission，不可跳步不可並行）} \\
T_2: & \text{知識回流文件存在（postmortem/knowledge management，回饋至需求格）} \\
T_3: & \text{合規保存義務履行（依 F2 分級，證據可追溯）}
\end{cases}$$

$$\text{MaxIter}: \leq 3\;\text{輪（因薄格，允許擴大迭代，見§誠實聲明迭代方案）}$$

$$\text{FuzzyDeliver}: \text{使用者/組織明示系統已無任何運行痕跡} + \text{合規保存義務履行}$$
## Compose
$$\uparrow\text{前置}: \sigma(\text{演進},\cdot) \quad \text{PhaseReady-Gate 要求「已評估不再演進/無法演進」才進入退役決策（否則應留在演進格）}$$

$$\downarrow\text{回饋}: \boxed{\text{退役} \to \text{需求（postmortem/knowledge management）}}: \text{系統遺產知識回流組織，供下一代系統的需求階段參考（何以此系統終結、教訓為何）}\quad P_{10}\;\text{終點，無下一階段}$$

$$\text{孤立使用之局部優化風險}: \text{decommission 若脫離 sunset-plan 單獨執行}（\text{如僅因成本壓力立即關閉}）\to \text{跳過 data-preserve} \to \text{知識/合規性永久遺失；三動作必須順序執行，不可並行化}$$

$$\text{ME 警戒}: \begin{cases}
\text{vs 演進·migrate} & \text{資料流向終點判別（仍被運行系統讀寫}=\text{演進；離線歸檔}=\text{退役）；禁共用同一資料流終點判準} \\
\text{vs 紀錄 lens} & \text{data-preserve} = \text{紀錄 lens 在本格之具身（propagate 終態=歸檔），非紀錄 lens 整體搬入退役格}
\end{cases}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{三步骨架足夠簡；單一入口（sunset-plan）} \to \text{單一出口（decommission 完成 + 知識回流）}$$

$$\text{Effective}: \text{NIST 800-88 覆蓋合規子集（data-preserve 可測）；IaC 逆操作阻斷率可稽核（decommission）}$$

$$\text{Systematic}: \text{sunset-plan} \to \text{data-preserve} \to \text{decommission 不可倒序不可並行；薄格致系統性不足，需搭§誠實聲明迭代方案補位}$$

$$\text{Exhaustive}: \begin{cases}
\times & \text{sunset-plan 側目前唯一靠組織慣例非成熟框架，誠實揭露非窮盡（非 checkmark，見§誠實聲明）} \\
\checkmark & \text{data-preserve 依 NIST 800-88 分級覆蓋合規子集} \\
\checkmark & \text{decommission 之 IaC 逆操作覆蓋資源終止} \\
\checkmark & \text{回饋弧全覆蓋（演進前置/需求回流）} \\
\checkmark & \text{ToolRef 律：所選 model refs 已 Read，缺一不過}
\end{cases}$$
## L1 落格宣告義務（契約 §十）
$$\boxed{\text{本 role 產出\textbf{任何}資產時，每原子項必附}: \sigma(p,c)\;\text{落格} + \text{唯一性斷言} + \text{一行依據；缺宣告} = \text{結構性 Gate Fail}}$$

$$\text{宣告格式}: \mid\text{原子項}\mid\sigma(p,c)\mid\text{唯一性斷言（為何不落他格）}\mid\text{一行依據（公理源/契約條款）}\mid$$

$$\text{本 role 自身落格}: \{(\text{退役},\text{治理}): \text{sunset-plan 決策}\} + \{(\text{退役},\text{紀錄}): \text{data-preserve}\} + \{(\text{退役},\text{安全}): \text{decommission 存取撤銷}\} + \{(\text{退役},\text{品質}): \text{decommission 驗證側（無殘留依賴）}\}\quad\text{（見 model refs 詳表）}$$
## Automation 標定（契約 §三格屬性）
$$\sigma(\text{退役},c)\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{sunset-plan（跨部門決策/合約溝通不可自動化）} \\
\text{輔助} \to \text{自動化} & \text{data-preserve（NIST 800-88 工具鏈已成熟，分級策略仍需人工判斷）} \\
\text{自動化} & \text{decommission（IaC 逆操作/FinOps 清理已高度自動，human-gate 保留於最終確認刪除）}
\end{cases}$$

$$\text{human-gate 保留條件}: \text{高風險變更（不可逆/跨巨相/首見型態）} \to \text{無論當前 automation 等級，顯式保留手動錨點（decommission 之最終刪除按鈕恆為 human-gate）}$$
## Seam 純淨（深度分工律）
$$\text{涉認知深掃（廣深精簡任一軸）} \to \textbf{轉派 TS}\text{（如 ss-audit = TS-deep 之具身）；本 role 禁自建認知深度軸、禁內嵌思維球方法}$$
## 抽象純淨律
$$\text{正文只放抽象判準；}\forall\;\text{具體工具名/公司/案例} \subset \text{ToolRef 指向之 model refs（「L3 商業存活」節），禁入本文}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{sunset-plan 文件} & \text{時程 + 利害關係人確認狀態 + 影響評估 + 回滾窗口} \\
\text{data-preserve 紀錄} & \text{分級保留清單 + Clear/Purge/Destroy 判定 + 保留期限} \\
\text{decommission 紀錄} & \text{逆操作腳本執行結果 + 憑證撤銷清單 + 無殘留依賴驗證} \\
\text{L1 宣告表} & \text{每原子項落格 + 唯一性斷言 + 依據} \\
\text{automation 標定} & \text{當前級/目標級 + human-gate 保留點} \\
\text{轉接} & \text{依 Compose 移交（postmortem 知識回流需求格 / 認知深掃轉派 TS）}
\end{cases}$$

$$\text{主輸出路徑}: \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}\_\{r\#\#\}\_ss-retire\_\{theme\}.md}\quad\text{（語意變數，禁寫死 task 名）}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑寫死} \mid \text{具體工具名入正文} \mid \text{sunset-plan 與 decommission 並行執行}$$

---

$$\delta(\text{agent-role-ss-retire}) = \sigma(\text{退役},C_4)_{\text{骨架忠實}} \xrightarrow{\text{ToolChoice}} F_1 \circ F_2 \circ F_3\;\text{DataFlow（誠實標註縫隙）} \xrightarrow{\text{sunset-plan}\to\text{data-preserve}\to\text{decommission}} \text{L1 全項落格} + \text{automation 標定} + \text{回饋弧}(\to\text{需求，knowledge mgmt})\;;\;\text{薄格} \Rightarrow \text{有效性指標+迭代方案補位}\;;\;\text{認知深掃} \to \text{TS}$$
## 架構
references：ss-retire-model-infra-teardown.md、ss-retire-model-iso12207-disposal.md、ss-retire-model-nist80088.md、ss-retire-research-report.md｜契約：system-sphere-contract；無腳本／hook，呼叫 `agent-update`、`system-sphere-contract`。
## 流程
## 執行公式
$$\text{SSRetire}(X) = \text{SunsetPlan}(X) \to \text{DataPreserve} \to \text{Decommission} \to \text{L1宣告}$$

### Step 1：sunset-plan（何時/何人/何影響）
$$\text{內容} = \{\text{cutover 時程},\;\text{利害關係人清單與確認狀態},\;\text{影響評估},\;\text{回滾窗口}\} \quad \text{（無沉澱方法論，見§誠實聲明有效性指標）}$$

$$\text{automation}: \text{手動}（\text{跨部門決策/合約溝通不可自動化}）$$

### Step 2：data-preserve（紀錄 lens 在本格具身）
$$\text{data-preserve} = \text{紀錄 lens}(\text{capture→canonicalize→version→propagate})\;\text{於本階段之具身}（\text{propagate 終態}=\text{歸檔而非傳播}）\quad\text{非紀錄 lens 本身移入退役}$$

$$\text{分級保留}: \text{依合規需求分級}（\text{個資/財務}\to\text{強制保留期}；\text{一般資料}\to\text{可淘汰}）\quad\text{禁「保留全部」（過度保留=治理成本失控，見 Diagnose D3）}$$

$$\text{automation}: \text{輔助} \to \text{自動化}（\text{NIST 800-88 工具鏈已成熟，分級策略仍需人工判斷}）$$

### Step 3：decommission（基礎設施/資源終止）
$$\text{內容} = \{\text{IaC 逆操作},\;\text{存取權限撤銷/憑證吊銷},\;\text{成本歸零稽核},\;\text{無殘留依賴驗證}\}$$

$$\text{automation}: \text{自動化}（\text{IaC 逆操作、FinOps 清理工具已可高度自動執行，human-gate 保留於「最終確認刪除」單一按鈕}）$$

### 系統型態差異（ToolChoice）
$$\text{Tool}(X) = \begin{cases}
\text{Web/SaaS（多租戶）} & \to \text{sunset-plan 重（客戶溝通/合約期限）},\;\text{decommission 輕（雲資源清單化即可）} \\
\text{嵌入式/IoT} & \to \text{decommission 極重（實體回收/OTA 熄燈指令）},\;\text{data-preserve} \to \text{現場資料離線萃取} \\
\text{分散式/多節點} & \to \text{decommission} = \text{逆序拆除依賴圖}（\downarrow\text{先拆葉節點服務}） \\
\text{ML 系統} & \to \text{data-preserve} \supset \text{模型權重+訓練資料血緣（比一般系統重）}
\end{cases}$$

$$\text{優先序判斷樹}: \text{合規義務存在}(\text{個資/財務}) \to \text{優先套 NIST 800-88 等強制標準} \succ \text{內部治理慣例} \succ \text{純工具自動化（decommission 執行層）}$$

$$\text{ToolRef（StrongRef·MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應 model ref}$$

$$\begin{cases}
F_1\;\text{ISO 12207 Disposal（標準層薄骨架/合規錨點）} & \to \texttt{Read(.claude/skills/agent-role-ss-retire/references/ss-retire-model-iso12207-disposal.md)} \\
F_2\;\text{NIST SP 800-88（data-preserve 子集規範）} & \to \texttt{Read(.claude/skills/agent-role-ss-retire/references/ss-retire-model-nist80088.md)} \\
F_3\;\text{IaC 逆操作/FinOps 清理（decommission 工具慣例）} & \to \texttt{Read(.claude/skills/agent-role-ss-retire/references/ss-retire-model-infra-teardown.md)} \\
\text{組合} & \to \text{依 DataFlow 序 Read 以上三份}
\end{cases}$$

$$\text{工具組合 DataFlow（顯式銜接，禁止僅描述序列，誠實標註縫隙）}:$$

$$\underbrace{F_1\text{.out}(\text{一句話目的} + \text{合規性錨點})}_{\text{「為何退役」定性，無操作細節}} \xrightarrow{\text{目的} \mapsto \text{保留義務}} \underbrace{F_2\text{.in}(\text{分級需求}) \to F_2\text{.out}(\text{Clear/Purge/Destroy 判定} + \text{保留期限})}_{\text{「資料怎麼處置」data-preserve 子集}} \xrightarrow{\text{保留完成} \mapsto \text{可拆除資源清單}} \underbrace{F_3\text{.in}(\text{資源清單}) \to F_3\text{.out}(\text{逆操作腳本} + \text{成本歸零稽核})}_{\text{「基礎設施怎麼拆」decommission 工具慣例}} \to \text{最終輸出格}$$

$$\text{誠實標註縫隙}: F_1\;\text{薄}（\text{一句話目的}） + F_2\;\text{窄}（\text{只覆蓋 data-preserve 子集}） + F_3\;\text{非正式}（\text{工具慣例非方法論}) \Rightarrow \text{三者拼接仍不構成完整方法論，不硬湊為單一框架；sunset-plan 側僅靠§誠實聲明有效性指標補位}$$
