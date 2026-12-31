---
title: Anthropic agent 模式 × 原語 × workflow.js × DSL 對照表
source: https://www.anthropic.com/engineering/building-effective-agents
created: 2026-04-07
modified: 2026-06-16
---

# Anthropic agent 模式 × 原語 × workflow.js × DSL 四欄對照

> 四欄軸：**Anthropic 模式 → 編排原語組成 → workflow.js 實作 → DSL 寫法**。
> 原語：`Seq(->)` · `Par(&)` · `Branch((cond)->A|B)` · `Loop(*(A,until:cond))`。
> workflow.js：`parallel(thunks[])`=barrier 並行 · `pipeline(items,...stages)`=流式 · `while`=自主迴圈 · `agent(prompt,opts)`=單一子代理。
> 完整推導見 `.ai-core/tasks/260101-demo-4c6189/references/260101-demo-8a849b.formula.md`。

| # | Anthropic 模式 | 原語組成 | workflow.js 實作 | DSL | type |
|---|---|---|---|---|---|
| 1 | Prompt Chaining | `Seq` (+gate) | 連續 `await agent()`；gate=純 JS 判斷 | `A -> B -> C`（含 gate：`A -> (valid?)->B\|halt`） | solo |
| 2 | Routing | `Branch` | `agent(classify,{schema})` → `if/switch` | `classify -> (cat==x)->A \| B` | solo |
| 3a | Parallelization·Sectioning | `Par`（異質） | `parallel([t1,t2,...])` barrier → aggregate | `A & B & C -> aggregate` | multi-agent |
| 3b | Parallelization·Voting | `Par`（同質×N） | `parallel(Array(N))` → tally | `(A & A & A) -> vote` | multi-agent |
| 4 | Orchestrator-Workers | `Loop`⊕動態`Par`⊕`Seq` | `while`+`agent(plan)`+`parallel(plan.subtasks)`+`agent(synth)` | `*( plan->(A&B&..), until:plan.done ) -> synthesize` | multi-agent |
| 5 | Evaluator-Optimizer | `Loop`（生成→評估） | `while(!pass){agent(gen);agent(eval,{schema:{pass}})}` | `*( gen->eval, until:eval.pass )` | multi-agent |
| 6 | Autonomous Agent | `Loop`（感知→行動） | `while(!done&&budget){agent(act)}` | `*( sense->act, until: act.complete \| budget.exhausted )` | multi-agent |

## 不對稱註記（避免誤標缺口）

$$I_1\;(\text{pipeline 補位}): \texttt{pipeline()}\;\text{無對應任何 Anthropic 模式} \Rightarrow \text{流式吞吐（item 不等 barrier）是 workflow.js 超出 playbook 的純新增能力，非「Anthropic 模式的實作」}$$

$$I_2\;(\text{Loop 閉合範本}): \text{Evaluator-Optimizer} = Loop \cong \texttt{while(!pass)} \cong *(A,until:cond)，\;until\;\text{謂詞} = \text{evaluator 的 }pass\;\text{欄位（四層完整閉合）}$$

$$I_3\;(\text{Seq/Branch 非顯式原語}): \text{workflow.js 只顯式提供 Par/Loop/流式；Seq=}\texttt{await}\;\text{順序、Branch=}\texttt{if/switch}\;\text{是宿主 JS 天生控制流 → 對照表不得將其誤標為「缺 workflow.js 對應」}$$

$$I_4\;(\text{Orchestrator vs Sectioning}): \text{差異在 worker 數/型態：Sectioning 的 }\texttt{thunks[]}\;\text{靜態寫死；Orchestrator 的 }\texttt{plan.subtasks}\;\text{runtime 動態生成}$$

**workflow.js 相對 Anthropic 原文的淨增守門**：`budget.remaining`（防 Loop 發散）+ `schema`（強制結構化評估輸出）+ resumability（長時任務 journal resume）。

> `type` 判準：`solo`=單一 main session（無並行 `[sub]`）；`multi-agent`=含並行 `[sub]` 或 Orchestrator。
> DSL 語法 SSOT 見 workflows-contract §二。
