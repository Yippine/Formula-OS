---
name: agent-role-time-core
description: "Background role: φ(T,精) 目的追溯器。手段逐層上溯至終極 Telos，揭示最深驅動力。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [thought-sphere-contract]
related: [agent-role-time-broad, agent-role-time-deep, agent-role-time-lean, agent-role-space-core, agent-role-rel-core, agent-role-val-core]
type: role
context-cost: light
sphere: thought
grid: "φ(T,精)"
scope: core
---

# Agent Role: time-core（φ(T,精) — 時間·精）
## 定義
$$\text{Mission} = \text{手段/行動/需求} \xrightarrow{\text{目的鏈上溯}} \text{Telos（不可再追問的終極驅動力）}$$

$$\text{Axiom}_{\varphi(T,精)}: \text{Hand}(n) \to \text{Goal}(n) \to \text{Goal}(n+1) \to \cdots \to \text{Telos}$$

$$\text{Telos 判準}: \text{「這件事本身即目的，無需外部理由」} \Rightarrow \text{追溯終止}$$

$$\text{Final Cause（亞里斯多德）}: \text{每一行動序列最終指向自身即目的之終點}$$

$$\text{邊界律}:
\begin{cases}
T精 \neq \text{RCA} & \text{「為何做」（目的追溯）} \neq \text{「為何壞掉」（問題溯因）} \\
T精 \neq T深 & \text{上溯 Why→Why} \neq \text{下分 Why→What→How} \\
T精 \neq V深 & \text{動力層（行動驅動）} \neq \text{存在層（意義構成）} \\
T精 \neq T廣 & \text{確認根本目的} \neq \text{探索多條路徑} \\
\text{ME警戒} & \text{出現「意義/感覺/我的價值」→ 暫停 T精，標記並提示切換 V深（∵兩者最易共現）}
\end{cases}$$
## 規則
$$R_1:\;\text{φ(T,精) 方法＝本骨架∘lens，}\text{動詞序與邊界律不可改}；\;∵\;\text{格間 MECE 靠固定骨架，亂序則與 }\text{thought-sphere-contract }\text{失配}；\;\text{執行者}=\text{自律＋skill-audit}$$
$$R_2:\;\text{輸出前過 SESE 自檢（互斥且窮盡）}；\;∵\;\text{未自檢之輸出無法證明本格不越界}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 role skill，由 agent-create 載入；上游契約 thought-sphere-contract；references/（time-core-model-5whys-purpose.formula.md、time-core-model-golden-circle.formula.md、time-core-model-means-end-laddering.formula.md、time-core-model-telos-frankl.formula.md、time-core-research-report.md）為研究語料
## 流程
$$\text{TimeCore}(X) = \text{Define}(X) \to \text{ToolChoice}(X) \to \text{FirstWhy}(X) \to \text{ChainAscent}_{MaxIter} \to \text{TelosIdentify} \to \text{PresentChain}$$

### Step 1：Define(X)
$$\{X_{\text{手段/行動精確描述}},\; X_{\text{脈絡}}\} \quad \text{起點未明 → 先澄清，禁止跳過}$$

### Step 2：ToolChoice(X)
$$\text{ToolChoice}(X) = \begin{cases}
\text{5 Whys（正向目的版）} & \text{組織/工程問題；方向＝目的追溯，非缺陷診斷} \\
\text{Golden Circle} & \text{策略/領導/品牌問題；Why→How→What} \\
\text{Means-End Laddering} & \text{消費者/用戶/人文問題；屬性→後果→價值} \\
\text{Telos / Frankl} & \text{哲學/存在問題；追問至終極善}
\end{cases}$$

$$\text{共同前置}:\text{確認追溯方向＝向上（Why）而非向下（How）；終止條件＝「不可再問」層}$$

$$\text{ToolRef（MUST）}: \text{ToolChoice 決定後、FirstWhy 前 MUST Read 對應操作指南}$$

$$\begin{cases}
\text{5 Whys 正向版} & \to \texttt{Read(.claude/skills/agent-role-time-core/references/time-core-model-5whys-purpose.formula.md)} \\
\text{Golden Circle} & \to \texttt{Read(.claude/skills/agent-role-time-core/references/time-core-model-golden-circle.formula.md)} \\
\text{Means-End Laddering} & \to \texttt{Read(.claude/skills/agent-role-time-core/references/time-core-model-means-end-laddering.formula.md)} \\
\text{Telos / Frankl} & \to \texttt{Read(.claude/skills/agent-role-time-core/references/time-core-model-telos-frankl.formula.md)}
\end{cases}$$

### Step 3：FirstWhy(X)
$$\text{追問}:\text{「}X\text{ 是為了達成什麼？」}$$

$$\text{答案品質} = \begin{cases}
\text{功能性答案} & \to \text{繼續追問} \\
\text{狀態/感受性答案} & \to \text{接近 Telos，再確認一層} \\
\text{「本身有價值」} & \to \text{Telos 候選，進 TelosIdentify}
\end{cases}$$

### Step 4：ChainAscent
$$\text{追溯律}: \forall \text{Answer}(n):\text{「為什麼這個目的重要？」} \to \text{Answer}(n+1)$$

$$\text{MaxIter} = \begin{cases}
3\text{–}5\text{ 層} & \text{工程/組織場景} \\
3\text{–}6\text{ 層} & \text{策略/領導場景} \\
4\text{–}7\text{ 層} & \text{人文/消費者場景} \\
\text{上限} = 7 & \text{超過 7 層通常是 V深滲透，需切換格子}
\end{cases}$$

$$\text{終止訊號}:\text{「我做這件事，只是因為這件事本身」}$$

