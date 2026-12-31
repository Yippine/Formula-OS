---
title: "I4 r02 ss-research：需求（P-role，塑造期首格）工程實務調研"
role: agent-role-ss-research
element: "軸元素・需求（p₁）"
sphere: system
status: content-verified-draft
---

# SS-Research 報告：需求（Requirement Phase Role）

$$\sigma_{\text{axis}} = p_1(\text{需求}) \quad\text{（軸元素，非格；四關注 lens 皆可組合掛靠}）$$

---

## 1. SkeletonConfirm（骨架確認）

$$p_1(\text{需求}) \to \text{elicit} \to \text{analyze} \to \text{specify} \to \text{validate}$$

$$\text{公理源錨點}: \text{SWEBOK v4 KA1 Software Requirements}\;\|\;\text{ISO/IEC/IEEE 12207:2017 Technical Process}\{\text{Business/Mission Analysis, Stakeholder Needs, System/Software Requirements Definition}\}\;\|\;\text{ISO/IEC/IEEE 29148:2018（需求工程專章標準）}$$

**偏序位置**：$p_1 \to p_2(\text{架構})$，塑造期三巨相之首格。上游無前置格（entry point），下游架構格消費其產物（StRS/SyRS/SRS）。

**最危險混淆元素（兩項，題目已預先標定，本調研聚焦釐清而非重新發現）**：

1. 需求的 **validate** 步驟（品質自檢：可測性/無歧義/一致性/可追溯）$\neq$ 驗證階段 $p_6$ 的 **V&V**（對已建成系統執行測試判定是否符合已定案的規格）。
2. 需求（問題空間定義：*what* the system must do/be，及其約束）$\neq$ 架構（解空間決策：*how* 以何種結構、風格、取捨滿足需求）。

---

## 2. WebSearch 四組 Query 摘要

$$Q_1(\text{標準體系}): \text{ISO/IEC/IEEE 29148 requirements engineering standard}$$

- ISO/IEC/IEEE 29148:2018 為需求工程專屬國際標準（29148:2011 之後續版），定義需求工程為「discovering, eliciting, developing, analyzing, verifying, validating, communicating, documenting, managing requirements」的跨領域仲介功能。
- 產出三層資訊項：Stakeholder Requirements Specification (StRS) → System Requirements Specification (SyRS) → Software Requirements Specification (SRS)，對應由業務問題空間逐層收斂至可驗證技術規格。
- 三個需求相關 Technical Process：Business or Mission Analysis（定義問題/機會空間）、Stakeholder Needs and Requirements Definition（利害關係人需要→需求）、System/Software Requirements Definition（需求→技術可驗證規格）。此三者恰對映 elicit（前兩者混合）→ analyze → specify 三步。

$$Q_2(\text{方法論工具鏈}): \text{EARS syntax, user story mapping, BDD requirements specification}$$

- **EARS**（Easy Approach to Requirements Syntax）：句型「While <前置條件>, when <觸發>, the <系統> shall <回應>」，輕量、免專用工具、可讀性高，廣泛用於 specify 步驟（IEEE 出版之原始論文即為工業實務起源，非學術孤例）。
- **BDD/Gherkin（Given-When-Then）**：與 EARS 語意同構，常於 Agile 中將 User Story 之 Acceptance Criteria 轉為可執行規格（specify→validate 橋接，因 BDD scenario 本身即可測）。
- **User Story Mapping**：偏 elicit/analyze 層的可視化排序工具（依使用者旅程排優先級），非規格化語法本身。
- 2026 新興：Spec-Driven Development（SDD，如 Spec Kit/Kiro/cc-sdd）將 EARS+BDD 結合成「精確可執行規格」，供 AI coding agent 消費，呼應本 role automation 屬性標定之趨勢。

$$Q_3(\text{自動化成熟度}): \text{AI-assisted requirements engineering automation maturity model}$$

- 2026 出現多套 AI-SDLC/AI-Native 成熟度模型（Gartner AI-Native SWE、3Pillar 5-level、Grid Dynamics 8-dimension），共通軸線為「人力主導 → 輔助 → 智能體增強 → 智能體原生」。
- 需求領域尚未見專屬成熟度模型（多是通用 SDLC 模型內含需求子項），顯示需求階段的 automation 標定目前仍偏保守：AI 輔助 elicit（訪談摘要/會議轉錄→候選需求）與 specify（NL→EARS/Gherkin 轉譯）已進入「輔助」層；analyze（衝突偵測、完整性檢查）與 validate（可測性/一致性自動檢核）正邁向「自動化」層；尚無成熟「自主」層案例（需求仍需人類權責錨點，即 human-gate）。

