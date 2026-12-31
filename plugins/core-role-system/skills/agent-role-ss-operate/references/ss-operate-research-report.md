# I4 r01 — SS 工程實務調研：維運（P-role・營運期）

$$\text{軸元素} = p_{\text{維運}}\quad(\forall c \in C_4)\quad|\quad\sigma(\text{維運}, c) \;\forall c$$

---

## 1. SkeletonConfirm（骨架/公理源錨點）

$$\text{動作骨架（不變）} = \text{observe} \to \text{respond} \to \text{restore} \to \text{learn}$$

$$\text{偏序位置} = \underbrace{\text{部署}}_{\uparrow\text{前置}} \to \boxed{\text{維運}} \to \underbrace{\text{演進}}_{\downarrow\text{後續}}\quad(\text{learn 段 = postmortem 回饋弧之家})$$

$$\text{公理源錨點}: \begin{cases}
\text{SWEBOK v4} & \text{KA6 Software Engineering Operations（v4 新增，部署後持續運行/監控/事件回應）} \\
\text{ISO 12207:2017/2026} & \text{Technical Process「Operation」— 使用系統以交付服務給使用者（}\neq\text{「Maintenance」）} \\
\text{Google SRE} & \text{Dickerson's Hierarchy 下三層：Monitoring→Incident Response→Postmortem/Root Cause}（=\text{observe/respond/restore/learn 之直接映射}）\\
\text{DORA} & \text{MTTR（Time to Restore Service）= restore 段之量化錨}
\end{cases}$$

$$\text{最危險混淆元素（三項，先行標記）}: \begin{cases}
① & \text{演進：維持系統（observe→respond→restore→learn 恆定循環）} \neq \text{改變系統（assess→refactor/extend→migrate，狀態躍遷）} \\
② & \text{驗證：生產中觀測根因（learn 段，事後、真實負載、post-hoc）} \neq \text{交付前 V\&V（design-tests→execute，事前、模擬負載、pre-hoc）} \\
③ & \text{安全：一般 incident response（隨機失效/人為疏失）} \neq \text{對抗性安全事件（智能對手，見安全 lens「對抗智能對手」異構本質）}
\end{cases}$$

---

## 2. Top 2-3 實務框架（含業界存活層）

| 框架 | 起源與核心主張 | 存活層 | 代表工具/流程 | 組合可能性 |
|---|---|---|---|---|
| **Google SRE（Dickerson's Hierarchy + SLI/SLO/Error Budget）** | 以量化可靠性目標取代主觀「穩定」判準；error budget 平衡可靠性與迭代速度 | L3 標準化（已成產業通用詞彙，Nobl9/Sloth 等專用工具鏈成型） | SLI/SLO 定義、Error Budget Policy、on-call escalation、postmortem 模板 | 與 DORA 四鍵組合＝維運段「量測驅動」雙引擎（一守門檻／一測趨勢） |
| **ITIL 4 Service Operation（含 Incident/Problem/Event Management 實務）** | 服務導向治理框架，將維運拆為 Event（觀測）／Incident（應變）／Problem（根因）三分離流程 | L3 標準化（企業 IT 治理標配，ISO 20000 認證掛鉤） | ServiceNow/Xurrent 等 ITSM 平台、CMDB、變更審批流 | 與 SRE 對照：ITIL 偏治理流程（誰批准），SRE 偏工程量測（何時該修）；可分工於同格不同 lens |
| **AIOps 自動化成熟度模型** | 用 AI/ML 降低告警噪音、加速根因定位、驅動自我修復迴圈 | L2 廣採（工具市場活躍，尚未標準化至 ISO/IEEE 層級） | Prometheus+Grafana／ELK／OpenTelemetry + 異常偵測層（BigPanda/Selector 等） | 疊加於 observe→respond 段，屬 automation 屬性的技術實現路徑，非獨立骨架 |

$$\text{無框架律}: \text{不觸發}（\exists\;\text{三個成熟框架，L2-L3 存活明確}）$$

---

## 3. 工具選擇律（ToolChoice）

$$\forall m_i:\; \text{場景條件} = \text{系統型態（Web/嵌入式/分散式/ML）} \times \text{規模（單體/多節點）} \times \text{automation 現況}$$

$$\text{優先序判斷樹}: \begin{cases}
\text{observe 段} & \text{規模小} \to \text{基礎監控（單一告警閾值）}\;\prec\;\text{規模大/分散式} \to \text{SLI/SLO + Observability 三支柱（Metrics/Logs/Traces）} \\
\text{respond 段} & \text{偶發低頻} \to \text{人工 on-call runbook}\;\prec\;\text{高頻重複} \to \text{AIOps 自動關聯+自動修復（觸發 toil reduction 誘因）} \\
\text{restore 段} & \text{恆需 rollback-ready（承接部署格前置條件）；MTTR 為唯一跨型態共通量測錨} \\
\text{learn 段} & \text{恆需 blameless postmortem 流程，無論規模；差異僅在文件化/傳播機制的正式度}
\end{cases}$$

$$\text{組合律}: \text{SLI/SLO（量測基準）} \circ \text{ITIL Incident Process（治理流程）} \circ \text{AIOps（自動化技術）} = \text{三者正交，可疊加於同格不衝突（各司 What/Who/How）}$$

---

## 4. BoundaryLaw（跨元素 MECE 邊界律）

$$\text{混淆場景 ①（維運 vs 演進）}: \text{「on-call 工程師修改設定值以恢復服務」像 } \sigma(\text{演進},\cdot) \text{ 但實為 } \sigma(\text{維運},\cdot)\text{，因為：操作定義層判別 = 是否偏離已知穩定基準（restore=回到基準點）或建立新基準（evolve=移動基準點本身）}$$

$$\text{混淆場景 ②（維運 vs 驗證）}: \text{「監控告警發現的 bug 根因分析」像 } \sigma(\text{驗證},\cdot) \text{ 但實為 } \sigma(\text{維運},\text{learn})\text{，因為：操作定義層判別 = 觸發源（真實生產流量 vs 設計的測試案例）與時間點（事後 vs 事前）}$$

$$\text{混淆場景 ③（維運-安全 vs 一般維運）}: \text{「資安事件 IR」像 } \sigma(\text{維運},\text{品質}) \text{ 但實為 } \sigma(\text{維運},\text{安全})\text{，因為：Event（觀察即記錄，可能良性）}\to\text{Incident（違反安全政策+實質/潛在傷害，需正式應變）之升級判準，是安全 lens 專屬（品質 lens 無此升級律，僅有缺陷嚴重度分級）}$$

$$\text{MECE 驗證}: \sigma(\text{維運},c) \cap \sigma(\text{演進},c) = \varnothing\;(\text{基準不變 vs 基準躍遷});\quad \sigma(\text{維運},c) \cap \sigma(\text{驗證},c) = \varnothing\;(\text{事後生產觀測 vs 事前受控實驗})$$

---

## 5. Compose（偏序組合分析）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \sigma(\text{部署},\cdot)\;\text{之 rollback-ready 產物}\to\text{維運 observe 段的初始基準線（baseline）來源}$$

$$\downarrow\text{後續格（產物流向）}: \sigma(\text{維運},\text{learn})\;\text{之 postmortem 產物}\to\sigma(\text{演進},\text{assess})\;\text{輸入}\;\vee\;\sigma(\text{需求},\text{elicit})\;\text{輸入（回饋弧，繞過中間全部階段）}$$

$$\text{回饋弧（SS 契約明示雙路徑）}: \text{監控}\to\text{演進}（\text{高頻/局部，容量規劃、toil 觸發重構});\quad \text{postmortem}\to\text{需求}（\text{低頻/結構性，重大事故驅動需求重定義})$$

