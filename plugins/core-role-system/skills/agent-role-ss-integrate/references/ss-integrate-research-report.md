---
title: "I4 r02 ss-research：整合 σ(整合, c) 工程實務調研"
task: 260101-demo-c9eae6
item: I4
role: ss-research
element: "整合（P-role・建成期中格）"
sphere: system
grid: [整合]
status: content-verified
---

# ss-research 報告：整合（Integration）

$$\sigma(\text{整合}, c) = \{\text{assemble}\to\text{contract-test}\to\text{incremental}\} \circ \{\text{品質},\text{安全},\text{紀錄},\text{治理}\}$$

## 1. SkeletonConfirm（骨架/lens 確認）

$$\text{目標元素骨架}: \text{assemble}\to\text{contract-test}\to\text{incremental}\quad(\text{system-sphere-contract §一})$$

$$\text{相鄰元素}: \underbrace{\text{實作}}_{\uparrow\text{前置}} \to \boxed{\text{整合}} \to \underbrace{\text{驗證}}_{\downarrow\text{後續}}$$

$$\text{最危險混淆元素} = \{\text{實作}(\text{ss-implement，已上線}),\;\text{驗證}(\text{ss-verify，已上線})\}$$

$$\text{公理源錨點}: \text{ISO/IEC/IEEE 12207:2017 §Technical Processes} \to \texttt{Integration}\;(\text{「將系統元素組合為完整、符合設計的系統」}) \mid \text{SWEBOK v4 KA4 Construction 與 KA5 Testing 之間的跨接地帶（未獨立成 KA，證實整合本質為「組合動作」而非新知識領域）} \mid \text{DORA Continuous Integration capability}$$

## 2. Top₂-3 實務框架清單

$$m_1 = \text{ISO 12207 Integration Process}: \begin{cases}
\text{核心主張} & \text{「build it right」前段：將已實作元素依設計組合為完整系統，非驗證正確性} \\
\text{存活層} & L_3\text{（國際標準化，SWEBOK/ISO 雙源交叉引用）} \\
\text{代表流程} & \text{Integration Plan}\to\text{依 dependency graph 逐步組裝}\to\text{組裝後移交 Verification} \\
\text{組合可能性} & \text{與 DORA CI capability 疊合形成「標準定義」+「自動化落地」雙層}
\end{cases}$$

$$m_2 = \text{DORA Continuous Integration + Trunk-Based Development capability}: \begin{cases}
\text{核心主張} & \text{每次 commit 觸發建置+自動化測試，主幹保持常綠(green)，避免分支長期發散} \\
\text{存活層} & L_2\text{（Accelerate 24 能力廣泛採用，業界事實標準）} \\
\text{代表工具/流程} & \text{CI pipeline（build+test 自動觸發）, feature flag 取代長分支, PR-stage contract/API test} \\
\text{組合可能性} & \text{trunk-based 為前提，contract testing 為守門，兩者合流即「incremental」骨架具身}
\end{cases}$$

$$m_3 = \text{Contract Testing（消費者驅動契約測試, CDCT）}: \begin{cases}
\text{核心主張} & \text{以介面契約（非完整端到端環境）驗證元件間可組裝性，避免整合測試環境成本} \\
\text{存活層} & L_2\text{（微服務/分散式團隊廣採，Pact 等工具生態成熟，未進 ISO 標準）} \\
\text{代表工具/流程} & \text{Consumer-driven contracts, PR 階段 scoped integration/contract test} \\
\text{組合可能性} & \text{嵌入 m_2 的 PR pipeline 中，作為「contract-test」步驟的技術實現}
\end{cases}$$

$$\text{無框架律}: \text{不觸發}（\exists\;m_{1\text{-}3}\;\text{三層框架完整覆蓋 assemble/contract-test/incremental 三動作，非工程創新任務）}$$

## 3. ToolChoice（工具選擇律）

