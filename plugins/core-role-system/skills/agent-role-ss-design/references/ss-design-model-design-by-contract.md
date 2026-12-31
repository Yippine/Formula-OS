---
title: "F2 — Design by Contract + Interface Segregation Principle（介面契約・interface 層）"
related: [agent-role-ss-design, ss-design-model-ieee1016, ss-design-model-ddd-tactical]
type: model-ref
---

# F2：Design by Contract (DbC) + ISP — 介面的契約語意來源

$$\text{核心主張} = \text{介面} = \text{前置條件}+\text{後置條件}+\text{不變量之顯式契約};\;\text{客戶端不應被迫依賴用不到的介面（ISP）}$$

## 骨架對應

$$\text{直接對應骨架 interface 步}；\text{DDD 領域操作（見 F3）為契約方法之語意來源，契約定案為 consistency 步之驗證對象}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = \text{領域操作（來自 F3）} \to \text{每方法定前置/後置/不變量} \to \text{依 ISP 拆分介面（客戶端專屬視角）} \to \text{契約} \to F_1\text{.in}$$

## 銜接（DataFlow 位置）

$$F_3\text{.out}(\text{Bounded Context/Aggregate 邊界}) \xrightarrow{\text{領域操作} \mapsto \text{介面方法}} F_2\text{.in} \to F_2\text{.out}(\text{前置/後置/不變量契約}) \to F_1\text{.in}\quad\text{（無 F3 則介面方法為任意切法無業務錨點）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採）**：OO 語言與微服務社群之 IDEALS 原則之一（ISP）；DbC 為 Eiffel 語言原生特性，衍生至現代型別系統。
- **落地案例**：TypeScript interface + 型別系統內建 assert；OpenAPI/protobuf schema 作為跨服務契約載體；微服務 API 版本治理常以契約測試（consumer-driven contract）驗證前後置條件未破壞。
- **公理源錨點**：Bertrand Meyer《Object-Oriented Software Construction》（DbC 原始出處）；Robert C. Martin SOLID 原則（ISP）。
- **失效邊界**：只定方法簽名而無前後置條件/不變量 = D2「interface 流於命名」——契約徒具形式無法驗證，介面看似存在實則不可測試。
