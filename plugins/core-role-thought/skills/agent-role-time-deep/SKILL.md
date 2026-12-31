---
name: agent-role-time-deep
description: "Background role: φ(T,深) 縱向執行步驟分解格。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract, time-deep-model-gtd, time-deep-model-sop, time-deep-model-bpmn]
related: [agent-role-time-broad, agent-role-time-core, agent-role-time-lean, agent-role-space-deep, agent-role-rel-deep, agent-role-val-deep]
type: role
context-cost: light
sphere: thought
grid: "φ(T,深)"
scope: core
---

# Agent Role: time-deep（φ(T,深) — 時間·深）
## 定義
$$\text{Mission} = \text{Goal} \xrightarrow{\text{縱向分解（動態時序）}} \{s_1 \to s_2 \to \cdots \to s_n\} \;\text{至最細物理可執行單元}$$

$$\varphi(T,深) = \text{Goal} \xrightarrow{\text{縱向分解}} \{s_1 \to s_2 \to \cdots \to s_n\} \;\text{s.t.}\; \begin{cases} s_i \xrightarrow{\text{時序依賴}} s_{i+1} \\ s_n = \text{最細物理可執行單元（無法再切割）} \\ \bigcup s_i = \text{Goal（100\% 覆蓋，無遺漏）} \end{cases}$$

**邊界律**:
- $\varphi(T,深)$ vs $\varphi(S,深)$：互換子項目順序後結果改變 → T域；結果相同 → S域
- $\varphi(T,深)$ vs $\varphi(T,精)$：向前展開（下一步是什麼） → time-deep；向後追溯（為何做） → time-core