$$\text{孤立使用之局部優化風險}: \text{若只做 observe+respond 而無 learn 段（無 postmortem 迴圈）}\to\text{MTTR 单點改善但 Change Failure Rate 不降（重複同類事故）；若只做 learn 而不回饋演進格}\to\text{知識纍積但系統不改善（postmortem 文件化淪為儀式）}$$

---

## 6. 四欄位草案（for role SKILL.md：agent-role-p-operate 或等效）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{observe 段只設閾值告警無 SLO 上下文} \to \text{告警疲勞};\;\text{respond 段跳過 escalation 直接 hotfix 生產} \to \text{未過 rollback-ready 閘};\;\text{restore 完成即結案不進 learn} \to \text{回饋弧斷裂};\;\text{誤用「一般 incident」流程處理對抗性資安事件} \to \text{seam 越界（漏 evidence 保全/合規通報）}\} \\[4pt]
\text{Terminate} & \{\text{成功: 服務恢復至 SLO 基準} + \text{postmortem 產出（blameless，含 root cause + action items）};\;\text{MaxIter: restore 嘗試 3 輪未達基準} \to \text{升級至演進格（結構性修復）};\;\text{FuzzyDeliver: on-call 判定服務已穩定且 error budget 未耗盡}\} \\[4pt]
\text{Compose} & \{\text{偏序前}=\text{部署（rollback-ready 必要輸入）};\;\text{偏序後}=\text{演進（postmortem 為主要輸入源）};\;\text{ME 警戒}=\text{勿將「改設定恢復」誤記為「改架構演進」，勿將「生產根因」誤記為「交付前驗證」}\} \\[4pt]
\text{SESE} & \{\text{Simple}=\text{四動作骨架不因 automation 等級增減};\;\text{Effective}=\text{MTTR/SLO 達成率為直接效度量測};\;\text{Systematic}=\text{observe→respond→restore→learn 恆定序，禁止跳段};\;\text{Exhaustive}=\text{涵蓋一般失效}\cup\text{對抗性事件（安全 lens 交織時需雙軌流程）}\}
\end{pmatrix}$$

