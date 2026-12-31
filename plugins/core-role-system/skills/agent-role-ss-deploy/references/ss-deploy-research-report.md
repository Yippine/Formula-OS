---
title: "SS 工程實務調研報告 — 部署（p=部署, c=∀）"
element: "部署（P-role・營運期階段）"
sigma: "σ(部署, c) ∀c ∈ {品質,安全,紀錄,治理}"
skeleton: "package→stage→release→rollback-ready"
type: reference
status: draft
created: 2026-07-03
---

# I4_r01：SS 工程實務調研 — 部署（Deploy）

$$\text{Mission}: \sigma(\text{部署}, c) \xrightarrow{\text{WebSearch}} \text{報告}(\text{邊界律}+L_1\text{落格宣告}+\text{四欄位草案})$$

---

## 1. 骨架確認（SkeletonConfirm）

$$p = \text{部署}, \quad \text{不變動作骨架} = \text{package} \to \text{stage} \to \text{release} \to \text{rollback-ready}$$

$$\text{偏序位置}: \underbrace{\text{驗證}}_{\text{build it right}} \to \boxed{\text{部署}}_{\text{build→run 相變切點}} \to \underbrace{\text{維運}}_{\text{run it well}}$$

**公理源錨點**：
- DORA：Deployment Frequency / Lead Time for Changes（四鍵中兩鍵直接錨定本格）；Continuous Delivery + Deployment Automation 兩項 Capability
- ISO/IEC/IEEE 12207:2017：Technical Process「Transition」——「將已驗證系統部署至營運環境」，本元素之官方對應
- Google SRE：Release Engineering（工程化、可重現之建置發布流程）

**最危險混淆元素**（依派工簡報預先標記，經 Q4 交叉驗證）：
1. **整合階段**（組裝 ≠ 交付到環境）——整合是「將系統元素組合為完整系統」（12207: Integration），部署是「將已驗證系統交付營運環境」（12207: Transition）；整合的產出仍在建成期內部迴圈，部署的產出已跨越 build/run 相變邊界。
2. **維運階段**（release 完成點 vs 運行中觀測起點）——部署骨架終於 `rollback-ready`（一個**狀態就緒判準**，尚未進入觀測迴圈）；維運骨架始於 `observe`（一個**持續迴圈起點**）。兩者共享同一時間切點但方法本質不同：部署方法族 = 一次性/冪等的狀態轉移操作；維運方法族 = 恆常運行的偵測-回應迴圈。

---

## 2. Top 2-3 工程實務框架（含業界存活層）

### 框架 1：DORA Continuous Delivery / Deployment Automation Capabilities

$$\text{起源} = \text{Accelerate（Forsgren/Humble/Kim）+ Google DORA 年度報告}$$

- **核心主張**：部署自動化程度（人工介入比例）與部署頻率、變更前置時間正相關；部署步驟須 idempotent + order-independent；package（CI 產出物）須可部署至任意環境（環境無關的可部署單元）。
- **業界存活層**：$L_2$ 廣採（Fortune 500 ~ 新創皆量測四鍵）$\to L_3$ 標準化（Deployment Frequency / Lead Time 已成產業通用語彙，CD Foundation 持續擴充至 5-metric 模型）。
- **代表工具/流程**：CI/CD pipeline（GitHub Actions/GitLab CI/Jenkins）+ artifact registry + deployment automation script。
- **組合可能性**：與框架 2（Progressive Delivery）正交組合——DORA 定義「自動化到什麼程度」，Progressive Delivery 定義「用什麼策略釋出流量」。

### 框架 2：Progressive Delivery（Canary / Blue-Green / GitOps）

$$\text{起源} = \text{Flagger/Argo Rollouts 社群 + James Governor（RedMonk）「Progressive Delivery」命名（2018）}$$

- **核心主張**：部署（package 到環境）與流量切換（release 給使用者）解耦；透過漸進式流量遷移 + 自動化健康分析，將 `release` 步驟的風險攤薄為可觀測、可回滾的連續動作。GitOps 令 Git repo 成為 stage/release 狀態的單一事實來源（declarative desired state + controller reconcile）。
- **業界存活層**：$L_2$ 廣採（Kubernetes 生態系標準做法，Argo Rollouts/Flagger 為主流控制器）；於雲原生系統型態已近 $L_3$（多數 K8s 平台原生整合）；非 K8s 系統型態仍多為 $L_2$。
- **代表工具/流程**：Argo Rollouts + ArgoCD（canary/blue-green analysis-driven rollout）、Flagger、feature flag 平台（漸進式流量與功能開關疊加）。
- **組合可能性**：與框架 1 疊加（自動化程度 × 釋出策略二維矩陣）；與框架 3（IaC）疊加（gitops-bridge pattern：IaC 佈建資源 + GitOps 消費宣告狀態）。

