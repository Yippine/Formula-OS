# Model Ref F2：NIST SSDF（Secure Software Development Framework, SP 800-218）

$$\text{歸屬}: \text{agent-role-ss-security} \to \text{ToolChoice}\;F_2\;\text{（合規底線基準）}$$

## 核心主張

$$\text{政府採購驅動之最小安全實務基準} = \{\text{Prepare Org, Protect Software, Produce Well-Secured Software, Respond to Vulnerabilities}\}$$

SSDF 四功能與本 role lens 四步同構：Prepare/Protect ≈ threat-model 前置、Produce ≈ harden+verify、Respond to Vulnerabilities ≈ respond。SSDF 定義的是「至少要做到什麼」，非成熟度光譜（那是 SAMM 的角色）。

## 四功能 × 落地對照

| 功能 | 對應 lens 步 | 典型產出 |
|---|---|---|
| Prepare the Organization (PO) | threat-model 前置治理 | 角色職責、工具鏈準備、安全需求基準 |
| Protect the Software (PS) | harden | 程式碼保護、版本控制、發布完整性 |
| Produce Well-Secured Software (PW) | harden+verify | 安全設計、安全編碼、審查/測試 |
| Respond to Vulnerabilities (RV) | respond | 漏洞識別、根因分析、修補與揭露 |

## L3 業界存活層

$$\text{L}_3\;（\text{標準化，美國聯邦採購強制引用（EO 14028 供應鏈行政命令）；供應鏈合規硬門檻，非自願}）$$

## L3 商業存活（具體工具/流程，僅此節可含具體名）

- SBOM（Software Bill of Materials）產生：供應鏈交付強制附件，通常由 CI/CD 自動生成。
- 供應鏈簽章驗證：發布產物簽章 + 驗簽流程，對應 Protect the Software 功能。
- 漏洞回應 SLA：對應 Respond to Vulnerabilities，政府/醫療/金融合規常明訂修補時限（如 Critical 30 天內）。
- CSRC SSDF References 頁面提供官方對照工具清單，供快速比對現有流程覆蓋率。

## 組合可能性

$$\text{SSDF 為 SAMM 的合規底線層}：\text{可作 threat-model/STRIDE 等方法論的落地驗收清單，正交組合於 Protect/Produce 實務內}$$

當場景為需合規採購/供應鏈交付（政府、醫療、金融），SSDF 恆為底線基準（MUST），再疊 SAMM 做成熟度光譜規劃。

related: agent-role-ss-security（本體）、ss-security-model-samm（成熟度光譜兄弟件）、ss-security-model-stride-toolchain（執行落地兄弟件）
