---
title: "I4 r02 調研 — 治理（C-role，橫切關注）"
task: 260101-demo-c9eae6
item: I4
role: ss-research
element: "治理（Governance），C_4 之一，橫切全 P_10"
lens: "measure → assess → decide → correct"
essence: "觀測驅動管制迴圈（量測/成本/管理/效期）；不可量測即不可管理"
coverage: content-verified
---

# 治理（C-role・橫切關注）工程實務調研報告

## 1. 骨架確認（SkeletonConfirm）

$$\sigma(\ast, \text{治理}) = \text{不變 lens}: \text{measure} \to \text{assess} \to \text{decide} \to \text{correct}$$

公理源錨點：
- **ISO/IEC/IEEE 12207:2017** Technical Management Processes（8 processes）：Project Planning / Project Assessment and Control / **Decision Management** / **Risk Management** / Configuration Management / Information Management / **Measurement** / Quality Assurance — 治理格對應 **Project Assessment and Control + Decision Management + Risk Management + Measurement** 四者的組合（非單一 process 對映，因治理是橫切 lens 而非階段）。
- **SWEBOK v4**：Software Engineering Management KA（規劃/追蹤/資源）+ Software Engineering Economics KA（成本估算/風險-效益）。
- **DORA**：四鍵指標本身即量測驅動治理層的具身；Accelerate 24 能力中 Lean Management & Monitoring 分類（變更審批精簡化、WIP 限制、精實管理）直接對映治理 lens。

最危險相鄰混淆元素：**品質**（治理 measure 對象 = 管制指標／流程健康度 ⊥ 品質 measure 對象 = 產物缺陷率，ss-quality L1 已裁）；次危險：**紀錄**（治理消費紀錄產出決策，紀錄使記錄為真——治理是紀錄的下游使用者，非紀錄本身）。

## 2. Top 2-3 實務框架

### (1) GQM — Goal/Question/Metric
$$\text{GQM} = \text{Goal}(\text{object}, \text{purpose}, \text{quality-focus}, \text{viewpoint}) \to \text{Question}_{1..n} \to \text{Metric}_{1..m}$$
起源：Victor Basili（NASA SEL），業界存活層 = **L2 廣採**（學術+企業測量計畫廣用，未標準化為單一 ISO 文件，但被 ISO 12207 Measurement Process 及多數量測計畫間接吸收）。核心主張：先定目標與問題，反推該量測什麼，杜絕「蒐集大量無用資料」。代表工具/流程：量測計畫模板、GQM+Strategies（延伸版連結企業策略）。組合可能性：與 DORA 四鍵並用——DORA 提供「What to measure」的既定答案，GQM 提供「Why/for whom」的推導骨架，尤其在 DORA 四鍵不適用（如非部署密集型系統）時補位。

### (2) DORA 四鍵 + Accelerate 能力模型
$$\text{DORA} = \{\text{Deployment Frequency}, \text{Lead Time for Changes}, \text{Change Failure Rate}, \text{MTTR}\} \xrightarrow{\text{2025+}} +\text{Reliability}(5\text{th})$$
起源：Google DORA 研究團隊（Forsgren/Humble/Kim《Accelerate》），業界存活層 = **L3 標準化**（事實標準，CD Foundation 治理其 5-metric 擴充版）。代表工具/流程：Four Keys dashboard、CD Foundation SPACE/DORA 整合儀表板。組合可能性：DORA 四鍵是治理格「measure」子步驟的預設指標集；「assess/decide/correct」仍須治理格自身的判斷框架（如 Accelerate Lean Management 分類的變更審批流程精簡化、WIP 限制）承接。

### (3) COBIT（lite 取用）
$$\text{COBIT 2019} = 6\,\text{principles} + 7\,\text{enablers} + 40\,\text{objectives}(\text{EDM/APO/BAI/DSS/MEA})$$
起源：ISACA，業界存活層 = **L3 標準化**（IT 治理事實標準，與 SOX/ISO 27001/PCI DSS/DORA 法規並列映射）。核心主張：治理（EDM，董事會層）⊥ 管理（APO/BAI/DSS/MEA，執行層）分離。**SS lite 取用範圍**：僅借「量測驅動管制目標架構」思路（MEA 域：Monitor/Evaluate/Assess），**不吸收其組織治理層（EDM 董事會決策）**——工程系統球的治理格是工程管制迴圈，非企業合規框架；COBIT 全量吸收會越界進企業治理（品牌/工具層，非 SS 核心）。

