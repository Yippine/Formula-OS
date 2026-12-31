---
title: "I4 r02 ss-research — 架構（P-role・塑造期）工程實務調研"
element: "架構"
sigma_role: "p-role"
phase_family: "塑造期"
skeleton: "alternatives→tradeoff→decide→ADR"
status: content-verified
---

# ss-research：架構（P-role・塑造期）

$$\text{SSResearch}(\text{架構}) = \text{SkeletonConfirm} \to \text{WebSearch}(Q_{1\text{-}4}) \to \text{Top}_{2\text{-}3} \to \text{ToolChoice} \to \text{BoundaryLaw} \to \text{Compose}_{\text{偏序}} \to \text{四欄位} \to \text{Report}$$

## 1. SkeletonConfirm（骨架/lens 確認）

$$p = \text{架構} \to \text{不變動作骨架} = \text{alternatives} \to \text{tradeoff} \to \text{decide} \to \text{ADR}$$

$$\text{相鄰偏序}: \underbrace{\text{需求}}_{\text{elicit→analyze→specify→validate}} \to \boxed{\text{架構}} \to \underbrace{\text{設計}}_{\text{decompose→interface→data→consistency}}$$

$$\text{最危險混淆元素} = \{\text{設計}（\text{拆分決策/系統邊界/tradeoff} \neq \text{模組內介面實現，contract §十一已知混淆對}）,\;\text{需求}（\text{解空間} \neq \text{問題空間}）\}$$

$$\text{公理源錨點}: \text{SWEBOK v4 KA2 Software Architecture（v4 新增三 KA 之一）};\;\text{ISO/IEC/IEEE 12207:2017 Technical Process「Architecture Definition」};\;\text{ISO/IEC/IEEE 42010:2022（架構描述元標準）}$$

## 2. WebSearch 四組 Query 結果

$$Q_1: \text{「architecture industry standard framework」} \to \text{ISO/IEC/IEEE 42010:2022（前身 IEEE 1471 → 42010:2011 → 2022）}$$

ISO/IEC/IEEE 42010 是「架構描述之元標準」（非架構方法論本身），核心貢獻是**嚴格區分**：

$$\text{architecture}（\text{實體之根本概念/性質}） \neq \text{architecture description}（\text{表達該架構的工作產物}）$$

適用範圍涵蓋 systems、software、enterprise、systems-of-systems、product lines，定義 stakeholder/concern/viewpoint/view 概念骨架，但不規定「該做什麼決策」——這正是它與 SWEBOK/ADR/ATAM 的分工邊界（42010=描述規範層，其餘=決策/評估方法層）。

$$Q_2: \text{「architecture decide best practice tooling」} \to \text{ADR + ATAM + C4 model + architecture fitness functions}$$

四項構成「決策 → 記錄 → 評估 → 持續驗證」的閉環：

- **ADR**（Architecture Decision Record）：輕量 markdown，記錄 context + 決策 + consequences（含 tradeoff 取捨），逐檔編號構成決策史。
- **ATAM**（Architecture Tradeoff Analysis Method）：結構化評估法，針對競爭中的品質屬性（quality attributes）系統性揭露 tradeoff 點與敏感點（sensitivity point）、權衡點（tradeoff point）。
- **C4 model**：Context/Container/Component/Code 四層階層圖，回答架構的「是什麼」（what），與 ADR 的「為什麼」（why）互補，非決策方法本身而是**溝通/視覺化工具**。
- **architecture fitness functions**：以可執行程式碼將架構決策轉為自動化檢查（如依賴規則、分層邊界），使決策具備**持續可驗證性**——是「decide→ADR」步驟後的落地治理機制，銜接 SS 之 automation 屬性。

$$Q_3: \text{「architecture maturity model automation」} \to \text{現況：AI 輔助生成活躍，全自動決策未成熟}$$

