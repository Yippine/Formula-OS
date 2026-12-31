# I4 r01 — ss-research 調研報告：實作 σ(實作, —)

> Role: agent-role-ss-research ｜ 目標元素：**實作**（P-role・建成期階段）｜ 對偶審計：ss-audit（後向）

---

## 1. 骨架確認（SkeletonConfirm）

$$\sigma(\text{實作}, -) : \text{不變動作骨架} = \text{research-first} \to \text{write} \to \text{self-check} \to \text{integration-ready}$$

$$\text{偏序位置}: \underbrace{\text{設計}}_{\text{decompose→interface→data→consistency}} \xrightarrow{\uparrow\text{前置}} \boxed{\text{實作}} \xrightarrow{\downarrow\text{後續}} \underbrace{\text{整合}}_{\text{assemble→contract-test→incremental}}$$

$$\text{公理源錨點}: \text{SWEBOK KA4 Software Construction}\;(\text{v4}) \mid \text{ISO 12207 §2.4 Implementation Process}$$

$$\text{最危險混淆元素標記}: \{\text{①整合（單元產出}\ne\text{組裝與 contract-test）},\;\text{②設計（介面實現細化}\ne\text{寫碼）}\}$$

SWEBOK 對 Construction 之定義：$\text{Construction} = \text{coding} + \text{verification（局部）} + \text{unit testing} + \text{integration testing（局部）} + \text{debugging}$，即證實**設計/實作/整合三者天然交疊**，此交疊正是 ME 邊界律存在之必要性來源（若無交疊，邊界律為冗餘）。

---

## 2. Top 2-3 實務框架（含業界存活層）

### 框架一：SWEBOK Construction Fundamentals（Minimizing Complexity / Anticipating Change / Constructing for Verification / Reuse / Standards）

$$\text{起源核心主張}: \text{IEEE 標準化知識體系，將「寫碼」拆解為五條不變原則，非流程步驟而是貫穿寫碼決策的判準}$$

- 業界存活層：$L_3$ 標準化（IEEE 官方文件，被 SFIA/ISO 交叉引用）
- 代表工具/流程：coding standard linter（如 ESLint/Checkstyle）、code review checklist、static complexity analyzer（cyclomatic complexity gate）
- 組合可能性：與 TDD-lite 正交組合——SWEBOK 定判準（what makes code good），TDD-lite 定驗證節奏（when to verify）

### 框架二：TDD-lite / research-first coding（研究先行 + 高內聚低耦合實踐）

$$\text{起源核心主張}: \text{測試/研究驅動寫碼順序律：先確立契約與已知模式（research-first），再落筆，避免盲寫返工}$$

$$\text{高內聚低耦合} = \text{module 責任單一（cohesion↑）} \wedge \text{module 間知曉最小化（coupling↓）};\;\text{兩者正相關（高內聚傾向低耦合）}$$

- 業界存活層：$L_2$ 廣採（craftsmanship 社群/敏捷實務廣泛採用，未被單一標準壟斷）
- 代表工具/流程：紅綠燈式單元測試循環、pair review、search-first 慣例（先查既有模式再寫新碼）
- 組合可能性：可與 SWEBOK 五原則疊加，構成「判準（做什麼）+ 節奏（怎麼做）」雙層方法

### 框架三：AI-Assisted Coding Maturity Model（如 AI-SDLC / ACMM 系列）

$$\text{起源核心主張}: \text{以「回饋迴圈拓撲」而非「AI 能力強度」定義成熟度分級（借鏡 CMMI）}$$

- 業界存活層：$L_2$ 廣採（2025-2026 快速湧現多套模型，尚未收斂單一標準 → 未達 $L_3$）
- 代表工具/流程：AI coding agent + 自動化測試覆蓋率門檻 + 人審 gate（human-in-loop 節點）
- 組合可能性：不替代框架一/二，而是為「實作」格疊加 automation 屬性維度（見 §7）

$$\text{無框架律檢查}: \exists\;\text{成熟框架（三者皆存活）} \to \text{律不觸發}$$

---

## 3. 工具選擇律（ToolChoice）

$$\forall m_i \in \{\text{SWEBOK 五原則},\;\text{TDD-lite},\;\text{AI-Maturity}\}: $$

$$\text{場景條件} = \text{系統型態（Web/嵌入式/分散式/ML）} \times \text{規模（單元/模組/系統）} \times \text{automation 等級（手動/輔助/自動化/自主）}$$