$$\forall m_i: \begin{cases}
\text{系統型態} & \text{單體/低元件數} \to \text{輕量 CI+單元整合測試足夠；分散式/微服務} \to \text{必須 } m_3\text{（contract test）否則整合成本爆炸} \\
\text{規模} & \text{小團隊} \to \text{trunk-based 即可；多團隊/多倉} \to \text{需顯式 Integration Plan}(m_1) \text{ 定義依賴序} \\
\text{automation 等級} & \text{手動組裝}(\text{早期/PoC}) \prec \text{CI 自動觸發}(m_2) \prec \text{契約自動守門}(m_3) \prec \text{自主（尚無成熟自主整合框架，標記缺口）}
\end{cases}$$

$$\text{優先序判斷樹}: \text{先確立}\;m_1\text{（骨架/依賴序）} \to \text{以}\;m_2\text{（trunk+CI）落地自動化節奏} \to \text{以}\;m_3\text{（contract test）作為組裝正確性的輕量守門，避免每次組裝都需完整環境}$$

$$\text{組合律}: m_1 \circ m_2 \circ m_3 \;\text{非互斥，三者分別對應「做什麼」「多常做」「怎麼驗組裝」，實務中同時並存}$$

## 4. 邊界律（跨元素 MECE）

$$\text{vs 實作（ss-implement）}: \text{以「產物數量」判別}\Rightarrow \text{單元產出（單一元件/模組完工）}=\text{實作} \mid \text{已組裝待驗（≥2 元件組合為一體）}=\text{整合}$$

$$\text{操作定義}: \text{混淆場景「寫完 module A 的單元測試」像整合但實為實作，因為 self-check 只涉自身邊界，非跨元件組裝}；\text{反例「A+B 組裝後跑 smoke」= 整合起點}$$

$$\text{vs 驗證（ss-verify）}: \text{整合 contract-test = 元件級（介面契約，是否組得起來）} \perp \text{驗證 = 系統級 V\&V（build the right thing，是否符合需求/滿足利害關係人）}$$

$$\text{操作定義}: \text{混淆場景「跑了一輪自動化測試」像驗證但實為整合，因為測試對象是「元件間介面是否相容」而非「系統是否滿足需求」——即 SWEBOK Testing KA 前段（integration testing）掛整合格，後段（system/acceptance testing）掛驗證格}$$

$$\text{vs 部署（ss-deploy）}: \text{組裝} \neq \text{交付到環境}；\text{整合終點 = 系統元素完整拼合於受控建置環境；部署起點 = 該拼合體被交付至 staging/production 環境}$$

$$\text{MECE 驗證}: \sigma(\text{實作},c) \cap \sigma(\text{整合},c) = \varnothing\;(\text{產物數量判準無重疊區間，「恰好完成最後一個模組」時點以「是否已與其他模組組裝」二值判定，非灰階}) \mid \sigma(\text{整合},c) \cap \sigma(\text{驗證},c) = \varnothing\;(\text{元件介面 vs 系統行為，判準對象不同層級}) \mid \sigma(\text{整合},c) \cap \sigma(\text{部署},c) = \varnothing\;(\text{建置環境 vs 交付環境，判準地點不同})$$

## 5. Compose（偏序組合分析）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \text{實作}(p=\text{實作})\;\text{完成 write+self-check+integration-ready，元素以「可組裝」狀態移交}$$

$$\downarrow\text{後續格（產物流向）}: \text{驗證}(p=\text{驗證})\;\text{接收「已組裝完整系統」進行 design-tests→execute→coverage→judge}$$

$$\text{回饋弧}: \text{contract-test 失敗} \to \text{回饋至實作（介面不相容需改回元件）}；\text{此為 SS 契約明定之「驗證→設計」回饋弧之整合層鏡射（整合→實作）}$$

$$\text{孤立使用之局部優化風險}: \text{若整合格脫離 incremental（如仍採大爆炸式整合 big-bang integration）} \to \text{contract-test 失去逐步隔離故障的效力，回饋弧延遲、根因定位成本暴增（Dickerson 可靠性金字塔「底層未穩固則上層投資無效」同構警示）}$$

