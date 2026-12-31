---
source: stack-pack-create
date: 2026-10-20
topic: web-contract 系統球掛格表（SSOT）
---

# 系統球掛格表

$$\sigma(p,c)：p \in \{\text{需求,架構,設計,實作,整合,驗證,部署,維運,演進,退役}\}，\;c \in \{\text{品質,安全,紀錄,治理},\;—\}$$

每支 skill 只落一個主格；新增／改名／封存 web-* skill 必同步本表。

## §1 skill → 格

| 階段 | 主落格 skill（關注） | 覆蓋 |
|---|---|---|
| 需求 | — | 空：交通用 `agent-role-ss-requirements` |
| 架構 | web-contract（治理：FSD 分層／U1 雙 SSOT 定錨，見全階段列） | 薄：選型交 `agent-role-ss-architecture` |
| 設計 | web-schema-create（品質：Zod 驗證 SSOT） | 薄 |
| 實作 | web-feature-create、web-page-create、web-component-create、web-api-feature-create（皆 —）；web-db-model-create（紀錄：持久層結構 SSOT） | 厚 |
| 整合 | — | 空：交通用 `agent-role-ss-integration` |
| 驗證 | web-architecture-audit（治理，唯一入口）、web-feature-read（品質） | 中 |
| 部署 | — | 空：交通用 `agent-role-ss-deploy` |
| 維運 | — | 空：交通用 `agent-role-ss-operations` |
| 演進 | — | 空：交通用 `agent-role-ss-evolve`（migration 不可變律見 web-contract） |
| 退役 | — | 空：交通用 `agent-role-ss-retire` |
| 全階段 × 治理 | web-contract | — |

不掛格：web-fetch-dynamic、web-fetch-browser（網頁抓取工具，非開發技術棧；stack.yaml exclude）。

系統球角色查表方式：落格在 `agent-role-ss-{階段}`，專案技術棧含 web（FSD）→ 本表該列即候選特化件。

## §2 audit 檢查項 → 修復 skill（`web-architecture-audit` Δ 時查此；機器可讀 SSOT＝`checks.yaml`）

| Δ 項 | 修復 skill | 格 |
|---|---|---|
| W1 FSD 依賴方向違規 | web-feature-create（搬進正確 slice）→ web-page-create | 實作 |
| W2 Public API 覆蓋 <100% | web-feature-create（補 index 出口） | 實作 |
| W3 Atomic 分層／純淨 | web-component-create | 實作 |
| W4 client 隔離洩漏 | web-api-feature-create | 實作 |
| W5 ESLint 邊界規則缺位 | —（手動配置 eslint-plugin-fsd／boundaries） | 驗證 |