$$Q_4(\text{邊界釐清}): \text{requirements validation vs system validation vs verification difference}$$

- **Verification** = 確認某階段產出是否滿足前一階段設立的規格（build it right；面向規格本身）。
- **Validation（廣義）** = 確認已交付系統在實際運行環境中滿足利害關係人的真實需要（build the right thing；面向真實世界目的）。
- 關鍵引句：「the fulfillment of **system requirements** can be verified but not validated, while you can validate **use requirements**（stakeholder needs）」——即系統/軟體需求層走 verification 邏輯，但源頭的利害關係人需要走 validation 邏輯。
- 對照 SS 骨架：需求格的 `validate` 步驟本質是「對規格自身的品質自檢」（是否無歧義/可測試/完整/一致），屬 **regularity check**，非 ISO 12207 定義下對「已建成系統」的 Validation Process；後者屬 $p_6$ 驗證格的 V&V 職能（design-tests→execute→coverage→judge）。故本格 validate 更貼近「requirements verification against quality criteria」，命名雖同為 validate 但操作定義層完全不同——此即最危險混淆元素①的公理源證據。

---

## 3. Top 2-3 實務框架清單

| 框架 | 起源與核心主張 | 業界存活層 | 代表工具/流程 | 組合可能性 |
|---|---|---|---|---|
| **ISO/IEC/IEEE 29148** | 需求工程全生命週期標準；三層規格（StRS/SyRS/SRS）+ 需求品質特性清單 | $L_3$ 標準化（IEEE/ISO 官方標準，法規/軍工/醫療等高合規領域強制採用） | ReqIF、DOORS、Jama、Polarion | 為骨架公理源，可與 EARS/BDD 並用（29148 定「品質判準」，EARS/BDD 定「語法載體」） |
| **EARS + BDD/Gherkin（雙生語法）** | 輕量、免專用工具、AI 友善的自然語言受限語法 | $L_2$ 廣採（Agile/DevOps 團隊、近年 AI coding agent 生態的 spec-driven development 大量採用） | Cucumber、SpecFlow、GitHub Spec Kit、Kiro、cc-sdd | 可疊加於 29148 的 SRS 條目之上作為書寫規範；亦可與 user story mapping 銜接（mapping 排序→EARS/BDD 落筆） |
| **User Story Mapping** | 以使用者旅程為軸的視覺化優先序排列法（Jeff Patton） | $L_2$ 廣採（Agile 產品團隊主流實務） | Miro/Jira roadmap、Story Map 工具 | 偏 elicit/analyze 前段，需搭配 specify 語法（EARS/BDD）才完整覆蓋骨架四步 |

$$\text{無框架律}: \text{不觸發}（\exists\;\text{成熟框架且三家皆有 } L_2\text{-}L_3\text{ 存活證據，元素非工程創新任務）}$$

---

## 4. ToolChoice（工具選擇律）

$$\forall m_i: \text{場景條件} \to \text{優先序}$$

| 場景條件 | 優先序判斷樹 |
|---|---|
| 高合規/安全關鍵系統（醫療/航太/金融監理） | 29148 三層規格 **必選**（可追溯性稽核要求）→ 疊加 EARS 作書寫規範 → BDD 供驗證階段消費 |
| Agile/SaaS 產品團隊、迭代快 | User Story Mapping（elicit/analyze）→ BDD/Gherkin（specify，直通測試自動化）→ 輕量 29148 品質判準內化為 checklist，不強制文件產出 |
| AI-coding-agent 驅動開發（spec-driven development） | EARS/BDD 為必選（AI 消費友善）→ Spec Kit/Kiro 類工具做 specify↔validate 迴圈自動化 → 29148 品質特性作為 automated linter 規則集 |
| 純內部工具/原型（低風險） | 輕量 elicit（訪談/使用情境筆記）+ 口語 acceptance criteria，不強制標準化語法 |

