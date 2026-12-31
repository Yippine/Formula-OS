# I4 r01 — SS 工程實務調研：品質（C-role・橫切關注）

$$\sigma(\forall p,\;\text{品質}) = \text{define-criteria} \to \text{review/test} \to \text{measure} \to \text{improve}\quad\text{本質}=\text{對抗隨機失效}$$

---

## 1. 骨架確認（SkeletonConfirm）

$$\text{目標元素} = c_{\text{品質}}\in C_4,\;\text{lens 恆貫十階段}\;\forall p\in P_{10}$$

$$\text{公理源錨點}: \begin{cases}
\text{SWEBOK v4 KA12} & \text{Software Quality — 品質保證、品質模型、量測、持續改善} \\
\text{ISO 12207 §2.2/2.3} & \text{Quality Management（組織級）} + \text{Quality Assurance（技術管理級・獨立確保）} \\
\text{DORA} & \text{Change Failure Rate + 測試自動化 = 品質 lens 的交付端量化代理} \\
\text{Google SRE} & \text{SLI/SLO/Error Budget = 品質 lens 的維運端量化代理}
\end{cases}$$

$$\text{相鄰元素邊界}: \text{同格四關注列}\{\text{品質},\text{安全},\text{紀錄},\text{治理}\} \mid \text{偏序前置格=驗證階段的 design-tests}$$

$$\text{最危險混淆元素}: \boxed{①\;\sigma(\forall p,\text{安全}) \quad ②\;\sigma(\text{驗證},\forall c)}$$

---

## 2. Top 2-3 實務框架

### F1：ISO/IEC 25010:2023（SQuaRE 產品品質模型）
$$\text{核心主張} = \text{九大品質特性}(\text{functional suitability, performance efficiency, compatibility, interaction capability, reliability, security-attr, maintainability, flexibility, safety}) \to \text{可測量子特性}$$
- 業界存活層：$L_3$（標準化，ISO 官方 + 衍生 SQuaRE 家族 25012-25024）
- 代表工具/流程：品質模型 → 驗收準則 → 測試計畫的來源詞彙表；非工具本身
- 組合可能性：與 F2（quality gate 工具鏈）互補——F1 定義「量什麼」，F2 定義「怎麼卡關」
- 2023 修訂新增 safety 為獨立特性、usability→interaction capability、portability→flexibility（顯示品質特性隨系統型態演化，但骨架 define→measure 不變）

### F2：Quality Gate 工具鏈（SonarQube/Qodana/CI 整合模式）
$$\text{核心主張} = \text{閾值化準則}(\text{複雜度},\text{重複率},\text{覆蓋率},\text{新增債務}) \to \text{CI pipeline 卡關} \to \text{PR 阻斷/放行}$$
- 業界存活層：$L_2$（廣採，SonarQube/CodeQL/ESLint/Checkstyle 為代表性工具生態）
- 代表工具/流程：SonarQube quality gate、AI code review（1-3分鐘）+ SAST（3-5分鐘）並行於 PR 階段
- 組合可能性：quality gate = define-criteria→measure 兩段的自動化具身；review/test 段需搭配 F3 分級

### F3：TMMi（Test Maturity Model Integration）
$$\text{核心主張} = \text{五階成熟度}(\text{Initial}\to\text{Managed}\to\text{Defined}\to\text{Measured}\to\text{Optimization}) \to \text{組織測試能力分級}$$
- 業界存活層：$L_2/L_3$ 之間（TMMi Foundation 標準化，但採用度不如 CMMI 本體）
- 代表工具/流程：測試計畫/設計/執行/自動化/量測五構面逐級成熟
- 組合可能性：作為 automation 等級標定（本報告 §7）的組織級對照表；不與 F1/F2 競爭，而是「品質 lens 執行成熟度」的量尺

$$\text{無框架律檢查}: \exists\;\text{三個成熟框架，未觸發（}\sim\!\exists\;\text{成熟框架}\to\text{工程創新任務）}$$

---

## 3. 工具選擇律（ToolChoice）

$$\text{判斷樹} = \begin{cases}
\text{系統型態} = \text{Web/SaaS} & \to \text{高頻 CI quality gate（F2）+ 契約/回歸測試自動化} \\
\text{系統型態} = \text{嵌入式/IoT} & \to \text{驗證權重前移，靜態分析 + MISRA 類規則優先於動態覆蓋率} \\
\text{系統型態} = \text{ML 系統} & \to \text{CFDS 之 D 放大：資料品質準則（漂移/標註一致性）並行於代碼品質準則} \\
\text{規模} = \text{個人/小團隊} & \to \text{輕量 linter + 人工 review，暫緩 F1 全九特性建模} \\
\text{規模} = \text{組織/多團隊} & \to \text{F1 全量作準則詞彙 + F3 定位當前成熟度 + F2 落地執行}
\end{cases}$$

