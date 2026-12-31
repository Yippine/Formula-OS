---
title: "F2 — TDD-lite / research-first coding（節奏）"
parent: agent-role-ss-implement
related: [ss-implement-model-swebok-construction, ss-implement-model-ai-assisted-coding]
---

# F2：TDD-lite / research-first coding（研究先行 + 高內聚低耦合）

$$\text{起源核心主張}: \text{測試/研究驅動寫碼順序律：先確立契約與已知模式（research-first），再落筆，避免盲寫返工}$$

$$\text{業界存活層} = L_2\;\text{廣採（craftsmanship 社群/敏捷實務廣泛採用，未被單一標準壟斷）}$$

## 高內聚低耦合

$$\text{高內聚低耦合} = \text{module 責任單一（cohesion↑）} \wedge \text{module 間知曉最小化（coupling↓）};\;\text{兩者正相關（高內聚傾向低耦合）}$$

此原則**繼承自設計格之判準延續**，非本格新增橫切列——設計階段亦用於模組切分，故對「規模」不變但對「階段」不必然不變。

## 節奏機制（紅綠燈循環）

$$\text{Red}(\text{寫失敗測試/明確驗證條件}) \to \text{Green}(\text{最小實現使通過}) \to \text{Refactor}(\text{在通過狀態下清理}) \to \text{repeat}$$

research-first 前置於循環之外：先查既有模式與契約，再進入紅綠燈循環——避免循環本身淪為盲目試錯。

## Q2 判斷樹銜接

$$\text{驗證成本 vs 返工成本？} \to \begin{cases} \text{驗證低成本（如純函式/前端元件）} \to \text{TDD-lite 循環優先，高頻小步} \\ \text{驗證高成本（如嵌入式燒錄/資料庫遷移）} \to \text{self-check 加重，減少 integration-ready 前迭代次數，循環步幅放大} \end{cases}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- 紅綠燈式單元測試循環：Jest watch mode、pytest-watch
- pair review：VS Code Live Share、GitHub Copilot pair session
- search-first 慣例：grep/ripgrep 既有模式查詢、內部 Confluence/wiki 慣例庫

## 組合可能性

$$\text{可與 F1（SWEBOK 五原則）疊加，構成「判準（做什麼）+ 節奏（怎麼做）」雙層方法}$$

$$\delta(F_2) = \text{research-first 前置} \to \text{Red-Green-Refactor 節奏} \times \text{高內聚低耦合（繼承設計判準）} \mid L_2\text{廣採}$$
