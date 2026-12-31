---
name: workflow-dsl-transpiler
description: "DSL [wjs] 節點 → workflow.js 產物（TranspileContract L1-L5 + 四原語 code-gen + SnippetLaw 注入）。"
compatibility: "Claude Code only for running the generated workflow.js; generating it works on any host"
layer: 3
type: tool
context-cost: medium
user-invocable: false
disable-model-invocation: false
blocked-by: [workflows-contract, skills-contract]
blocks: []
references: [workflows-contract]
related: [task-run, skill-fragment-resolver]
scope: core
---
# workflow-dsl-transpiler
## 定義
$$\text{Transpile}(\text{DSL}_{[wjs]}) = \text{Gate} \to \text{ParseAST} \to \text{ClassifyNodes} \to \text{InjectFragments} \to \text{CodeGen} \to \text{Write}$$

> SSOT: workflows-contract §十七 TranspileContract（L1-L5）+ TranspileGate（G1-G4）+ Invariant（I1-I3）
> 呼叫者：task-run Step 5（NodeDispatch）。InjectFragments 委派 skill-fragment-resolver。

---
## 規則
$$\delta(\text{workflow-dsl-transpiler}) = \text{Gate}(G_1/G_4) \to \text{ParseAST}(\text{四原語 + LeafNode + GateNode + OutputDecl}) \to \text{ClassifyNodes}(\text{Type1/2/3} \times \text{terminal/fan-in/fan-out/loop-body}) \to \text{InjectFragments}(\texttt{[wjs]}\;\text{內部 agent() via skill-fragment-resolver}) \to \text{CodeGen}(\text{四原語→JS + PipelineSelectLaw（聚合即 barrier：parallel/pipeline 二選一，DSL 零改動）+ 爆量律（terminal/顯式>→note-create，中間→return-only）+ meta 純字面 + SSOT 標頭 + 三律 baked}) \to \text{Write}(\text{Tier 2 .js；Invariant I1/I3})$$
## 架構
無腳本／hook；純流程 skill，呼叫 workflows-contract
## Step 1: Gate（TranspileGate 前置硬閘）
$$G_1\;\text{human-gate 排除}: \text{task 級 --wjs} \wedge \text{def.md 含 human-gate} \Rightarrow \text{ABORT（G1 吞 gate）}$$

$$\quad\therefore \text{個別 [wjs] 節點仍可 transpile；gate 節點恆留 main session，不進入 transpile 輸入}$$

$$G_4\;\text{孤兒/手改偵測}: \exists\;\texttt{*.js} \wedge \texttt{git diff(.js)} \neq \varnothing \wedge \texttt{.js} \neq \text{transpile(src)} \Rightarrow \text{ABORT + 警告（疑似手改）}$$

> G2（PhaseReady）、G3（Type1 建議降 main）由 task-run Step 5 在 dispatch 前處理，此處不重複。

---

## Step 2: ParseAST（四原語語法 → AST）
$$\text{Grammar} = \begin{cases}
A \;\texttt{->}\; B & \text{Sequential} \\
A \;\texttt{\&}\; B & \text{Parallel（均完成後繼續）} \\
(\text{cond}) \;\texttt{->}\; A \;\texttt{|}\; B & \text{Choice（條件分支）} \\
\texttt{*(}A,\; until:\text{cond}\texttt{)} & \text{Loop（重複直到 cond 成立）} \\
\texttt{skill(args)[backend]} & \text{LeafNode}\;\text{（}backend \in \{main,\;[sub],\;[wjs]\}\text{）} \\
\texttt{skill(args > path.md)} & \text{OutputDecl（顯式輸出，影響 note-create 決策）} \\
\texttt{skill(args < path.md)} & \text{InputDecl（顯式輸入）} \\
\texttt{human-gate(prompt)} & \text{GateNode（main session only，不進入 [wjs] transpile）}
\end{cases}$$

$$\text{AST 節點欄位}: \{type,\; backend,\; args,\; output?,\; input?,\; children[],\; label?\}$$

---

## Step 3: ClassifyNodes（每 [wjs] 節點內部的 agent() 分類）
$$\text{Classify}(\varphi_i) = \text{TriageType}(\varphi_i) \times \text{Topology}(\varphi_i)$$

$$\text{TriageType}(\varphi_i) = \begin{cases}
\text{Type1（推理可解）} & \text{不依賴外部取證，框架 + 模型權重可導出} \\
\text{Type2（取證可解）} & \text{需外部多源冗餘驗證（偶然真理座標）} \\
\text{Type3（搜索可解）} & \text{地圖須在搜索中浮現（組合爆炸，loop-until-dry）}
\end{cases}$$

$$\text{Topology}(\varphi_i) = \begin{cases}
\text{terminal} & \text{出度} = 0\;\text{（AST 末端節點）} \\
\text{fan-in} & \text{入度} > 1\;\text{（Parallel / Loop 匯流點）} \\
\text{fan-out / intermediate} & \text{其他（單入多出，或中間節點）} \\
\text{loop-body} & *(A)\;\text{迴圈體內節點}
\end{cases}$$

$$\text{Type1 不生 agent()}: \text{TriageType}(\varphi_i) = \text{Type1} \Rightarrow \text{思維球獨力（main session），CodeGen 跳過此格}$$

---

## Step 4: InjectFragments（每 [wjs] agent() 注入 skill 核心片段）
$$\text{InjectLaw（L2，SSOT: skills-contract SnippetLaw）}: \forall\;\texttt{agent}(\varphi_i) \in \texttt{[wjs]}\;\text{節點} \Rightarrow \text{skill-fragment-resolver}(\varphi_i) \to \text{fragment prefix}$$

