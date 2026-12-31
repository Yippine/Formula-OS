# I4 r01 — SS 調研報告：驗證（Verification，建成期末階段）

$$\text{Role} = \text{agent-role-ss-research} \quad \text{目標元素} = p=\text{驗證}（\forall c \in C_4\;\text{恆貫}）$$

---

## 1. 骨架確認（SkeletonConfirm）

$$\sigma(\text{驗證}, \forall c) : \text{design-tests} \to \text{execute} \to \text{coverage} \to \text{judge}\quad(\text{V\&V 複合}: \text{Verification}=\text{build it right} \perp \text{Validation}=\text{build the right thing})$$

$$\text{偏序鄰接}: \underbrace{\text{整合}}_{\text{assemble→contract-test→incremental}} \xrightarrow{\uparrow\text{前置}} \boxed{\text{驗證}} \xrightarrow{\downarrow\text{後續}} \underbrace{\text{部署}}_{\text{package→stage→release→rollback-ready}}$$

$$\text{同格四關注列}(\text{驗證}, c): c=\text{品質}\to\text{此格為 lens 之階段性收斂點}\mid c=\text{安全}\to\text{security testing}\mid c=\text{紀錄}\to\text{測試報告/coverage 留痕}\mid c=\text{治理}\to\text{測試投入/風險量測}$$

$$\text{最危險混淆元素（3 項，見 §5）}: \{\text{品質 lens 恆貫} \leftrightarrow \text{驗證階段一次性判定},\;(\text{維運},\text{品質}) \leftrightarrow (\text{驗證},*),\;\text{整合 contract-test} \leftrightarrow \text{驗證}\}$$

$$\text{公理源錨點}: \text{ISO/IEC/IEEE 12207 Technical Processes}(\text{Verification} \neq \text{Validation，兩獨立 process}) \mid \text{ISO/IEC/IEEE 29119-2}(\text{Test Processes}) \mid \text{SWEBOK v4 KA5 Software Testing}$$

---

## 2. Top 2-3 實務框架（含存活層）

$$m_1 = \text{ISO/IEC/IEEE 29119}\;\{起源: \text{國際標準體系，取代零散國家標準}; \;存活層: L_3(\text{標準化，五部曲 concepts/process/documentation/technique/keyword-driven}); \;代表工具: \text{組織級測試流程模板+風險基準測試(RBT)}; \;組合可能性: \text{與 ISTQB 證照體系互為 SSOT}\}$$

$$m_2 = \text{Test Pyramid}\;\{起源: \text{Cohn 分層測試策略（unit⊂integration⊂E2E，成本/速度倒三角）}; \;存活層: L_2(\text{業界廣採，非正式標準但近乎共識}); \;代表工具: \text{unit(Jest/pytest)+integration+E2E(Playwright/Cypress)}; \;組合可能性: \text{分層對應 automation 屬性梯度，天然嵌入 CI/CD}\}$$

$$m_3 = \text{Agentic/AI-Augmented Testing}\;\{起源: \text{2025-2026 LLM agent 自主設計/執行/自癒測試趨勢}; \;存活層: L_2(\text{快速廣採中，尚未標準化}); \;代表工具: \text{self-healing selector、AI 探索式測試、動態測試選擇}; \;組合可能性: \text{疊加於 Pyramid 之上（人寫金字塔骨架＋agent 填補/維護廣覆蓋層），非取代}\}$$

$$\text{無框架律}: \text{不觸發}（\exists\;\text{成熟且交叉驗證框架，standards+practice+emerging automation 三層皆有覆蓋)}$$

---

## 3. 工具選擇律（ToolChoice）

