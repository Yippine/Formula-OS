---
title: "F3 — TMMi（Test Maturity Model Integration・成熟度校準層）"
related: [agent-role-ss-quality, ss-quality-model-iso25010, ss-quality-model-quality-gate]
type: model-ref
---

# F3：TMMi — 品質 lens 執行成熟度的量尺

$$\text{核心主張} = \text{五階成熟度}(\text{Initial}\to\text{Managed}\to\text{Defined}\to\text{Measured}\to\text{Optimization}) \to \text{組織測試能力分級}$$

## 五階與 automation 對照（SKILL.md automation 標定節之 SSOT 細節）

| Level | 名稱 | 特徵 | automation 對位 |
|---|---|---|---|
| 1 | Initial | 測試 = debug 附屬，無流程 | 手動 |
| 2 | Managed | 測試計畫/監控存在，專案級 | 手動 |
| 3 | Defined | 組織級測試流程 + 獨立測試組織 + 非功能測試納入 | 輔助 |
| 4 | Measured | 量測驅動：品質量測體系 + 同儕審查制度化 | 自動化 |
| 5 | Optimization | 缺陷預防 + 流程自我優化 + 測試自動化為常態 | 自主 |

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = F_2\text{ 執行數據（阻斷率/覆蓋率/缺陷逃逸時序）} \to \text{對照五構面（計畫/設計/執行/自動化/量測）} \to \text{定位當前級} \to \text{下一級路線圖}$$

$$\text{逐級律}: \text{禁跳級——成熟度低者先建底層實踐（Level 2 計畫），勿直上「自主」級工具鏈；F3 定位反向決定 } F_1/F_2 \text{ 投入深度}$$

## 定位（不與 F1/F2 競爭）

$$F_3 \neq \text{準則來源}(F_1) \neq \text{執行機制}(F_2)\quad;\quad F_3 = \text{跨格量尺，不落單一}\;\sigma(p,c)\text{，唯一角色 = 成熟度校準（L1: 用於 automation 標定，非格資產）}$$

## 銜接（DataFlow 位置）

$$F_2\text{.out}(\text{執行數據}) \to F_3\text{.in} \quad;\quad F_3\text{.out} = \text{成熟度定位} + \text{下一級路線} \to \text{最終輸出格（automation 標定節）} + \text{回饋 } F_1/F_2 \text{ 投入深度}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂/L₃ 之間**：TMMi Foundation（荷蘭非營利組織）維護標準與正式評鑑（TMMi assessment），採用度不如其母型 CMMI，但為測試域唯一標準化成熟度模型。
- **評鑑案例**：金融/電信外包商以 TMMi Level 認證作投標資格；印度/東歐大型 QA 服務商（如 Infosys、Cognizant 測試部門）曾公開 Level 4-5 認證。
- **量化代理互補**：DORA Change Failure Rate + 測試自動化程度 = 交付端品質代理；Google SRE 的 SLI/SLO/Error Budget = 維運端品質代理——兩者可作 TMMi Level 4「量測體系」的現代化落地形態，補足 TMMi 偏傳統測試組織的盲區。
- **失效邊界**：自評問卷式定級（無 F2 執行數據支撐）= 成熟度通膨；定級必須以 gate/量測時序數據為證據。
