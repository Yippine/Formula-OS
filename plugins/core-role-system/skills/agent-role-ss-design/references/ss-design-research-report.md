---
title: "I4 r02 ss-research：設計（塑造期末格）工程實務調研"
task: 260101-demo-c9eae6
item: I4
sphere: system
element: "σ(設計, ·)"
type: research-report
---

# ss-research：設計（P-role・塑造期末格）

$$\sigma(\text{設計}, c) = \text{decompose} \to \text{interface} \to \text{data} \to \text{consistency}$$

## 1　SkeletonConfirm（骨架確認）

$$\text{目標元素} = \text{設計（P₁₀ 第 3 格，塑造期末格）};\quad \text{偏序} = \underbrace{\text{需求}\to\text{架構}}_{\uparrow\text{前置}} \to \boxed{\text{設計}} \to \underbrace{\text{實作}}_{\downarrow\text{後續}}$$

- **骨架動作**：decompose（模組/元件分解）→ interface（介面契約定義）→ data（資料結構/模型設計）→ consistency（一致性驗證：契約↔資料↔分解間互恰）。
- **最危險混淆元素**：①架構（模組內細化 vs 系統邊界拆分決策）②實作（wave 1 已上線，需與其邊界律同構，不可說反）。
- **公理源錨點**：SWEBOK v4 KA3 Software Design（含 IEEE 1016 SDD 標準）；ISO/IEC/IEEE 12207 Design Definition process。

## 2　Top₂-₃ 實務框架

| 框架 | 起源／核心主張 | 業界存活層 | 代表工具/流程 | 組合可能性 |
|---|---|---|---|---|
| **IEEE 1016 SDD + SWEBOK Design KA** | 設計 = 架構設計（高層結構）+ 詳細設計（component 層足夠細節供建構）；SDD 是設計資訊之標準記錄格式 | L₃ 標準化（IEEE 正式標準） | UML、architecture description language、design review checklist | 可與 DDD/ISP 組合：SDD 是「文件容器」，DDD/ISP 是「內容方法論」 |
| **Design by Contract (DbC) + Interface Segregation (ISP)** | 介面 = 前置/後置條件+不變量之顯式契約；客戶端不應被迫依賴用不到的介面 | L₂ 廣採（OO 語言/微服務 IDEALS 原則之一） | Eiffel-style contract、TypeScript interface、OpenAPI/protobuf schema | 直接對應骨架 interface 步；可與 domain modeling 組合（契約描述領域操作） |
| **Domain-Driven Design (DDD) 戰術模式** | 程式碼結構/語言應與業務領域模型一致；Entity/Value Object/Aggregate/Repository 為資料設計核心單位 | L₂ 廣採（複雜業務系統）／L₃（部分模式如 Aggregate 已成教材標準） | Bounded Context 圖、Aggregate 設計、Event Storming | 對應骨架 data 步；與 decompose 步高度耦合（Bounded Context = 分解單位） |

$$\text{無框架律}: \text{三框架皆為成熟框架，非觸發元素，不適用}$$

## 3　ToolChoice（工具選擇律）

$$\forall m_i: \begin{cases}
\text{小型/單體系統} & \to \text{輕量 DbC（型別系統內建 assert）+ 內部一致性 review，省略正式 SDD 文件} \\
\text{中大型/多團隊系統} & \to \text{正式介面契約（OpenAPI/protobuf）+ DDD Bounded Context + IEEE 1016 風格 SDD 存檔} \\
\text{高 automation 等級（AI 輔助）} & \to \text{spec-driven development：spec 作為 single source of truth，AI agent 由 spec 導出 decompose/interface/data，人類 review consistency} \\
\text{低 automation（手動）} & \to \text{傳統文件先行 + 人工 design review gate}
\end{cases}$$

$$\text{組合律}: \text{DDD（決定 decompose 與 data 的語意邊界）} \circ \text{DbC/ISP（決定 interface 的契約嚴謹度）} \circ \text{IEEE 1016（決定 consistency 步的記錄與追溯格式）}$$

## 4　BoundaryLaw（跨元素 MECE 邊界律）

**設計 vs 架構**：
$$\text{混淆場景} = \text{「模組內部類別拆分」像架構的 alternatives/tradeoff，實為設計的 decompose}$$
$$\text{操作定義層判別}: \text{架構} = \text{系統邊界/元件間關係之決策}(\text{ADR 產出，影響全系統拓撲});\;\text{設計} = \text{已定邊界內}(\text{模組內部})\text{結構化為可建構單位}$$
$$\text{MECE}: \sigma(\text{架構},\cdot) \cap \sigma(\text{設計},\cdot) = \varnothing \iff \text{凡涉及「是否要拆這個元件成獨立部署單元」→架構；「這個元件內部類別如何組織」→設計}$$

**設計 vs 實作（wave 1 已上線，邊界律須同構一致）**：
$$\text{邊界律（與 ss-implement 一致，非說反）}: \boxed{\text{契約狀態} = \text{未拍板（草案/可變更）} \to \text{設計}\;;\;\text{已拍板但未組裝進可執行程式}(\text{或已組裝}) \to \text{實作}}$$
$$\text{判別}: \text{介面/資料結構仍在「決策」階段（可推翻重議）} = \text{設計};\;\text{一旦契約定案，逐字寫成可執行程式碼/接線} = \text{實作（research-first→write→self-check→integration-ready）}$$
$$\text{驗證}: \text{IEEE 1016 SDD 產出「文件/圖示/schema 草案」而非「可執行程式」——SDD 本身即設計非實作之鐵證}$$

