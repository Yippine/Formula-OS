---
title: "I1 chain r02 — Case 5：SS-navigate 拆解正確性由誰把關"
task: 260101-demo-c9eae6
item: I1
round: r02
role: agent-role-chain
date: 2026-07-03
origin: "Sonnet 延伸質疑（case 1/2/4 的運行時治理缺口）"
status: completed
---

# Case 5 裁決 — 拆解正確性的把關機制

$$X: \text{SS-navigate}(\text{大概念} \to \text{原子項} \to \text{落格}) \text{ 的拆解正確性，由誰、何時、以何密度驗證？}$$

## Decompose → PremiseTest

$$c_1(\text{拆解=上游認知判斷}) \xrightarrow{Hold} c_2(\text{orchestrator 只管派工}\perp\text{拆解判斷}) \xrightarrow{Hold} c_3(\text{書面規則}\neq\text{執行遵守}) \xrightarrow{Hold} c_4(\text{故需驗證機制}) \xrightarrow{Hold} c_5(\text{機制=ss-audit 抽查？}) \xrightarrow{\textbf{Weak}}$$

- $c_1$-$c_4$ 全 Hold。$c_3$ 有 AI Core 自家實證定律直接背書：**結構性 Gate(ABORT) ≻ 語言 MUST**（MUST 泛用會稀釋強制語意）——「複合概念分解落格律」若只是書面 MUST，必然重蹈覆轍。
- $c_5$ **Weak**（鏈上最脆弱前提）：ss-audit 是**事後靜態審計**（掃已落格資產），而拆解錯誤發生在**執行當下**——時間尺度錯配。單靠 ss-audit = 錯誤先傳播、審計後收屍。Reframe 上升一層：把關不是單點，是**分時間尺度的三層**。

## Reframe → Converge：三層把關（Q1 成立 + Q2 裁定）

$$\text{Q1 裁決：成立}——\text{ss-contract 明文「拆解結果不可默認正確」；但機制} \neq \text{單一 ss-audit 抽查，而是：}$$

| 層 | 時機 | 機制 | 密度 | 同構先例 |
|---|---|---|---|---|
| **L1 結構自檢** | 每次 navigate 輸出時 | **落格宣告義務**：每個原子項必附 (P,C) 格 + 唯一性斷言 + 拆解依據一行；缺宣告 = 結構性 Gate Fail（不是建議，是輸出格式義務） | 每次必做（零額外 agent 成本） | 思維球「必須標記」律（D_key 可解釋）+ Provenance 律 |
| **L2 對抗驗證** | 條件觸發 | 拆解屬「不可逆決策 ∨ 原子項 ≥5 ∨ 跨巨相 ∨ 首見概念」→ 派 critic/chain 攻擊拆解本身（lens 多樣化，非同質 refuter） | 條件觸發 | 反偏誤律 Law 3 + conscience 二階 T（感知⊥裁決分離） |
| **L3 週期抽查** | 事後 | ss-audit 巡檢：已落格資產唯一性 + 拆解紀錄抽樣覆核；發現錯 → 走 (維運,品質) learn 段回饋弧（自吃狗糧） | 抽樣；**密度隨 automation 屬性等級遞增**（自動化越高、抽查越密，權責對等） | P6 審計模式 + SRE postmortem |

**Q2 三選項裁決**：「每次必查（第二 agent）」❌（成本爆炸 + 同質 reviewer 無效）；「僅錯誤後追查」❌（偶然真理座標的錯誤會靜默傳播）；「抽樣查」✅ 但**僅作為 L3**——單獨採任一選項都錯，正解 = L1 恆常結構義務 + L2 條件對抗 + L3 抽樣巡檢。

**深層同構**：此三層 = conscience-contract 在 SS 域的鏡像——SS-navigate 拆解是 O/T 相動作，把關是**二階 T**；AI Core 早已裁定「感知不裁決、裁決獨立於感知」，SS 運行時治理直接繼承此結構，非新發明。

## Q3 裁決：併入 I2，不回補 I1-chain.md

- **輪次產物不可變**（append-only 產物律）：I1-chain.md 為 r01 產物，禁止回寫；本檔（r02）即 case 5 的正式載體，log 已鏈，可追溯性無損。
- **歸屬判定**：case 5 本質 = SS-navigate 機制的**運行時治理規格**，是 case 2 產出（SS-navigate/deep 章）的子節——屬 ss-contract 起草規格（I2 輸入），非結構裁定（I1 邊界 = P₁₀×C₄ 結構存廢）。
- 故 ss-contract 四補 → **五補**：深度分工律 + SS-navigate/deep 章 + coverage 聲明 + 分解落格律 + **三層把關律（本案）**。

$$\text{Converge}: \text{MECE}(\text{三時間尺度全覆蓋：即時/條件/週期}) \cap \text{SESE}(\text{L1 零成本恆常、L2/L3 按需，收斂單點 ss-contract}) ✅$$