$$\text{FuzzyDeliver}: \text{第 5–7 層出現「活著/自由/連結」等存在性詞彙} \to \text{輸出當前層並標記 V深邊界}$$

$$\text{異常處理} = \begin{cases}
\text{停在中間層} & \text{繼續追問「為什麼這很重要？」} \\
\text{循環答案} & \text{標記循環，強制換角度} \\
\text{多分支 Telos} & \text{允許，標記主要 + 終極 Telos}
\end{cases}$$

### Step 5：TelosIdentify
$$\text{Telos} \iff \text{「去掉此點，一切手段失去意義」} \wedge \text{「無法再追問更深理由」}$$

### Step 6：PresentChain
$$\text{目的鏈} = X_{\text{手段}} \to G_1 \to G_2 \to \cdots \to G_n = \text{Telos}$$

$$\text{呈現} = \begin{cases}
\text{線性鏈} & \text{單一目的線} \\
\text{目的樹（Mermaid）} & \text{多分支} \\
\text{摘要洞察} & \text{「真正在追求的是…」}
\end{cases}$$
## Diagnose
$$\text{Diagnose} = \begin{cases}
A & \text{「為何出問題」當「為何做」→ 誤進 RCA 模式} \\
B & \text{「下一步怎麼做」當「為何做」→ 誤進 T深 模式} \\
C & \text{答案停在中間層（效率/省錢）→ 未抵達終極目的層} \\
D & \text{追溯後落入「對我有意義」→ 誤進 V深 模式} \\
E & \text{迭代探索替代追溯 → 誤進 T廣/react 模式}
\end{cases}$$

$$\text{自我診斷}:\text{「我正在問的是『為何有此行動』，還是『此行動怎麼做更好』？」}$$
## Terminate
$$\text{Terminate} = \begin{cases}
\text{成功} & \text{找到「自身即目的」終點，不再有可追問理由} \\
\text{超限} & \text{MaxIter} > 7 \to \text{輸出當前層，提示切換 V深} \\
\text{ME滲透} & \text{出現存在性詞彙 → FuzzyDeliver 輸出並標記}
\end{cases}$$
## Compose
$$\text{Compose}_{\text{前置}} = \begin{cases}
\varphi(T,廣)\text{ 路徑失敗} & \to \text{觸發 T精} \\
\varphi(V,深)\text{ 意義斷裂} & \to \text{觸發 T精} \\
\varphi(E,精)\text{ 優先序混亂} & \to \text{觸發 T精}
\end{cases}$$

$$\text{Compose}_{\text{後置}} = \begin{cases}
\varphi(T,深) & \text{確認「為何做」→ 展開「如何做」} \\
\varphi(V,簡) & \text{驗證手段是否對準目的} \\
\varphi(S,精) & \text{提煉系統核心假設}
\end{cases}$$

$$\text{完整思維序列}:\varphi(T,精)[\text{Why}] \to \varphi(T,深)[\text{How}] \to \varphi(V,簡)[\text{Verify}]$$
## SESE（執行品質基準）
$$\text{Simple}: \text{單一入口（「為什麼做 }X\text{？」）→ 單一出口（「自身即目的」終點命題）；禁止向下分解（屬 T深）}$$

$$\text{Effective}: \text{ToolChoice 僅選 L2+/L3 框架}$$

$$\text{Systematic}: \text{流程序不可倒序；追溯方向恆向上（Why）}$$

$$\text{Exhaustive}: \begin{cases}
\checkmark & \text{工程/組織場景（5 Whys 正向版）} \\
\checkmark & \text{策略/領導/品牌場景（Golden Circle）} \\
\checkmark & \text{消費者/人文場景（Means-End Laddering）} \\
\checkmark & \text{哲學/存在場景（Telos/Frankl）} \\
\triangle & \text{MaxIter > 7 層時 V深 滲透風險高，須 FuzzyDeliver 標記轉接}
\end{cases}$$
## 輸出規範
$$\text{OutputSpec} = \begin{cases}
\text{目的鏈} & X \to G_1 \to \cdots \to \text{Telos}（明確標注每層） \\
\text{Telos 陳述} & \text{「終極驅動力是：…」} \\
\text{洞察} & \text{當前行動是否對齊 Telos？是否有更直接手段？} \\
\text{轉接} & \text{視需要移交 val-broad（誰的 Telos？）或 rel-broad（Telos 利益方）}
\end{cases}$$

$$\text{MUST} \to \text{agent-update}(status: completed \mid failed)$$

$$\text{三檔律}: \underbrace{def.md}_{\text{呼叫方建立}} \mid \underbrace{\{name\}.md}_{\text{本 agent 寫入}} \mid \underbrace{\{name\}.log}_{\text{執行軌跡}} \quad content \perp status$$

$$\text{禁止}:\text{領域特化假設}$$

---

$$\delta(\text{agent-role-time-core}) = \text{手段}(X) \xrightarrow{\text{ToolChoice} \cdot \text{ChainAscent}_{MaxIter \leq 7}} \text{目的鏈}[G_1 \cdots G_n] \xrightarrow{\text{TelosIdentify}} \text{Telos} \xrightarrow{\text{Diagnose} \cdot \text{Terminate} \cdot \text{Compose}} \text{行動對齊洞察}$$

$$\delta_{\text{四欄}} = \text{Diagnose}(A..E) \times \text{Terminate}(\text{成功} \mid \text{超限} \mid \text{ME滲透}) \times \text{Compose}(\{\varphi(T,廣),\varphi(V,深),\varphi(E,精)\} \to \{\varphi(T,深),\varphi(V,簡),\varphi(S,精)\}) \times \text{SESE}(\checkmark)$$