### 框架 3：IaC 治理（Terraform / Pulumi / OpenTofu）—— 補 ECC 弱區

$$\text{起源} = \text{HashiCorp Terraform（2014）確立宣告式 IaC 範式；Pulumi 引入通用語言（TS/Python/Go）IaC}$$

- **核心主張**：`package` 不僅是應用程式產物，亦含環境定義本身（infrastructure-as-code）；環境一致性（blue/green 兩環境須為精確複本）依賴 IaC 而非手動組態，是 `stage` 步驟能否可重現的前提。
- **業界存活層**：$L_2$ 廣採（雲原生團隊事實標準）；狀態管理/provider 生態已 $L_3$ 標準化（Terraform state/provider registry 為產業共通介面）。
- **代表工具/流程**：Terraform（最廣 provider 生態、企業支援）、Pulumi（原生語言+IDE 支援+單元測試友善）、OpenTofu（開源 fork，治理中立訴求）。
- **組合可能性**：作為框架 2 的地基層——GitOps 執行的 desired state 常由 IaC 產出的 metadata 驅動（gitops-bridge pattern）。

$$\text{無框架律}: \text{不觸發}（\exists\;\text{三個成熟且業界存活框架，非工程創新任務}）$$

---

## 3. 工具選擇律（ToolChoice）

$$\text{ToolChoice}(\sigma(\text{部署},c)) = f(\text{系統型態}, \text{規模}, \text{automation 目標等級})$$

| 場景條件 | 優先框架 | 判斷依據 |
|---|---|---|
| K8s / 雲原生 + 多環境 | 框架2（Progressive Delivery）+ 框架3（IaC） | 平台原生支援 canary/blue-green controller；環境複本一致性靠 IaC 保證 |
| 單體 / 傳統 VM 部署 | 框架1（DORA CD Automation）為主 | 無 K8s 控制平面時，先確保 package 環境無關 + 部署步驟 idempotent，再談漸進式策略 |
| 高變更頻率、低容錯（金融/醫療） | 框架2 canary 優先於 blue-green | 漸進流量可即時止血；blue-green 為全有全無切換，風險集中於切換瞬間 |
| 多節點/分散式基礎設施 | 框架3（IaC）為前提層，其上疊框架1/2 | 無 IaC，環境漂移會使 stage/release 步驟不可重現 |
| automation 目標 = 自主等級 | 框架1（自動化程度）驅動框架2（自動回滾策略）+ 框架3（自愈基礎設施） | 三框架須疊加才能達自主部署（見 §7 automation 標定） |

$$\text{組合律}: \text{框架3（環境定義）} \prec \text{框架1（發布自動化）} \prec \text{框架2（流量策略）}；\text{三者疊加而非互斥}$$

---

## 4. MECE 邊界律（BoundaryLaw）

**混淆場景 1：整合 vs 部署**

> 「CI pipeline 把服務組裝起來跑通測試，這像 σ(整合,c) 但其實混了 σ(部署,c) 的操作」

- **操作定義層判別**：整合的操作對象是「系統元素之間的組裝關係」（產物落在 CI 內部、不面向真實營運環境）；部署的操作對象是「已驗證整體系統與目標環境的綁定關係」（產物落在真實/類真實環境，含 rollback 準備）。
- **判準**：若動作的終點是「產出一個通過 contract-test 的組裝體」→ 整合；若動作的終點是「該組裝體已在某個可服務環境中就緒且具回滾路徑」→ 部署。
- **MECE 驗證**：$\sigma(\text{整合},c) \cap \sigma(\text{部署},c) = \varnothing$——CI pipeline 常見的「build+test+push image」橫跨兩格，須依 CFDS 產物切分：image build/組裝測試落整合，push 至 registry 並觸發環境釋出落部署。

**混淆場景 2：部署 vs 維運**

> 「release 後的 smoke test / 健康檢查監控，這像 σ(維運,c) 但其實是 σ(部署,c) 的 rollback-ready 判準」

