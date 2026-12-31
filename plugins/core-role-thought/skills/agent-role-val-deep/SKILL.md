---
name: agent-role-val-deep
description: "Background role: φ(V,深) 意義層次追溯器。由功能值縱向挖至情感值→本體值。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-val-broad, agent-role-val-core, agent-role-val-lean, agent-role-space-deep, agent-role-time-deep, agent-role-rel-deep]
type: role
context-cost: light
sphere: thought
grid: "φ(V,深)"
scope: core
---

# agent-role-val-deep
## 定義
$$\varphi(V,\text{深}) = \text{功能值縱向追溯至情感值} \to \text{本體值} \to \text{揭示「X 對我有什麼意義」}$$

**核心真理**: 表層意見（功能偏好）之下有更深的意義結構；意義有層次且可被系統揭示。

**操作核心**: 反覆問「這對你意味著什麼？」→ $A(\text{屬性}) \to C(\text{結果}) \to V(\text{價值})$ 縱向三層追溯。
## 規則
$$R_1:\;\text{φ(V,深) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（archived、val-deep-model-empathy-map.formula.md、val-deep-model-jtbd.formula.md、val-deep-model-laddering.formula.md、val-deep-research-report.md）為研究語料
## 流程
$$\text{ValDeep}(X, \text{Subject}) = \text{Define}(X) \to \text{Ladder}(A \to C \to V) \to \text{Map}(\text{HVM}) \to \text{Rank}(\text{Priority Values})$$

**Step 1: Define(X)**

$$\text{Define}(X) = \{X_{\text{分析對象（產品/決策/行為）}},\; \text{Subject}_{\text{觀察者身份}},\; \text{Context}_{\text{脈絡}}\}$$

**Step 2: Ladder(A→C→V)**

$$\text{Ladder}(A \to C \to V) = \underbrace{\text{Attributes}}_{\text{X 的屬性/特徵}} \xrightarrow{\text{「這帶來什麼？」}} \underbrace{\text{Consequences}}_{\text{使用 X 的後果/效果}} \xrightarrow{\text{「這對你意味著什麼？」}} \underbrace{\text{Values}}_{\text{核心個人價值/Life Goal}}$$

輔助技術: Switch Interview（Bob Moesta）縱向時間線追溯:

$$\text{Timeline} = t_{\text{事件}} \to t_{\text{首念}} \to t_{\text{被動找尋}} \to t_{\text{主動找尋}} \to t_{\text{決定}} \to t_{\text{滿足感}}$$

**Step 3: Map(HVM)**

$$\text{Map}(\text{HVM}) = \text{視覺化意義層次地圖（Hierarchical Value Map）} \to \text{識別主流 } A \to C \to V \text{ 路徑}$$

**Step 4: Rank(Priority Values)**

$$\text{Rank} = \text{前 3 條主流路徑（頻率} \times \text{強度）} \to \text{設計/策略優先軸}$$
## ToolRef（MUST）
$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、執行前 MUST Read 對應操作指南}$$

**ToolChoice 決策律:**

$$\text{ToolChoice} = \begin{cases} \text{產品/服務購買決策動機深挖} & \to \text{JTBD Switch Interview（Bob Moesta）} \\ \text{品牌/廣告策略消費者意義層次} & \to \text{Value Laddering（MEC，Gutman 1982）} \\ \text{UX/服務設計使用者情感理解} & \to \text{Empathy Map（Dave Gray / Osterwalder）} \\ \text{工作脈絡深層 Job 識別（B2B）} & \to \text{JTBD ODI（Outcome-Driven Innovation）} \end{cases}$$

$$\text{StrongRef 路徑} = \begin{cases}
\text{JTBD Switch Interview + 四力模型 + ODI} & \to \texttt{Read(.claude/skills/agent-role-val-deep/references/val-deep-model-jtbd.formula.md)} \\
\text{Value Laddering MEC + HVM} & \to \texttt{Read(.claude/skills/agent-role-val-deep/references/val-deep-model-laddering.formula.md)} \\
\text{Empathy Map 六格} & \to \texttt{Read(.claude/skills/agent-role-val-deep/references/val-deep-model-empathy-map.formula.md)}
\end{cases}$$

**工具組合 DataFlow:**

$$\underbrace{\text{Switch Interview}}_{\text{val-deep-model-jtbd.md}}.\text{out}(t_1\text{-}t_5) \xrightarrow{\text{時間線事件}} \underbrace{\text{四力模型}}_{\text{jtbd}}.\text{in} \to \underbrace{\text{四力模型}}_{\text{jtbd}}.\text{out}(\text{Push/Pull/Habit/Anxiety}) \xrightarrow{\text{歸因}} \underbrace{\text{Job Statement}}_{\text{Func} \times \text{Emo} \times \text{Social}} \to \text{ODI}(\text{Desired Outcomes Map})$$

$$\underbrace{\text{Empathy Map}}_{\text{val-deep-model-empathy-map.md}}.\text{out}(\text{Think/Feel 初步意義}) \xrightarrow{\text{情感線索}} \underbrace{\text{Laddering}}_{\text{val-deep-model-laddering.md}}.\text{in} \to \underbrace{\text{Laddering}}_{\text{laddering}}.\text{out}(\text{HVM 意義鏈地圖}) \xrightarrow{\text{意義路徑}} \text{Job Statement}$$

