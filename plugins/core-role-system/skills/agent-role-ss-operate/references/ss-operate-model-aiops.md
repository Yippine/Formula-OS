# Model Ref F3：AIOps 自動化成熟度模型（自動化技術，ECC 弱區補位）

$$F_3 = \text{用 AI/ML 降低告警噪音、加速根因定位、驅動自我修復迴圈}\quad\text{（incident response 技術實現路徑，非獨立骨架）}$$

## 核心主張

$$\text{核心} = \text{疊加於 observe→respond 段，屬 automation 屬性之技術實現，非替代 SRE/ITIL 之治理或量測本體}$$

- 異常偵測：從固定閾值進化到動態基線偵測（降低告警疲勞，對應本 role D1）
- 自動關聯：多來源告警去重/歸因為單一事件根因候選
- 自我修復：僅限已知模式（runbook 自動化執行），非通用問題解決

## 對 observe→respond→restore→learn 之映射

$$\text{異常偵測} \mapsto \text{observe 段強化}\quad;\quad\text{自動關聯/自動修復} \mapsto \text{respond 段輔助（僅已知模式，human-gate 仍在「是否升級」）}$$

## DataFlow 位置

$$F_3\text{.in}(\text{告警噪音/根因歷史，來自 F2 治理紀錄}) \to F_3\text{.out}(\text{自動關聯} + \text{自我修復候選}) \to \text{最終輸出格（自動化投資反向決定 F1/F2 人力配置深度）}$$

toil reduction 之量測本身屬治理 lens（σ(維運,治理)），非品質 lens：以「減少人工重複勞動」為治理目標，非直接可靠性指標（見本 role §L1 落格宣告義務示例）。

## 存活層

$$\text{L2 廣採}: \text{工具市場活躍，尚未標準化至 ISO/IEEE 層級（與 F1/F2 之 L3 標準化形成對照）}$$

## L3 商業存活（具體工具，禁入正文）

- Observability 三支柱：Prometheus+Grafana、ELK、OpenTelemetry
- 異常偵測/自動關聯：BigPanda、Selector、Moogsoft
- 自我修復：Ansible/Rundeck runbook 自動化整合

## Diagnose 關聯（見本 role §Diagnose）

$$\text{respond 段「高頻重複」場景} \to \text{AIOps 自動關聯+自動修復（觸發 toil reduction 誘因）}\quad\text{；偶發低頻仍以人工 on-call runbook 為主，勿過度自動化未經驗證模式}$$

## related

- ../SKILL.md（agent-role-ss-operate 主體）
- ./ss-operate-model-google-sre.md（F1·量測驅動，提供異常偵測之基線來源）
- ./ss-operate-model-itil4.md（F2·治理流程，提供自動關聯之治理脈絡）