- **操作定義層判別**：部署骨架的 smoke test 是**一次性驗證動作**（判斷本次 release 是否達 rollback-ready 門檻，屬 gate）；維運的 observe 是**恆常迴圈**（不以單次 release 為界，持續偵測系統狀態）。
- **判準**：若觀測動作有明確終止條件（本次部署健康與否已判定完畢即結束）→ 部署範疇的 release gate；若觀測動作無終止條件（持續運行直到下次事件）→ 維運範疇。
- **MECE 驗證**：canary 分析視窗（如 10 分鐘自動化健康評分）屬部署的 `release` 步驟延伸（有限視窗、有判定終點）；視窗結束後轉交維運的持續 SLI/SLO 監控——此為兩格之間唯一合法交接點，不可雙記。

---

## 5. 偏序組合分析（Compose・SS 特有）

$$\Psi_{SS}(\sigma(\text{部署},c)) = \uparrow\text{前置格必然存在} + \downarrow\text{後續格必然到來} + C_4\text{恆貫四列}$$

- **↑ 前置格（PhaseReady 依賴）**：σ(驗證,品質) 的 judge 結果 = 部署 `package` 步驟的入場憑證（未通過驗證的產物不得進入 package）；σ(整合,c) 的 contract-test 通過 = 部署對象的組裝完整性前提。
- **↓ 後續格（產物流向）**：部署 `rollback-ready` 狀態 → 維運 `observe` 起點的初始基準線（baseline）；部署的 release metadata（版本/組態）→ 紀錄關注列的 canonicalize 對象。
- **回饋弧**：維運 postmortem（事件根因指向部署策略缺陷，如未做漸進釋出）→ 回饋至部署 σ(部署,治理)（調整 release 策略/自動化等級）；此為系統球十二律回饋弧之一例，非新增弧線。
- **C₄ 恆貫四列**：
  - 品質：package 前置的驗證通過率、release 後 Change Failure Rate（DORA 第三鍵，量測部署品質之滯後指標）
  - 安全：package 內容之供應鏈掃描（SBOM/簽章）、release 權限最小化（誰可觸發 production release）
  - 紀錄：每次 release 的版本/組態/變更集需 canonicalize + version（12207 Configuration Management 對應）
  - 治理：release 節奏之審批流程精簡化（DORA Lean Management Capability：change approval streamlining）
- **孤立使用之局部優化風險**：若僅優化「部署頻率」（框架1）而不搭配框架2的漸進策略與框架3的環境一致性，會將風險從「部署慢」轉移為「部署快但變更失敗率上升」（DORA 四鍵彼此制衡，Change Failure Rate 是 Deployment Frequency 的天然對抗指標）；孤立導入 GitOps 而無 IaC 地基，會使 declared state 與實際基礎設施漂移，隱性破壞 blue/green 環境對稱性前提。

---

## 6. 四欄位草案（for SS role SKILL.md：agent-role-ss-p-deploy）

$$\begin{pmatrix}
\text{Diagnose} & \begin{aligned}
&\text{①過淺：僅做「把檔案丟上機器」，缺 rollback-ready 判準（未驗證即宣告完成）}\\
&\text{②跑偏：把整合階段的組裝/contract-test 誤當部署完成（seam 越界至整合格）}\\
&\text{③誤用框架：K8s 環境卻僅用框架1手動觸發，未接框架2漸進策略，喪失風險攤薄}\\
&\text{④seam 越界：把 release 後的持續監控寫入本格（應交維運 observe 起點）}
\end{aligned} \\
\text{Terminate} & \begin{aligned}
&\text{成功判準：package 通過驗證入場憑證 + stage 環境與 production 對稱 + release 執行且有限窗口健康判定通過 + rollback 路徑已驗證可用}\\
&\text{MaxIter}=3\text{輪（同一 release 反覆 canary 失敗 3 次 → 升級至治理列人審}\\
&\text{FuzzyDeliver：使用者/自動化 gate 明示「可對外服務」}
\end{aligned} \\
\text{Compose} & \begin{aligned}
&\text{偏序前：驗證(judge通過)、整合(contract-test通過)}\\
&\text{偏序後：維運(observe基準線)、紀錄(canonicalize release metadata)}\\
&\text{ME 警戒：勿混整合的組裝動作；勿混維運的恆常觀測迴圈}
\end{aligned} \\
\text{SESE} & \begin{aligned}
&\text{Simple：四步骨架（package→stage→release→rollback-ready）不變、跨系統型態通用}\\
&\text{Effective：直接錨定 DORA 兩大關鍵指標，量測有據}\\
&\text{Systematic：三框架分層疊加（IaC地基→自動化→漸進策略）非孤立選用}\\
&\text{Exhaustive：涵蓋傳統/K8s/分散式三型態工具選擇律，含 IaC/Release Management 補位}
\end{aligned}
\end{pmatrix}$$