$$\text{組合律}: \text{F1（準則語意）} \circ \text{F2（執行機制）} \circ \text{F3（成熟度校準）} = \text{三者正交，非互斥選一}$$

$$\text{automation 等級判斷}: \text{手動 review} \prec \text{linter/formatter 輔助} \prec \text{quality gate 自動阻斷} \prec \text{AI review 自主分級+可信度路由（不確定才升人審）}$$

---

## 4. 跨元素 MECE 邊界律

### 4.1 品質 vs 安全
$$\text{混淆場景} = \text{「SAST 掃描像 } \sigma(\forall p,\text{安全}) \text{ 但常被歸類為品質工具」}$$
$$\text{操作定義層判別}: \text{對抗對象}(\text{隨機失效，機率分布可窮舉} \mid \text{智能對手，主動規避/適應防禦})$$
$$\text{一句依據}: \text{「quality 測試回答 Yes/No（穩不穩定），security 測試回答 It depends（視攻擊者能力而定）」——quality code 可以不 secure，但 secure code 必為 quality code（單向蘊含，非對稱，證明二者非同一集合）}$$
$$\text{MECE 驗證}: \sigma(\forall p,\text{品質}) \cap \sigma(\forall p,\text{安全}) = \varnothing\;\text{於方法族層（review/test vs threat-model/harden 異構）；交集僅見於物理工具重疊（SAST 掃兩類規則），非 lens 本身重疊}$$

### 4.2 品質 vs 驗證階段
$$\text{混淆場景} = \text{「驗證階段的 design-tests→execute→coverage→judge 像品質 lens 本體」}$$
$$\text{操作定義層判別}: \text{驗證} = P_{10}\;\text{中單一有向階段（時間點事件，一次性 build-it-right 判準）}\;\neq\;\text{品質} = C_4\;\text{中恆貫全階段的橫切能力（define→review/test→measure→improve 迴圈於每一格重演）}$$
$$\text{一句依據}: \text{「define-criteria 發生於需求格，improve 迴圈跨越演進格，若品質=驗證則此二者無處安放」——品質 lens 在驗證格的具身只是 review/test 動作最密集之處，非其定義域邊界}$$
$$\text{MECE 驗證}: \sigma(\text{驗證},c) \;\forall c \in C_4\;\text{仍分裂為四格（驗證×品質、驗證×安全、驗證×紀錄、驗證×治理），驗證階段本身不等於任一 } c$$

---

## 5. 偏序組合分析（Compose）

$$\uparrow\text{前置格依賴}: \sigma(\text{需求},\text{品質})_{\text{define-criteria 起點}} \to \sigma(\text{架構},\text{品質}) \to \sigma(\text{設計},\text{品質}) \to \cdots\;\text{（define-criteria 必須在需求格首次落地，否則後續 review/test 無準則可依）}$$

$$\downarrow\text{後續格產物流向}: \sigma(p,\text{品質}) \to \sigma(p+1,\text{品質})_{\text{準則繼承}}\quad;\quad\sigma(\text{維運},\text{品質})_{\text{SLI/SLO 觀測}} \to \sigma(\text{演進},\text{品質})_{\text{improve}}$$

$$\text{回饋弧}: \sigma(\text{維運},\text{品質}) \xrightarrow{\text{postmortem/incident}} \sigma(\text{需求},\text{品質})\quad(\text{符合 §一表回饋弧律：監控→演進、postmortem→需求})$$

$$\text{孤立使用之局部優化風險}: \text{若僅在}\sigma(\text{實作},\text{品質})\text{（單元測試覆蓋率）局部優化，}\underbrace{\text{measure→improve 迴圈斷鏈於格邊界}}_{\text{coverage 高≠系統品質高}}\text{；DORA Change Failure Rate 證明品質量測須貫穿部署後才閉環，孤立於實作格 = 假陽性風險}$$

---

