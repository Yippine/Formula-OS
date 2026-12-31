---
name: web-feature-read
description: "審查 FSD feature 結構合規（四段式/PublicAPI/依賴方向），read-only。"
layer: 5
blocked-by: [web-contract]
blocks: []
references: [web-contract]
related: []
type: tool
context-cost: medium
user-invocable: true
stack_primary: vue3
created: 2026-07-03
modified: 2026-07-03
scope: domain
domain_tag: vue3
---

# web-feature-read
## 定義
$$\text{web-feature-read} = \text{Locate} \to \text{StructureScan} \to \text{PublicAPICheck} \to \text{DepDirectionCheck} \to \text{StoreCheck} \to \text{Report}(\Delta) \to \text{Recommend}$$
## 規則
$$R_1: \text{ComplianceMatrix}(f) = \underbrace{\text{四段式}}_{api+model+ui+index} \times \underbrace{\text{出口純度}}_{\text{index 唯一出口}} \times \underbrace{\text{依賴方向}}_{\text{只向下}} \times \underbrace{\text{store 歸屬}}_{\in\ model\ segment}$$

$$R_2\;(\text{web-contract L11}): \text{OnlyReport}: \text{read} \perp \text{write}；\forall \Delta \to \text{recommend，不代改}；\;∵\;\text{診斷與修復分離，修復一律回 create（自律）}$$
## 架構
無腳本／hook；契約 `web-contract`；修復→`web-feature-create`，全域→`web-architecture-audit`；R_1–R_2 自律執行。
## 流程

### Step 1: Locate

解析參數 `{layer}/{name}`。未給 layer → 依序在 `features/ → widgets/ → entities/` 尋找；找不到 → 回報不存在並推薦 `web-feature-create`，ABORT。

### Step 2: StructureScan

列出既存 segments，對照四段式（Vue 3 = `api/ · composables/ · components/ · index.js`）記缺失 Δ。

### Step 3: PublicAPICheck

讀 index 出口；grep 全 repo 是否有 consumer 繞過 index 直接 import 內部路徑（`from '.*/{name}/(api|composables|components)'`），命中即違規。

### Step 4: DepDirectionCheck

grep slice 內部 import：features 只准引 entities/shared；引 pages/widgets/app 或其他 feature 內部 = 違規（cross-import 需經對方 Public API，並標記為升格 widgets 候選）。

### Step 5: StoreCheck

確認狀態（Pinia store / reactive state）位於 model segment；發現根層 `stores/{name}` 對應物 → 記為遷移 Δ。

### Step 6: Report

輸出合規矩陣（每維度 ✓/✗）+ Δ 清單 + 違規 import 位置（檔:行）。

### Step 7: Recommend

- Δ ≠ ∅ → 推薦 `web-feature-create {name}`（冪等補缺）。
- 違規屬全域模式（多 slice 同病）→ 推薦 `web-architecture-audit`。

---

## Variant — React / Next.js

四段式對照：`api/ · model/(hooks) · ui/(tsx) · index.ts`；其餘檢核同 DNA。

---

## Confirm

```
✅ web-feature-read: {layer}/{name}

四段式:   {✓ | ✗ 缺 N segments}
PublicAPI: {✓ | ✗ N 處繞過 index}
依賴方向:  {✓ | ✗ N 條違規邊}
Store:    {✓ model segment | ✗ 根層殘留}
Δ:        {清單 | ∅}
下一步:    {web-feature-create {name} | web-architecture-audit | 無}
```

驗證：零寫入——執行前後 `git status` 無差異。

---

## 邊界

| 相鄰 | 分界 |
|------|------|
| `web-feature-create` | read 只診斷不修復；修復一律回 create（冪等） |
| `web-architecture-audit` | read = 單 slice 顯微鏡；audit = 全 repo 跨層 X 光 |

---

$$\delta(\text{web-feature-read}) = \text{Locate} \to \text{Scan}(\Delta_{segments}) \to \text{PublicAPI}(\text{bypass grep}) \to \text{DepDir}(\text{只向下}) \to \text{Report} \to \text{Recommend}(create \mid audit)；\text{read-only}$$
