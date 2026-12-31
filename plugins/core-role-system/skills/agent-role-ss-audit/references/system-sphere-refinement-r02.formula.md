---
title: "I1 — ss-contract 結構精煉裁定（r02·chain 三題）"
task: 260101-demo-c9eae6
item: I1
round: r02
role: workflow-role-research
date: 2026-07-02
inputs:
  - references/I1_r01_research-report.formula.md   # r01 裁定（P₁₀×C₆ 有向球面）
  - workflows/I1_mat-standards.md                   # 四源公理
  - workflows/I1_mat-ecc.md                         # ECC 驗證集
  - "user-verdict r01：P軸過／C軸混淆／7±2 可用性／role 全建自害／frappe 古法違背"
status: ai-verdict-satisfied · 待 user-verdict
---

# I1 r02 — 三題 chain 裁定

$$\text{T1}: C_6 \to C_?\qquad \text{T2}: P_{10}\,\text{分塊切點}\qquad \text{T3}: \text{role 錨定層級（axis vs cell）}$$

## T1 — 橫切軸壓縮：C₆ → **C₄**（C₃ 否決）

$$\text{合併判準（定律②衍生）}: \text{merge}(c_i, c_j) \Leftrightarrow \text{兩者共享單一不變方法族（否則 role 純淨律破裂）}$$

| 候選合併 | 方法族檢驗 | 裁定 |
|---|---|---|
| 品質+安全 → 守 | 品質=對抗**隨機失效**（test-design→review→measure）；安全=對抗**智能對手**（threat-model→harden→verify→respond）。兩不變方法族**異構**；SWEBOK v4 特意將 Security 升格獨立 KA 即此因 | ❌ 不併 |
| 組態/版本+文件/知識 → 真相 | 同為「使記錄為真」：capture→canonicalize→version→propagate→retire，方法同構（一管產物真相、一管理解真相）；AI Core 自身即統一實踐（全 md 版控+SSOT 律+archive≠delete） | ✅ 併 |
| 量測/成本+管理/效期 → 治理 | 量測=O、管理=T/A，同屬一條管制迴圈（measure→assess→decide→correct）；ISO 12207 本就把 Measurement 放在 Technical **Management** group 內；「不可量測即不可管理」 | ✅ 併 |

$$\boxed{C_4 = \{\text{品質},\;\text{安全},\;\text{真相（組態/版本/文件/知識）},\;\text{治理（量測/成本/管理）}\}}$$

- MECE 覆核：r01 C₆ 六項 → C₄ 映射零殘留（對 mat-standards §5.2 表逐項檢 ✅）。
- C₃（守記治）否決理由：「守」內含兩個異構方法族，錨 role 時必然分裂 → 美感讓位純淨律。

## T2 — 階段軸分塊：P₁₀ → **三巨相**（切點雙驗證）

$$P_{10} = \underbrace{\text{需求·架構·設計}}_{\text{塑造期（想清楚）}} \mid \underbrace{\text{實作·整合·驗證}}_{\text{建成期（做出來）}} \mid \underbrace{\text{部署·維運·演進·退役}}_{\text{營運期（跑得住）}}$$

- **切點 1（設計|實作）**：spec→code 的產物相變；ISO Design Definition→Implementation 同切。
- **切點 2（驗證|部署）**：build→run 相變；**四源自證**——SWEBOK/ISO 高解析區止於驗證、DORA/SRE 高解析區起於交付（mat-standards §5.3 兩放大鏡的接縫即此切點）。
- 塊平衡 3/3/4，各塊 ≤4 ✅；2 塊（Dev|Ops）過粗（失去 想/做 邊界）、4 塊（拆退役）過細（退役單薄）皆否決。

$$\text{7±2 終檢}: \text{人類記憶單位} = \underbrace{3\,\text{巨相}}_{\text{展開 }P_{10}} + \underbrace{4\,\text{關注}}_{C_4} = 7 \;✅\qquad \text{雙解析度球面} = \underbrace{3 \times 4 = 12}_{\text{人類粗地圖（啟發）}} \;\subset\; \underbrace{10 \times 4 = 40}_{\text{AI 細網格（導航）}}$$

