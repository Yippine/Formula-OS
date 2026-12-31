---
name: goal-ledger
description: "執行目標帳（hub-monitor）六原子入口：綁定、讀、改狀態、加開額度、連結、排序、封存；爬山監督讀同一本。Trigger: 執行目標, card goal, 加開續開, 目標封存"
argument-hint: "list [--hub H] [--state S] | show {acs} | bind {acs} [--task T] [--goal 文字] [--budget N] | set-state {acs} {state} --why … | grant {acs} N --why … | link {acs} task:T|acs:A [--unlink] | sort [--hub H] | archive {acs} --why … | prune | check-set {acs} --cmd 指令 [--dir pass|max|min] [--target X] [--no-lock 檔] | check-set {acs} --unscorable 理由 | check-run {acs}  （寫入皆加 --apply）"
layer: 1
ledger_type: hub-monitor
user-invocable: true
blocked-by: [ledgers-contract, sessions-contract]
blocks: []
references: [ledgers-contract, sessions-contract, monitor-contract]
related: [workflow-role-goal, hub-cards-ledger, hub-ledger, task-run, monitor-create, session-hub-develop, session-hub-discuss]
type: tool
context-cost: light
iteration: converge
scope: core
persona: fos
---

# goal-ledger（執行目標帳）

## 定義
> 型別＝`ledgers-contract/references/catalog/hub-monitor.yaml`（一中心一份 `hub-monitor-{hub}.json`：中心卡檔旁優先，只有舊址 `sessions/` 有檔時退回舊址；欄位本檔不抄）。規則 SSOT＝`sessions-contract/references/goal-ledger.formula.md`（額度、轉態、綁定、封存、驗收判準）；監督與爬山 SSOT＝`monitor-contract/references/climb-law.formula.md`。本 skill 只把六原子對到 `goal_ledger.py`，不另立規則。

$$D:\;goal=\text{一張卡（ACS）正在做到底的那件事}；\;|goal(card)|\le1；\;\text{目標}\ne\text{task（做什麼）}\ne\text{卡（在哪做）}\Rightarrow\text{不另立六原子實體，正本}=\text{帳本條目}$$

## 規則
$$R_1:\;\text{一般卡開發端只准 }\{bind,\;\text{首次 }check\text{-}set,\;\texttt{+ goal:},\;\text{新目標初估}\}；\;\{\text{核定續開次數},\;grant,\;archive,\;prune\}=\text{中心開發端}；\;\text{一般卡最後一窗未達標}\to\text{停止續開、通報中心一次，失敗可重送}；\;\text{中心開發端決定是否追加，不必問使用者}；\;\text{SelfExtendLaw 僅限中心卡或無目標卡}$$

$$R_2:\;\neg\text{手改 }\texttt{hub-monitor-*.json}\text{、}\texttt{RELAY.json}\text{ goal 欄}；\;\because\text{帳本、卡端、Goal 欄三處同步與鎖都在腳本內}；\;\text{自律}$$

$$SuperviseSeat(c)=\text{卡 }c\text{ 所屬正式中心最新討論端}\Rightarrow\{check\text{-}set\;\texttt{--why},\;set\text{-}state\in\{stopped,awaiting\text{-}decision,closed\text{-}incomplete\}\}；\;\{grant,archive\}=\text{中心開發端}$$

$$R_3:\;\text{結束}=\text{同輪封存（GoalArchiveLaw）}；\;\text{改判續做}=\texttt{set-state running}\text{ 由封存復原，}\neg\text{另設同文字新目標}；\;\because\text{重設會讓已用次數歸零}；\;\text{執 }\texttt{goal\_atoms.bind}$$

## 架構：六原子
| 原子 | 入口 | 說明 |
|---|---|---|
| create | `bind {acs} [--task T] [--goal 文字] [--budget N]` | GoalBindLaw，冪等；`/task-run -w goal` 開工前自動呼叫；新設必附 `--budget`。一般卡 N 由中心開發端定，不受預設 5 次限制。T1 新設目標可用 `+ goal-budget: N` 初估，中心可用 `relay-goal {acs} --keep --budget N --apply` 覆寫；`sync` 由卡端回溯補建 |
| read | `list`｜`show {acs}` | `show` 先看現行、再看最近封存；是否有進展看 `goal_progress.py {acs}`；判準現值看 `check-run {acs}`（唯讀實跑） |
| update | `set-state`｜`grant {acs} N`｜`confirm {acs}`｜`standing add\|rm`｜`check-set {acs} --cmd …` | 轉態必附 `--why`，歷史留在條目。grant 會推播停下的一般卡，`wake` 待送鈴照 session-send 處理，失敗只補送；`check-set`＝設驗收判準並鎖定（GoalCheckLaw；指令引用的檔若正是要改的成果，用 `--no-lock` 排除），無法評分時用 `check-set {acs} --unscorable "理由" --apply` 記錄，不能覆蓋既有判準。已設後帶 `--why` 重設（座位見 SuperviseSeat；另含本卡討論端、中心開發端） |
| archive | `archive {acs} --why …`｜`prune` | archive＝不加開結案（`closed-incomplete`）；達成走 T1 `+ goal: 清空（達成）`；prune 清孤兒 |
| link | `link {acs} task:{名}\|acs:{名} [--unlink]` | 存 `links[]`，單向；連結前查對象存在 |
| sort | `sort [--hub H]` | 唯讀：額度用完 → 等裁決 → 執行中；同態剩餘額度少、久未更新者在前。卡片順序另見 `hub-cards-ledger sort` |

`estimate {acs}` 唯讀估算建議續開次數，列出卡上待做數、歷史每代完成數與來源，以及帳本可查到的過去達標用量。

## 流程：執行
```bash
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/goal_ledger.py" $ARGUMENTS
```

寫入預設乾跑，先看輸出再加 `--apply`。`result=refused` → 照 `why` 處理，不換文字重試。

$$\delta(\text{goal-ledger})=\text{bind}\to\text{check-set（能打分就鎖定指令，否則記理由）}\to\text{running}\to\{\text{討論端 30 分監督}\;\oplus\;\text{續開扣額度}\}\to\begin{cases}\text{達成}\\\text{不加開}\\\text{爬山失效}\end{cases}\to\text{同輪封存}$$
