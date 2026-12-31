---
title: "DDD Core Domain — 操作律"
tool: "Domain-Driven Design（Eric Evans）"
usage: "軟體/業務系統核心概念模型提煉；space-core Strip 步驟業務系統工具"
grid: space-core
related: [agent-role-space-core, space-core-model-first-principles.formula.md, space-core-model-triz-ifr.formula.md, space-core-model-socratic.formula.md]
---

# DDD Core Domain 操作律

$$\text{DDD} = \underbrace{\text{Ubiquitous Language}}_{\text{業務術語統一}} \to \underbrace{\text{Core Domain 識別}}_{\text{不可替換的業務本質}} \to \underbrace{\text{Bounded Context}}_{\text{語意邊界定義}} \to P_{\text{本體定義}}$$

## Core Domain 識別律

$$\text{Core Domain} = \{D \mid D\;\text{是業務最底層概念} \wedge D\;\text{不可被替換為通用解法} \wedge D\;\text{代表競爭差異}\}$$

$$\text{識別問} = \begin{cases}
\text{「這個概念是這個業務特有的？」} & \to \text{業務唯一性} \\
\text{「去掉這個概念，業務還能運作嗎？」} & \to \text{不可缺性} \\
\text{「這個概念能用現成軟體替代嗎？」} & \to \text{不可替換性}
\end{cases}$$

$$\text{Subdomain 律} = \begin{cases}
\text{Core Domain} & \text{業務核心，差異所在 → 自行開發，投入最多資源} \\
\text{Supporting Subdomain} & \text{支持 Core，非差異 → 自行開發或外包} \\
\text{Generic Subdomain} & \text{通用功能 → 購買現成解法（禁止自建）}
\end{cases}$$

## Ubiquitous Language 律

$$\text{UL} = \text{業務專家術語} \cap \text{代碼實現術語} \to \text{無翻譯損耗的共同語言}$$

$$\text{建立律} = \text{消除歧義（同詞異義/異詞同義）} \to \text{在 Bounded Context 內確保一詞一義}$$

## Bounded Context 邊界律

$$\text{Bounded Context} = \text{模型術語有明確語意的邊界範圍}$$

$$\text{邊界測試}: \text{「在這個 Context 內，每個術語只有一個含義嗎？」}$$

$$\text{整合模式} = \begin{cases}
\text{Shared Kernel} & \text{共享部分模型（緊密協作團隊）} \\
\text{Anti-Corruption Layer} & \text{下游建立翻譯層（保護 Core Domain 不受污染）} \\
\text{Open Host Service} & \text{提供開放協議供多下游整合}
\end{cases}$$

## Entity/Value Object/Domain Event 律

$$\text{Entity} = \text{有唯一 Identity；屬性改變仍是同一個 Entity}$$

$$\text{Value Object} = \text{無識別，由屬性值定義；屬性相同即同一個（不可變）}$$

$$\text{Domain Event} = \text{已發生的業務事實；不可修改，代表狀態轉換記錄}$$

## 操作約束律

$$\text{只在 Domain Layer}: \text{Entities + Value Objects + Domain Events + Domain Services}$$

$$\text{禁入}: \text{Application Layer（協調用例）} \cup \text{Infrastructure Layer（技術實現）}$$

$$\text{ABORT}_{\text{DDD}}: \text{問題轉向「為什麼這個業務存在（Telos）」} \Rightarrow \text{移交 time-core}$$