**無框架律**：治理格三個框架均為成熟框架，未觸發無框架律。

## 3. 工具選擇律（ToolChoice）

$$\text{場景條件} \to \text{優先序}: \begin{cases}
\text{部署密集型系統}(\text{Web/SaaS，高頻發布}) & \to \text{DORA 四鍵優先} \to \text{Dashboard 自動化}(\text{Four Keys/Sleuth 類}) \\
\text{規範/受監管系統}(\text{金融/醫療}) & \to \text{COBIT lite}(\text{MEA 域} + \text{審計軌跡}) + \text{GQM 補充領域特化指標} \\
\text{新系統/無既定指標基線} & \to \text{GQM 優先}(\text{先定目標問題再選指標，避免指標先於目的}) \\
\text{規模小/單人開發} & \to \text{輕量治理}(\text{手動 correct，automation 級=手動至輔助即可，勿過度工程化})
\end{cases}$$

$$\text{組合律}: \text{GQM}(\text{推導 what-to-measure}) \circ \text{DORA/領域指標}(\text{既定量測集}) \circ \text{COBIT-lite}(\text{assess/decide 結構化框架}) \;\text{三者正交互補，非互斥}$$

## 4. 邊界律（BoundaryLaw）

$$\text{混淆場景 1}: \text{「治理 measure 產物缺陷率」像品質 lens，實為品質格；治理只量測「管制指標本身」（如：缺陷率*趨勢*是否偏離管制界線} \to \text{correct 管制動作}）$$

$$\text{操作定義判別}: \text{品質} = \text{define-criteria} \to \text{review/test} \to \boxed{\text{measure(缺陷率)}} \to \text{improve（改進產物）}；\;\text{治理} = \boxed{\text{measure(該缺陷率指標本身是否在管制界線內、趨勢是否惡化)}} \to \text{assess} \to \text{decide}(\text{要不要投入更多測試資源}) \to \text{correct}(\text{調整流程/資源配置})$$

$$\text{MECE 驗證}: \sigma(\ast,\text{品質}) \cap \sigma(\ast,\text{治理}) = \varnothing \Leftrightarrow \text{品質改的是「產物」；治理改的是「產出產物的管制迴圈本身」}$$

$$\text{混淆場景 2}: \text{「紀錄該量測值」像紀錄 lens，實為治理下游依賴；紀錄}(capture{\to}canonicalize{\to}version{\to}propagate)\text{使數字為真（存在性/正確性），治理消費該真數字做 assess/decide（意義判斷）——紀錄是治理的必要前提但非治理本身}$$