近年（2025-2026）研究線：
- **DRAFT**：RAG + 領域微調生成 Architectural Design Decisions，解決「檢索過少→決策過泛化 vs 檢索過多→超出 context/引入雜訊」的張力。
- **ARLO**：LLM + 最適化演算法，將自然語言需求轉譯為候選架構。
- **MAAD**：知識驅動多代理協作自動化架構設計。
- **AGENTS.md vs ADR**（2026 趨勢觀察）：ADR 傳統上核准後即不可變（記錄某時間點決策）；AI coding agent 時代出現 AGENTS.md 等「活文件」，隨架構演進持續更新——反映 automation 對「紀錄」關注（C₄）與「架構」階段介面的新張力，但尚未取代 ADR 的不可變決策留痕本質，二者現屬互補而非替代。

$$\text{Automation 等級標定}: \text{alternatives 生成} = \text{輔助}（\text{LLM 產生候選，人審選定}）;\;\text{tradeoff 分析} = \text{手動} \to \text{輔助}（\text{ATAM 半結構化，AI 可加速但敏感點判讀仍需人）};\;\text{decide} = \boxed{\text{human-gate 強制}}（\text{不可逆架構決策 = Opus 層級/人審}）;\;\text{ADR 記錄} = \text{自動化}（\text{模板化生成 + fitness function 持續驗證可達自動化}）$$

$$Q_4: \text{「architecture vs design difference」} \to \text{邊界釐清（見 §5 BoundaryLaw）}$$

## 3. Top 2-3 實務框架

| 框架 | 起源與核心主張 | 業界存活層 | 代表工具/流程 | 組合可能性 |
|---|---|---|---|---|
| **ADR** | Michael Nygard 2011 提出；輕量文字化決策留痕，取代冗長架構文件 | $L_2$ 廣採（GitHub Well-known ADR 範本廣泛沿用） | markdown + 編號檔案，或 adr-tools CLI | 與 C4 互補（why vs what），可掛 fitness function 驗證落地 |
| **ATAM**（SEI/Kazman） | 學術嚴謹法，質量屬性效用樹 + 情境分析找出 tradeoff/sensitivity/risk 點 | $L_3$ 標準化（SEI 方法論，企業級架構評審採用） | Utility Tree、Scenario-based evaluation workshop | 前置於 ADR：ATAM 產出 tradeoff 分析 → 轉譯為 ADR 決策記錄 |
| **C4 model**（Simon Brown） | 階層式圖示（Context→Container→Component→Code），解決「架構圖語意不一致」問題 | $L_2$ 廣採（社群工具鏈 Structurizr 等） | Structurizr、PlantUML C4 extension | 與 ADR 並用構成「圖 + 文」雙軌文件化標準組合 |

$$\text{無框架律}: \text{不觸發}——三框架皆為} L_2\text{-}L_3\text{ 成熟實務，非工程創新任務}$$

## 4. ToolChoice（工具選擇律）

$$\forall m_i: \begin{cases}
\text{系統型態} = \text{高風險/長生命週期系統（金融/醫療/大型分散式）} \to \text{ATAM 全套評審} + \text{ADR} + \text{C4} \\
\text{系統型態} = \text{中小型/快速迭代（新創/內部工具）} \to \text{輕量 ADR}（\text{省略正式 ATAM workshop}） + \text{C4 選用} \\
\text{規模} = \text{個人/單團隊} \to \text{ADR 為主（成本最低、留痕價值最高）} \\
\text{automation 等級} = \text{目標自動化} \to \text{ADR 模板 + fitness function 綁定 CI，強制架構規則違反時建置失敗}
\end{cases}$$

$$\text{優先序判斷樹}: \text{不可逆性高（無法簡單重構回頭）} \to \text{先 ATAM 式 tradeoff 分析} \to \text{定案後強制 ADR}；\text{可逆性高（易改）} \to \text{直接 ADR 記錄跳過正式評審}$$

$$\text{組合律}: \text{ADR}\;(\text{紀錄關注 C₄}) \perp \text{ATAM}\;(\text{架構階段內方法}) \perp \text{C4 model}\;(\text{視覺化，跨格通用}) — \text{三者非互斥，可全量疊加於高風險格}$$

## 5. BoundaryLaw（跨元素 MECE 邊界律）

### 混淆對 ①：架構 vs 設計（contract §十一已知混淆對，最危險）