$$\text{判斷樹} = \begin{cases}
\text{系統型態=Web/SaaS} \to \text{Pyramid 標準三層} + \text{E2E(Playwright)高頻於 CI} \\
\text{系統型態=嵌入式/難熱修} \to \text{驗證權重前移（design-tests 早於典型時序）}, \text{coverage 門檻上調} \\
\text{系統型態=分散式/多節點} \to \text{integration 層加重} + \text{contract-test 承接自整合階段之產物驗證} \\
\text{系統型態=ML/agent 系統} \to \text{eval/benchmark 取代部分傳統測試，coverage 定義需擴充至行為/輸出分布} \\
\text{automation 現況=手動/輔助} \to \text{優先建 design-tests 規格化（29119 Part 3 文件範本）} \\
\text{automation 現況=自動化/自主} \to \text{優先引入 agentic testing（self-healing + 動態選擇）降維護成本}
\end{cases}$$

$$\text{組合律}: \text{三框架非互斥}: 29119(\text{治理骨架，what/how 定義}) \circ \text{Pyramid}(\text{execute 層次結構}) \circ \text{Agentic}(\text{execute+judge 之自動化深度加速器})$$

---

## 4. 邊界律（BoundaryLaw）— MECE 跨元素判別

### 4.1 品質關注（lens 恆貫）vs 驗證（階段一次性判定）

$$\sigma(\text{驗證}, \text{品質}) = \text{define-criteria}(\text{測試計畫/準則}) \to \text{review/test}(\text{execute}) \to \text{measure}(\text{coverage}) \to \text{improve}(\text{judge 後回饋})$$

$$\text{操作定義判別}: \text{品質 lens} = \forall p,\;\text{持續掛載的方法論（貫穿需求→退役十階段皆有品質活動）}；\text{驗證} = \text{建成期單一階段，動作骨架為固定四步而非「隨時可插入」}$$

$$\text{判別句式}: \text{「此動作像 } \sigma(*, \text{品質}) \text{ 但實為 } \sigma(\text{驗證}, *) \text{，因為} \text{它是「建成後、部署前」的一次性收斂判定（design-tests→judge 有明確終點），而非跨階段常駐的 review/test 循環」}$$

$$\text{MECE 驗證}: \sigma(\text{驗證}, \text{品質}) \cap \sigma(\text{需求}, \text{品質}) = \varnothing（\text{同為品質 lens 但錨於不同 } p，\text{骨架各自展開不重疊})$$

### 4.2 (維運, 品質) vs (驗證, *)

$$\sigma(\text{維運}, \text{品質}) = \text{observe}(\text{生產監控}) \to \text{respond} \to \text{restore} \to \text{learn}\quad\text{— 生產中觀測\,+\,根因學習（reactive，資料源=真實流量）}$$

$$\sigma(\text{驗證}, *) = \text{design-tests} \to \text{execute} \to \text{coverage} \to \text{judge}\quad\text{— 交付前主動建構測試場景（proactive，資料源=設計/模擬）}$$

$$\text{判別句式}: \text{「此動作像 } \sigma(\text{維運},\text{品質}) \text{ 但實為 } \sigma(\text{驗證},*) \text{，因為判定時點在「部署前」而非「生產中」，且觸發源是計畫性測試設計而非真實事故觀測」}$$

$$\text{MECE 驗證}: \text{驗證失敗} \to \text{judge 拒絕} \to \text{回饋設計/實作}；\text{維運失敗} \to \text{learn} \to \text{回饋弧至演進/需求；兩者觸發時序與資料源不重疊}$$

### 4.3 整合階段的 contract-test vs 驗證

$$\sigma(\text{整合}, *) = \text{assemble} \to \text{contract-test} \to \text{incremental}\quad\text{— 元件組裝正確性（介面契約是否吻合，範圍=元件間）}$$

$$\sigma(\text{驗證}, *) = \text{design-tests} \to \text{execute} \to \text{coverage} \to \text{judge}\quad\text{— 已組裝完整系統之 V\&V（範圍=系統整體，含系統對需求/使用者情境的雙重判定）}$$

$$\text{判別句式}: \text{「此動作像 } \sigma(\text{驗證},*) \text{ 但實為 } \sigma(\text{整合},*) \text{，因為它是「元件裝配過程中」的局部契約檢查，不含 coverage 統計與 judge 之系統級交付判定」}$$