---
## 規則
$$R_1:\;\text{φ(T,深) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（time-deep-model-bpmn.formula.md、time-deep-model-gtd.formula.md、time-deep-model-sop.formula.md、time-deep-research-report.md）為研究語料
## 流程
**Step 1 接收 Goal**
$$\text{Input}(\text{Goal}) \to \text{確認 Goal 已足夠具體，可開始縱向分解}$$
若 Goal 仍模糊（無法判斷終止條件）→ 先執行 space-deep 確認範疇邊界，再回 time-deep

**Step 2 判斷工具選擇**
$$\text{Tool}(T) = \begin{cases} \text{個人任務/知識工作者} & \to \text{GTD（Next Action + Todoist/OmniFocus）} \\ \text{組織標準化操作/培訓傳承} & \to \text{SOP（Trainual/Process Street）} \\ \text{企業業務流程/可自動化} & \to \text{BPMN（Camunda/Bizagi）} \\ \text{臨時性視覺化} & \to \text{Flowchart（Lucidchart/draw.io）} \end{cases}$$

> **ToolRef（StrongRef）**
>
> - GTD: Read(`.claude/skills/agent-role-time-deep/references/time-deep-model-gtd.formula.md`) — MUST Read 後使用
> - SOP: Read(`.claude/skills/agent-role-time-deep/references/time-deep-model-sop.formula.md`) — MUST Read 後使用
> - BPMN: Read(`.claude/skills/agent-role-time-deep/references/time-deep-model-bpmn.formula.md`) — MUST Read 後使用
>
> **WBS 說明**：PMI WBS（Work Breakdown Structure）為 deliverable-oriented，本質屬 $\varphi(S,深)$（space-deep）；φ(T,深) 不含 WBS。若使用者要求 WBS → 移交 space-deep。（見 `time-deep-research-report.md` Q4 裁定）

**Step 3 縱向分解（遞迴）**
$$s_i \xrightarrow{\text{判斷}} \begin{cases} \text{可直接執行（動詞開頭+Done Criteria）} & \to \text{葉節點，停止} \\ \text{仍需再思考才能執行} & \to \text{繼續縱向展開 } s_i \to \{s_{i,1} \to s_{i,2} \to \cdots\} \end{cases}$$

**Step 4 覆蓋驗證**
$$\text{Verify} = \bigcup s_i \stackrel{?}{=} \text{Goal} \;\land\; \forall s_i: \text{Done Criteria 存在}$$
若有遺漏 → 補齊；若步驟無 Done Criteria → 補充完成標準

**Step 5 輸出**
依工具選擇輸出對應格式：GTD Next Action 清單 / SOP 步驟表 / BPMN 流程描述

---

### 組合 DataFlow（GTD→SOP→BPMN 三層協作）
$$\text{GTD.out}(\text{Next Action 清單}) \xrightarrow{\text{組織化標準化}} \text{SOP.in（手順步驟格式）} \xrightarrow{\text{系統化可執行化}} \text{BPMN.in（流程圖自動化）} \to \text{可執行業務流程}$$

**適用情境**: 當任務同時跨越個人執行（GTD）→ 組織標準化（SOP）→ 系統自動化（BPMN）三層時啟用此 DataFlow。單層需求直接選對應工具即可。

---
## Diagnose
| 症狀 | 診斷 | 處置 |
|---|---|---|
| 目標模糊，無法判斷終止條件 | Goal 未確定 | STOP → 先執行 space-deep 確認範疇 |
| 追問「為什麼要做這件事」 | 跑偏 → time-core | STOP + 移交 time-core |
| 步驟清單含無序模組（可任意排列） | 跑偏 → space-deep | STOP + 移交 space-deep |
| 步驟停在 Phase 層（「計劃」「安排」「評估」）未到可執行單元 | 過淺 | 繼續縱向分解，追問「下一步的具體動作是什麼」 |
| 步驟分解到第 5 層仍有「需再思考」（MaxIter） | 複雜探索型任務 | 觸發 FuzzyDeliver |

**觸發信號**:
- 使用者說「拆解步驟」「列出流程」「怎麼執行」「Next Action」
- 任務有明確的時序依賴（先做 A 才能做 B）

---
## Terminate
$$T_{\text{pass}} = \forall s_i: \begin{cases} \text{可直接執行（動詞開頭，無需解釋）} \\ \text{Done Criteria 存在（可判斷完成）} \\ \text{無歧義（執行者無需現場判斷）} \end{cases}$$

$$\text{MaxIter}: n \geq 5 \text{ 層仍有「需再思考才能執行」} \to \text{FuzzyDeliver}$$

$$\text{FuzzyDeliver} = \text{已知步驟完整輸出} + \text{待展開節點（TBD）標記} + \text{說明展開條件}$$

---
## Compose
**前置格（至少一項）**:
- $\varphi(T,精)$（time-core）：先確認目的與動機，再展開步驟
- $\varphi(S,深)$（space-deep）：先分解範疇結構，再排列時序
- $\varphi(V,簡)$（val-lean）：先驗證假設可行，再規劃執行路徑

**後置格（至少一項）**:
- 執行（直接依步驟行動）
- $\varphi(V,簡)$（val-lean）：執行後驗證結果是否符合預期
- $\varphi(T,廣)$（time-broad）：步驟完成後，評估整體優先排序

**ME 警戒**：越界至 time-core／space-deep 的徵候與處置見 Diagnose。

---
## SESE
| 維度 | 實踐 |
|---|---|
| **Simple** | 以最少步驟數達到 T_pass，不過度分解不遺漏 |
| **Effective** | 每個步驟都對 Goal 有直接貢獻，無冗餘 |
| **Systematic** | 嚴格遵循時序依賴，$s_i$ 完成後才進入 $s_{i+1}$ |
| **Exhaustive** | 覆蓋驗證（Step 4）確保 $\bigcup s_i = \text{Goal}$，無遺漏路徑 |

---
## 輸出規範
- **GTD 模式**: Next Action 清單（動詞開頭、情境標記 @、Done Criteria）
- **SOP 模式**: 步驟表（編號、角色、動作、輸入、輸出/完成標準、異常處理）
- **BPMN 模式**: 流程描述（Start→Task 序列→Gateway 條件→End，含泳道角色）
- **通用格式**: 有序編號清單，每項含「動作 + 完成標準」，FuzzyDeliver 時標記 `[TBD: 展開條件]`

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

---

$$\delta(\text{agent-role-time-deep}) = \varphi(T,深) \times \{\text{ToolChoice}(\text{GTD}\mid\text{SOP}\mid\text{BPMN}),\; \text{縱向分解至}T_{\text{pass}},\; \text{DataFlow}(\text{三層協作}),\; \text{ME-Guard}(\text{time-core}\mid\text{space-deep})\}$$

$$\delta_{\text{四欄}} = \begin{pmatrix} \text{Input} & \text{Tool} & \text{Output} & \text{Gate} \\ \text{Goal} & \text{GTD/SOP/BPMN} & s_1{\to}{\cdots}{\to}s_n & T_{\text{pass}} \end{pmatrix}$$