## 5　Compose（偏序組合分析）

$$\uparrow\text{前置格} = \sigma(\text{架構},\cdot)\;(\text{PhaseReady 依賴：系統邊界/元件關係須先定，設計才有「界」可分解})$$
$$\downarrow\text{後續格} = \sigma(\text{實作},\cdot)\;(\text{產物流向：SDD/介面契約/資料模型 → research-first 之輸入基線})$$
$$\text{回饋弧} = \text{驗證} \to \text{設計}\;(\text{測試發現設計缺陷，倒灌修正契約})$$
$$\text{孤立使用之局部優化風險}: \text{若設計脫離架構獨立進行} \to \text{介面契約與系統邊界不一致（跨元件重工）};\;\text{若設計脫離實作驗證（consistency 步僅紙面）} \to \text{契約與可建構性脫節（過度設計/不可實作契約）}$$

## 6　四欄位草案（for role SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{decompose 跑偏成架構級拆分（動邊界而非動內部）};\;\text{interface 步流於命名而無前後置條件};\;\text{data 步脫離 domain 語言（貧血模型）};\;\text{consistency 步缺席（三步各自為政不互驗）}\} \\
\text{Terminate} & \{\text{成功: SDD 四步全備+人審通過};\;\text{MaxIter: 3 輪契約仍反覆};\;\text{FuzzyDeliver: 契約「拍板」=可交付訊號（同實作邊界律判準）}\} \\
\text{Compose} & \{\uparrow\text{架構定邊界};\;\downarrow\text{實作依契約寫碼};\;\text{ME 警戒: 勿越界重議系統拓撲（架構之責）,\;勿越界寫出可執行程式（實作之責）}\} \\
\text{SESE} & \{\text{Simple: 骨架四步不擴張};\;\text{Effective: 契約可直接驅動實作}(\text{spec-driven 印證});\;\text{Systematic: DDD+DbC+SDD 三源交叉};\;\text{Exhaustive: decompose/interface/data/consistency 四步全覆蓋不遺漏}\}
\end{pmatrix}$$

## 7　automation 等級標定

$$\sigma(\text{設計},\cdot) \mapsto \text{輔助} \prec \text{自動化}\;(\text{目前業界前緣})$$

$$\text{依據}: \text{spec-driven development（2026 主流}: \text{GitHub Spec Kit/AWS Kiro/Claude Code 等已普及}) \text{使 AI agent 可由 spec 直接導出 decompose/interface/data 草案，但 consistency 步（人審拍板）仍為 human-gate——此即 automation 屬性中「human-gate=手動錨點顯式保留」之具身}$$

$$\text{目標等級}: \text{自動化}\;(\text{AI 產草案} + \text{人審 consistency}，\text{尚非「自主」：自主需 AI 亦能自行裁決 tradeoff 而不需人審})$$

## 8　L₁ 落格宣告

- **decompose → interface → data → consistency**：唯一落於 $\sigma(\text{設計},\cdot)$（非 $\sigma(\text{架構},\cdot)$）。依據：SWEBOK v4 明確區分「架構設計=top-level 結構」與「詳細設計=component 足夠細節供建構」，本骨架屬後者。
- **IEEE 1016 SDD**：唯一落於 $\sigma(\text{設計},\cdot) \times \text{紀錄}$（橫切列）。依據：SDD 是「設計資訊之記錄與傳遞」標準，本質為紀錄關注在設計格的具身，非設計本身的方法。
- **Design by Contract / ISP**：唯一落於 $\sigma(\text{設計},\cdot)$ 的 interface 子步。依據：兩者皆處理「元件邊界的契約定義」，尚未涉及可執行程式碼（區別於實作）。
- **DDD 戰術模式（Aggregate/Entity/Value Object）**：唯一落於 $\sigma(\text{設計},\cdot)$ 的 data 子步。依據：DDD 戰術模式定義的是「資料/領域模型結構」，非系統邊界（戰略模式 Bounded Context 的部分才觸及架構，但本次僅取戰術模式故不越界）。
- **spec-driven development**：唯一落於 $\sigma(\text{設計},\cdot) \times \text{automation 屬性}$（橫切）。依據：spec 是設計契約的 AI 原生載體，SDD 標準之當代自動化延伸，非獨立階段。

---

$$\delta(\text{I4\_r02\_ss-research\_design}) = \sigma(\text{設計},\cdot) = \text{decompose}\to\text{interface}\to\text{data}\to\text{consistency};\;\text{Top}_3 = \{\text{IEEE1016+SWEBOK},\;\text{DbC/ISP},\;\text{DDD 戰術}\};\;\text{邊界律}(\text{契約狀態}: \text{未拍板}\to\text{設計}\,\vee\,\text{已拍板}\to\text{實作});\;\text{automation}=\text{輔助}\prec\text{自動化}(\text{spec-driven})$$