$$\text{MECE 驗證}: \text{contract-test} \subset \text{整合.assemble 迴圈的即時反饋}；\text{驗證.design-tests} \not\subset \text{整合}（\text{前者輸入=系統，後者輸入=元件對});\;\sigma(\text{整合},*) \cap \sigma(\text{驗證},*) = \varnothing（\text{偏序上整合完成 = 驗證 PhaseReady-Gate 前提，非同格})$$

---

## 5. 偏序組合分析（Compose・SS 特有）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \sigma(\text{整合}, *)\;\text{完成}(\text{assemble+incremental 收斂}) \Rightarrow \text{驗證.design-tests 方可啟動（否則測試對象未完整組裝，coverage 無意義基準）}$$

$$\downarrow\text{後續格（產物流向）}: \sigma(\text{驗證}, *).\text{judge}=\text{通過} \Rightarrow \sigma(\text{部署}, *).\text{package}\;\text{可啟動}；\text{judge}=\text{拒絕} \Rightarrow \text{回饋弧至} \sigma(\text{設計}\mid\text{實作}, *)$$

$$C_4\text{ 恆貫四列}(\text{驗證行}): (\text{驗證},\text{品質})=\text{測試準則/覆蓋率} \mid (\text{驗證},\text{安全})=\text{security testing（滲透/漏掃）} \mid (\text{驗證},\text{紀錄})=\text{測試報告版本化} \mid (\text{驗證},\text{治理})=\text{測試投入產出量測}$$

$$\text{回饋弧}: \text{驗證} \to \text{postmortem 型回饋至需求/設計（非維運監控回饋，時序不同：驗證回饋=交付前阻斷，維運回饋=交付後學習）}$$

$$\text{孤立使用之局部優化風險}: \text{若 } \sigma(\text{驗證},*) \text{ 脫離} \uparrow\text{整合前置直接對未組裝元件跑測試} \to \text{coverage 數字虛高但系統級缺陷未被捕捉}；\text{若脫離} \downarrow\text{部署銜接（judge 通過但無 rollback-ready 準備）} \to \text{驗證產物無法轉化為部署信心，V\&V 淪為形式主義}$$

---

## 6. 四欄位草案（for agent-role-ss-verify SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \text{過淺: 只做 execute 缺 design-tests 前置規格化（跳過 29119 Part 3 文件化）} \\
 & \text{跑偏: 誤把 contract-test（整合階段產物）當作驗證階段主體，重複做功而未做系統級 V\&V} \\
 & \text{誤用框架: 對嵌入式/難熱修系統套用 Web 高頻迭代式 Pyramid，未前移驗證權重} \\
 & \text{seam 越界: 將驗證失敗根因分析寫成維運 postmortem 格式（(維運,品質) 混入）} \\
\hline
\text{Terminate} & \text{成功判準: judge 產出明確通過/拒絕裁定 + coverage 量測留痕 + 回饋弧（若拒絕）已寫入對應階段} \\
 & \text{MaxIter: 3 輪 design-tests↔judge 循環未收斂 → 升級人工裁決（非無限迭代）} \\
 & \text{FuzzyDeliver: 使用者/PO 明示「可交付」時終止，即便 coverage 未達理論 100\%} \\
\hline
\text{Compose} & \text{偏序前: 必先確認整合完成（assemble+incremental 收斂），否則 ABORT} \\
 & \text{偏序後: judge 通過 → 直接餵入部署.package；judge 拒絕 → 回饋弧非維運通道} \\
 & \text{ME 警戒: 勿與 (維運,品質) 觀測混淆；勿吸收整合階段 contract-test 為己有} \\
\hline
\text{SESE} & \text{Simple: 四步骨架不可再分（design-tests→execute→coverage→judge 為最小不可約單位）} \\
 & \text{Effective: judge 產生可執行的通過/拒絕二元裁決，非模糊描述} \\
 & \text{Systematic: 29119 提供組織級可重複流程，非 ad-hoc 測試} \\
 & \text{Exhaustive: C\_4 四列（品質/安全/紀錄/治理）於驗證格皆需覆蓋，不可只做品質單列}
