---
name: workflow-role-complete
description: "Workflow 角色：完備三鏡（mece & sese & pareto 並行合流）。零重疊零盲點＋簡單完整＋80/20 槓桿，一次檢查交付物是否完備。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract]
related: [task-run, agent-role-mece, agent-role-sese, agent-role-pareto, workflow-role-audit, workflow-role-truth, note-complete]
type: role
context-cost: light
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] \"對象或範圍\""
scope: core
---
# Workflow Role: Complete（完備三鏡）
## 定義
$$\text{Complete}(X) \equiv \texttt{/task-run -w "agent-role-mece \& agent-role-sese \& agent-role-pareto"}；\;\text{固化為具名 role（使用者 261106 指定名）}$$

$$\text{Complete}(X) = \big(\text{MECE}(X) \parallel \text{SESE}(X) \parallel \text{Pareto}(X)\big) \to \text{Merge} \to \text{note-create}(\text{complete-report})$$

$$\text{三鏡}: \begin{cases} \text{MECE} & \to \text{漏什麼}（\text{盲點}）\oplus\text{哪裡重疊}（\text{重複}） \\ \text{SESE} & \to \text{是否簡單}\wedge\text{有效}\wedge\text{系統}\wedge\text{窮盡}（\text{Simple}\leftrightarrow\text{Exhaustive 張力}） \\ \text{Pareto} & \to \text{哪 20\% 決定 80\% 效果}（\text{先補／先看}） \end{cases}$$

$$\text{Merge} = \text{缺口}(\text{MECE.CE} \cup \text{SESE.E}) \oplus \text{冗餘}(\text{MECE.ME} \cup \text{SESE.S}) \to \text{Pareto 排序} \to \text{修正清單（高槓桿在前）}；\;\text{三鏡互斥結論} \to \text{並列標衝突，}\neg\text{自行抹平}$$

> 與 `note-complete` 區分：`note-complete`＝筆記補槽成品（會改 note）；本 role＝唯讀檢查任一交付物是否完備（只出報告，不改對象）。
## 規則
$$\delta(\text{workflow-role-complete}) = \begin{cases} (-t\;T) \to \text{task-read}(T) \to (\text{MECE}(>\text{mece.md}) \parallel \text{SESE}(>\text{sese.md}) \parallel \text{Pareto}(>\text{pareto.md}))[sub] \to \text{Merge}(\text{缺口}\oplus\text{冗餘}\to\text{Pareto 排序}) \to \text{note-create}(T/\text{references/complete-report.formula.md}) \\ \sim(-t\;T) \to (\text{MECE} \parallel \text{SESE} \parallel \text{Pareto}) \to \text{Merge} \to \text{note-create}(\text{complete-report.formula.md}) \end{cases} + \neg\text{改對象（唯讀；唯 Climb 例外）} + \text{PhaseReady Gate} + \text{OutputSpec}$$
## 架構
呼叫 workflows-contract；Climb 用 `scripts/role_eval.py`（用法見檔頭；例子放任務 references，不進本包）
## 流程
## Pipeline DSL 模板
$$\text{Pipeline} = \begin{cases}
(-t\;T) & \to \text{task-read}(T) \to (\text{MECE} \parallel \text{SESE} \parallel \text{Pareto})[sub] \to \text{note-create}(T/references) \\
\sim(-t\;T) & \to (\text{MECE} \parallel \text{SESE} \parallel \text{Pareto}) \to \text{note-create}(complete\text{-}report)
\end{cases}$$

```python
# task-based（-t T）
(-t T): task-read({T}):
    agent-role-mece(scope > agents/mece.md)[sub]
        & agent-role-sese(scope > agents/sese.md)[sub]
        & agent-role-pareto(scope > agents/pareto.md)[sub]
    -> note-create({T}/references < agents/mece.md, < agents/sese.md, < agents/pareto.md)

# ad-hoc（~(-t T)）
~(-t T): agent-role-mece(scope) & agent-role-sese(scope) & agent-role-pareto(scope)
    -> note-create(complete-report)
```

## 範例
```bash
/task-run -w complete "中心卷軸 SCROLL.md 是否完整涵蓋本週子卡進展"
/task-run -t my-task -w complete "r02 方案書"
```

## 適用情境
$$\text{Use When}: \text{交付前檢查完備性（清單、卷軸、方案、規格）}；\;\text{需攻擊假設} \to \text{audit}；\;\text{需反覆調研收斂} \to \text{truth}（\text{已內含本組合}）；\;\text{要修根因並套用到既有與未來物件} \to \text{iterate}（\text{以本 role 收尾驗收}）；\;\text{只出根因與方案} \to \text{review}$$

## Climb（對象是 role 時的補完，選用）
$$\text{Climb}(r)\Leftarrow\text{交辦明說要補}\wedge r\text{ 有驗收例子（公開}\ge2\text{、保留}\ge1\text{）}；\;\text{否則維持唯讀，只出報告}$$

$$\text{run}(T_0)\to\Big[\text{Merge 首條缺口}\to\text{施工分支補一段}\to\text{run}(T_{i})\to\texttt{gate}=\begin{cases}KEEP&\to\text{commit},\;T_0\leftarrow T_i\\REVERT&\to\text{還原該段}\\UNKNOWN&\to\text{補跑∨補例子，}\neg\text{當通過}\end{cases}\Big]^{*}\;\text{至無缺口}\vee\text{連 2 次 }REVERT\vee\text{已近滿分（先加難題）}；\;\text{刪減}\to\texttt{gate --no-worse}(\text{合併後最終版})$$

- 一次只補一段；補的人不讀保留題（只看通過數）；例子不足 → 先補例子，不改 role；不為過題改例子（改例子須另一模型提出並重量 $T_0$）。

## PhaseReady Gate
$$\text{PhaseReady}(\text{note-create}) \Leftrightarrow \text{mece.status} = \text{sese.status} = \text{pareto.status} = completed$$

## Output Spec
```
content output:
  task-based:  tasks/{T}/references/{item-id}-complete-report.formula.md
  ad-hoc:      complete-report.formula.md

tracking files（由 task-run 管理，role MUST NOT 寫入）:
  workflows/{item-id}_complete.{def.md, md, log}
```

## Frontmatter 補充
```yaml
nodes:
  - task-read
  - agent-role-mece
  - agent-role-sese
  - agent-role-pareto
  - note-create
```

---