## 6. 四欄位草案（for agent-role-ss-quality SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{define-criteria 缺席→review 無據可依};\;\text{誤用 F2 閾值當終局判準（局部優化風險，見§5）};\;\text{與安全 lens 方法族混併（seam 越界）};\;\text{把驗證階段等同品質本身（見§4.2）}\} \\
\text{Terminate} & \{\text{成功: 準則明示+量測數據可追溯+improve 迴圈至少一輪落地};\;\text{MaxIter: 3 輪閾值調整未收斂→升級人審};\;\text{FuzzyDeliver: 使用者確認準則已足夠精確}\} \\
\text{Compose} & \{\uparrow\text{需求格 define-criteria 起點};\;\downarrow\text{全階段繼承+維運回饋弧至需求};\;\text{ME 警戒: 禁與安全 lens 共用威脅建模方法} \} \\
\text{SESE} & \{\text{Simple: 準則語言人類可讀（F1 詞彙表）};\;\text{Effective: quality gate 實際阻斷率可測（F2）};\;\text{Systematic: TMMi 成熟度可分級（F3）};\;\text{Exhaustive: 四回饋弧全覆蓋（需求/維運/演進）}\}
\end{pmatrix}$$

---

## 7. Automation 等級標定

$$\sigma(p,\text{品質})\;\text{automation 屬性} = \begin{cases}
\text{手動} & \text{人工 code review、探索式測試（human-gate 顯式保留於高風險變更）} \\
\text{輔助} & \text{linter/formatter 提示、IDE 內建靜態分析（開發者仍決策是否採納）} \\
\text{自動化} & \text{CI quality gate 自動阻斷（SonarQube/CodeQL）、覆蓋率門檻強制、TMMi Level 3-4 對應} \\
\text{自主} & \text{AI code review 自主分級+可信度路由、TMMi Level 5 Optimization、僅不確定案例升人審}
\end{cases}$$

$$\text{TMMi 對照}: \text{Level 1-2（Initial/Managed）}\approx\text{手動};\;\text{Level 3（Defined）}\approx\text{輔助};\;\text{Level 4（Measured）}\approx\text{自動化};\;\text{Level 5（Optimization）}\approx\text{自主}$$

---

## 8. L1 落格宣告

| 原子項 | 落格 $\sigma(p,c)$ | 唯一性斷言 | 依據 |
|---|---|---|---|
| define-criteria | $\sigma(\forall p,\text{品質})$ 起手式 | 唯一落於品質 lens 首動作，不與安全 threat-model 混同 | SWEBOK KA12「品質模型」為準則來源 |
| review/test | $\sigma(\forall p,\text{品質})$ 第二動作 | 與驗證階段（$P_{10}$ 單一格）正交，非同一物 | ISO 12207 QA 為「獨立確保」而非階段本身 |
| measure | $\sigma(\forall p,\text{品質})$ 第三動作 | 與治理 lens 的 measure→assess 不同：品質 measure 對象=產物缺陷率，治理 measure 對象=管制指標 | DORA Change Failure Rate / SRE SLI 為品質量測代理 |
| improve | $\sigma(\forall p,\text{品質})$ 收尾動作，經回饋弧接回需求格 | 唯一透過 postmortem 弧回流，不與演進階段的 assess→refactor 混同（演進階段動作骨架含更廣的架構級變更） | SS 契約 §一表回饋弧律：postmortem→需求 |
| ISO 25010 九特性 | 特化件掛 $\sigma(\forall p,\text{品質})$ 準則層，非核心 role | 準則詞彙不具維度不變性演化史（2023 版增刪特性），故非公理骨架本體 | SS 契約 §五特化件掛格律 |
| Quality Gate（F2） | $\sigma(\text{實作}/\text{整合}/\text{驗證},\text{品質})$ 的 automation 具身 | 屬「做的深度」屬性，不新增階段或關注軸 | SS 契約 §三 automation 格屬性 |
| TMMi | 跨格量尺，非落於單一 $\sigma(p,c)$，用於 §7 automation 標定 | 唯一角色=成熟度校準，不與 F1/F2 競爭準則或執行權 | 本報告 §2 F3 業界存活層判定 |
| 品質 vs 安全邊界 | 橫切列對立關係，非格 | 對抗對象異構（隨機失效 vs 智能對手）保證 MECE | §4.1 一句依據 |
| 品質 vs 驗證階段邊界 | 軸對立關係（$C_4$ vs $P_{10}$），非格 | 品質 lens 恆貫十階段，驗證僅其中一次密集具身 | §4.2 一句依據 |

---

$$\delta(\text{I4\_r01\_quality}) = \sigma(\forall p,\text{品質}) \to \{F_1(\text{ISO 25010}), F_2(\text{quality gate}), F_3(\text{TMMi})\} \to \text{ToolChoice}_{\text{場景樹}} \to \text{Boundary}(\neq\text{安全} \wedge \neq\text{驗證階段}) \to \text{Compose}_{\text{回饋弧=維運}\to\text{需求}} \to \text{四欄位} + L_1\text{全項落格}$$
