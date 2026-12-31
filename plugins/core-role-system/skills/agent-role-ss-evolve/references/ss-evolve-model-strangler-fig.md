---
title: "F2 — Strangler Fig Pattern（Fowler・架構手段層）"
related: [agent-role-ss-evolve, ss-evolve-model-iso14764, ss-evolve-model-acmm]
type: model-ref
---

# F2：Strangler Fig Pattern — 演進的架構手段

$$\text{核心主張} = \text{漸進式絞殺遺留系統：新舊並存} \to \text{路由層逐步導向新實作} \to \text{舊系統可安全移除}$$

## 三階段機制

| 階段 | 動作 | 產物 |
|---|---|---|
| Transform | 建構新實作，與舊系統功能對等 | 新模組（並存，未接流量） |
| Coexist | API Gateway/reverse proxy 路由切換，雙寫同步層維持資料一致 | 流量分流比例（可觀測、可回退） |
| Eliminate | 舊系統流量歸零後移除 | 技術債清除、新基準生效 |

$$\text{對應本 role Step 2}: \text{規模大／跨系統邊界時之 refactor/extend 具體手段}；\text{Eliminate 階段完成} = \text{Step 3 migrate 之落地條件}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = \text{遺留系統邊界界定} \to \text{路由層插入（gateway/proxy/feature flag）} \to \text{雙寫同步層} \to \text{流量漸進切換} \to \text{Eliminate（舊系統移除）} \to F_3\text{.in}$$

$$\text{技術債清理律}: \text{Eliminate 階段不執行} \to \text{雙寫同步層/舊路徑永續滯留} \Rightarrow \text{技術債累積（本 role Diagnose D5）}$$

## 銜接（DataFlow 位置）

$$F_2\text{.out} = \text{路由層漸進切換} + \text{雙寫同步層進度} \xrightarrow{\text{automation 目標既定}} F_3\text{.in}\quad\text{（F2 定「架構怎麼換」；無 F2 則 F3 標定空洞、無實體重構可測）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採）**：AWS Prescriptive Guidance、Azure Architecture Center、Microsoft Learn 均收錄為官方架構遷移模式；與資料庫遷移（database migration，如 dual-write + backfill + cutover）組合最常見。
- **落地案例**：API Gateway（Kong/Envoy/Nginx）路由規則之流量比例切分（canary-style migration）；Netflix/Amazon 微服務化過程之經典案例引用。
- **公理源錨點**：Martin Fowler, "StranglerFigApplication"（原文命名源自絞殺榕）；ECC 資產聚類 §9 維護/重構。
- **失效邊界**：Strangler Fig 只是架構手段，不含正當性判斷（誰授權遷移）或 automation 深度標定——需分別搭配 F1（治理殼）與 F3（automation 標定）；孤立套用而無 ISO 14764 CR 殼 = D1 之架構級版本。
