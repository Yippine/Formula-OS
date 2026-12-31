---
title: "F3 — Domain-Driven Design 戰術模式（領域資料模型・data 層）"
related: [agent-role-ss-design, ss-design-model-ieee1016, ss-design-model-design-by-contract]
type: model-ref
---

# F3：DDD 戰術模式 — 資料設計的領域語意來源

$$\text{核心主張} = \text{程式碼結構/語言應與業務領域模型一致};\;\text{Entity/Value Object/Aggregate/Repository 為資料設計核心單位}$$

## 骨架對應

$$\text{對應骨架 data 步；與 decompose 步高度耦合（Bounded Context = 分解單位，但本 role 僅取戰術模式，戰略模式之邊界劃定屬架構格，不越界）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = \text{Bounded Context 內業務語言梳理（Event Storming 可輔助）} \to \text{識別 Entity/Value Object} \to \text{群組為 Aggregate（一致性邊界）} \to \text{Repository 存取介面} \to F_2\text{.in}$$

## 銜接（DataFlow 位置）

$$F_3\text{.out}(\text{Bounded Context 邊界} + \text{Aggregate/Entity/VO 語意}) \to F_2\text{.in}\quad\text{（decompose+data「切什麼」確立，為 interface 契約提供業務錨點）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂-L₃（複雜業務系統廣採；部分模式已成教材標準）**：Aggregate/Entity/Value Object 為主流 OO/DDD 教材固定教學單位。
- **落地案例**：Bounded Context 圖作為多團隊資料模型邊界溝通工具；Event Storming workshop 用於梳理領域語言與 Aggregate 邊界；ORM 框架（如 Hibernate/Django ORM）之 Aggregate Root 設計常直接映射 DDD 戰術模式。
- **公理源錨點**：Eric Evans《Domain-Driven Design》（戰術模式原始出處）；Vaughn Vernon《Implementing Domain-Driven Design》。
- **失效邊界**：資料模型若脫離業務領域語言（純 getter/setter 貧血模型）= D3「data 脫離 domain 語言」；若戰術模式誤用來重議 Bounded Context 邊界（戰略決策）= 越界至架構格，違反 vs 架構之 MECE 邊界律。