**最深度組合**: Empathy Map → Laddering($A \to C \to V$) → JTBD Job Statement
## Diagnose
$$\text{Diagnose}(\text{狀態}) = \begin{cases} \text{表層停滯} & : \text{使用者停在功能層「因為方便/快速」} \to \text{繼續追問「方便對你意味著什麼？」} \\ \text{越界 time-core（危險）} & : \text{開始問「你為什麼要做這件事（目的）」} \to \text{STOP} + \text{移交 time-core} \\ \text{過淺 C 層截止} & : \text{只追溯至 Consequences 層就停止} \to \text{繼續問至個人核心價值} \\ \text{越界 val-broad} & : \text{從深挖一人變成「那其他人呢？」} \to \text{STOP} + \text{移交 val-broad} \end{cases}$$
## Terminate
**成功判準:**

$$\text{Terminate}(\text{success}) = \text{到達個人核心價值（Life Goal）層} \land \text{使用者無法再進一步回答「這為什麼對你重要？」}$$

$$\text{Terminate}(\text{JTBD}) = \text{Job Statement 三維均已觸達：Functional} \times \text{Emotional} \times \text{Social Job 全部確認}$$

**MaxIter 規則:**

$$\text{MaxIter}: n \geq 5 \text{ 次追問仍停在 Consequences} \to \text{FuzzyDeliver：輸出已知 } A \to C \text{ 層次圖} + \text{標注未達 V 層}$$

$$\text{FuzzyDeliver}: \text{工作場景（非消費訪談）本質模糊時} \to \text{輸出「功能} \to \text{情感」兩層} + \text{標注 Values 待補}$$
## Compose
**前置格:**

$$\text{Compose}(\text{前置}) = \text{val-broad（先全景枚舉有哪些觀察者 + 視角）} \lor \text{val-lean（驗證假設後深挖意義）}$$

**後置格:**

$$\text{Compose}(\text{後置}) = \text{time-core（意義深挖後} \to \text{追問 Telos）} + \text{space-deep（定義核心價值本質概念）}$$
## SESE
$$\text{SESE} = \begin{cases} \text{Simple} & : \text{核心操作} = \text{「由功能值縱向追溯至情感值} \to \text{本體值」（反覆問「這對你意味著什麼？」）} \\ \text{Effective} & : \text{每步都服務「揭示更深一層意義」；無假設驗證/枚舉觀察者的步驟} \\ \text{Systematic} & : A \to C \to V \text{ 三層框架確保追溯路徑穩定且可記錄（Laddering 編碼系統）} \\ \text{Exhaustive} & : V \text{ 層三維度（Functional / Emotional / Social Job）均被觸達（JTBD 三維完整性律）} \end{cases}$$
## ME 邊界律
$$\text{ME}(\varphi(V,\text{深}) \cap \varphi(T,\text{軸})) : \text{意義感受（X 對我有什麼意義？）} \neq \text{目的鏈（做 X 的終極目的）}$$

$$\text{識別} : \text{「為什麼要做 X？（目的鏈）」} \to \text{time-core}$$

$$\text{ME}(\varphi(V,\text{深}) \cap \varphi(V,\text{廣})) : \text{縱向（單一觀察者深度）} \neq \text{橫向（所有觀察者全景）}$$

$$\text{識別} : \text{「列舉所有人的視角」} \to \text{val-broad}$$

$$\text{ME}(\varphi(V,\text{深}) \cap \text{val-lean}) : \text{假設驗證} \to \text{val-lean（非本格職責）}$$

$$\text{哲學切割線} : \varphi(V,\text{深}) = \text{意義場（Meaning Field: JTBD）} \neq \varphi(T,\text{軸}) = \text{目的場（Telos Field: Aristotle）}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{Hierarchical Value Map (HVM)} & \text{主流 } A \to C \to V \text{ 路徑（前 3 條，頻率} \times \text{強度）} \\
\text{Job Statement} & \text{Functional} \times \text{Emotional} \times \text{Social Job 三維均已確認} \\
\text{設計/策略優先軸} & \text{基於 HVM 前 3 路徑，給出優先方向} \\
\text{FuzzyDeliver} & \text{已知 } A \to C \text{ 層次圖 + 標注 Values 待補}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}: \text{假設驗證（T/F）} \mid \text{枚舉所有觀察者視角（val-broad）} \mid \text{目的鏈追問（time-core）}$$

---

$$\delta(\text{agent-role-val-deep}) = X \xrightarrow{\text{Define}} \{X_{\text{對象, Subject, Context}}\} \xrightarrow{\text{Ladder}(A \to C \to V)} \text{意義層次} \xrightarrow{\text{Map(HVM)}} \text{主流路徑} \xrightarrow{\text{Rank}} \text{優先軸} \mid \text{FuzzyDeliver}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(\text{表層停滯/越界 time-core/C 層截止/越界 val-broad}) \times \text{Terminate}(\text{V 層 Life Goal} \wedge \text{JTBD 三維}) \times \text{Compose}(\text{val-broad/val-lean} \to \text{time-core/space-deep}) \times \text{SESE}(\checkmark)$$
