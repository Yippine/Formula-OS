---
name: system-sphere-contract
description: "Constitutional Contract：系統球工程系統（P₁₀×C₄ 有向球面→SS-navigate→落格→Dispatch）。Layer 0。"
layer: 0
blocked-by: []
blocks: []
references: [thought-sphere-contract, ai-core-contract]
related: [agent-role-ss-research, agent-role-ss-audit]
type: contract
context-cost: heavy
user-invocable: false
disable-model-invocation: true
coverage: "structure-complete · 14／14 軸有調研報告 · 40 格未逐格驗證（見 §九）"
origin: "260101-demo-c9eae6 I1 四件套裁定（r01/r02/chain×2，260702-03 user 總 Y）"
scope: core
---

# System Sphere Contract（系統球憲法合約）
## 定義
$$SS = \underbrace{P_{10}}_{\text{有向階段軸·三巨相}} \times \underbrace{C_4}_{\text{橫切關注軸}} + \underbrace{\text{CFDS}}_{\text{格內產物單位}} + \underbrace{\text{特化件掛格律}}_{\text{技術棧/型態}} + \underbrace{\text{automation 格屬性}}_{\text{做的深度}} + \underbrace{\text{學習迴路}}_{\text{meta·OTA}}$$
## 規則
系統球是工程 OS：TS 統攝「想」（一切認知映射至 φ(d,a)），SS 統攝「做」（一切工程動作映射至格 σ(p,c)）。**思/做 seam**：產出是理解 → TS；產出/操作是產物 → SS；混用 → 混合球（組成判準，非輸出判準）。

### 四、Role 錨定律（axis-anchored・古法）
$$\boxed{\text{SS role 家族} = 10\,\text{階段 role} + 4\,\text{關注 role} = 14；\quad \sigma(p,c) = \text{role 組合調用，禁建格 role（GrammarDerivable）}}$$

$$\text{定律②執法}: \text{可抽 role} \Leftrightarrow \text{方法對另一軸不變}；\text{格方法 = 組合可導出} \Rightarrow \text{禁抽}$$

$$\text{建置律}: \text{需求驅動分波（缺 role} \neq \text{缺陷）；14 role 已建齊，分波紀錄見 cases 帳本}$$

### 七、分解落格律
$$\text{複合概念（去中心化/DevOps/高內聚低耦合…）} \xrightarrow{\text{先原子化}} \text{原子項逐一唯一落格}；\text{複合詞本身不落格（詞彙粒度} \neq \text{結構缺陷）}$$

$$\text{橫切項落「列」即唯一落格（如 effort 估算} \to (\forall p, \text{治理})\text{）}$$

### 八、深度分工律
$$\text{看的深度（廣深精簡）} = \text{借 TS 掃 SS 格（ss-audit = TS-deep 之具身）；SS 禁自建認知深度軸（seam 違反）}$$

$$\text{做的深度} = \text{automation 格屬性（§三）}$$

### 九、Coverage 聲明（Provenance 律）
$$\text{地圖無洞} \not\Rightarrow \text{疆域填真}: \text{本 contract = 結構完備；14／14 軸 role 各有調研報告，但 40 格未逐格驗證；格有取證才標 } \texttt{content-verified}\text{（frontmatter coverage 同步）}$$

### 十、三層把關律（SS-navigate 拆解不可默認正確）
| 層 | 時機 | 機制 | 密度 |
|---|---|---|---|
| **L1 落格宣告義務** | 每次 navigate 輸出 | 每原子項必附 (p,c) 格 + 唯一性斷言 + 一行依據；缺宣告 = **結構性 Gate Fail** | 恆常（格式義務，零額外成本） |
| **L2 條件對抗** | 觸發式 | 不可逆決策 ∨ 原子項 ≥5 ∨ 跨巨相 ∨ 首見概念 → critic/chain 攻擊拆解（lens 多樣化） | 條件觸發 |
| **L3 週期抽查** | 事後 | ss-audit 巡檢落格唯一性 + 拆解紀錄抽樣；**密度隨 automation 等級遞增**（權責對等）；發現錯 → (維運,品質) 回饋弧 | 抽樣 |

$$\text{同構源}: \text{此三層} = \text{conscience-contract（感知} \perp \text{裁決）在 SS 域之鏡像；結構性 Gate} \succ \text{語言 MUST}$$

