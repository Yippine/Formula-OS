---
name: web-architecture-audit
description: "全 repo 架構審查：FSD 依賴方向 + PublicAPI 覆蓋率 + Atomic 合規 + client 隔離 + ESLintGate，輸出分數與修復 dispatch 清單。read-only。"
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
# web-architecture-audit
## 定義
$$\text{web-architecture-audit} = \text{LayerScan} \to \text{PublicAPICoverage} \to \text{AtomicCheck} \to \text{IsolationCheck} \to \text{ESLintGate} \to \text{ScoreReport}(\Delta \to \text{dispatch})$$
---
## 規則
$$R_1:\;\text{五維度} = \underbrace{\text{依賴方向}}_{\text{FSD 只向下}} \times \underbrace{\text{PublicAPI 覆蓋率}}_{\#index/\#slices} \times \underbrace{\text{Atomic 合規}}_{\texttt{shared/ui}\ \text{分層+純淨}} \times \underbrace{\text{Client 隔離}}_{\text{VSA import 洩漏}} \times \underbrace{\text{ESLint 邊界}}_{\text{規則配置+通過}}；\;∵\;\text{五維度各自獨立可量，缺一維即有盲區}；\;\text{執行者}=\text{自律（Step 1–6）}$$
$$R_2:\;\text{OnlyReport 律（web-contract L11）}: \text{audit} \perp \text{write}；\ \forall \Delta \to \text{recommend 對應 skill}（\text{feature/component/api-feature/db-model-create}\ldots）\text{，不代改}；\;∵\;\text{審查者兼修復者會自證合格}；\;\text{執行者}=\text{自律（零寫入，git status 無差異）}$$
$$R_3:\;\text{op 邊界}: architecture\ \text{僅有 audit 一格（I02 §3 = 0 自然格 + audit）}；\text{提議 web-architecture-\{create/update/archive/link/sort\} = 違律}；\;∵\;\text{architecture 無自然 CRUD 格，多餘 op 只會分裂 SSOT}；\;\text{執行者}=\text{自律}$$
---
## 架構
無腳本／hook；純唯讀審查 skill，依 `web-contract`（L7、L11）掃 `src/` import graph，Δ 轉 recommend 給 `web-*-create`；相鄰 `web-feature-read`、`skill-audit`（見「邊界」）
## Steps
### Step 1: LayerScan
全 `src/` import graph 掃描——違規態樣：下層引上層（shared → features）、pages 引 pages、cross-slice 繞過 index 直入內部路徑；輸出違規邊清單（from → to，檔:行）。
### Step 2: PublicAPICoverage
統計各層 slices 具 index 出口的比例；對照 D3 目標（Public API 100%）。
### Step 3: AtomicCheck
`shared/ui` 是否分層（atoms/molecules/organisms）、層內元件是否含業務 import（純淨律）、可選 MagicScan（token 殘量）。
### Step 4: IsolationCheck
supabase/client import 洩漏掃描（合法域 = `shared/api` ∪ `features/*/api`，同 web-contract L7 ClientIsolate）。
### Step 5: ESLintGate
確認邊界規則已配置（eslint-plugin-fsd / eslint-plugin-boundaries 擇一）且 `npm run lint` 層級違規 = 0；未配置 → 列為最高優先 Δ（規則缺位 = 其餘維度無法自動守恆）。
### Step 6: ScoreReport
輸出五維度百分比對照 D3 目標表（FSD 85% / VSA 70% / Atomic 80% / PublicAPI 100% / ESLint 100%）+ Δ 清單，每筆 Δ 附 recommend：該 dispatch 哪個 web-* skill 修復。
### Step 7: TrendLog（可選收尾）
分數落 task references 供跨輪比較（D5 累積效果曲線）；此為唯一允許的寫入且須明示。
---
## Confirm
```
✅ web-architecture-audit: {repo}

依賴方向:  {N%}（目標 FSD 85%）｜違規邊 {M} 條
PublicAPI: {N%}（目標 100%）
Atomic:   {N%}（目標 80%）
Isolate:  {N%}（目標 VSA 70%）｜洩漏 {M} 處
ESLint:   {✓ violations=0 | ✗ N | ⚠️ 規則未配置（最高優先 Δ）}
Dispatch: {Δ → web-*-create 清單}
```
驗證：零寫入——執行前後 `git status` 無差異（TrendLog 除外且須明示）。
---
## 邊界
| 相鄰 | 分界 |
|------|------|
| `web-feature-read` | 單 slice 顯微鏡 vs 全 repo X 光；單點問題可下鑽 feature-read |
| 全部 `web-*-create` | audit 只 recommend 不修復；每筆 Δ 對應一個 create skill 的冪等補齊 |
| `skill-audit` / `ai-core-audit` | 那是審 skill 生態自身；本 skill 審外部 web repo，勿混淆 |
---
$$\delta(\text{web-architecture-audit}) = \text{LayerScan}(\text{FSD 向下}) \to \text{Coverage}(\#index/\#slices) \to \text{Atomic}(\text{分層+純淨}) \to \text{Isolation}(\text{client import 合法域}) \to \text{ESLintGate}(\text{violations}=0) \to \text{Score}(\text{五維 vs D3 目標}) + \forall\Delta \to \text{recommend}(web\text{-*-create})；\ \text{read-only 不代改}$$