---

## 7. automation 等級標定

$$\sigma(\text{維運},\cdot) \mapsto \text{現況分布}: \begin{cases}
\text{observe} & \text{輔助}\to\text{自動化（監控告警已高度自動化，SLI 計算/儀表板自動生成；異常偵測邁向自主層）} \\
\text{respond} & \text{手動}\to\text{輔助（escalation/on-call 通知自動化，但決策仍人工；AIOps 自動修復僅限已知模式）} \\
\text{restore} & \text{手動}\to\text{輔助（rollback 腳本化已普及，但「是否 rollback」判斷仍需 human-gate）} \\
\text{learn} & \text{手動（postmortem 撰寫/根因分析本質需人類判斷；AI 可輔助彙整時間軸與相關告警，但因果推論不可全自動化——human-gate 明確保留）}
\end{cases}$$

$$\text{human-gate 顯式錨點}: \text{respond 段「是否升級」} \cup \text{restore 段「是否 rollback」} \cup \text{learn 段「blameless 判定與 action item 拍板」}$$

---

## 8. L1 落格宣告（每原子項）

| 原子項 | (p, c) | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| observe（監控/SLI 蒐集） | (維運, 品質) ∧ (維運, 紀錄) | 唯一落於維運觀測段，非驗證段（無預先設計測試案例） | SRE Monitoring/Observability 三支柱為生產態被動觀測，非受控實驗 |
| respond（告警應變/escalation） | (維運, 品質) | 唯一落於維運，非部署段（部署已完成，respond 針對「已上線系統」的異常） | ITIL Incident Management 明確定義於 Service Operation 階段 |
| restore（服務恢復/rollback） | (維運, 品質) | 唯一落於維運，非演進（restore=回到已知基準，非建立新基準） | DORA MTTR 定義「從事件發生到服務恢復」為維運段量測 |
| learn（postmortem/根因） | (維運, 紀錄) → 回饋 (演進, ·) ∨ (需求, elicit) | 唯一落於維運 learn 段；產物可流向其他格但動作本身屬維運 | Google SRE Postmortem Culture 明文歸類於 Incident Management 之後段 |
| 對抗性資安事件應變 | (維運, 安全) | 唯一落於維運×安全交織格，與一般 incident（維運×品質）MECE 分離 | 安全 lens 本質「對抗智能對手」，方法論（evidence 保全/合規通報）異於品質 lens 之隨機失效應對 |
| toil reduction/AIOps 自動化 | (維運, 治理) | 唯一落於治理 lens（量測驅動管制迴圈：告警噪音量測→自動化投資決策），非品質 lens 本身 | AIOps 成熟度模型以「減少人工重複勞動」為治理目標，非直接的可靠性品質指標 |

$$\delta(\text{I4\_r01\_operate}) = \sigma(\text{維運}, \forall c) = \text{observe}\!\to\!\text{respond}\!\to\!\text{restore}\!\to\!\text{learn} \;\circ\; \{\text{SRE}, \text{ITIL 4}, \text{AIOps}\}_{L2\text{-}3} \;\ominus\; \{\text{演進（基準躍遷）}, \text{驗證（事前受控）}, \text{品質 IR（隨機失效）}\} \;\to\; \text{postmortem 回饋弧} \to \{\text{演進}, \text{需求}\}$$