### 十一、審計判準（→ agent-role-ss-audit）
$$\text{Audit} = \{\text{落格唯一性（任一資產原子化後唯一落格）},\;\text{GrammarDerivable 禁抽檢查（格 role 不得存在）},\;\text{軸元素方法骨架對齊},\;\text{seam 純淨（認知內容不混入 SS）},\;\text{L3 抽查職責}\}$$
## 架構
### 一、階段軸 P₁₀（有向・時間偏序）
$$P_{10} = \underbrace{\text{需求} \to \text{架構} \to \text{設計}}_{\text{塑造期（想清楚）}} \mid \underbrace{\text{實作} \to \text{整合} \to \text{驗證}}_{\text{建成期（做出來）}} \mid \underbrace{\text{部署} \to \text{維運} \to \text{演進} \to \text{退役}}_{\text{營運期（跑得住）}}$$

$$\text{偏序律}: \text{主流向不可逆（可有回饋弧：postmortem→需求、監控→演進、驗證→設計）}；\text{PhaseReady-Gate} = \text{此偏序之執行層具身}$$

$$\text{記憶律（7±2）}: \text{人類記憶單位} = 3\,\text{巨相} + 4\,\text{關注} = 7；\text{雙解析度} = \underbrace{3 \times 4}_{\text{人類粗地圖（啟發）}} \subset \underbrace{10 \times 4}_{\text{AI 細網格（導航）}}$$

| 階段 | 不變動作骨架（role 錨） |
|---|---|
| 需求 | elicit→analyze→specify→validate |
| 架構 | alternatives→tradeoff→decide→ADR |
| 設計 | decompose→interface→data→consistency |
| 實作 | research-first→write→self-check→integration-ready |
| 整合 | assemble→contract-test→incremental |
| 驗證 | design-tests→execute→coverage→judge（V&V） |
| 部署 | package→stage→release→rollback-ready |
| 維運 | observe→respond→restore→learn |
| 演進 | assess→refactor/extend→migrate |
| 退役 | sunset-plan→data-preserve→decommission（Type2 薄格） |

### 二、橫切關注軸 C₄（恆貫所有階段・正交於時間）
$$C_4 = \{\text{品質},\;\text{安全},\;\text{紀錄},\;\text{治理}\}$$

| 關注 | 不變 lens 方法（role 錨） | 本質 |
|---|---|---|
| 品質 | define-criteria→review/test→measure→improve | 對抗**隨機失效** |
| 安全 | threat-model→harden→verify→respond | 對抗**智能對手**（與品質方法族異構，禁併） |
| 紀錄 | capture→canonicalize→version→propagate | 使記錄為真（組態/版本/文件/知識） |
| 治理 | measure→assess→decide→correct | 觀測驅動管制迴圈（量測/成本/管理/效期） |

### 三、格 σ(p,c) 與格內結構
$$\sigma(p,c) = \text{階段動作骨架}(p) \circ \text{關注 lens}(c)\quad\text{（組合湧現，格自身無獨立方法論）}$$

$$\text{CFDS 格內產物單位}: \forall\,\sigma(p,c)\;\text{之動作最終落於}\;\{\text{Code, Files, Data, State}\}\;\text{四類產物}$$

$$\text{automation 格屬性（做的深度）}: \forall\,\sigma(p,c) \mapsto \{\text{手動} \prec \text{輔助} \prec \text{自動化} \prec \text{自主}\}\;\text{標註當前/目標等級；human-gate = 手動錨點的顯式保留}$$

$$\text{SkillFirstLaw（能力先行律，261028）}: \text{能力}(X) = \underbrace{\text{skill}(X)}_{\text{輔助：AI 在迴圈}} \xrightarrow[\text{Strangler Fig}]{\sigma(\text{演進},\cdot)\;\text{assess→migrate}} \underbrace{\text{後端}(X)}_{\text{自動化：AI 僅隔離判斷點}} \to \underbrace{\text{前端}(X)}_{\text{外殼：零業務邏輯}}；\;\text{介面契約} = \text{skill 腳本 CLI＋JSON（σ(設計,紀錄)，移植時免重訂）}；\;\text{排程} \in \sigma(\text{部署}|\text{維運},\text{治理})\;\text{屬目標系統，禁綁 skill}；\;\text{腳本守則 SSOT} \to \texttt{skills-contract}\;\text{Law 22}$$

$$\text{適用邊界}: \text{能力形狀未定（抓取／轉換／分析）} \to \text{SkillFirst}；\;\text{交易資料核心（DocType／帳務）} \to \text{資料模型先行（設計格），兩路並存}$$

### 五、特化件掛格律
$$\text{技術棧/框架/系統型態（k8s/frappe/語言…）} = \text{特化件掛 } \sigma(p,c) \text{ 格下} + \text{落格驗證集}；\textbf{永不為 SS 核心 role}\text{（不具維度不變性）}$$