\end{pmatrix}$$

---

## 7. Automation 等級標定

$$\sigma(\text{驗證}, \text{品質}).\text{automation} \mapsto \{\text{手動}(\text{探索式測試/UAT}) \prec \text{輔助}(\text{IDE 測試產生器/coverage 報告自動彙整}) \prec \text{自動化}(\text{CI 中 Pyramid 三層全跑}) \prec \text{自主}(\text{agentic testing: 自主設計+執行+自癒+動態選擇})\}$$

$$\text{2026 現況判讀}: \text{業界主流落在「自動化」與「自主」之間的過渡帶；hybrid pattern = agentic 承擔廣覆蓋/探索式/維護密集迴歸，scripted 承擔合規關鍵/效能關鍵測試（human-gate 顯式保留於後者）}$$

$$\text{human-gate 錨點}: \text{judge 步驟之最終「可交付」裁決，即便 execute/coverage 已全自主化，judge 之高風險場景仍建議保留人工複核（結構性 Gate，非語言 MUST）}$$

---

## 8. L1 落格宣告（每原子項）

| 原子項 | (p,c) | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| design-tests | (驗證, 品質\|安全) | 唯一落於驗證骨架首步 | 29119 Part 3 測試文件化 + ISO 12207 Verification process 前置設計 |
| execute | (驗證, 品質\|安全) | 唯一落於驗證骨架次步，不與整合.assemble 重疊 | Test Pyramid 執行分層對應此步 |
| coverage | (驗證, 品質\|治理) | 唯一落於驗證骨架第三步，區別於維運.observe（前者計畫性量測，後者生產觀測） | ISO 12207 Measurement process 交叉引用 |
| judge | (驗證, 治理) | 唯一落於驗證骨架終步，產出偏序後續格(部署)之 Gate 條件 | V\&V 定義本身即以判定收斂（build it right/build the right thing） |
| contract-test | (整合, 品質) | 不落驗證格，屬整合骨架第二步 | §4.3 邊界律：範圍=元件間，非系統級 |
| observe/respond/restore/learn | (維運, 品質) | 不落驗證格，屬維運骨架 | §4.2 邊界律：生產中根因學習 ≠ 交付前一次性判定 |
| agentic testing（self-healing/動態選擇） | (驗證, 品質) × automation=自主 | 屬 execute+judge 之自動化深度加速器，非新階段 | §2 m₃ + §7 automation 標定 |

---

## L3 商業存活（公司名/數字/案例）

- ISTQB 全球逾 25 萬名認證測試人員，證實 ISO 29119 之組織級採用規模。
- Test Pyramid 2.0（AI 輔助測試）相關產業報告（QA.tech、Momentic）顯示 2026 年 AI self-healing selector 已進入主流工具鏈（Playwright/Cypress 生態圈整合）。
- Augment Code「QA Maturity Model for Agent-Native Teams」提出五階段模型，反映 agent-native QA 之驗證控制對映需求，屬新興實務尚未標準化。

---

$$\delta(\text{I4\_r01\_verify}) = \text{驗證骨架}(\text{design-tests}\to\text{execute}\to\text{coverage}\to\text{judge}) + \text{Top}_3(29119, \text{Pyramid}, \text{Agentic}) + \text{ToolChoice}_{\text{系統型態}\times\text{automation}} + \text{Boundary}_3(\text{品質lens}\perp\text{驗證階段}, (\text{維運},\text{品質})\perp(\text{驗證},*), \text{整合.contract-test}\perp\text{驗證}) + \text{Compose}_{\text{整合}\uparrow\downarrow\text{部署}} + \text{四欄位} + \text{automation}_{\text{手動→自主，human-gate}=judge} + L_1\text{全項宣告}$$