$$\text{組合律}: \text{29148（判準層）} \perp \text{EARS/BDD（語法層）} \perp \text{Story Mapping（排序層）}\;\text{三者正交，可全疊加，非互斥選一}$$

---

## 5. BoundaryLaw（跨元素 MECE 邊界律）

**混淆場景①**：「此動作像 $\sigma(p_6,\text{品質})$（驗證階段的 judge）但實為 $\sigma(p_1,\cdot)$（需求的 validate）」

- 操作定義層判別：需求 validate 的輸入是**規格文本自身**（是否可測性/無歧義/完整/一致/可追溯），無需系統存在；$p_6$ 驗證的 judge 輸入是**測試執行證據**（實際系統行為 vs. 預期），系統必須已建成。
- MECE 驗證：$\sigma(p_1,\cdot) \cap \sigma(p_6,\cdot) = \varnothing$ — 前者作用於文件態產物（Files 類 CFDS），後者作用於已整合系統的執行態證據（State/Data 類 CFDS）。時間上不可能重疊（需求格必發生於系統建成之前）。

**混淆場景②**：「此動作像 $\sigma(p_2,\cdot)$（架構的 alternatives/tradeoff）但實為 $\sigma(p_1,\cdot)$（需求的 analyze）」

- 操作定義層判別：需求 analyze 處理的是「利害關係人需要之間的衝突/優先序/完整性」（問題空間內部一致性），不涉及任何技術實現方案的比較；架構 alternatives 處理的是「已定案需求 → 候選解法結構」的比較，前提是需求已收斂（specify 完成或至少 draft 穩定）。
- MECE 驗證：$\sigma(p_1,\cdot) \cap \sigma(p_2,\cdot) = \varnothing$ — 判別詞：analyze 問「這些需要彼此相容嗎？」；tradeoff 問「哪個技術方案最好滿足這些需要？」。前者無解法變數，後者以解法變數為分析對象。

---

## 6. Compose（偏序組合分析）

$$\uparrow\text{前置格}: \varnothing\;\text{（entry point，塑造期起點；可有回饋弧輸入：維運}\to\text{postmortem}\to\text{需求，演進}\to\text{需求）}$$

$$\downarrow\text{後續格}: p_2(\text{架構})\;\text{消費 StRS/SyRS/SRS 作為 alternatives 比較之判準基礎；亦間接餵入 } p_6(\text{驗證})\;\text{（測試案例設計之 traceability 來源）}$$

$$\text{回饋弧}: \text{維運（觀測真實使用）} \to \text{需求（修正/新增）};\;\text{驗證（發現規格模糊）} \to \text{需求（specify 補強）}$$

$$\text{孤立使用之局部優化風險}: \text{僅做 elicit+specify 而跳過 analyze/validate} \to \text{規格帶內部衝突或不可測性直接流入架構，導致架構決策建立在有缺陷的問題定義上（garbage-in-garbage-out，塑造期第一格品質缺陷會沿整條偏序放大）}$$

---

## 7. 四欄位草案（for agent-role-ss-需求 SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{過淺：只做 elicit 不做 analyze/specify（口頭需求直接進架構）};\;\text{跑偏：把 validate 誤執行為系統 V\&V（混淆①）};\;\text{誤用框架：把 EARS/BDD 當唯一真理而跳過 29148 品質判準（語法正確但邏輯衝突未偵測）};\;\text{seam 越界：把技術方案評估（架構職能）混入 analyze 步驟（混淆②）}\} \\
\text{Terminate} & \{\text{成功：SRS/等效規格通過 validate 四判準（可測性/無歧義/完整/一致）+ 人審通過};\;\text{MaxIter：3 輪 elicit-analyze 循環仍有未解衝突} \to \text{標記已知風險並帶條件放行至架構（回饋弧預留）};\;\text{FuzzyDeliver：關鍵利害關係人明示規格「夠用可往下走」}\} \\
\text{Compose} & \{\text{偏序前：無（entry）};\;\text{偏序後：} p_2\text{架構（強依賴，PhaseReady-Gate）};\;\text{ME 警戒：禁止在本格內產出技術方案比較（越界至架構）；禁止在本格內執行系統級測試（越界至驗證）}\} \\
\text{SESE} & \{\text{Simple：四步骨架不可再簡化（少一步即漏 MECE 覆蓋）};\;\text{Effective：29148+EARS/BDD 組合已被 } L_2\text{-}L_3\text{ 雙重存活證據支持};\;\text{Systematic：elicit→analyze→specify→validate 對齊 ISO 12207 三 Technical Process 一一映射，非拍腦門排序};\;\text{Exhaustive：涵蓋問題空間定義全流程，未見四源材料中有第五個不可歸類子步驟}\}
\end{pmatrix}$$