## T3 — role 錨定層級：**axis-anchored**（cell-anchored 否決）

$$\text{定律②全元素過檢}: \forall p \in P_{10}\;\exists\,\text{跨關注不變動作骨架 ✅}\qquad \forall c \in C_4\;\exists\,\text{跨階段不變 lens 方法 ✅}$$

| 軸元素 | 不變方法骨架（role 錨） |
|---|---|
| 需求 | elicit→analyze→specify→validate |
| 架構 | alternatives→tradeoff→decide→ADR |
| 設計 | decompose→interface→data→consistency |
| 實作 | research-first→write→self-check→integration-ready |
| 整合 | assemble→contract-test→incremental |
| 驗證 | design-tests→execute→coverage→judge（V&V） |
| 部署 | package→stage→release→rollback-ready |
| 維運 | observe→respond→restore→learn |
| 演進 | assess→refactor/extend→migrate |
| 退役 | sunset-plan→data-preserve→decommission（Type2 薄格，Flag ④ 續留） |
| 品質 | define-criteria→review/test→measure→improve |
| 安全 | threat-model→harden→verify→respond |
| 真相 | capture→canonicalize→version→propagate |
| 治理 | measure→assess→decide→correct |

$$\boxed{\text{SS role 家族} = 10\,\text{階段 role} + 4\,\text{關注 role} = 14\;;\quad \text{格} = \text{階段 role} \circ \text{關注 lens（組合湧現，不單建格 role）}}$$

- cell-anchored（40-60 role）否決：格方法 = 組合可導出（GrammarDerivable）→ 依定律②**禁抽**；全建 = 使用者所言「害自己」，確認。
- 雙向映射保全：每 role ↔ 一軸元素唯一；比 TS（每格一 role）更徹底生成式——TS 記 16 格，SS 記 14 元素、40 格當場組合。
- 14 ≈ 16 為巧合非目標（定律③紀律聲明）。

## 定稿結構（ss-contract 基石・r02 版）

$$\boxed{SS = \underbrace{P_{10}}_{\text{有向階段軸·三巨相分塊}} \times \underbrace{C_4}_{\text{橫切關注軸}} + \text{CFDS（格內產物單位）} + \text{特化件掛格律} + \text{automation 格屬性} + \text{學習迴路（meta）}}$$

**特化件掛格律（r01 措辭修正定版）**：frappe-*/ECC 等領域資產 = 格下特化件 + 落格唯一性驗證集，**永不為 SS 核心 role**；核心 role 僅由軸元素依定律②推導（古法）。

## I2-I5 銜接修訂（待 user Y 後執行 task-update）

- **I4 改寫**：「各維度 SS agent-role 全建」→「axis-anchored 14 role 需求驅動分波建置；wave 1 = 實作/驗證/部署/維運 + 品質/安全（6 role，覆蓋 DORA 四鍵高槓桿 8 格）」。
- I2 ss-research/ss-audit：審計判準補「落格唯一性 + GrammarDerivable 禁抽檢查」。
- I5 不變。

## Flag(D̄) 續留探針

- ① automation-depth 格屬性 → 若成主分軸再升軸重審（r01 Flag ②沿用）。
- ② 退役格 Type2 取證待補（r01 Flag ④沿用）。
- ③ 多智能體時代新階段假說（r01 Flag ③沿用）。
- ④ 新增：三巨相與 TS「思/做」seam 的關係（塑造期思-重、營運期做-重）——TS/SS 混合 workflow 的組成判準可能需依巨相加權，留 I3 ss-build 檢驗。

---
ai-verdict: satisfied（三題全裁、7±2 過檢=7、定律②③全程執法、r01 誤導措辭修正）
user-verdict: satisfied（細節見 cases.ndjson，law＝UserVerdict）
