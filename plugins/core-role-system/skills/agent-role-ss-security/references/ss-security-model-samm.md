# Model Ref F1：OWASP SAMM（Software Assurance Maturity Model）

$$\text{歸屬}: \text{agent-role-ss-security} \to \text{ToolChoice}\;F_1\;\text{（成熟度光譜規劃）}$$

## 核心主張

$$\text{組織級成熟度自評模型} = 5\;\text{業務功能}(\text{Governance, Design, Implementation, Verification, Operations}) \times \text{每功能 3 實務} \times \text{成熟度 } 0\text{-}3$$

SAMM 不是一份漏洞清單，而是一把「量尺」：讓組織對自己在安全治理上的落地深度自評分，再依分數決定下一步該投資哪個功能。

## 五業務功能 × 落地對照

| 功能 | 對應 lens 步 | 典型實務方向 |
|---|---|---|
| Governance | threat-model 之前置治理 | 策略/度量、政策合規、教育訓練 |
| Design | threat-model | 威脅評估、安全需求、安全架構 |
| Implementation | harden | 安全建置、依賴管理、安全部署 |
| Verification | verify | 架構評估、需求測試、安全測試 |
| Operations | respond | 事件管理、環境管理、營運管理 |

## L2 業界存活層

$$\text{L}_2\;（\text{廣採，開源基準工具鏈廣泛引用；非強制法規門檻，屬自願成熟度框架}）$$

## L3 商業存活（具體工具/流程，僅此節可含具體名）

- SAMM 官方自評問卷（OWASP 發布，五功能 × 三實務評分表）。
- SAMMY：語意映射工具，用於 SAMM ↔ NIST SSDF 對照，協助組織將 SSDF 合規底線映射至 SAMM 成熟度光譜的哪一級。
- 常見落地模式：以 SAMM 自評分數決定「wave」（優先補強哪個功能），Governance 通常先於 Implementation（治理未立、實作補強易失焦）。

## 組合可能性

$$\text{SAMM} \circ \text{NIST SSDF}: \text{SSDF} = \text{MUST（合規底線）}\;;\;\text{SAMM} = \text{成熟度光譜（超越底線後往哪走）}$$

SAMM 常作為 SSDF 落地時的自評儀表板：先用 SSDF 確認「有沒有做到底線」，再用 SAMM 確認「這條底線做得多成熟、下一步該加碼在哪個功能」。

related: agent-role-ss-security（本體）、ss-security-model-ssdf（合規底線兄弟件）、ss-security-model-stride-toolchain（執行落地兄弟件）