$$\text{已裁定對齊（wave 1，本報告繼承不重裁）}: (\text{維運},\text{治理}) \text{格} \to \text{容量規劃/管制指標偏離歸此}；\;\text{effort 估算} \to (\forall p, \text{治理})\text{（橫切項落列律，I1 chain Case 4 #2）}$$

## 5. 偏序組合分析（Compose・SS 特有）

$$\uparrow\text{前置}: \text{治理格恆需}(\ast,\text{紀錄})\text{ 提供可信量測資料（無紀錄則量測失真，回到「不可量測即不可管理」的隱含前提：不可信量測 = 不可管理）}$$

$$\downarrow\text{後續}: \text{治理 correct 動作} \to \text{可能改動任一階段格}(\text{如：資源重分配} \to \text{實作/驗證階段})，\text{correct 不落固定後續格，是回饋弧起點}$$

$$\text{回饋弧}: \text{治理}(\text{維運}) \xrightarrow{\text{管制指標偏離}} \text{治理}(\text{演進})(\text{postmortem} \to \text{流程改善}) \xrightarrow{} \text{治理}(\text{需求})(\text{effort 估算校準下一輪計畫})$$

$$\text{孤立使用風險}: \text{單格治理（如僅維運治理）而缺全階段治理串聯} \to \text{局部指標優化（如僅衝 Deployment Frequency）掩蓋全域風險（Change Failure Rate 上升）；治理格必須橫貫全 P_{10} 才具管制迴圈完整性，單點治理 = 偽治理}$$

## 6. 四欄位草案（for SS role SKILL.md，供治理相關 role 承接）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{measure 對象誤置}(\text{量了產物非管制指標}) \to \text{與品質混淆};\;\text{無 GQM 前置} \to \text{指標先於目的（蒐集無用資料）};\;\text{COBIT 全量吸收} \to \text{越界企業治理層（seam 違反）}\} \\
\text{Terminate} & \{\text{成功: 管制指標定義} + \text{measure→assess→decide→correct 四步全跑通};\;\text{MaxIter: 3};\;\text{FuzzyDeliver: correct 動作已落地且可觀測}\} \\
\text{Compose} & \{\uparrow\text{恆需紀錄格供資料};\;\downarrow\text{correct 為回饋弧起點，不落固定格};\;\text{ME 警戒: 勿與品質(產物缺陷率) / 紀錄(使記錄為真) 混淆}\} \\
\text{SESE} & \{\text{Simple: 一句 lens 足描述};\;\text{Effective: DORA/GQM 皆有實證存活};\;\text{Systematic: 橫貫 P_{10} 全階段};\;\text{Exhaustive: 量測/成本/管理/效期四子域已 r02 合併裁定}\}
\end{pmatrix}$$

## 7. Automation 等級標定

$$\text{治理格 automation}: \text{measure} \xrightarrow{\text{自動化程度最高}} \{\text{自動化}\}(\text{DORA dashboard 自動抓取 CI/CD 資料}) \;\prec\; \text{assess} \xrightarrow{} \{\text{輔助}\}(\text{異常偵測/趨勢告警輔助人判斷}) \;\prec\; \text{decide} \xrightarrow{} \{\text{手動}\}(\text{human-gate 強制：資源分配/流程變更屬管理決策，不可自主化}) \;\prec\; \text{correct} \xrightarrow{} \{\text{手動至輔助}\}(\text{執行面可自動如 auto-scaling correct 容量，組織面須手動)}$$

$$\text{human-gate 顯式保留}: decide\text{ 子步驟 = 治理格的手動錨點，即使 measure/assess 全自動化，decide 仍需人類（或明確授權的決策規則）介入，防止「指標驅動的失控自動化」}$$

## 8. L1 落格宣告（每原子項）

| 原子項 | (p,c) | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| GQM（目標導向量測） | (∀p, 治理) | 與品質 lens 唯一區隔：GQM 問「為何測」非「測什麼缺陷」 | Basili GQM 三層模型 = measure 子步驟的目標推導法 |
| DORA 四鍵 | (部署, 治理) ∩ (維運, 治理) | 唯一落於「交付/部署→維運」段治理格，非驗證格（驗證格量測缺陷率屬品質） | DORA 官方定義 + 四源交集表（I1_mat-standards §5.1） |
| Accelerate Lean Management（WIP限制/審批精簡） | (∀p, 治理) | 屬管制迴圈的 correct 機制，非流程本身（流程本身歸各階段骨架） | Accelerate 24 能力分類第四類 |
| effort 估算(COCOMO/story point) | (∀p, 治理) | 已於 I1 chain Case 4 #2 裁定橫切落列，本報告不重裁僅引用 | SWEBOK Economics KA + ISO 12207 Project Planning |
| COBIT lite(MEA 域) | (∀p, 治理) | 僅取「量測驅動管制」思路，EDM 董事會層不落 SS（越界企業治理） | COBIT 2019 六原則七致能因子四十目標架構 |
| 容量規劃/管制指標偏離 | (維運, 治理) | wave 1 已裁定歸此格，本報告繼承 | I1 chain Case 4 已定案 |
| 風險管理(Risk Management) | (∀p, 治理) | ISO 12207 Technical Management 八流程之一，橫跨全生命週期非單階段 | ISO/IEC/IEEE 12207:2017 §2.3 |

---

$$\delta(\text{I4\_r02\_governance}) = \sigma(\ast,\text{治理}) \xrightarrow{\text{measure}\to\text{assess}\to\text{decide}\to\text{correct}} \{\text{GQM}, \text{DORA四鍵+Accelerate}, \text{COBIT-lite}(\text{MEA域取用})\} \perp \text{品質}(\text{產物缺陷率}) \perp \text{紀錄}(\text{使記錄為真}) + \text{human-gate}@\text{decide} + \text{回饋弧起點}(\text{correct}\to\text{任一格})$$
