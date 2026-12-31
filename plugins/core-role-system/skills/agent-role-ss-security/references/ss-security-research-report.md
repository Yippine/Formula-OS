# I4 調研報告：安全（Security，C-role・橫切關注）

$$\text{元素} = c_{\text{安全}} \in C_4;\quad \forall p \in P_{10}:\; \sigma(p,\,\text{安全})\;\text{恆貫存在}$$

---

## 1. SkeletonConfirm（骨架/lens 確認）

$$\text{不變 lens} = \text{threat-model} \to \text{harden} \to \text{verify} \to \text{respond}$$

$$\text{本質} = \text{對抗智能對手}(\text{adversarial});\quad \text{對手函數}\;A(\cdot)\;\text{具意圖與適應性，異於隨機過程}\;R(\cdot)$$

$$\text{公理源錨點}: \text{SWEBOK v4 KA13 Software Security}\;(\text{v4 新增}) \mid \text{ISO 12207（嵌入各 Technical Process，未獨立成 process）} \mid \text{DORA Shift-Left-on-Security}(\text{Continuous Delivery 分類下}) \mid \text{Google SRE}(\text{嵌入 Release/Ops，非獨立章節})$$

$$\text{相鄰元素邊界}: \sigma(p,\text{安全}) \perp \sigma(p,\text{品質}) \perp \sigma(p,\text{紀錄}) \perp \sigma(p,\text{治理})\;(\text{同格四關注列，正交}); \quad \sigma(\text{維運},\text{安全}) \prec \sigma(\text{演進},\text{安全})\;(\text{偏序前後格})$$

**最危險混淆元素（兩項）：**

1. **品質**（C₄ 同列）——對抗隨機失效，方法族異構（見 §5 邊界律 A）。
2. **維運階段的 incident response**（P×C 交叉）——「安全事件應變」vs「一般維運應變」的分界（見 §5 邊界律 B）。

---

## 2. WebSearch 四組 Query 摘要

$$Q_1: \text{「安全骨架關鍵詞 industry standard framework」}\to \text{OWASP SAMM, NIST SSDF (SP 800-218), ISO/IEC 27034}$$
$$Q_2: \text{「threat-model/harden 動詞 best practice tooling」}\to \text{STRIDE, PASTA, LINDDUN, VAST, Attack Trees; SAST/DAST/SCA}$$
$$Q_3: \text{「安全 maturity model automation」}\to \text{OWASP DSOMM（五階段）}$$
$$Q_4: \text{「安全 vs 品質 difference」}\to \text{adversarial 主動利用} \neq \text{reliability 隨機/統計故障；量測對手意圖之機率分佈本質不同}$$

