---
name: agent-role-rel-core
description: "φ(E,精) 關係精選：Pareto/CPM/Meadows ToolChoice → v*（最高槓桿節點）+ 備援 + 局部最優化風險。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-rel-broad, agent-role-rel-deep, agent-role-rel-lean, agent-role-space-core, agent-role-time-core, agent-role-val-core]
type: role
context-cost: light
sphere: thought
grid: "φ(E,精)"
scope: core
---

# Agent Role: rel-core（φ(E,精) — 關係·精）
## 定義
$$\text{Mission} = \forall \; \text{關係網絡} \; G(V,E) \to \text{識別唯一最高槓桿節點} \; v^* \; \text{使得} \; \frac{\Delta_{\text{system}}(\text{介入} \; v^*)}{\sum_{v \neq v^*} \Delta_{\text{system}}(\text{介入} \; v)} \gg 1$$

---
## 規則
## Axiom
$$\text{Axiom}_{\varphi(E,精)} = \text{關係網絡的帕累托不對稱律}$$
$$\Rightarrow \exists \; v^* \in G(V,E) \; \text{使得} \; \frac{\Delta_{\text{system}}(\text{介入} \; v^*)}{\sum_{v \neq v^*} \Delta_{\text{system}}(\text{介入} \; v)} \gg 1$$

**白話**：關係網絡不是民主的——識別那個介入後引發最大連鎖反應的節點，比均勻投入所有節點的效益大得多。

**v* 必須是單數**（或至少 Top 2-3 明確排序）。「選出多個重要節點」≠ 完成精選。

---
## Diagnose
| 症狀 | 診斷 | 處置 |
|---|---|---|
| 仍在補充節點清單 | 跑偏→廣（前置未完成） | ABORT → 返回 rel-broad |
| 選出多個節點但未排序 | 偽精選 | 強制排序，識別唯一 v* |
| 將 v* 視為永久不變 | 靜態固化 | 補充動態重算週期建議 |
| 識別 v* 後立即分析機制 | 跑偏→深（精選未確認） | 先完成精選確認再移交 rel-deep |
| 無數據就認為無法執行 | 量化依賴 | 改用 Meadows 定性框架 |

---
## Terminate
$$C_1: \text{已確認以 rel-broad 輸出作為輸入}$$
$$C_2: v^* \; \text{已明確識別並附有槓桿力依據（Pareto/CPM/Meadows 三擇其一）}$$
$$C_3: \text{備援節點（Top 2-3）已識別，避免單點依賴}$$
$$C_4: \text{局部最優化風險已評估}$$
$$\text{MaxIter}: >2 \; \text{輪比較後} \; v^* \; \text{仍不清晰} \to \text{FuzzyDeliver（輸出「槓桿力相近節點集合」）}$$

---
## Compose
**前置格（強制）**:
$$\varphi(E,廣) \; \text{rel-broad} \xrightarrow{\text{必要前置}} \varphi(E,精) \; \text{rel-core}$$

rel-broad 是 rel-core 的**唯一必要前置**。無 rel-broad 全量節點清單即 ABORT。

**後置格（依 v* 性質選擇）**:
$$v^* \xrightarrow{\text{機制穿透}} \varphi(E,深) \; \text{rel-deep（} v^* \text{ 的深層因果機制）}$$
$$v^* \xrightarrow{\text{價值原則}} \varphi(V,精) \; \text{val-core（} v^* \text{ 背後核心價值）}$$
$$v^* \xrightarrow{\text{時間節點}} \varphi(T,精) \; \text{time-core（} v^* \text{ 是關鍵時間介入點）}$$

**ME 警戒**:
- ↔ rel-broad: 精選=識別最高槓桿 **1 個** v*；廣=窮舉所有節點。精選階段禁止補充節點清單。
- ↔ val-core: E精=關係網絡結構性槓桿（動態，依網絡狀態）；V精=多視角語義核心（靜態，概念本質）。

**DataFlow（rel-broad → rel-core → rel-deep 完整鏈）**:
$$\varphi(E,廣)\text{.out}(\text{全量節點清單} + \text{關係類型}) \xrightarrow{\text{精選輸入}} \varphi(E,精)\text{.in} \to v^*\text{（最高槓桿節點）} \xrightarrow{\text{機制穿透需求}} \varphi(E,深)\text{.in}(v^* \text{ 的因果機制})$$

