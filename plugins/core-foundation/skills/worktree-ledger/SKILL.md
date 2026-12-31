---
name: worktree-ledger
description: "AI 自建 worktree／分支帳本（每 repo 一本）：記擁有 ACS、用途、keep｜reap｜released；git 事實現場算；進場接手、收尾登記、回收器 hold 第一來源。"
argument-hint: "show | list | keep {分支} --acs A --purpose P | release {分支} | reject {分支} --acs A | abandon {分支} --acs A | register {分支|--worktree P} [--acs A] | enter --acs A | close --acs A [--keep B]… | sync [--apply]"
persona: fos
layer: 1
ledger_type: worktree
user-invocable: true
blocked-by: [ledgers-contract]
blocks: []
references: [ledgers-contract, git-commit]
related: [session-develop, session-next, ledger-read]
type: tool
context-cost: light
iteration: converge
scope: core
---
# worktree-ledger（AI 自建 worktree／分支帳本）
## 定義
$$\text{TruthSplit}:\;\underbrace{\text{git}}_{\text{事實：已併・閒置・dirty・lock（讀帳時現場算）}}\;\perp\;\underbrace{\text{帳本}}_{\text{意圖：owner\_acs・purpose・status・ccs・since・note}}；\;\neg\text{把 git 事實存進帳（漂移）}$$
## 規則
$$R_1:\;\text{Lease}:\;status=keep\iff\texttt{git worktree lock --reason acs:\{acs\}}\;（\text{keep 上鎖、release／reap 解自家鎖；他人／人工鎖不動}）$$
$$R_2:\;\text{HoldOrder}(\texttt{branch\_reap.held}):\;\text{帳本 }keep\succ\text{worktree lock}\succ\underbrace{\text{帳本有主}\wedge status\in\{reap,released\}}_{\text{照常判，跳過啟發式}}\succ\underbrace{\texttt{reaphold}\;\text{相容}\succ\text{交接包提及}}_{\text{帳本外／owner 未知}}$$
ReviveFirstLaw（復活優先＋到期清除）：
$$R_3:\;\text{Enter}\to revivable=\{\text{本 ACS 的 archived 項}\}\times\texttt{archive\_tags.drift}\to\begin{cases}merged&\text{內容已在 dev → 不必復活，等到期清}\\revive&\text{能乾淨疊到最新 dev（等價基點，扛得住 squash 改寫）}\to\texttt{archive\_tags.py revive \{tag\} --acs \{acs\} --apply}\\stale&\text{與最新 dev 衝突＝版本落差太大}\to\text{從最新 dev 重開，標籤留到到期清}\end{cases}$$
$$R_4:\;\text{Revive}:\;\texttt{worktree add -b \{b\}}（\text{detached 者 }\texttt{revive/\{名\}}）\to\texttt{rebase --onto dev \{base\}}（\text{衝突即還原，判 stale}）\to\text{wip 快照}\to\text{還原成未提交改動}\to\text{帳本 keep＋lock}\to\texttt{git tag -d}$$
$$R_5:\;\text{Expire}（\texttt{/squash-release}\cup\texttt{/squash-release-all}，\text{與 stash 檢查同步}）:\;\neg keep\wedge\big(\text{內容已在 dev}\vee\max(\text{最後提交},archived\_at)\ge30\text{ 天}\big)\to\text{Gate 核可}\to\texttt{expire --apply}（\texttt{tag -d}\oplus\text{帳本移出}）；\;\text{無 dev／main 之 repo 不判}$$
- 開新 worktree／分支前先看進場 JSON 的 `worktrees.revivable`（develop-enter 已把復活指令放進 next 首句）；有 `revive` 判定就復活，不重頭開。
- 舊標籤（帳本 archived 機制前打的）沒有擁有 ACS，不進任何卡的 revivable，只走到期清除。
- 子代理 worktree 的建立者無法機械得知 → 補登為 owner 未知；擁有 ACS 的開發端收尾時以 `update {b} --acs {acs}` 認領或 `keep` 登記。
- `branch_reap.py --hold {b} --acs {acs}`／`--release {b}` 已改寫帳本（帳本缺時才退回 git config）。
- 自建施工分支時用 `register {分支} --acs {acs}` 登記建立者與目前 worktree。舊帳若缺建立者，由原手動登記的擁有 ACS 確認是自己建立後補做 `register`。接手或補認領只改擁有者。
- 本 ACS 自建且已明確退件或決定放棄時，用 `reject`／`abandon` 登記當前提交，再從主工作目錄執行 `branch_reap.py --repo . --apply --no-integrate`。有 h45 同名分支、同提交的最新 FAIL 時，回收器可直接辨識退件。符合條件就先打 `archive/{分支}` 標籤再自行回收，無須詢問使用者。舊版未記提交的 h45 FAIL 由擁有者確認後用 `reject` 登記。
- 回收器保留鎖住、使用中、帳本路徑不符、有進行中 Git 操作或有未提交檔案的工作目錄，包含未追蹤及忽略的檔案。忽略檔只放行任一層的 `__pycache__/`、`.pytest_cache/`（含其下檔案）與執行期狀態 `.claude/state/`（內有 `preauth.yaml` 或 `pending-auth.jsonl` 就保留）；放行的內容隨工作目錄丟棄。標記後分支提交有變則保留，由擁有者確認新版處置。
- 寫的是狀態（誰擁有、為何留），不是規則（ledgers-contract LocateLaw）。
## 架構
> 型別＝`ledgers-contract/references/catalog/worktree.yaml`（state；欄位不抄）；實例＝`personas/fos/ledgers/worktree.{repo}.yaml`（`{repo}`＝主工作目錄資料夾名；回收屬 FOS 機制 → 落 fos 人格，`--by mech:worktree_ledger`；AI Core 根＝該 repo 的 `.ai-core` ≻ `~/.ai-core`）。回收器＝`hooks/branch_reap.py`（BranchReapLaw）。
| status | 意思 | 回收器 |
|---|---|---|
| keep | 擁有 ACS 暫停中、之後會再啟動 | 恆不動（不刪、不併、不快照、不打 tag） |
| reap | 照回收器規則判（補登項預設） | merged 刪／orphan 併回／衝突打 `archive/{b}` |
| released | 擁有者收尾交回 | 同 reap |
| rejected | 自建者登記特定版本已退件 | 先打標籤再回收 |
| abandoned | 自建者登記特定版本已放棄 | 同 rejected |
| archived | 回收器已打 `archive/` 標籤收掉（`tag`、`archived_at`；保留 owner_acs） | 標籤在就留帳；標籤清掉才移出 |