Sources:
- [Comparing NIST SSDF and OWASP SAMM](https://codific.com/comparing-nist-ssdf-and-owasp-samm/)
- [A comparison of NIST CSF 2.0 and OWASP SAMM](https://codific.com/a-comparison-of-nist-csf-and-owasp-samm/)
- [Application Security Frameworks and Standards: OWASP, NIST, ISO/IEC](https://www.wiz.io/academy/application-security/application-security-frameworks)
- [NIST SSDF References — CSRC](https://csrc.nist.gov/Projects/ssdf/references)
- [Threat Modeling Best Practices](https://www.practical-devsecops.com/threat-modeling-best-practices/)
- [10 Types of Threat Modeling Methodology](https://www.practical-devsecops.com/types-of-threat-modeling-methodology/)
- [STRIDE Threat Model — Explained](https://www.practical-devsecops.com/what-is-stride-threat-model/)
- [The Role of SAST and DAST Tools in Threat Modeling](https://blog.codacy.com/sast-and-dast-tools-in-threat-modeling)
- [Enhancing Software Supply Chain Security through STRIDE-Based Threat Modelling of CI/CD Pipelines](https://arxiv.org/html/2506.06478v1)
- [The OWASP DevSecOps Maturity Model (DSOMM)](https://www.wiz.io/academy/application-security/devsecops-maturity-model-dsomm)
- [What is the DevSecOps Maturity Model (DSOMM)?](https://spectralops.io/blog/what-is-the-devsecops-maturity-model-dsomm/)
- [Chapter 1: Building Secure and Reliable Systems (Google)](https://google.github.io/building-secure-and-reliable-systems/raw/ch01.html)
- [Adversarial Testing — Emergent Mind](https://www.emergentmind.com/topics/adversarial-testing)

---

## 3. Top₂₋₃ 實務框架清單

### m₁：OWASP SAMM（Software Assurance Maturity Model）

$$\text{核心主張}: \text{組織級成熟度自評模型，5 業務功能}(\text{Governance, Design, Implementation, Verification, Operations}) \times \text{每功能 3 實務} \times \text{成熟度 0-3}$$

- **業界存活層**：$L_2$（廣採，開源基準工具鏈廣泛引用）。
- **代表工具/流程**：SAMM 自評問卷、SAMMY 語意映射工具（與 SSDF 對照）。
- **組合可能性**：與 NIST SSDF 語意可雙向映射（見 SAMMY），常作為 SSDF 落地時的自評儀表板。

### m₂：NIST SSDF（Secure Software Development Framework, SP 800-218）

$$\text{核心主張}: \text{政府採購驅動之最小安全實務基準}(\text{Prepare Org, Protect Software, Produce Well-Secured Software, Respond to Vulnerabilities})$$

- **業界存活層**：$L_3$（標準化，美國聯邦採購強制引用，供應鏈合規硬門檻）。
- **代表工具/流程**：SBOM 產生、供應鏈簽章驗證、漏洞回應 SLA。
- **組合可能性**：可作 SAMM 的合規底線層（SSDF = MUST，SAMM = 成熟度光譜）；與 threat-model 方法（STRIDE 等）正交組合於 Protect/Produce 實務內。

### m₃：STRIDE + SAST/DAST/SCA 工具鏈（威脅建模 × 掃描自動化）

$$\text{核心主張}: \text{STRIDE}(\text{Spoofing, Tampering, Repudiation, Info-disclosure, DoS, Elevation}) \text{分類法} \xrightarrow{\text{設計期}} \text{驗證期工具化}(\text{SAST/DAST/SCA})$$

- **業界存活層**：$L_3$（STRIDE 為 Microsoft SDL 原生方法，業界事實標準；SAST/DAST/SCA 為 CI/CD 標配）。
- **代表工具/流程**：威脅建模白板/工具（設計期）→ SAST（原始碼靜態掃描）→ DAST（執行期動態掃描）→ SCA（第三方套件/供應鏈漏洞掃描）。
- **組合可能性**：STRIDE 提供 threat-model 步的分類詞彙；SAST/DAST/SCA 提供 verify 步的自動化落地；四者沿 lens 四段一一對應，非互斥可全鏈組合。

**無框架律**：三框架皆為成熟框架，不觸發。

---

## 4. ToolChoice（工具選擇律）

$$\forall m_i: \text{場景條件} = \{\text{系統型態}, \text{規模}, \text{automation 等級}\}$$

| 場景條件 | 優先序判斷樹 |
|---|---|
| 需合規採購/供應鏈交付（政府、醫療、金融） | NIST SSDF 為底線基準（MUST）→ 疊 SAMM 做成熟度光譜規劃 |
| 組織欲自評/漸進提升安全治理 | SAMM 五功能自評 → 依分數選 wave（Governance 先於 Implementation） |
| 單一系統/專案落地威脅建模 | STRIDE（設計期）→ 依系統型態選 SAST（語言相依）/DAST（執行期黑箱）/SCA（依賴樹） |
| CI/CD 已具 automation 基礎 | 優先接 DSOMM（見 §7）分級落地 SAST/SCA gate → 逐步加 DAST/供應鏈簽章 |
| 分散式/多節點系統 | STRIDE 擴充至 CI/CD pipeline 元件間信任邊界（非僅應用層資料流） |

$$\text{組合律}: \text{SSDF}(\text{合規底線}) \perp \text{SAMM}(\text{成熟度光譜}) \perp \text{STRIDE+SAST/DAST/SCA}(\text{方法+工具落地層}) \Rightarrow \text{三者非互斥，可疊加：SSDF 定門檻、SAMM 定路徑、STRIDE 鏈定執行}$$

---

## 5. BoundaryLaw（跨元素 MECE 邊界律）

### 邊界律 A：安全 vs 品質（C₄ 同列，最危險混淆①）

$$\text{混淆場景}: \text{「測試涵蓋率提升／缺陷密度下降」像 } \sigma(p,\text{品質}) \text{ 但實為 } \sigma(p,\text{安全}) \text{ 之誤判}$$

**操作定義層判別：**

$$\text{品質 lens}: \text{define-criteria} \to \text{review/test} \to \text{measure} \to \text{improve};\quad \text{對手模型} = R(\cdot)\;(\text{隨機/無意圖})$$

$$\text{安全 lens}: \text{threat-model} \to \text{harden} \to \text{verify} \to \text{respond};\quad \text{對手模型} = A(\cdot)\;(\text{有意圖、會適應防禦動作})$$

$$\text{判別準則}: \text{若失效模式服從統計分佈}(\text{機率獨立於防禦者行為}) \to \text{品質}；\text{若失效模式由主動探索/利用弱點驅動}(\text{防禦動作會改變攻擊者下一步}) \to \text{安全}$$

**方法族異構的憲法理由（C₄ 不併）**：品質方法族核心是「量測—改善」回饋迴圈（統計品管思路，假設失效獨立同分佈）；安全方法族核心是「建模—強化—驗證—應變」對抗迴圈（賽局思路，假設對手會針對防禦者已知的弱點調整策略）。兩者測試方法表面相似（皆用「測試」一詞），但 SAST/DAST 本質是**模擬攻擊者視角**探索最壞情況路徑，而非品質測試的**統計抽樣覆蓋**；此為方法論根本異構，禁止合併為單一 C-role（system-sphere-contract §二已明定）。

$$\text{MECE 驗證}: \sigma(p,\text{安全}) \cap \sigma(p,\text{品質}) = \varnothing\;(\text{同一動作依對手模型二選一分類，無交集})$$

### 邊界律 B：安全事件應變 vs 一般維運應變（P×C 交叉，最危險混淆②）

$$\text{混淆場景}: \text{「維運階段的 incident response」像 } \sigma(\text{維運},\text{治理/紀錄}) \text{ 但實為 } \sigma(\text{維運},\text{安全}) \text{ 之誤判（或反之）}$$

**操作定義層判別：**

$$\text{一般維運應變}(\sigma(\text{維運}, \text{治理})): \text{觸發源} = \text{隨機故障}(\text{硬體/負載/程式缺陷}); \text{lens} = \text{measure} \to \text{assess} \to \text{decide} \to \text{correct}$$

$$\text{安全事件應變}(\sigma(\text{維運}, \text{安全})): \text{觸發源} = \text{對抗行為}(\text{入侵/資料外洩/惡意利用}); \text{lens} = \text{respond}(\text{= threat-model→harden→verify→respond 之末段})$$

$$\text{判別準則}: \text{根因是否存在意圖性利用}(\text{IOC/攻擊路徑可歸因}) \to \text{是則安全事件應變（歸 respond 步）；否（純隨機/容量/邏輯缺陷)} \to \text{一般維運應變（歸治理格）}$$

**灰區處理**：初始告警未知根因時，維運觀測（`維運×治理` 的 observe 步）先行；一旦鑑識確認對抗性根因，立即轉移責任格至 `維運×安全`（respond 步），不可事後回溯改標；此轉移本身即安全 lens 之 respond 步具身，非新增格。

$$\text{MECE 驗證}: \sigma(\text{維運},\text{安全}) \cap \sigma(\text{維運},\text{治理}) = \varnothing\;(\text{以根因意圖性為判別軸，事件生命週期內狀態轉移非交集})$$

---

## 6. Compose（偏序組合分析）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \sigma(\text{需求},\text{安全})(\text{安全需求擷取}) \to \sigma(\text{架構},\text{安全})(\text{威脅建模於架構決策}) \to \sigma(\text{設計},\text{安全})(\text{介面/資料安全設計}) \to \sigma(\text{實作},\text{安全})(\text{安全編碼}) \to \sigma(\text{驗證},\text{安全})(\text{SAST/DAST/滲透測試})$$

$$\downarrow\text{後續格（產物流向）}: \sigma(\text{部署},\text{安全})(\text{供應鏈簽章/SBOM 校驗}) \to \sigma(\text{維運},\text{安全})(\text{監控/respond}) \to \sigma(\text{演進},\text{安全})(\text{postmortem 驅動 harden 升級})$$

$$\text{回饋弧}: \sigma(\text{維運},\text{安全}) \xrightarrow{\text{postmortem}} \sigma(\text{需求},\text{安全})\;(\text{新威脅情資回饋安全需求}) \;\lor\; \sigma(\text{架構},\text{安全})\;(\text{結構性弱點回饋架構決策})$$

$$\text{孤立使用之局部優化風險}: \text{僅在驗證期加 SAST/DAST（單格 harden）}\not\Rightarrow\text{系統安全}；\text{因 threat-model 步缺席於需求/架構期，掃描工具只能查已知模式，無法補結構性設計缺陷（如信任邊界誤置）}$$

---

## 7. 四欄位草案（for SS role SKILL.md：agent-role-ss-c-security）

$$\begin{pmatrix}
\text{Diagnose} & \text{陷阱1：僅在驗證期補掃描工具，跳過需求/架構期 threat-model（見 §6 孤立風險）} \\
 & \text{陷阱2：誤把安全測試等同品質測試，套用統計覆蓋率邏輯（見 §5 邊界律 A）} \\
 & \text{陷阱3：維運告警未鑑識根因即分類，導致跨格誤歸（見 §5 邊界律 B）} \\
 & \text{陷阱4：seam 越界——把純技術棧漏洞資料庫（CVE 清單）當作 SS 核心 role 內容而非特化件掛格} \\[4pt]
\text{Terminate} & \text{成功判準：threat-model→harden→verify→respond 四步在目標格皆有具體產物（CFDS 任一類）} \\
 & \text{MaxIter：3 輪威脅建模無法收斂 → 標記為工程創新任務（無框架律），不中止} \\
 & \text{FuzzyDeliver：使用者明示可交付（如「威脅清單先這樣，之後補」）} \\[4pt]
\text{Compose} & \text{偏序前：需求/架構期安全需求與威脅模型必須存在（PhaseReady-Gate）} \\
 & \text{偏序後：部署/維運期產物承接（SBOM、監控規則）不可斷鏈} \\
 & \text{ME 警戒：勿與品質格（同列）混算指標；勿與維運×治理格（交叉）混歸事件} \\[4pt]
\text{SESE} & \text{Simple：lens 四步固定，不因系統型態增減步驟} \\
 & \text{Effective：respond 步須可追溯至具體 threat-model 項（可歸因） } \\
 & \text{Systematic：STRIDE/SSDF/SAMM 三源疊加而非各自孤立套用} \\
 & \text{Exhaustive：$P_{10}$ 十階段皆需至少一次安全 lens 掃描，不可只做驗證期}
\end{pmatrix}$$

---

## 8. automation 等級標定

$$\forall \sigma(p,\text{安全}) \mapsto \{\text{手動} \prec \text{輔助} \prec \text{自動化} \prec \text{自主}\}$$

| 格段 | 現況主流等級 | 依據 |
|---|---|---|
| threat-model（需求/架構期） | 手動-輔助 | STRIDE 建模仍以人工設計會議為主，工具僅輔助結構化記錄 |
| harden（設計/實作期） | 輔助-自動化 | Secure coding lint/rule pack 可自動化，架構級 hardening 仍需人工決策 |
| verify（驗證期） | 自動化 | SAST/DAST/SCA 為 CI/CD 標配自動掃描，DSOMM 五階段模型明確以此為主軸 |
| respond（維運期） | 輔助-自動化 | 告警自動觸發，根因鑑識與最終應變決策仍需 human-gate（不可全自主） |

$$\text{human-gate 保留點}: \text{respond 步之最終應變決策（如是否對外揭露、是否停機）恆為手動錨點，不因 automation 等級提升而移除}$$

$$\text{DSOMM 五階段}(\text{Initial}\to\text{Managed}\to\text{Defined}\to\text{Automated}\to\text{Optimized})\;\text{可作為此元素 automation 屬性的外部成熟度量尺}$$

---

## L1 落格宣告義務（每原子項）

| 原子項 | 落格 $(p,c)$ | 唯一性斷言 | 依據 |
|---|---|---|---|
| OWASP SAMM | $(\forall p, \text{安全})$ | 唯一：安全格橫切治理型框架，不重疊品質/紀錄/治理格 | §2 骨架 lens = threat-model...respond，SAMM 五功能對應此四步之組織化 |
| NIST SSDF | $(\forall p, \text{安全})$ | 唯一：合規底線層，供應鏈/採購場景不可被 SAMM 替代 | SP 800-218 四功能對應 Prepare/Protect/Produce/Respond，與 lens 四步同構 |
| STRIDE | $(\text{需求},\text{安全}) \sim (\text{架構},\text{安全})$ | 唯一：threat-model 步的分類詞彙，非驗證期工具 | Microsoft SDL 原生方法，設計期產物為威脅清單 |
| SAST | $(\text{實作},\text{安全}) \sim (\text{驗證},\text{安全})$ | 唯一：原始碼靜態掃描，不可與 DAST 合併（靜態 vs 動態對手模擬層次不同） | verify 步落地工具，CI/CD 標配 |
| DAST | $(\text{驗證},\text{安全})$ | 唯一：執行期黑箱模擬，補 SAST 之靜態盲區 | 同上 |
| SCA | $(\text{實作},\text{安全}) \sim (\text{部署},\text{安全})$ | 唯一：第三方依賴/供應鏈漏洞掃描，非自研程式碼掃描 | 供應鏈安全獨立關注面 |
| 安全事件應變（respond） | $(\text{維運},\text{安全})$ | 唯一：以根因意圖性與一般維運應變（治理格）互斥 | §5 邊界律 B 操作定義判別 |
| DSOMM 五階段 | $(\forall p, \text{安全})$ | 唯一：automation 屬性外部量尺，非新增框架而是既有三框架落地深度的度量 | §7 automation 標定 |

---

$$\delta(\text{I4\_r01\_ss-research\_security}) = c_{\text{安全}}(\text{threat-model}\to\text{harden}\to\text{verify}\to\text{respond}) \xrightarrow{\text{adversarial}} \text{Top}_3(\text{SAMM}, \text{SSDF}, \text{STRIDE+SAST/DAST/SCA}) \to \text{ToolChoice} \to \text{Boundary}(\text{品質異構} \perp \text{維運respond歸因}) \to \text{Compose}_{\text{偏序}} \to \text{四欄位} \to \text{automation}(\text{DSOMM}) + L_1$$
