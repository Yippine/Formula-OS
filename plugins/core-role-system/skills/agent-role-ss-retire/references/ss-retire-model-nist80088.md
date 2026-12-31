---
title: "F2 — NIST SP 800-88 Rev.1 Media Sanitization（data-preserve 子集規範）"
related: [agent-role-ss-retire, ss-retire-model-iso12207-disposal, ss-retire-model-infra-teardown]
type: model-ref
---

# F2：NIST SP 800-88 — data-preserve 動作的「不保留」分支具身

$$\text{核心主張} = \text{資料處置三級}(\text{Clear}\prec\text{Purge}\prec\text{Destroy}) \to \text{依資料敏感度與媒介型態擇級} \to \text{data-preserve 之銷毀/清除分支操作準則}$$

## 三級處置模型

| 級別 | 定義 | 適用情境 | 代表方法 |
|---|---|---|---|
| Clear | 邏輯技術覆寫，防一般復原工具還原 | 內部重新部署、非機敏資料設備再利用 | 標準覆寫工具（單/多次覆寫） |
| Purge | 物理或邏輯技術使資料在實驗室級技術下亦不可還原 | 設備轉售/捐贈、機敏資料退場 | Crypto-erase（金鑰銷毀）、degauss、ATA Secure Erase |
| Destroy | 媒介本身物理破壞，資料不可能被還原 | 最高機敏（個資/國安/財務憑證） | 碎紙、熔毀、粉碎 |

$$\text{擇級判準}: \text{資料敏感度分類} \times \text{媒介是否重複使用} \to \{\text{Clear}: \text{低敏+內部重用},\;\text{Purge}: \text{中高敏+外部轉移},\;\text{Destroy}: \text{最高敏+終局銷毀}\}$$

$$\text{窄框架標註}: \text{本框架只覆蓋 data-preserve 之「不保留（銷毀）」分支}；\text{「保留（歸檔）」分支需另搭 GDPR/SOX 等法遵驅動之 retention schedule（本 role 骨架未內建，屬領域特化，SKILL.md 抽象純淨律禁入正文）}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_2) = \text{資料分級}（\text{個資/財務/一般}） \to \text{擇處置級}（\text{Clear/Purge/Destroy}） \to \text{選工具鏈執行} \to \text{產出銷毀證明（合規稽核用）}$$

$$\text{分級 vs 保留全部}: \text{未分級直接「保留全部」} = \text{Diagnose D3 過度保留}（\text{治理成本失控}）；\text{未分級直接「全部銷毀」} = \text{合規/知識遺失風險}$$

## 銜接（DataFlow 位置）

$$F_2\text{.in}(\text{分級需求，來自 F1 之合規義務判定}) \to F_2\text{.out}(\text{Clear/Purge/Destroy 判定} + \text{保留期限/銷毀證明}) \xrightarrow{\text{保留完成} \mapsto \text{可拆除資源清單}} F_3\text{.in}\quad\text{（F2 的判定結果是 F3 判斷「哪些資源可安全拆除」的前提；無 F2 則 F3 拆除可能誤刪未履行保留義務之資料）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₃（政府採購強制標準）**：美國聯邦機構採購合約常強制要求 800-88 合規證明；金融/醫療產業（PCI-DSS、HIPAA）常引用作為資料銷毀稽核依據。
- **落地案例**：disk wipe 工具鏈（如 DBAN、Blancco）、雲端供應商 crypto-erase 機制（AWS/Azure/GCP 帳戶關閉前之金鑰銷毀選項）、企業 IT 資產淘汰（ITAD）流程中的三級分類作業單。
- **公理源錨點**：法遵驅動（GDPR 被遺忘權、SOX 財務紀錄保存年限）與本標準交集但非同一框架；雲端供應商「data export before account closure」慣例是本標準之逆向操作（先匯出保留分支，再執行銷毀分支）。
- **失效邊界**：僅覆蓋「銷毀/清除」子集，不含「歸檔保留」子集（法遵保存期限落在另一治理框架）；亦不含跨部門溝通/利害關係人確認（屬 sunset-plan，見 SKILL.md §誠實聲明無框架律）。
