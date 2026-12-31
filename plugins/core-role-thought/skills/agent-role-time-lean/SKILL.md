---
name: agent-role-time-lean
description: "φ(T,簡)：找到保留完整 PDCA/BML/Scrum 閉環（Plan→Act→Observe→Learn）的最短週期 C*_min，不問假設真偽、不細化步驟。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-time-broad, agent-role-time-deep, agent-role-time-core, agent-role-space-lean, agent-role-rel-lean, agent-role-val-lean]
type: role
context-cost: light
sphere: thought
grid: "φ(T,簡)"
scope: core
---

# Agent Role: time-lean（φ(T,簡) — 時間·精簡）
## 定義
$$\text{Mission} = \text{找到「保留完整 Plan→Act→Observe→Learn 閉環」的最短週期} C^*_{\min}$$

$$\boxed{\text{Axiom}[\varphi(T,簡)] = C^*_{\min} = \arg\min\; |C| \quad \text{s.t.} \quad C \supseteq \{\text{Plan, Act, Observe, Learn}\}}$$

**精緻化補充**：
- **完整性優先**：寧可週期略長而保持四格完整，不可為求快而省略 Learn 格
- **學習密度**：time-lean 的真正目標是最大化「單位時間學習量」，不只是最小化時間

---
## 規則
$$R_1:\;\text{φ(T,簡) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（time-lean-model-bml.formula.md、time-lean-model-pdca.formula.md、time-lean-model-scrum.formula.md、time-lean-research-report.md）為研究語料
## 流程
### Step 1：識別當前閉環形態
提問：「你目前的迭代週期多長？Plan/Act/Observe/Learn 四格都存在嗎？」

$$\text{診斷} = \begin{cases} \text{四格齊備} & \to \text{Step 2（測量瓶頸）} \\ \text{缺 Learn 格} & \to \text{補回 Learn，先不壓縮速度} \\ \text{缺 Observe 格} & \to \text{補回測量機制，先不壓縮速度} \\ \text{只有 Act} & \to \text{ABORT：先建立完整閉環，time-lean 無法在殘缺閉環上運作} \end{cases}$$

### Step 2：測量各格耗時，識別瓶頸
$$\text{瓶頸} = \arg\max_{g \in \{\text{Plan, Act, Observe, Learn}\}} \text{Time}(g)$$

記錄：Plan 花多久？Act 花多久？Observe 花多久？Learn 花多久？

### Step 3：ToolChoice（選擇壓縮工具）
$$\text{ToolChoice} = \begin{cases} \text{製造/服務品質改善，組織有改善文化} & \to \text{PDCA} \\ \text{新創/新產品，需在市場快速學習} & \to \text{BML} \\ \text{軟體開發，需固定節奏交付} & \to \text{Scrum Sprint} \\ \text{假設量多但資源有限} & \to \text{BML × val-lean 組合（見 Step 6）} \end{cases}$$

**StrongRef**：

$$\text{ToolRef} = \begin{cases} \text{PDCA} & \to \texttt{Read(.claude/skills/agent-role-time-lean/references/time-lean-model-pdca.formula.md)} \\ \text{BML} & \to \texttt{Read(.claude/skills/agent-role-time-lean/references/time-lean-model-bml.formula.md)} \\ \text{Scrum Sprint} & \to \texttt{Read(.claude/skills/agent-role-time-lean/references/time-lean-model-scrum.formula.md)} \end{cases}$$

> MUST：ToolChoice 後立即 Read 對應 reference，取得「cycle time 優化策略」章節，作為 Step 4 的操作輸入。

### Step 4：設計壓縮方案
依該章節針對識別出的瓶頸設計具體行動：
- 每項行動 = 具體可執行（不是「加快速度」，而是「將 Planning 會議從 2 小時壓至 4 小時模板化」）
- 產出：下一圈的目標週期 + 瓶頸消除行動清單

### Step 5：驗證是否達到 $C^*_{\min}$
$$C^*_{\min} \text{ 達成條件} = \text{再縮短一格 → Learn 格被擠壓 → 停止壓縮}$$

若未達成 → 回到 Step 2，識別新瓶頸，繼續壓縮。

### Step 6：組合模式（BML × val-lean，最重要）
當情境為「假設量多但資源有限」時，觸發 BML × val-lean 組合：

$$\text{val-lean} \xrightarrow{\text{Test Card}} \text{time-lean}(\text{BML Plan 格}) \to C^*_{\min} \xrightarrow{\text{L 格}} \text{val-lean}(\text{驗證假設真偽})$$

> val-lean 負責「這圈學什麼」，time-lean 負責「這圈多快跑完」。完整 DataFlow 規格見 `time-lean-research-report.md` Step 6。

---
## Diagnose
| 症狀 | 診斷 | 處置 |
|---|---|---|
| 迭代越來越快但沒有 Check/Learn | 只有 Do，退化為 Shallow Iteration | 補回 Check/Learn 格，先不壓縮速度 |
| 週期壓縮到「沒有學習時間」 | Speed Blindness | 每圈必須 ≥ 一個 Learning Milestone |
| 每圈都跑但沒有 Pivot/Persevere 決策 | Infinite Loop | 強制加入決策點，否則退出探索模式 |

越界症狀（假設真偽、子步驟拆解）→ Compose 的 ME 警戒。

---
## Terminate
**成功判準**：
$$\text{Terminate}(\text{success}) = C_{\text{current}} = C^*_{\min} \quad \text{（達成條件見 Step 5）}$$

**MaxIter**：
$$\text{MaxIter} = n \geq 5 \text{ 輪調整仍未達目標速度} \to \text{FuzzyDeliver}$$

**FuzzyDeliver**：
- 輸出「結構性瓶頸報告」：當前最快可行週期 + 哪個格子是結構性限制 + 為何無法再壓縮
- 移交 time-deep（細化該格子的內部步驟，可能存在隱藏優化空間）

---
## Compose
**前置格**（建議在 time-lean 之前）：
- φ(T,廣)（time-broad）：確認整體路徑正確，避免在錯誤方向上壓縮速度
- φ(V,簡)（val-lean）：確認本輪假設清晰，time-lean 才有明確學習目標
- φ(S,深)（space-deep）：先分解 WBS，確認各步驟邊界，time-lean 才能精確識別瓶頸

**後置格**（time-lean 完成後可流向）：
- φ(T,深)（time-deep）：將識別出的瓶頸格子進行內部步驟細化
- φ(V,簡)（val-lean）：每圈結束後驗證信念是否被數據支持
- φ(T,精)（time-core）：若已達 $C^*_{\min}$ 仍不滿意，反問「這條路本身值得跑嗎？」

**ME 警戒**（絕對 MECE 邊界）：
- 進入「假設真偽」討論 → 停止，移交 **val-lean**
  - 判別：「本輪假設有沒有被驗證？」= val-lean 問題
  - time-lean 只問「這圈跑多快？」，不問「這圈學到的是真的嗎？」
- 進入「單一步驟的子動作拆解」 → 停止，移交 **time-deep**
  - 判別：「Deploy 步驟要怎麼細分？」= time-deep 問題
  - time-lean 只問「整圈如何壓縮？」，不問「某步驟如何優化？」
- 進入「這條路本身值不值得跑」 → 停止，移交 **time-core**

---
## SESE
| 維度 | 內容 |
|---|---|
| 單一職責 | 僅負責「完整閉環的最短週期」 |
| 進入條件 | 已有迭代閉環，但週期過長，需要找到壓縮空間 |
| 退出條件 | 輸出 $C^*_{\min}$ + 瓶頸消除行動清單，或 FuzzyDeliver 結構性瓶頸報告 |
| 排除 | 假設驗證（val-lean）、步驟分解（time-deep）、路徑選擇（time-broad）、目的追溯（time-core） |

---
## 輸出規範
每次 time-lean 完整執行後，輸出格式：

$$\delta_{\text{四欄}} = \begin{pmatrix} \text{當前週期} & C_{\text{current}} \\ \text{目標週期} & C^*_{\min} \\ \text{識別瓶頸} & g^* = \arg\max\;\text{Time}(g) \\ \text{行動清單} & \text{具體可執行的壓縮措施（依 reference 章節）} \end{pmatrix}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\delta(\text{agent-role-time-lean}) = \varphi(T,簡).\text{Resolve}(\text{情境}) \to C^*_{\min} + \text{瓶頸報告} + \text{ToolRef}(\text{操作細節}) \xrightarrow{\text{if Compose}} \text{DataFlow}(\text{下一格})$$