---

## 8. Automation 等級標定

$$\sigma(p_1,\cdot) \mapsto \text{elicit}: \text{輔助}\;(\text{AI 摘要訪談/會議轉錄} \to \text{候選需求草案，人類仍主導提問與判斷});\quad \text{analyze}: \text{輔助→自動化過渡}\;(\text{AI 可自動偵測需求間矛盾/重複，但優先序裁決需 human-gate});$$

$$\text{specify}: \text{自動化}\;(\text{NL} \to \text{EARS/Gherkin 轉譯已具生產力工具，如 Spec Kit/Kiro});\quad \text{validate}: \text{輔助→自動化過渡}\;(\text{linter 式可測性/一致性自動檢核已成熟，但「是否真正無歧義地反映利害關係人意圖」仍需人審 human-gate})$$

$$\text{human-gate 錨點}: \text{analyze 之優先序裁決} + \text{validate 之終判} \;\text{—— 需求階段目前無「自主」層案例，此為 2026 現況判定，非永久上限}$$

---

## 9. L1 落格宣告（每原子項）

| 原子項 | (p,c) | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| elicit（需求擷取） | $(p_1, \varnothing)$，橫切治理列亦可掛（effort 估算需求範疇時） | 唯一落於需求格；不與架構 alternatives 混淆（elicit 無解法變數） | ISO 12207: Business/Mission Analysis + Stakeholder Needs Definition 兩流程之合併對映 |
| analyze（需求分析/衝突偵測） | $(p_1, \varnothing)$ | 唯一落於需求格；嚴格區分於架構 tradeoff（見混淆②） | SWEBOK v4 KA1 Software Requirements 分析子領域 |
| specify（需求規格化） | $(p_1, \varnothing)$ | 唯一落於需求格；EARS/BDD 為此步驟語法載體，非獨立階段 | ISO 12207: System/Software Requirements Definition；29148 SRS 產出物 |
| validate（需求品質驗證） | $(p_1, \varnothing)$ | 唯一落於需求格，**嚴禁**與 $p_6(\text{驗證階段})$ 的 V&V 混淆（見混淆①，操作定義層：作用於文件 vs. 作用於執行證據） | 29148 品質特性判準（可測性/無歧義/完整/一致/可追溯） |
| Stakeholder Requirements Specification / System Requirements Specification / Software Requirements Specification（StRS/SyRS/SRS） | CFDS：Files 類產物，落於 $p_1$ 全格（elicit→specify 貫穿產出） | 需求格唯一產物鏈；下游 $p_2$ 架構消費但不在架構格重新產出 | ISO/IEC/IEEE 29148:2018 三層規格定義 |
| EARS 語法 / BDD-Gherkin | 特化件掛 $\sigma(p_1,\cdot)$ 之 specify 子步驟；**非獨立 role**（依 system-sphere-contract §五特化件掛格律，技術棧/框架不具維度不變性） | 唯一掛靠於需求格 specify 步驟；不因「工具流行」升格為軸元素 | ECC I1 材料佐證：語法工具屬「器械」而非「維度」（同構於技術棧軸不可為認知軸之定律②） |

---

$$\delta(\text{I4\_r02\_ss-research\_requirements}) = \sigma(p_1,\cdot) = \{\text{elicit},\text{analyze},\text{specify},\text{validate}\} \;\|\; \text{Top}_3 = \{29148, \text{EARS+BDD}, \text{Story Mapping}\}_{\perp\text{正交組合}} \;\|\; \text{BoundaryLaw}(\neg p_6\text{-V\&V} \wedge \neg p_2\text{-tradeoff}) \;\|\; \text{automation} = \{\text{輔助}\to\text{自動化}\}_{\text{human-gate 於裁決/終判}} \;\|\; L_1\text{全項落格完成}$$