---

## 7. Automation 格屬性標定

$$\forall\,\sigma(\text{部署},c) \mapsto \{\text{手動} \prec \text{輔助} \prec \text{自動化} \prec \text{自主}\}$$

| 等級 | 部署格具體樣態 |
|---|---|
| 手動 | 人工 SSH 上機部署、手動切換流量；無 IaC，環境組態手動維護 |
| 輔助 | CI 產出 package，人工觸發 release；部署步驟已腳本化但需人工按鈕 |
| 自動化 | 框架1+2+3 疊加：merge 後自動觸發 pipeline → IaC 保證環境一致 → canary/blue-green 自動流量遷移 → 未達健康門檻自動 rollback，全程無人介入 |
| 自主 | 系統依業務/技術雙重約束自主決策「何時 release」（非僅「release 後自動回滾」），對應成熟度模型頂層之自我調適 pipeline（目前業界罕見，多數團隊止於「自動化」層） |

$$\text{human-gate 顯式保留建議}: \text{production release 觸發鈕（治理列）+ 高風險變更之人工核可（安全列）——即使達自動化等級，此二點仍建議保留手動錨點}$$

---

## 8. L1 落格宣告（每原子項）

| 原子項 | 落格 (p,c) | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| package（產物封裝，環境無關） | (部署, 品質) | 不落整合（整合產物尚未含環境綁定資訊） | 12207 Transition 定義「已驗證系統」為輸入，驗證完成後才 package |
| stage（環境就緒/一致性） | (部署, 紀錄) | 不落維運（stage 是一次性環境準備，非持續觀測） | IaC 環境一致性為 stage 步驟前提（框架3） |
| release（流量/版本釋出） | (部署, 治理) | 不落維運 observe（release 是有限窗口的釋出動作，非恆常迴圈） | DORA Deployment Frequency/Lead Time 直接量測此步驟 |
| rollback-ready（回滾就緒判準） | (部署, 品質) | 不落維運 respond（rollback-ready 是部署完成的必要狀態，respond 是維運對已發生事件的反應） | Progressive Delivery 之自動回滾機制錨定此步驟終點 |
| IaC（環境代碼化） | (部署, 紀錄) + 掛 σ(部署,治理) | 特化件掛格，非獨立階段 role（依§五特化件掛格律） | Terraform/Pulumi 屬技術棧，不具跨階段方法不變性 |
| canary/blue-green 分析視窗 | (部署, 品質) | 唯一落部署 release 步驟延伸，視窗結束後交維運（見§4邊界律） | Argo Rollouts/Flagger 之 analysis 為有限判定終點動作 |
| Change Failure Rate 量測 | (部署, 品質)（滯後指標源自部署決策） | 不落維運（量測對象是部署策略品質，非運行時事件） | DORA 四鍵定義：因「變更」（即 release）導致的降級佔比 |
| release management pipeline 鷹架 | (部署, 治理) | 補 ECC 弱區項，非特化件（屬部署階段之通用治理方法） | Google SRE Release Engineering 明確列為獨立實務領域 |

---

## L3 商業存活（案例/公司名/數字，抽離正文）

- DORA 報告引用「78% 企業回報透過漸進式部署技術提升發布信心」（來源：2026 產業調研摘要，未附出處機構全名，需後續查證）。
- Argo Rollouts + ArgoCD 為 Kubernetes 生態系代表性 canary/blue-green controller 組合，CNCF 生態活躍專案。
- Terraform（HashiCorp）provider 生態最廣、企業支援成熟；Pulumi 以原生語言（TS/Python/Go）+ IDE 自動完成+單元測試友善為差異化訴求；OpenTofu 為 Terraform 開源治理中立 fork。

---

$$\delta(\text{I4\_r01\_ss-research\_deploy}) = \sigma(\text{部署},\forall c) \to \{\text{DORA CD/DA}, \text{Progressive Delivery(GitOps)}, \text{IaC}\}_{Top_3} + \text{邊界律}(\neq\text{整合} \wedge \neq\text{維運}) + \text{四欄位} + \text{automation}_{4級} + L_1\text{落格宣告}_{8項}$$
