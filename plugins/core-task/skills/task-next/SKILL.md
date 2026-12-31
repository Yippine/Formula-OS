---
name: task-next
description: "task-run item 完成後的續航決策 checkpoint：評估 context/UI驗收/blocking，輸出繼續/新對話指引與下一條 /task-run 指令。"
argument-hint: "[-t T]"
user-invocable: true
layer: 2
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: [tasks-contract]
related: [task-run, task-update]
scope: core
---

# Task Next（Task 續航決策 Checkpoint）
## 定義
$$\text{TaskNext} = \text{StateRead} \to \text{Evaluate} \to \text{Decide} \to \text{Act} \to \text{Dashboard}$$
## 規則
> 呼叫時機：task-run Step 6 auto-chain（task 模式）或使用者手動 `/task-next`
> 使用者語境觸發：`{傳承|保存|傳遞|切換|新對話}` + 對話切換語境 → 等同直接呼叫 /task-next
## 架構
references＝`references/confirm.template.md`；契約／依賴＝tasks-contract
## 流程
## Step 1: StateRead
$$\text{task} = -t\,T \mid \text{context-inferred}$$

$$\text{StateRead} = \text{Read}(\text{TASK.md}) + \text{Read}(\text{completed item state}) + \text{CtxSource} + \text{EstimateRound}(\text{references/ r\#\# 輸出計數})$$

$$\textbf{CtxSource（上下文用量來源）} = \begin{cases}
\text{session 情境（session-mode 開啟）} & \to \texttt{python3 "\$S" budget \{session\_id\} --role develop}\;（S 定位見下註） \to \{used,\theta,over,stale\}；\;\theta \leftarrow \texttt{personas/fos/ledgers/session.json}\;(develop\;20\%，\text{不分難易同一門檻}) \\
\text{非 session 情境} & \to \text{沿用原估計：}\text{context\%} + \text{turns}\;（\text{門檻見}\;C_{1a},C_{1b}）
\end{cases}$$

> S 定位（core-task 與 core-session 不同包，PackageLocalLaw）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; S=$(xpkg sessions-contract scripts/session_views.py) || exit 3`（XpkgSh v1；找不到 → XPKG_MISSING 停）；`budget` 子命令內部再以同律定位 core-foundation `hooks/session_budget.py`（同根 ≻ FOS 工作樹 ≻ 快取最高版）。

$$\text{session 情境}: stale \vee \text{缺檔} \to \textbf{不自動收尾}，\text{僅提示一行「ctx 資料缺失／逾時，未自動收尾」}，C_{1}\leftarrow\bot；\;over=\top \to C_{1b}\;(\text{達 }\theta)\;；\text{否則 } C_{1a}=C_{1b}=\bot（\text{仍可由 turns>30／multi-agent 觸發 }C_{1a}）$$

> **ChainLaw（skills-contract）**：session-next ⊃ AutoChain{git-commit, task-next}；被 session-next 串接時，本 skill 的 **Decision** 供 session-next 採用（θ 以 session 情境為準）；本 skill 可單跑，不依賴 session-next。

## Step 2: Evaluate
$$E = \{C_0(\text{Gate Fail}),\; C_1(\text{context}),\; C_2(\text{UI 驗收}),\; C_3(\text{blocking}),\; C_4(\text{remaining items})\}$$

$$C_0: \text{task-run CompletionGate} = Fail$$

$$C_{1a}: \text{（非 session）context\%} \geq 50\% \vee \text{turns} > 30 \vee \text{multi-agent item（heavy context）} \quad \text{（建議切換）}$$

$$C_{1b}: \text{（非 session）context\%} \geq 70\% \;\vee\; \text{（session）}over=\top \quad \text{（Θ3 強制截斷，不詢問）}$$

$$C_2: \text{completed item output 含 UI 可見變更（頁面/報表/表單/component）}$$

$$C_3: \text{TASK.md blocked\_by} \neq \emptyset$$

$$C_4: \exists\; \text{pending items in TASK.md}$$

## Step 3: Decide
$$\text{Decision} = \begin{cases}
retry           & C_0 \\
done            & \sim C_0 \wedge \sim C_4 \\
block           & \sim C_0 \wedge C_3 \\
force\_new\_chat & \sim C_0 \wedge C_{1b} \wedge \sim C_3 \quad \text{（Θ3 強制，不詢問）} \\
new\_chat       & \sim C_0 \wedge C_{1a} \wedge \sim C_{1b} \wedge \sim C_3 \\
ui\_pause\;(\text{item 有驗收指令且無 look，通過}\Rightarrow\neg C_2)       & \sim C_0 \wedge C_2 \wedge \sim C_{1a} \wedge \sim C_3 \\
continue        & \sim C_0 \wedge \sim C_{1a} \wedge \sim C_2 \wedge \sim C_3 \wedge C_4
\end{cases}$$

> 優先序：$retry > done > block > force\_new\_chat > new\_chat > ui\_pause > continue$

## Step 4: Act
> **ReorderOwner**：task-next＝續航決策點，也是 items 動態重排的觸發點——Act 內的 `task-update all` 於 item 寫入後執行 ReorderLaw（`tasklist_reorder.py --apply`，緊急×重要，id 不變，已結項沉底）；故 NextCommand 取頂端即為最該做者。session-next AutoChain 亦經此鏈生效。

> ⚠️ **FORBIDDEN**：除 `retry` 外，所有決策輸出 Dashboard **前**，必須透過 `Skill` tool **實際呼叫** `task-update`（args: `all -t {T}`）。
> 僅在輸出中寫「task-update all 已執行」**不算執行**，屬違規，須補呼叫後才能繼續。

$$\text{Act}(d):\;d\neq retry \Rightarrow [\text{INVOKE Skill}(\texttt{task-update},\;\texttt{all -t T})]\;\text{先行}，\text{再依下式輸出：}\;\text{Act}(d) \to \begin{cases}
retry           & \text{Gate Fail 詳情} + \text{修復建議} + \text{重跑指令（同 item）} \\
done            & \text{完成摘要} \\
block           & \text{blocking 詳情} + \text{建議解除步驟} \\
force\_new\_chat & \text{強制輸出新對話指令（不詢問，Θ3）} \\
new\_chat       & \text{copy-paste /task-run 指令} \\
ui\_pause       & \text{驗收 checklist} + \text{驗收後 /task-run 指令} \\
continue        & \text{下一條 /task-run 指令}
\end{cases}$$

$$\text{ProdSync（CommitTimingLaw）}: \text{session 情境}\wedge\text{綁定 ACS 為 prod 模式}\wedge d\neq retry \to \texttt{python3 "\$S" prod-sync \{session\_id\} --reason task-next --apply}\;（\text{一次 commit＋push；非 prod}\to skip）$$

$$\text{NextCommand} = \text{Read}(\text{TASKLIST 首個 in\_progress} \mid \text{首個 pending}_{\neg blocked}) \to \begin{cases}
\exists\;item.workflow & \to \texttt{/task-run -t \{T\} -w \{W\}} \\
\exists\;item.agent   & \to \texttt{/task-run -t \{T\} -a \{A\}} \\
\text{otherwise}      & \to \texttt{/task-run -t \{T\} -r \{inferred-role\}}
\end{cases}$$

## Confirm
> **StrongRef**：What＝Confirm 儀表板範本（欄位＋七種 Decision 對應輸出行）／When＝Step 4 Act 完成後輸出 Dashboard 時／**MUST** 讀取 `references/confirm.template.md` 並依格式輸出。

$$\delta(\text{task-next}) = \text{StateRead}(\text{TASK.md} + \text{CtxSource}_{session\_budget\mid context\%} + \text{turns} + \text{GateFail?} + \text{Round}_{r\#\#}) \to \text{Evaluate}(C_0 \cdot C_{1a} \cdot C_{1b} \cdot C_2 \cdot C_3 \cdot C_4) \to \text{Decide}(retry > done > block > force\_new\_chat > new\_chat > ui\_pause > continue)$$
$$\to \text{Act}\bigl[\sim retry \Rightarrow \underbrace{[\text{INVOKE Skill}(\texttt{task-update},\;\texttt{all -t T})]}_{\text{MUST：工具呼叫，非文字輸出}} \to \text{NextCommand}(\texttt{-t T}[\text{-w W} \mid \text{-a A} \mid \text{-r R}])\bigr] \to \text{Dashboard}$$
