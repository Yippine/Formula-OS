---
title: "F3 — IaC 逆操作 + FinOps 清理清單（decommission 工具慣例，非正式框架）"
related: [agent-role-ss-retire, ss-retire-model-iso12207-disposal, ss-retire-model-nist80088]
type: model-ref
---

# F3：IaC 逆操作/FinOps 清理 — decommission 動作的自動化骨幹

$$\text{核心主張} = \text{decommission 自動化以「反向 IaC」形式存在}（\text{非獨立方法論}） \to \text{terraform destroy 類工具} + \text{雲資源孤兒清除} + \text{成本歸零稽核}$$

## 工具慣例分類

| 類別 | 代表工具/機制 | 覆蓋範圍 |
|---|---|---|
| IaC 逆操作 | `terraform destroy`、CloudFormation stack delete | 已宣告於 IaC 的資源逐一拆除（依賴圖逆序） |
| 孤兒資源偵測 | Cloud Custodian、AWS Config、Azure Resource Graph | 找出未受 IaC 管理、遊離於帳單外的殘留資源 |
| FinOps 清理稽核 | 成本歸零 checklist（供應商白皮書常見格式） | 確認拆除後計費項目歸零，防「刪除但仍計費」 |
| 存取撤銷 | IAM policy revoke、憑證/API key 吊銷腳本 | decommission 之安全側（見 SKILL.md D5 憑證殘留） |

$$\text{非正式框架標註}: \text{以上皆為雲端工程社群慣例（Terraform/AWS 白皮書衍生），非單一業界共識方法論}；\text{各家供應商工具鏈命名/步驟不一，不構成如 12207/800-88 之標準文件}$$

$$\text{依賴圖逆序律}: \text{分散式/多節點系統 decommission} = \text{逆序拆除依賴圖}（\downarrow\text{先拆葉節點服務，後拆共用底層服務}）\quad\text{錯序拆除}=\text{未退役系統依賴斷裂}$$

## 使用步驟（本 role 內嵌）

$$\text{Use}(F_3) = \text{確認 data-preserve 已完成}（\text{F2 輸出}） \to \text{列出可拆除資源清單} \to \text{依依賴圖逆序執行 IaC 逆操作} \to \text{孤兒偵測掃描補漏} \to \text{FinOps 稽核確認成本歸零} \to \text{human-gate 最終確認刪除}$$

$$\text{human-gate 保留}: \text{無論自動化程度多高，「最終確認刪除」單一按鈕恆為手動錨點}（\text{見 SKILL.md Automation 標定}）$$

## 銜接（DataFlow 位置）

$$F_3\text{.in}(\text{資源清單，來自 F2 之保留完成判定}) \to F_3\text{.out}(\text{逆操作腳本執行結果} + \text{成本歸零稽核} + \text{憑證撤銷清單}) \to \text{最終輸出格（decommission 紀錄）}\quad\text{（無 F2 前置則 F3 拆除可能誤刪尚未履行保留義務之資料，見 F2 銜接說明）}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採非標準化）**：雲端工程社群廣泛採用，但無正式標準文件；各雲供應商（AWS/Azure/GCP）白皮書各自定義最佳實務，命名與步驟數不一致。
- **落地案例**：`terraform destroy` 搭配 `-target` 逐步拆除；Cloud Custodian policy-as-code 定期掃描孤兒 EBS volume/未附掛 Elastic IP；FinOps 團隊常用月結帳單比對作為「拆除是否徹底」的最終驗證。
- **公理源錨點**：本框架對應 SKILL.md Finding_3（企業顧問界之非標準化 Legacy System Retirement Playbook 中的 cutover→decommission→post-retire-audit 段）。
- **失效邊界**：僅覆蓋「基礎設施終止」執行層，不含 sunset-plan 之跨部門治理決策，亦不單獨判斷資料是否已合規保留（依賴 F2 前置完成）；孤立執行 decommission（跳過 sunset-plan/data-preserve）即 SKILL.md D2/D4 之核心症狀。