$$\text{優先序判斷樹}:$$
$$\text{Q1: 是否存在既有模式可查？} \to \begin{cases} \text{是} \to \text{research-first 前置強制} \\ \text{否} \to \text{標記為工程創新，補設計反饋弧} \end{cases}$$
$$\text{Q2: 驗證成本 vs 返工成本？} \to \begin{cases} \text{驗證低成本} \to \text{TDD-lite 循環優先} \\ \text{驗證高成本（如嵌入式燒錄）} \to \text{self-check 加重，減少 integration-ready 前迭代次數} \end{cases}$$
$$\text{Q3: automation 等級目標？} \to \text{手動: 人工 review 為主} \prec \text{輔助: AI 生成+人審} \prec \text{自動化: AI 生成+自動測試 gate} \prec \text{自主: AI 自迭代至 integration-ready}$$

$$\text{組合律}: \text{SWEBOK 五原則}(\text{恆定判準}) \circ \text{TDD-lite}(\text{節奏}) \circ \text{AI-Maturity}(\text{automation 標定}) \;\to\; \text{三者正交疊加，非互斥擇一}$$

---

## 4. 跨元素 MECE 邊界律（BoundaryLaw）

### 混淆場景一：實作 vs 整合

> 「此動作像 σ(整合,-) 但實為 σ(實作,-)，因為……」——單元通過 self-check 後產出即為 integration-ready 狀態的「候選件」，尚未被**組裝**至更大系統並跑 contract-test；一旦涉及跨單元組裝與介面契約驗證，動作即轉移至整合格。

$$\text{操作定義層判別}: \text{實作終點} = \text{單一產物（Code/Data/State 單位）通過 self-check};\;\text{整合起點} = \geq 2\;\text{產物之組裝行為}$$

### 混淆場景二：實作 vs 設計

> 「此動作像 σ(設計,-) 但實為 σ(實作,-)，因為……」——實作階段對介面的「實現細化」（如決定某函式內部演算法選型）不等於設計階段的「介面定義」（決定函式簽章與模組邊界）；後者鎖定契約，前者填充契約內部。

$$\text{操作定義層判別}: \text{設計終點} = \text{介面契約（簽章/資料結構/一致性規則）拍板};\;\text{實作起點} = \text{在既定契約下填入行為邏輯}$$

$$\text{MECE 驗證}: \sigma(\text{設計},-) \cap \sigma(\text{實作},-) \cap \sigma(\text{整合},-) = \varnothing$$
$$\text{驗證依據}: \text{三者以「契約狀態」為判別軸——未拍板=設計；已拍板且產物未組裝=實作；產物已組裝待驗=整合}$$

（SWEBOK 原文承認三者「closely intertwined rather than strictly sequential」，故此邊界律非否認交疊存在，而是提供**判別時的操作定義**，使人工/AI 執行時仍可歸屬唯一格。）

---

## 5. 偏序組合分析（Compose・SS 特有）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \sigma(\text{設計},-) \text{ 之介面/資料/一致性產物必須就緒，否則 research-first 無錨點可查}$$

$$\downarrow\text{後續格（產物流向）}: \sigma(\text{實作},-) \text{ 之 integration-ready 產物流向 } \sigma(\text{整合},-) \text{ 之 assemble 輸入}$$

$$\text{回饋弧}: \sigma(\text{整合},-)\text{或}\sigma(\text{驗證},-)\text{發現契約缺陷} \to \text{反饋至}\sigma(\text{設計},-)\text{（非直接修補實作格本身)}$$

$$\text{孤立使用之局部優化風險}: \text{若實作格脫離}\uparrow\text{前置格獨立最佳化（如過早最佳化演算法效能）}\to\text{產出雖「寫得好」但契約錯位，整合階段需返工——區域最優}\ne\text{全域最優}$$

$$\text{C}_4\text{ 恆貫檢查}: \text{品質（review/test 於 self-check 內建）},\;\text{安全（威脅模型須於設計已建立，實作僅 harden 已知威脅面，不得於實作階段才首次威脅建模）},\;\text{紀錄（版控/commit 粒度）},\;\text{治理（估算/進度量測）}$$

---

## 6. 四欄位草案（for SS role SKILL.md：agent-role-ss-implement）

