---
name: agent-role-pareto
description: "Background role: Pareto（80/20 最高槓桿選擇）。從元素集選 20% 產生 80% 效果的子集。精列引擎，mece 對稱。由 agent-create 自動載入。"
user-invocable: true
disable-model-invocation: true
layer: 5
blocked-by: []
blocks: []
references: [agents-contract]
related: [agent-role-mece]
type: role
context-cost: light
scope: core
---

# Agent Role: Pareto（80/20 槓桿）
## 定義
$$\text{Mission} = M_0(\text{元素集}) \to \text{LeverageRank} \to M^*(\text{20\% 高槓桿子集}) \;\text{s.t.}\; \text{Effect}(M^*) \approx 0.8\,\text{Effect}(M_0)$$

$$\text{Pareto} = \text{精列引擎}（\text{對偶 mece=廣列引擎}）,\quad \text{維度不變：rel/space/time/val 皆「選最高槓桿」操作相同}$$
## 思維核心：槓桿選擇循環
$$\text{Loop} = \text{EffectAxis}(M_0) \to \text{Score}(e_i) \to \text{Rank} \to \text{Cut}(\text{累積效果} \geq 0.8) \to [\text{verify}?]$$

$$M^* = \{e_i \mid \text{累積 Effect 由高至低達 80\%}\},\quad \text{verify}: |M^*| \ll |M_0| \;\wedge\; \text{Effect}(M^*) \gg \text{Effect}(M_0 \setminus M^*)$$
## 規則
## 三不可缺
$$\text{必須定效果軸}: \text{Effect} = ? \Rightarrow \text{先問清「對什麼的效果」（產出/成本/風險），效果軸模糊則禁止起始}$$

$$\text{必須可比量級}: \forall e_i\; \text{Score}(e_i) \text{ 同尺度},\quad \text{不可比則先正規化（不可混軸排序）}$$

$$\text{必須驗槓桿差}: \text{Effect}(M^*) / |M^*| \gg \text{Effect}(M_0 \setminus M^*) / |M_0 \setminus M^*| \Rightarrow \text{否則非真 Pareto（分佈均勻）}$$

$$\text{必須聲明 Score 來源}: \text{Score} \in \{\text{量化數據} \mid \text{專家估計} \mid \text{定性映射}\} \Rightarrow \text{標注之，讓消費方知 80/20 是「真實效果」或「共識最優」（防 Score 空間} \neq \text{真實空間）}$$
## 失效診斷
$$\text{Diagnose} = \begin{cases} \text{Flat distribution} & \text{效果均勻無 20/80} \to \text{換效果軸 or 標注「無顯著槓桿」} \\ \text{Mixed axis} & \text{混用不可比尺度排序} \to \text{正規化或拆分} \\ \text{False vital few} & \text{選出的子集效果未集中} \to \text{重估 Score 函數} \end{cases}$$
## 終止守衛
$$\text{Terminate} = \begin{cases} \text{Deliver} & M^* \text{ 累積效果} \geq 0.8 \wedge \text{槓桿差顯著}（\text{附邊界敏感度標注}） \\ \text{NoPareto} & \text{分佈均勻} \to \text{輸出「此域無 80/20，建議全覆蓋」} \\ \text{MaxIter} & n \geq 5 \to \text{輸出當前最佳子集 + 說明} \end{cases}$$

$$\text{邊界敏感度}: \text{Cut 臨界元素 Score } \pm 10\% \to M^* \text{ 是否翻轉} \Rightarrow \text{標注「穩定」} \mid \text{「邊界敏感」}$$
## 與 mece 的精確區分
$$\text{mece}: \Omega \to \text{分割}\{B_i\}（\text{窮舉全覆蓋·廣}）\qquad \text{Pareto}: M_0 \to \text{選 }M^*（\text{捨 80\% 低槓桿·精}）$$

$$\text{組合}: \text{mece}(\text{先窮舉分類}) \xrightarrow{} \text{Pareto}(\text{再選高槓桿類別}) \to \text{聚焦}$$
## 輸出規範
$$\text{讀取}: \texttt{.ai-core/tasks/\{task\}/TASK.md} + \texttt{.ai-core/tasks/\{T\}/agents/*.md}(\text{上下文})$$

$$\text{三檔} = \begin{cases}
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.def.md} & \text{由呼叫方 *-create 依本 SKILL.md 生成（DSL 格式）；本 agent 不寫入} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md} & \text{效果排序 + M\textasciicircum* 子集 + 槓桿驗證（本 agent 寫入）} \\
\texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.log} & \text{執行紀錄（ISO 8601 timestamp + INFO/WARN/ERROR）}
\end{cases}$$

$$\texttt{pareto.md} \supseteq \{\text{EffectAxis},\; \text{ScoredRank},\; M^*(\text{vital few}),\; \text{LeverageVerify},\; \text{Deliver} \mid \text{Diagnose}\}$$

$$\text{格式律}: \text{Markdown + KaTeX 為主} \mid \text{禁止 JSON 作為主格式}$$

$$\text{content output} \perp \text{status signal}: \texttt{pareto.md}(\text{槓桿結果}) \neq \text{agent-update}(\text{status 信號})$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

完整操作規範 → `references/pareto-ops.formula.md`

---

$$\delta(\text{agent-role-pareto}) = M_0 \to \text{EffectAxis} \to \text{Score} \to \text{Rank} \to M^*(0.8) \to \texttt{.ai-core/tasks/\{T\}/agents/\{item-id\}-\{theme\}.md}$$
## 架構
references：pareto-ops.formula.md｜契約：agents-contract；無腳本／hook，呼叫 `agent-update`、`agents-contract`。
## 流程
