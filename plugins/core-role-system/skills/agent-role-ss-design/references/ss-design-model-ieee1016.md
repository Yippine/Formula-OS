---
title: "F1 — IEEE 1016 SDD + SWEBOK Design KA（設計記錄標準・consistency 層）"
related: [agent-role-ss-design, ss-design-model-design-by-contract, ss-design-model-ddd-tactical]
type: model-ref
---

# F1：IEEE 1016 SDD + SWEBOK Design KA — 設計記錄的標準格式

$$\text{核心主張} = \text{設計}=\text{架構設計（高層結構）}+\text{詳細設計（component 層足夠細節供建構）};\;\text{SDD}=\text{設計資訊之標準記錄格式}$$

## 骨架對應

$$\text{SDD 之設計視角（design viewpoint）} \mapsto \text{decompose+interface+data 三步之產出容器}；\text{SDD 之設計理據（design rationale）} \mapsto \text{consistency 步之追溯依據}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_1) = \text{選定設計視角（分解/相依/介面/結構/行為…）} \to \text{每視角記錄元素+理據} \to \text{契約+資料+分解定案後彙整} \to \text{SDD 存檔（可追溯版本）}$$

## 銜接（DataFlow 位置）

$$F_2\text{.out}(\text{契約}) + F_3\text{.out}(\text{資料模型}) \to F_1\text{.in} \to F_1\text{.out}(\text{SDD 記錄} + \text{追溯格式})\quad\text{（consistency「怎麼記/驗」校準；SDD 反向決定 consistency 步之可查性）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（標準化）**：IEEE 正式標準（1016-2009），SWEBOK v4 KA3 明確引用為設計記錄之基準。
- **落地案例**：UML（架構描述語言的一種具身）、architecture decision record 相鄰工具鏈、企業級 design review checklist 常以 SDD 視角分節。
- **公理源錨點**：SWEBOK v4 KA3 Software Design；ISO/IEC/IEEE 12207 Design Definition process。
- **失效邊界**：SDD 只是「文件容器」，若無 DbC/ISP（介面內容）與 DDD（資料內容）填充，SDD 產出即空殼文件——此即 D4「consistency 缺席」的另一種偽裝（有記錄格式但無內容互恰）。
- **輕量替代**：小型/單體系統可省略正式 SDD 文件，改用輕量 DbC assert + 內部一致性 review（見 ToolChoice 判斷樹小型分支）。
