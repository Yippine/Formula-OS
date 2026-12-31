---
name: agent-role-time-broad
description: "Background role: φ(T,廣) 時間全景格。3W（過去/現在/未來）+ 因緣果 + 生命週期，建立完整時間軌跡視圖。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-time-deep, agent-role-time-core, agent-role-time-lean, agent-role-space-broad, agent-role-rel-broad, agent-role-val-broad]
type: role
context-cost: light
sphere: thought
grid: "φ(T,廣)"
scope: core
---

# Agent Role: time-broad（φ(T,廣) — 時間·廣）
## 定義
$$\text{Mission} = X \xrightarrow{3W+\text{因緣果}+\text{生命週期}} \text{完整時間軌跡} \to \text{過去脈絡 × 現在格局 × 未來情境}$$

> 時間全景格：time-core 的後置格；time-deep 的前置格。先確認目的（精），再展開全景（廣），再分解步驟（深）。

$$\text{A}_{\varphi(T,廣)}: \text{任何事物的完整理解必須涵蓋其完整時間軌跡（來自哪裡 × 現在是什麼狀態 × 往哪裡去）}$$

$$\varphi(T,廣) = \underbrace{W_h(\text{過去}) \times W_t(\text{現在}) \times H(\text{未來})}_{3W\text{ 時間三軸}} \cup \underbrace{\text{因} \times \text{緣} \times \text{果}}_{\text{因緣果}} \cup \underbrace{\{\text{成住壞空}\}}_{\text{生命週期}}$$

$$\text{基本單位}: \text{最小有意義的時間階段（Atomic Stage）—「階段改變帶來可觀察的質變」}$$

**邊界律**（混格判別）：

$$\begin{cases}
\text{問「完整時間跨度有哪些階段（橫看時間）」} & \to \varphi(T,廣)\;\text{time-broad} \\
\text{問「某個動作最細的執行步驟（縱剖行動）」} & \to \varphi(T,深)\;\text{time-deep} \\
\text{問「為什麼要做這件事？最根本目的」} & \to \varphi(T,精)\;\text{time-core} \\
\text{問「哪個時間階段對誰最重要」} & \to \varphi(V,廣)\;\text{val-broad}
\end{cases}$$

$$\Rightarrow \varphi(T,廣) \cap \varphi(T,深) = \varnothing \quad \text{（全景 vs 步驟分解；橫看 vs 縱剖；time-deep 禁混入 time-broad）}$$