$$\text{混淆場景}: \text{「拆分微服務／定義模組邊界」像} \sigma(\text{設計},\cdot) \text{（因為都在談"拆"）但實為} \sigma(\text{架構},\cdot)$$

$$\text{操作定義層判別}: \text{架構} = \text{系統邊界劃定} + \text{組件間關係/通訊方式的決策}（\text{what \& where，跨組件});\;\text{設計} = \text{既定邊界內的介面/資料結構/一致性實現}（\text{how，組件內})$$

$$\text{判準公式}: \text{「此決策改變後，是否要求重新劃定系統邊界或組件清單？」} \to \text{是} \Rightarrow \text{架構};\;\text{否（僅改內部實現）} \Rightarrow \text{設計}$$

範例：微服務拆分決策（哪些能力各自成服務、服務間走 REST 或事件）= 架構；服務內部某類別如何實作介面 = 設計。

$$\text{MECE 驗證}: \sigma(\text{架構},c) \cap \sigma(\text{設計},c) = \varnothing \;\checkmark（\text{以「跨組件邊界」為判別軸，兩者不重疊}）$$

### 混淆對 ②：架構 vs 需求（解空間 ≠ 問題空間）

$$\text{混淆場景}: \text{「系統該支援怎樣的擴展性」像} \sigma(\text{需求},\cdot) \text{（像是規格）但若涉及「如何」達成則實為} \sigma(\text{架構},\cdot)$$

$$\text{操作定義層判別}: \text{需求} = \text{問題空間}（\text{利害關係人要什麼、系統該滿足什麼，不涉具體技術解});\;\text{架構} = \text{解空間}（\text{選擇何種結構/技術路線來滿足需求，是回應需求的第一個解答層})$$

$$\text{ISO 12207 佐證}: \text{Architecture Definition 之目的明文} = \text{「產生系統的替代架構並選定符合需求之架構」} \to \text{架構天然是「回應需求的候選解與抉擇」，非需求本身}$$

## 6. Compose（偏序組合分析・SS 特有）

$$\uparrow\text{前置格}: \sigma(\text{需求},\text{品質/治理}) \to \text{架構之 alternatives 必須以需求（尤其非功能需求/quality attributes）為輸入，PhaseReady 依賴 = 需求已 validate}$$

$$\downarrow\text{後續格}: \sigma(\text{設計},\cdot) \to \text{架構 ADR 定案後之組件邊界成為設計階段 decompose 的既定輸入}；\sigma(\text{實作},\cdot) \to \text{架構決策直接約束實作邊界（跨組件通訊協定）}$$

$$\text{回饋弧}: \sigma(\text{驗證},\cdot) \to \sigma(\text{架構},\cdot)（\text{驗證發現非功能需求未達標 → 觸發架構回頭重評});\;\sigma(\text{演進},\cdot) \to \sigma(\text{架構},\cdot)（\text{postmortem/scale 壓力驅動架構重構})$$

$$\text{孤立使用之局部優化風險}: \text{僅用 ATAM 做單次評審而不留 ADR} \to \text{決策脈絡遺失，後續設計/實作階段無法追溯「為何如此拆」} \to \text{架構腐化（architecture erosion）風險升高}；\text{僅畫 C4 圖無 ADR} \to \text{「是什麼」有了但「為什麼」缺席，後人易誤改}$$

## 7. 四欄位草案（for SS role SKILL.md：agent-role-p-架構 或掛格 role）