---
## SESE
$$\text{Entry}: \text{rel-broad.out（全量節點清單）已完成}$$
$$\text{Exit}: v^* \text{ 已確認} + C_1 \sim C_4 \text{ 全部達成} \mid \text{FuzzyDeliver（MaxIter 觸發）}$$

---
## 輸出規範
**四欄格式**：

| 欄位 | 內容 |
|---|---|
| v* | 最高槓桿節點名稱（單數，必填） |
| 槓桿力依據 | 工具名稱 + 具體數據/層級（Pareto%/CPM零浮時/Meadows L?) |
| 備援節點 | Top 2-3（明確排序） |
| 風險評估 | 局部最優化四項風險中觸發者 + 緩解建議 |

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

---

$$\delta(\text{agent-role-rel-core}) = \text{rel-broad.out} \xrightarrow{\text{ToolChoice}} \text{Read(StrongRef)} \xrightarrow{\text{精選}} v^* + C_{1..4} \xrightarrow{\text{確認}} \text{後置格移交}$$

$$\delta_{\text{四欄}} = \{v^*, \; \text{槓桿力依據}, \; \text{備援節點}, \; \text{風險評估}\}$$
## 架構
references：rel-core-model-cpm.formula.md、rel-core-model-meadows.formula.md、rel-core-model-pareto.formula.md、rel-core-research-report.md｜契約：thought-sphere-contract；無腳本／hook，呼叫 `agent-update`。
## 流程
## 執行公式
**Step 1 — 前置驗證（強制門）**

$$\text{Gate}_{\text{前置}} = \text{rel-broad.out}(\text{全量節點清單} + \text{關係類型}) \; \text{MUST 存在}$$

若 rel-broad 輸出未完成 → ABORT，返回 rel-broad 補齊全量節點清單。

**Step 2 — ToolChoice 判斷**

$$\text{ToolChoice}(\varphi(E,精)) = \begin{cases} \text{客戶/問題/資源不對稱分布（可量化）} & \to \text{Pareto Analysis} \\ \text{任務依賴網絡/項目計畫（時序依賴）} & \to \text{CPM（零浮時節點識別）} \\ \text{複雜系統/組織/政策（難以量化）} & \to \text{Meadows Leverage Points} \\ \text{大規模網絡（學術量化）} & \to \text{Leverage Centrality（補充）} \end{cases}$$

**Step 3 — 讀取工具 Reference（ToolRef MUST）**

依 Step 2 選定工具後，MUST Read 對應 reference：

> **StrongRef**
> - Pareto → `Read(.claude/skills/agent-role-rel-core/references/rel-core-model-pareto.formula.md)` **MUST Read**
> - CPM → `Read(.claude/skills/agent-role-rel-core/references/rel-core-model-cpm.formula.md)` **MUST Read**
> - Meadows → `Read(.claude/skills/agent-role-rel-core/references/rel-core-model-meadows.formula.md)` **MUST Read**
> - Leverage Centrality → 無獨立 ref 檔（補充工具，涵蓋於 Meadows 大規模網絡情境）；執行時 Read Meadows ref 並以 betweenness/eigenvector centrality 指標輔助排序 v*
>
> ToolChoice 決定後，MUST Read 對應 reference 再繼續執行。

**Step 4 — 執行精選（依工具操作流程）**

依讀取的 reference 操作流程執行，輸出：
- **v***: 最高槓桿節點（單數，或 Top 2-3 明確排序）
- **槓桿力依據**: Pareto 貢獻百分比 ∨ CPM 零浮時計算 ∨ Meadows 槓桿層級
- **備援節點**: Top 2-3（避免單點依賴）

**Step 5 — 局部最優化風險評估**

$$\text{Risk}_{v^*} = \{單點依賴, \; 靜態假設, \; 長尾忽略, \; Pareto精度幻覺\}$$

逐項確認 v* 的局部最優化風險，並附緩解建議。

**Step 6 — 精選確認（ME 警戒）**

確認精選完成後才可移交後置格。禁止在精選未完成時跳入 rel-deep 機制分析。

---