## 6. 四欄位草案（for agent-role-ss-implement-integrate SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{big-bang 整合（跳過 incremental）};\;\text{把 integration test 誤當 system test（跑偏至驗證格）};\;\text{無 contract 直接串接（跳過 contract-test，seam 越界至部署）};\;\text{只組裝不記錄依賴序（紀錄關注缺席）}\} \\
\text{Terminate} & \{\text{成功: 全部元件依 Integration Plan 組裝完成 + contract-test 全綠 + 移交驗證格};\;\text{MaxIter: 3 輪 contract-test 失敗仍未收斂} \to \text{回饋弧觸發（轉回實作）};\;\text{FuzzyDeliver: 使用者/上游明示「可進驗證」}\} \\
\text{Compose} & \{\uparrow\text{實作}(\text{integration-ready 產物}),\;\downarrow\text{驗證}(\text{完整系統}),\;\text{ME 警戒: 產物數量判別（實作）+ 元件級/系統級判別（驗證）+ 建置/交付環境判別（部署）}\} \\
\text{SESE} & \{\text{Simple: 三動作骨架(assemble/contract-test/incremental)可直接對應 CI pipeline 三步};\;\text{Effective: contract test 覆蓋介面層免完整環境成本};\;\text{Systematic: Integration Plan 顯式排序依賴避免隨機組裝};\;\text{Exhaustive: 三框架(ISO/DORA/CDCT)交叉覆蓋標準+落地+守門三層，無框架律未觸發}\}
\end{pmatrix}$$

## 7. automation 等級標定

$$\text{整合格 automation 現況}: \text{手動}(\text{早期 PoC 人工串接}) \prec \boxed{\text{輔助}\to\text{自動化}}(\text{CI pipeline 自動觸發 build+contract-test，業界主流 } L_2/L_3) \prec \text{自主（尚無成熟「自主決策整合序」框架，AI 驅動 dependency 排序屬新興，非成熟工具鏈，維持缺口標記，不中止）}$$

## 8. L1 落格宣告（每原子項）

| 原子項 | 落格 (p,c) | 唯一性斷言 | 依據 |
|---|---|---|---|
| ISO 12207 Integration Process | (整合, 治理) | 不落實作/驗證：定義「組合」動作邊界與依賴序，非產出新知識或驗證正確性 | ISO/IEC/IEEE 12207:2017 §Technical Processes（Integration 目的：將系統元素組合為完整、符合設計的系統） |
| DORA Continuous Integration | (整合, 品質) | 不落部署：CI 觸發 build+test 作用於「組裝後的建置態」，尚未交付環境 | dora.dev/capabilities/continuous-integration |
| Trunk-Based Development | (整合, 治理) | 不落實作：規範的是「何時/如何合併」的節奏治理，非單元寫碼行為本身 | dora.dev/capabilities/trunk-based-development |
| Contract Testing (CDCT) | (整合, 品質) | 不落驗證：判準對象是元件介面相容性（元件級），非系統對需求的滿足（系統級） | Pact/CDCT 業界實務，PR-stage scoped integration/contract test 慣例 |
| Integration Plan（依賴序顯式化） | (整合, 紀錄) | 不落架構：記錄的是「既定架構下的組裝順序」，非架構決策本身 | ISO 12207 Integration Process 前置文件慣例 |
| big-bang → incremental 演進 | (整合, 品質) | 不落維運：故障隔離發生於組裝建置階段，尚未進入生產監控 | Dickerson's Hierarchy of Reliability 同構警示（SRE，跨源印證） |

---

$$\delta(\text{I4\_r02\_ss-research\_integrate}) = \sigma(\text{整合},c) = \{\text{assemble}\to\text{contract-test}\to\text{incremental}\} \xrightarrow{\text{ISO12207}\oplus\text{DORA-CI/TBD}\oplus\text{ContractTesting}} \text{邊界}(\text{產物數量}\perp\text{實作}, \text{元件級 contract-test}\perp\text{系統級驗證}, \text{組裝}\perp\text{交付環境}) \to \text{四欄位} + L_1$$