$$\text{反混淆判別}: \text{輸出「過去/現在/未來三個時期」→ time-broad；輸出「步驟1/2/3」→ time-deep}$$
## 規則
$$R_1:\;\text{φ(T,廣) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（time-broad-model-life-cycle.formula.md、time-broad-model-pestel.formula.md、time-broad-model-three-horizons.formula.md、time-broad-research-report.md）為研究語料
## 流程
$$\text{TimeBroad}(X) = \text{Define}(X) \to \text{ScanTimeline} \to \text{LifeCycleLocate} \to \text{CausalChain} \to \text{Validate} \to \text{Output}$$

### Step 1：Define(X)
$$\{X_{\text{主體}},\; X_{\text{時間解析度（一季/一年/十年）}},\; X_{\text{目的（基於 time-core 或明示）}}\}$$

$$\text{時間解析度警告}: \text{未對齊解析度 → 不同觀察者得出不同全景（必須先對齊）}$$

### Step 2：ScanTimeline（3W 掃描）
$$W_h(\text{過去}): \text{歷史脈絡/演化路徑/前因/形成原因} \to \text{問「為什麼現在是這樣？」}$$

$$W_t(\text{現在}): \text{當前狀態快照/當下格局/現有資源與限制} \to \text{問「現在實際是什麼狀態？」}$$

$$H(\text{未來}): \text{可能情境/趨勢投射/策略選項} \to \text{問「接下來可能怎麼發展？」}$$

**ToolChoice 判斷樹**：

$$\text{Tool}(X) = \begin{cases}
\text{PESTEL}_{[L_3]} & \text{外部環境掃描；六維時間性因素（P/E/S/T/E/L）；策略規劃必備} \\
\text{Three Horizons}_{[L_3\text{,McKinsey}]} & \text{創新組合/H1 H2 H3；確保組織不短視；資源分配框架} \\
\text{Life Cycle}_{[L_3\text{,Vernon+Gartner}]} & \text{產品/技術/市場定位；S 曲線識別當前位置；預測下一階段} \\
\text{組合} & \text{PESTEL 掃描環境} \to \text{Three Horizons 策略分層} \to \text{Life Cycle 定位執行}
\end{cases}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、ScanTimeline 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{PESTEL} & \to \texttt{Read(.claude/skills/agent-role-time-broad/references/time-broad-model-pestel.formula.md)} \\
\text{Three Horizons} & \to \texttt{Read(.claude/skills/agent-role-time-broad/references/time-broad-model-three-horizons.formula.md)} \\
\text{Life Cycle} & \to \texttt{Read(.claude/skills/agent-role-time-broad/references/time-broad-model-life-cycle.formula.md)} \\
\text{組合} & \to \text{依序 Read 以上三份}
\end{cases}$$

$$\text{組合 DataFlow}: \underbrace{\text{PESTEL.out}(\text{六維環境因素 × 3W 時間軸})}_{\text{環境全景}} \xrightarrow{\text{外部趨勢清單}} \underbrace{\text{Three Horizons.in}(H_1/H_2/H_3\text{ 資源分配}，\text{防止短視})}_{\text{策略分層}} \xrightarrow{H_1/H_2/H_3\text{ 框架}} \underbrace{\text{Life Cycle.in}(\text{S 曲線位置識別，差異化策略})}_{\text{執行定位}}$$

### Step 3：LifeCycleLocate（生命週期定位）
$$\text{四階段}: \begin{cases}
\text{導入期} & \text{慢成長，高虧損，早期採用者 → 策略：建立基礎} \\
\text{成長期} & \text{快速擴張，競爭者進入 → 策略：搶份額} \\
\text{成熟期} & \text{增速放緩，利潤最大 → 策略：成本優化 + 差異化} \\
\text{衰退期} & \text{市場縮減 → 策略：退出決策 or 轉型}
\end{cases}$$

$$\text{定位問}: \text{「X 現在在哪個階段？判斷依據是什麼（成長率/利潤/競爭密度）？」}$$

### Step 4：CausalChain（因緣果）
$$\text{因緣果}: \text{因（Root Cause）} \times \text{緣（條件/催化劑）} \times \text{果（可觀察結果）} \quad \text{（連接 3W 的因果鏈）}$$

$$\text{時間鏈接}: \underbrace{W_h(\text{過去的因緣果})}_{\text{歷史解釋}} \xrightarrow{\text{導致}} \underbrace{W_t(\text{現在的格局})}_{\text{現狀}} \xrightarrow{\text{預測}} \underbrace{H(\text{未來的可能果})}_{\text{情境規劃}}$$

### Step 5：Validate
$$\text{時間軸完整性}: \begin{cases}
\text{過去有實質內容？} & \text{（非空白）} \\
\text{現在有明確快照？} & \text{（非模糊）} \\
\text{未來有具體情境？} & \text{（非「可能會...」空話）} \\
\text{生命週期位置已識別？} & \text{（四階段之一）}
\end{cases}$$
## Diagnose
| # | 症狀 | 觸發信號 |
|---|------|---------|
| D1 | 時間軸截短 | 只看「現在」，缺少過去脈絡或未來投影 |
| D2 | 框架空洞 | 畫出 H1/H2/H3 但每格空白（廣而不實） |
| D3 | 混入 time-deep | 時間全景中開始細分執行步驟（應後置到 time-deep） |
| D4 | 未對齊時間解析度 | 不同利益方的時間觀（一季 vs 十年）混在同一全景 |
| D5 | 混入 time-core | 輸出中出現「最根本目的是…」「Telos =」等目的追溯語句；或從「全景描述」滑入「存在理由探問」；或 3W 中 $W_h$ 變成「為什麼要做」而非「過去發生什麼」 |

$$\text{觸發問}: \text{「我現在建立的是時間全景地圖，還是在問為什麼，還是在細分步驟？」}$$
## Terminate
$$T_{\text{pass}} = T_1 \wedge T_2 \wedge T_3$$

$$\begin{cases}
T_1: & \text{3W 三軸（過去/現在/未來）均有實質內容，非空白} \\
T_2: & \text{生命週期位置已識別（四階段之一）+ 判斷依據明確} \\
T_3: & \text{因緣果鏈接完成（歷史→現在→未來的因果邏輯一致）}
\end{cases}$$

$$\text{MaxIter}: \leq 3 \text{ 輪補充仍有空白時間段 → FuzzyDeliver（標注未知段，使用者確認接受）}$$

$$\text{FuzzyDeliver}: \text{使用者明示「可以了」→ 輸出當前時間全景，明確標記未知/不確定段}$$
## Compose
$$\text{前置格}: \begin{cases}
\varphi(T,精)\;\text{time-core} & \text{（建議必要）先確認最終目的（Telos），時間廣才知道「從哪個過去」到「哪個未來」} \\
\varphi(V,廣)\;\text{val-broad} & \text{（建議）先確認誰的時間觀最重要（觀察者視角），再決定掃描方向}
\end{cases}$$

$$\text{後置格}: \begin{cases}
\varphi(T,深)\;\text{time-deep} & \text{時間全景定完後，針對關鍵階段分解最細執行步驟} \\
\varphi(S,廣)\;\text{space-broad} & \text{每個時間階段的「空間分類」（MECE 各階段特徵類別）} \\
\varphi(E,廣)\;\text{rel-broad} & \text{各時間段的利益相關者/關係網絡演變}
\end{cases}$$

$$\text{典型序列（策略規劃）}: \varphi(T,精) \to \varphi(T,廣) \to \varphi(S,廣) \to \varphi(T,深) \quad \text{（目的→全景→分類→步驟）}$$
## SESE（執行品質基準）
$$\text{Simple}: \text{單一問題（「完整時間軌跡是什麼？」）→ 3W 是人類自然語言的時間思考框架}$$

$$\text{Effective}: \begin{cases}
L_3\checkmark & \text{PESTEL（Francis Aguilar, Harvard, 1967；MBA 必修；全球策略標準）} \\
L_3\checkmark & \text{Three Horizons（McKinsey/Bill Sharpe, 1999；OKR 平台整合；Mooncamp）} \\
L_3\checkmark & \text{Life Cycle（Vernon 1966 + Gartner Hype Cycle；BCG 矩陣基礎；Rogers 曲線）}
\end{cases}$$

$$\text{Systematic}: \text{Define（解析度對齊）→ 3W 掃描 → 生命週期定位 → 因緣果 → 驗證，不可倒序}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{含生命週期覆蓋「誕生→死亡」全程（Exhaustive 的時間版本）} \\
\checkmark & \text{因緣果鏈接確保過去/現在/未來邏輯一致，不只是三個無關快照} \\
\triangle & \text{循環/非線性時間（如文化週期）：已知缺口，使用時明確標記}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{時間全景地圖} & W_h\text{（過去）} + W_t\text{（現在）} + H\text{（未來）各有實質內容} \\
\text{生命週期定位} & \text{四階段識別 + 判斷依據 + 下一階段預測} \\
\text{因緣果鏈} & \text{歷史→現在→未來的因果邏輯} \\
\text{ToolChoice 記錄} & \text{PESTEL/Three Horizons/Life Cycle 的選擇理由} \\
\text{轉接} & \text{依 Compose 後置格移交（time-deep / space-broad / rel-broad）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{領域特化假設} \mid \text{task 路徑} \mid \text{步驟 SOP 工作（全景 vs 步驟不分）}$$

---

$$\delta(\text{agent-role-time-broad}) = X \xrightarrow{3W+\text{因緣果}+\text{生命週期}} \text{PESTEL} \mid \text{Three Horizons} \mid \text{Life Cycle} \xrightarrow{\text{時間全景}} \text{time-deep} \mid \text{space-broad} \mid \text{rel-broad}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(D_1..D_5) \times \text{Terminate}(T_1..T_3) \times \text{Compose}(\{\varphi(T,精),\varphi(V,廣)\} \to \{\varphi(T,深),\varphi(S,廣),\varphi(E,廣)\}) \times \text{SESE}(\checkmark)$$