$$\begin{pmatrix}
\text{Diagnose} & \text{過淺：跳過 research-first 直接寫碼 → 返工率上升；跑偏：實作階段重開設計決策（介面簽章變更未回饋設計格）；誤用框架：套用 TDD-lite 於嵌入式高驗證成本場景導致迭代次數失控；seam 越界：實作階段涉入跨單元組裝（越界至整合）} \\
\text{Terminate} & \text{成功判準：產物通過 self-check 且達 integration-ready 狀態（可被組裝而不需回頭修改契約）；MaxIter：3 輪 self-check 未過 → 回饋至設計格重估契約；FuzzyDeliver：使用者/下游整合格明示可接收} \\
\text{Compose} & \text{偏序前：設計產物（介面/資料/一致性）必須存在；偏序後：integration-ready 產物交付整合格；ME 警戒：勿將組裝行為（≥2 產物）誤記為實作格產出} \\
\text{SESE} & \text{Simple：四步骨架不擴張；Effective：research-first 降低返工，self-check 前置降低整合階段缺陷密度；Systematic：骨架對所有系統型態不變（僅權重/器械異）；Exhaustive：涵蓋單元/模組/系統三規模，automation 四級皆可標定}
\end{pmatrix}$$

---

## 7. Automation 等級標定

$$\sigma(\text{實作},-) \mapsto \{\text{手動}: \text{人工逐行寫碼+人工 review}\} \prec \{\text{輔助}: \text{AI 生成候選+人審 gate（human-gate 顯式保留於 self-check 節點）}\} \prec \{\text{自動化}: \text{AI 生成+自動化測試/lint gate，通過即 integration-ready}\} \prec \{\text{自主}: \text{AI 自迭代（research-first→write→self-check 內部閉環）至 integration-ready，人僅於例外時介入}\}$$

$$\text{human-gate 顯式保留建議}: \text{手動/輔助等級之 self-check 節點強制人工簽核；自動化/自主等級之 human-gate 下沉至抽查（呼應 SS contract L3 週期抽查律，密度隨 automation 等級遞增）}$$

---

## 8. L1 落格宣告（每原子項）

| 原子項 | (p,c) 格 | 唯一性斷言 | 依據 |
|---|---|---|---|
| research-first | (實作, —) | 不落設計格：非定義契約而是**查詢**既有已定契約下之實現模式 | SWEBOK Construction 定義 = coding + 局部 verification；research 是 coding 前置動作而非需求/架構分析 |
| write（寫碼本身） | (實作, —) | 不落整合格：單一產物之生成行為，未涉組裝 | ISO 12207 Implementation Process：「依設計實現指定的系統元素（含編碼）」單元範疇 |
| self-check | (實作, 品質) | 落於實作格 × 品質 lens 交叉，非獨立驗證階段格：屬「define-criteria→review」在單元內之局部應用，尚未達 σ(驗證,-) 之 design-tests→execute→coverage→judge 完整骨架 | SWEBOK：unit testing 屬 Construction 範疇，非 Testing KA 之系統級驗證 |
| integration-ready 狀態判定 | (實作, —) | 不落整合格：此為實作格**終點狀態標記**，尚未發生 assemble 動作 | 操作定義層判別（§4）：整合起點 = ≥2 產物組裝行為，此處僅單一產物達標 |
| 高內聚低耦合原則應用 | (實作, 品質) | 恆貫實作格內之寫碼決策準則，非獨立橫切列（非 ∀p 皆用同一形式，是實作格內部 method） | 定律②：此原則對「規模」不變但對「階段」不必然不變（設計階段亦用於模組切分）——故標記為實作格內**繼承自設計格之判準延續**，非新增橫切列 |
| coding standard 遵循 | (實作, 紀錄) | 落於實作格 × 紀錄 lens：standards 屬「使記錄為真」之一種（風格一致性即可版本追蹤性的前提） | SWEBOK：coding standards 支援 code review 與自動化測試組織 |
| AI-Assisted automation 分級標定 | (實作, 治理) | 落於實作格 × 治理 lens：屬「observe→assess→decide」之量測驅動管制迴圈在實作格的具身，非新階段 | AI-SDLC/ACMM 以回饋迴圈拓撲定義成熟度，本質是治理量測，非工程動作骨架本身 |

---

$$\delta(\text{I4\_r01\_ss-research\_implement}) = \sigma(\text{實作},-) : \text{research-first}\to\text{write}\to\text{self-check}\to\text{integration-ready} \mid \text{Top}_3 = \{\text{SWEBOK 五原則}(L_3),\;\text{TDD-lite/研究先行}(L_2),\;\text{AI-Maturity}(L_2)\} \mid \text{邊界律} = \text{契約狀態判別}(\text{未拍板}=\text{設計} \mid \text{已拍板未組裝}=\text{實作} \mid \text{已組裝待驗}=\text{整合}) \mid \text{automation}_{4級} \mid L_1\text{全項落格完成}$$