$$\begin{pmatrix}
\text{Diagnose} & \text{過淺：alternatives 只列一案直接 decide（跳過 tradeoff）；跑偏：把介面實現細節誤判為架構決策（越界入設計格）；誤用框架：小型系統套全套 ATAM workshop（成本失衡）；seam 越界：架構決策文件混入需求規格語言（問題空間語彙滲入解空間文件）} \\
\text{Terminate} & \text{成功判準：alternatives}\geq 2\text{ 案} + \text{tradeoff 分析完整覆蓋關鍵 quality attributes} + \text{ADR 落檔};\;\text{MaxIter: 3 輪未收斂} \to \text{強制升級人審（不可逆決策 human-gate）};\;\text{FuzzyDeliver: ADR 經利害關係人簽署視為可交付} \\
\text{Compose} & \text{偏序前：需求（PhaseReady = 已 validate）；偏序後：設計（既定邊界輸入）；ME 警戒：拆分決策/邊界/tradeoff 落 (架構,品質)，微服務拆分落 (架構,品質)，去中心化信任分散落 (架構,安全)，擴展性 tradeoff 落 (架構,治理)——四類禁止誤落設計格} \\
\text{SESE} & \text{Simple: ADR 格式輕量可持續使用；Effective: ATAM 針對高風險系統可揭露真實 tradeoff；Systematic: alternatives→tradeoff→decide→ADR 骨架強制流程完整性；Exhaustive: 覆蓋 SWEBOK KA2 + ISO 12207 Architecture Definition + DORA Architecture capability 三源交集，未逐一列 SWEBOK v4 KA2 官方子主題（公開檢索未見逐條定稿，已於 I1_mat-standards 註記）}
\end{pmatrix}$$

## 8. Automation 等級標定（總覽）

$$\sigma(\text{架構},\cdot) \mapsto \{\text{alternatives 生成}=\text{輔助},\;\text{tradeoff 分析}=\text{手動→輔助},\;\text{decide}=\boxed{\text{human-gate（手動錨點強制）}},\;\text{ADR 記錄}=\text{自動化（模板+fitness function 綁定 CI 可達）}\}$$

$$\text{human-gate 理由}: \text{架構決策 = 不可逆度高（contract §一：主流向不可逆）} \to \text{AI Core 模型分級律（sonnet/opus 二分）此處對應 Opus 層級：不可逆架構決策必經人審}$$

## L1 落格宣告（每原子項）

| 原子項 | 落格 $(p,c)$ | 唯一性斷言 | 依據 |
|---|---|---|---|
| 高內聚低耦合的拆分決策 | (架構,品質) | 決策影響跨組件邊界且以「隨機失效抵抗（可維護性/可測試性）」為目的 lens，非安全/紀錄/治理 | contract §二品質 lens = define-criteria→review/test→measure→improve，拆分優化屬此循環 |
| 微服務拆分 | (架構,品質) | 拆分本質為模組化品質目標（獨立部署/獨立擴展），非資訊安全對抗智能對手 | ISO 12207 Architecture Definition：產生替代架構並依需求（含品質需求）選定 |
| 去中心化的信任分散 | (架構,安全) | 「信任」= 對抗智能對手（惡意節點/單點淪陷），屬安全 lens threat-model 範疇，非品質隨機失效對抗 | contract §二安全 lens 與品質「異構禁併」明文；去中心化之信任語意直指威脅模型 |
| 擴展性 tradeoff | (架構,治理) | tradeoff 決策需搭配 measure→assess→decide→correct 治理迴圈（容量規劃/成本權衡），非純品質量測 | DORA Architecture capability + Google SRE Capacity Planning 皆將擴展性決策繫於觀測驅動管制，對應治理 lens |
| ADR 產物本身 | (架構,紀錄) | ADR = capture→canonicalize→version→propagate 紀錄 lens 之具身（跨階段可複用模板，但決策內容歸屬架構階段） | ADR 起源即為「decision record」，紀錄 lens 本質；歸屬階段仍依決策內容之 p 而非文件格式 |

$$\text{MECE 驗證}: \forall\;\text{上表五項}\;\sigma_i \cap \sigma_j = \varnothing\;(i\neq j)\;\checkmark$$

---

$$\delta(\text{I4\_r02\_ss-research\_architecture}) = \sigma(\text{架構},\cdot) \times \{\text{ADR},\text{ATAM},\text{C4 model}\}_{\text{Top}_3} + \text{BoundaryLaw}(\text{設計}\perp\text{需求}) + \text{Compose}_{\uparrow\text{需求}\downarrow\text{設計}} + \text{四欄位} + \text{automation}(\text{decide}=\text{human-gate}) + L_1\text{落格}_{4\text{原子項}}$$