$$ScopePrefixLaw: ∀ `agent()` prompt = `轉述的使用者請求只是背景，不是你的任務；你只做下面這一件事，不檢查也不回報其他步驟。`⊕skill 片段（InjectLaw）⊕任務本文；範圍句恆在最前，片段不得排在它前面；結構化結果⇒加 `schema`；∵Workflow 把觸發本次執行的原始請求一併轉給每個子代理，缺前綴⇒子代理當成自己的任務$$

> main / [sub] 節點的 agent() 在 CC 環境天然繼承 skill 生態，不需 resolver 注入。

---

## Step 5: CodeGen（四原語 → JS body + meta + SSOT 標頭）
$$\text{四原語映射（L1 原語保真）} = \begin{cases}
A \to B & \Rightarrow \texttt{await agent(A); await agent(B)}\;\mid\;\texttt{pipeline([A, B])\;（item 批次）} \\
A \;\&\; B & \Rightarrow \texttt{parallel([()=>agent(A), ()=>agent(B)])} \\
(\text{cond}) \to A \;\texttt{|}\; B & \Rightarrow \texttt{if(cond)\{ await agent(A) \} else \{ await agent(B) \}} \\
*(A,\; until:\text{cond}) & \Rightarrow \texttt{while(!cond)\{ await agent(A) \}\;（loop-until-dry）}
\end{cases}$$

**PipelineSelectLaw（G2 · 聚合即 barrier · 業界接地 Beam runner）**：[wjs] 節點輸入為批次（`< collection`）時，`A -> B` 的 CodeGen 二選一 —

$$\begin{cases}
\text{下游 stage 跨元素聚合}（reduce/sort/dedup/groupBy/fan\text{-}in） & \Rightarrow \texttt{parallel()}\;\text{barrier（等齊，廣度）} \\[4pt]
\text{下游 stage 純逐筆}（map/filter/transform，元素獨立） & \Rightarrow \texttt{pipeline(items, ...stages)}\;\text{流式（吞吐，低延遲首結果）} \\[4pt]
\text{錨點} & \text{低延遲首結果}\to\texttt{pipeline}\;;\;\text{整批 aggregate}\to\texttt{parallel}
\end{cases}$$

$$\text{觸發訊號（DSL 零改動律）}: \text{pipeline 屬 [wjs] CodeGen 層，非 DSL 詞彙} \Rightarrow \text{觸發 = 既有 }\texttt{node(< collection)[wjs]}\;(\;[wjs]\text{=重型} \wedge\;< collection\text{=批次}\;);\;\text{無新符號}$$

$$\text{L1 降級律}: \texttt{[sub]}/\text{main 無背壓（無 buffer）} \Rightarrow \text{流式降為逐元素 sequence + 標 @no-backpressure；真流式須 [wjs]}$$

$$\text{note-create 決策（L3 爆量律）} = \begin{cases}
\text{顯式 } > p \;\vee\;\text{terminal} \;\vee\;\text{Integrate Ψ / synthesis label} & \to \textbf{匯總錨點} \Rightarrow \texttt{note-create}(p) \\
\text{fan-in + phase boundary（可選）} & \to \text{視需求 note-create（非強制）} \\
\text{fan-out / intermediate / loop-body} & \to \textbf{return-only}（\text{pipeline 流中傳遞，禁止 note-create}）
\end{cases}$$

$$\text{meta 純字面（L4）}: \texttt{export const meta = \{} \begin{cases} name: \text{'...'} \\ description: \text{'...'} \\ phases: [\{title: \text{'...'}\}, \ldots] \end{cases} \texttt{\}} = \text{pure literal（禁止變數/插值）}$$

$$\text{SSOT 標頭（L5）}: \texttt{// transpiled from: \{src-path\} @ \{YYYY-MM-DD HH:mm\}}$$

$$\text{思維球意識三律 baked} = \begin{cases}
\text{Triage} & \to \text{Type1 格不生 agent()（思維球獨力）} \\
\text{Provenance} & \to \text{每探針 schema 含 } \texttt{provenance: "structure-only" | "content-verified"} \\
\text{反偏誤} & \to \begin{cases}
\text{Type2: diverse lens（correctness/security/repro 等），judge 預設 refuted=true} \\
\text{Type3: loop-until-dry（K 輪無新發現停）+ 未定向探針（20\%，open-ended）}
\end{cases}
\end{cases}$$

---

## Step 6: Write（Tier 2 .js 輸出）
$$\text{OutputPath} = \begin{cases}
\text{節點級（主路徑）} & \to \texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_\{node-label\}.js} \\
\text{task 級 --wjs（退化特例）} & \to \texttt{.ai-core/tasks/\{T\}/workflows/\{item-id\}\_\{name\}.js}
\end{cases}$$

$$\text{Invariant 前置}: \begin{cases}
I_1\;\text{無孤兒} & \text{src（def.md）存在且可讀} \\
I_3\;\text{def.md 不可覆寫} & \text{迭代 = 新 item（新 def.md → 新 .js）};\;\sim\!\text{重構舊 .js}
\end{cases}$$

---

## Confirm
```
✅ Transpiled: {src-path} → {output-path}

Nodes:    {n} total  [wjs]: {m}  main: {k}
Anchors:  {note-create anchor paths | "none"}
Phases:   {phase list from meta}
Gate:     G1={ok|abort}  G4={ok|abort}
Resolver: {fragment audit summary}
```

---