### 六原子
| 原子 | 做法 |
|---|---|
| create | `register`／`keep`；回收器 `sync` 補登；首筆自動建帳檔 |
| read | `show`（表）／`enter`（進場視圖）／`list`（有帳的 repo）；原始 YAML `ledger_store.py read worktree --persona fos --repo {repo}` |
| update | `keep`／`release`／`reap`／`reject`／`abandon`／`update --acs --purpose --note`（引擎鎖內讀改寫、rev＋1） |
| archive | `archive {分支}` 移出（CHANGELOG `old_full`，可 `ledger_store.py undo`）；回收後由 `sync` 自動移出 |
| link | `link {分支} --ref {acs}:{NNN}` 指回交辦 turn |
| sort | `sort --by status｜owner｜idle` |
## 流程
### 觸發點（全自動為主）
$$\text{Enter}:\;\texttt{develop-enter}\to\texttt{worktree\_ledger.py enter --acs \{acs\}}\to out.worktrees\{mine,\,mine\_released,\,reapable,\,ownerless,\,revivable\}\;；\;mine\neq\varnothing\to next\text{ 首句：EnterWorktree path 接手}$$
$$\text{Close}:\;\texttt{/git-commit}\;\text{BranchReap 步}\cup\texttt{/session-next}\to\begin{cases}\text{本 ACS 的 worktree 未完成、要續用}&\to\texttt{keep \{b\} --acs \{acs\} --purpose …}\\\text{其餘}&\to\texttt{close --acs \{acs\}}\;（\text{未列 keep 者 released，交回收器}）\end{cases}$$
$$\text{Create}:\;\text{手動 }\texttt{git worktree add}\to\texttt{register \{b\} --acs \{acs\} --purpose …}；\;\text{子代理 isolation:worktree／漏登}\to\texttt{branch\_reap --apply}\;\text{收尾 }\texttt{sync}\;\text{補登（}source{=}auto\text{、owner 未知、reap）}$$
$$\text{Sync}(\texttt{branch\_reap --apply 每輪}):\;\texttt{git config branch.\{b\}.reaphold}\to keep(source{=}migrated)\text{＋上鎖＋移除 config}\;\oplus\;\text{未登記 worktree 補登}\;\oplus\;\text{已回收／已不存在項移出（CHANGELOG 留 old\_full）}$$
### 執行
```bash
W="${CLAUDE_SKILL_DIR}/scripts/worktree_ledger.py"
python3 "$W" show [--repo .]                    # 意圖＋現場事實表
python3 "$W" keep {分支|工作目錄} --acs {acs} --purpose "…" [--note …]
python3 "$W" release {分支}                      # 交回回收器
python3 "$W" reject {分支} --acs {acs}            # 已確認退件，登記目前提交
python3 "$W" abandon {分支} --acs {acs}           # 已決定放棄，登記目前提交
python3 "$W" register {分支} | --worktree {路徑} [--acs {acs}] [--purpose …] [--status keep|reap]
python3 "$W" enter --acs {acs} --json            # 進場視圖（develop-enter 自動呼叫）
python3 "$W" close --acs {acs} [--keep {分支}]… [--purpose …]   # 收尾
python3 "$W" sync [--apply]                       # 回收器收尾自動跑；手動補帳
A="${CLAUDE_SKILL_DIR}/scripts/archive_tags.py"
python3 "$A" list [--acs {acs}]                   # archive 標籤＋落差判定（merged／revive／stale）
python3 "$A" revive {標籤|分支} --acs {acs} [--apply]   # 復活：新 worktree 疊到最新 dev＋還原 wip
python3 "$A" expire [--days 30] [--apply]         # 到期清除（squash-release 系列 Gate 後呼叫）
```
$$\delta(\text{worktree-ledger})=\text{建立（register｜sync 補登）}\to\text{進場 enter（接手 keep 路徑）}\to\text{施工}\to\text{收尾 close（keep＋lock｜released）}\to\texttt{branch\_reap}(\text{held 第一來源；回收後 sync 移出})$$