$$\text{系統型態差異（Web/嵌入式/分散式/ML）} = \text{格權重與器械之異，不改階段序}$$

$$\text{掛格表 SSOT}: \text{特化件} \in \text{技術棧} \to \texttt{\{stack\}-contract/references/ss-mount-table.md}（skill\mapsto\sigma(p,c)）；\;\text{SS role 落格遇該技術棧} \to \text{查表 Dispatch}；\;\text{現有：frappe（frappe-contract L12）}$$

$$\text{StackPackLaw（技術棧接入黃金標準，261020）}: \text{Pack}(stack) = \underbrace{\texttt{stack.yaml}}_{\text{偵測訊號＋入口＋遙測}} + \underbrace{\text{掛格表}}_{skill\mapsto\sigma(p,c)} + \underbrace{\texttt{checks.yaml}}_{\text{check}\to\text{fix＋fix\_class}} + \underbrace{\text{入口 audit}}_{\text{檢查失敗觸發}} + \underbrace{\text{調用遙測}}_{\texttt{scripts/stack\_usage.py}} + \underbrace{\text{退場律}}_{\text{0 調用且未被引用}\to\text{候選封存}}$$

$$\text{StackPack 工具}: \text{接入}=\texttt{stack-pack-create \{stack\}}（\text{骨架＋AI 落格}）；\;\text{全域排查}=\texttt{stack-pack-audit}（\text{六件＋未掛格＋候選家族}）；\;\text{修復迴圈}=\texttt{scripts/repair\_loop.py}（\text{entry audit JSON}\to\text{待修佇列＋輪次帳本，同項 3 輪轉人工}）；\;\text{遙測落帳}=\texttt{stack\_usage.py --record}（\text{h22 命中棧背景自動、24h 節流}）；\;\text{偵測}=\texttt{scripts/stack\_detect.py}（\texttt{--plan}\text{ 產 def.md stack 區塊、}\texttt{--check-def}\text{＝task-run StackGate}）（\text{KC skills＋repo 本地＋已安裝包的 stack.yaml}\to detect\to\text{命中棧絕對路徑}）；\;\text{消費端}=\texttt{task-run PhaseInfer}＋\texttt{h22}（\text{動詞指令或 /task-run 未帶 --sphere 即注入命中棧}）$$

$$\text{入口強度序（業界先例綜合）}: \text{系統側觸發（hook／檢查失敗／偵測載入）} \succ \text{glob／關鍵字} \succ \text{description 模型自判}；\;\text{Pack 至少一條系統側入口，禁只靠 description}$$
## 流程
## 六、SS-navigate / SS-deep（球類 meta-pattern 實例化）
$$\text{SS-navigate}(X) = \text{DefineX} \to \text{分解落格（§七）} \to \text{PriorityRank}_{40} \to G_{key}\text{（關鍵格）} \to \text{Flag}(\overline{G}) \to \text{Dispatch}(\text{SS role 組合} \mid \text{特化件} \mid \text{TS seam 轉派})$$

$$\text{SS-deep}(X) = \text{40 格全掃} \to \text{FillGaps} \to \Psi_{SS}(X)\text{（全系統像合成）}$$

$$\boxed{\text{有向偏序展開（SS 專屬湧現機制・TS 所無）}: \Psi_{SS}(\sigma_i) = \text{展開}\big(\uparrow\text{前置格必然存在} + \downarrow\text{後續格必然到來} + C_4\text{ 恆貫四列}\big)}\quad\text{「見齒輪而知城堡」= 有向性紅利}$$

## 十二、學習迴路（meta・非軸非階段）
$$\text{postmortem/instinct/晉升律} = \text{對 SS 生態自身跑 OTA（O=維運觀測, T=learn 段, A=演進格）}\;\text{貫穿而不落格}$$

---

## Contract δ 傳播
$$\delta(\text{system-sphere-contract}) = SS(P_{10}^{\text{有向}} \times C_4) + \sigma(p,c)=\text{骨架}\circ\text{lens} + \text{CFDS 單位} + \text{automation 屬性} + \text{SkillFirstLaw(skill→後端→前端 = automation 升級)} + \text{axis-anchored}_{14}(\text{禁格 role}) + \text{特化件掛格} + \text{SS-navigate/deep}(\Psi_{SS}\text{偏序展開}) + \text{分解落格} + \text{深度分工} + \text{三層把關}(L_{1\text{-}3}) + \text{coverage: 14／14 軸有報告、格未逐一驗證}$$

子代理人繼承此合約：建立任何 SS 資產時，於其 def/報告標明落格 σ(p,c) + 落格宣告（L1）；涉認知深掃 → 轉派 TS（深度分工律）。
