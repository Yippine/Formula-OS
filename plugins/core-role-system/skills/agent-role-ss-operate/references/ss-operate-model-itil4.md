# Model Ref F2：ITIL 4 Service Operation（治理流程）

$$F_2 = \text{三分離流程} = \text{Event Management（觀測）} \mid \text{Incident Management（應變）} \mid \text{Problem Management（根因）}$$

## 核心主張

$$\text{核心} = \text{服務導向治理框架，明確拆分「誰批准/何時升級」之治理流程，非工程量測本身}$$

- Event Management：記錄任何可觀測狀態變化（可能良性，僅記錄）
- Incident Management：非計劃中斷/降級的正式應變（有 SLA 計時、審批鏈）
- Problem Management：根因調查，避免同類 Incident 重複發生（對應 learn 段之治理面）

## 對 observe→respond→restore→learn 之映射

$$\text{Event} \mapsto \text{observe（記錄，非決策）}\quad;\quad\text{Incident} \mapsto \text{respond}\!\to\!\text{restore（正式應變+審批）}\quad;\quad\text{Problem} \mapsto \text{learn（治理面根因）}$$

## 與 Google SRE 之分工（本 role §執行公式 ToolChoice 組合律）

$$\text{ITIL 偏治理流程（誰批准）}\quad;\quad\text{SRE 偏工程量測（何時該修）}\quad;\quad\text{可分工於同格不同 lens，非互斥}$$

## DataFlow 位置

$$F_2\text{.in}(\text{SLO 告警}) \to F_2\text{.out}(\text{Event/Incident/Problem 三分離流程} + \text{審批鏈}) \xrightarrow{\text{重複模式偵測}} F_3\text{.in（AIOps）}$$

無 F2 則 F3 的自動關聯缺乏治理脈絡，可能誤觸發未經審批的自動修復動作。

## Event→Incident 升級判準（本 role §邊界律 直接對應）

$$\text{Event}(\text{觀察即記錄，可能良性}) \to \text{Incident}(\text{違反安全政策/實質或潛在傷害，需正式應變})$$

> 此升級判準於安全 lens 交織格（σ(維運,安全)）額外要求 evidence 保全/合規通報，一般品質 lens 僅有缺陷嚴重度分級（無此升級律）。

## 存活層

$$\text{L3 標準化}: \text{企業 IT 治理標配，ISO 20000 認證掛鉤}$$

## L3 商業存活（具體工具，禁入正文）

- ITSM 平台：ServiceNow、Xurrent、Jira Service Management
- CMDB：ServiceNow CMDB、Device42
- 變更審批流：ITIL Change Advisory Board（CAB）流程具身於 ITSM 工單系統

## Diagnose 關聯（見本 role §Diagnose）

$$\text{D2（越過 rollback-ready 閘）之修復} = \text{respond 段強制經過 Incident 正式審批鏈，禁止跳過 escalation 直接 hotfix}$$

## related

- ../SKILL.md（agent-role-ss-operate 主體）
- ./ss-operate-model-google-sre.md（F1·量測驅動，先於 F2 提供量化門檻）
- ./ss-operate-model-aiops.md（F3·自動化技術，接續 F2 治理脈絡）
