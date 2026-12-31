# Model Ref F1：Google SRE（量測驅動可靠性）

$$F_1 = \text{Dickerson's Hierarchy 下三層} = \text{Monitoring} \to \text{Incident Response} \to \text{Postmortem/Root Cause}$$

## 核心主張

$$\text{核心} = \text{以量化可靠性目標（SLI/SLO/Error Budget）取代主觀「穩不穩定」判準；error budget 平衡可靠性與迭代速度}$$

- SLI（Service Level Indicator）：可量測的服務行為指標（延遲、錯誤率、可用性）
- SLO（Service Level Objective）：SLI 之目標區間，作為 observe 段告警閾值之量測門檻來源
- Error Budget：1 - SLO，可靠性與發版速度的量化交換基準；耗盡時觸發減速/凍結發版

## 對 observe→respond→restore→learn 之映射

$$\text{Monitoring} \mapsto \text{observe}\quad;\quad\text{Incident Response} \mapsto \text{respond}\!\to\!\text{restore}\quad;\quad\text{Postmortem/Root Cause} \mapsto \text{learn}$$

## DataFlow 位置（本 role §執行公式）

$$F_1\text{.out} = \text{SLI/SLO 量測基準} + \text{Error Budget} \xrightarrow{\text{事件觸發}} F_2\text{.in（ITIL 治理流程）}$$

無 F1 則 F2 的 Incident 升級判準只能靠人工經驗，無法量化「是否該升級」。

## 存活層

$$\text{L3 標準化}: \text{已成產業通用詞彙；Nobl9/Sloth 等 SLO 專用工具鏈成型，多雲監控平台原生支援 SLO burn-rate 告警}$$

## L3 商業存活（具體工具，禁入正文）

- SLO 工具鏈：Nobl9、Sloth、Google Cloud SLO Monitoring
- 告警：Prometheus Alertmanager burn-rate rules
- On-call 排班：PagerDuty、Opsgenie
- Postmortem 模板：Google SRE Book 公開範本（blameless culture）

## Diagnose 關聯（見本 role §Diagnose）

$$\text{D1（告警疲勞）之修復} = \text{閾值告警} \to \text{SLO burn-rate 告警（帶速率上下文，非單一閾值）}$$

## related

- ../SKILL.md（agent-role-ss-operate 主體）
- ./ss-operate-model-itil4.md（F2·治理流程，接續 F1 之後）
- ./ss-operate-model-aiops.md（F3·自動化技術，補位 F1/F2）
