---
name: agy-delegate
persona: fos
description: "子任務委派給 agy（Gemini 4）或 Codex：多帳號、機敏檔 deny、額度閘、可背景與續聊；edit 只在 worktree，Claude 驗 diff 再 commit"
argument-hint: "[--provider agy|codex] [--account N] [--model M|auto] [--effort E] [--mode plan|edit] [--bg] [--small] [--task T] [--hub 中心] [--conversation ID] [--json-schema F] \"子任務\" | status [JOB] | result JOB | cancel JOB | setup"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: []
references: [skills-contract, ai-core-contract]
related: [session-discuss, session-develop, worktree-ledger, task-run]
scope: tool
---

# Agy Delegate

> SSOT＝`references/agy-delegate.formula.md`；provider 宣告＝`references/providers/{agy,codex}.json`；借鑒出處＝`references/third-party-notice.md`。

$$\text{AgyDelegate} = \text{ModelFit}(ext) \to \text{Gates}(\text{deny 檔},\text{worktree},\text{續聊三一致},\text{登入},\text{額度}) \to \text{Guard}(L1 \mid L2) \to \texttt{agy -p --output-format json </dev/null} \to \text{job 檔}(\texttt{result.json}+\texttt{final}) \to \text{Claude 驗收}$$

## Step 0：ModelFit（h31 ExtModelFit 強制）

$$\text{指令}\ni\texttt{\# ModelFit: ext:\{model|auto\}｜\{類別\}｜\{理由\}}；\;\text{類別}\in\text{模型帳本 ext.allowed}\setminus\text{ext.forbidden}（\text{清單只在帳本，本檔不抄}）$$

查詢：`model_choice.py pick {類別} --hub {本中心}`（現在派誰，附可貼的 ModelFit 行）、`model_choice.py ext {model} {類別}`（這個型號能不能接這類）、`model_choice.py route`（總表；屬 ai-core-contract，core-foundation 必裝基座）。

## Step 1：派工

```bash
S=${CLAUDE_SKILL_DIR}/scripts/agy_delegate.py
python3 $S --model gemini-4-hydrogen-high "子任務"   # ModelFit: ext:gemini-4-hydrogen-high｜research｜第二意見
python3 $S --mode edit --bg --task {task} "子任務"     # ModelFit: ext:auto｜impl｜規格已定的實作草稿
python3 $S --provider codex --model gpt-5.6-luna --effort high "子任務"   # ModelFit: ext:gpt-5.6-luna｜review｜使用者指定 Codex
python3 $S status | result JOB | cancel JOB | setup [--provider codex]
```

| 參數 | 規則 |
|---|---|
| `--account N` | **不設預設帳號**：未指定＝依 cwd 查 `~/.account-routes`（目錄前綴→帳號，與 gh／cc／agy 共用），目錄外 `no_account` 拒跑（AccountDirLaw）；**單人機**（沒有路由表或表內零規則，且沒有 `~/.agy-accounts/*`）→ 直接用本人登入，`account` 記 `@self`；`HOME=~/.agy-accounts/N`、去 D-Bus、`XDG_RUNTIME_DIR=$H/rt`（同 `~/.bashrc` `_agy_run`）；**不自動輪替**，額度用完回報換帳號 |
| `--model` | `auto`＝plan→hydrogen-high、edit→neon-high；只收 `providers/agy.json` 的 `allowed_prefixes`：`gemini-4-{hydrogen,neon,carbon}-*`、`gemini-helium-*`（沒有 4）、`claude-{opus,sonnet}-5-5-*`（agy 內的 Claude，沒有 xhigh）；額度閘看該型號那一組（Gemini 與 Claude 分開算） |
| `--provider`／`--effort` | `agy`（預設）或 `codex`（型號用全名 `gpt-*`，沒給用帳號預設；無額度查詢）；強度依 EffortLaw（見 formula）：agy 併進模型名（carbon 沒有 xhigh）、codex 另帶參數 |
| `--mode plan` | 預設，唯讀；**預設看不到 `~/.ai-core`**，要讀就用 `--ai-core` 點名 |
| `--ai-core 子路徑` | plan 才可，可重複（例 `--ai-core tasks/{卡} --ai-core notes/work`）；只掛、只掃點名的；密庫與機敏檔拒收。沒有 bwrap 時藏不住 → 照舊整個掃 |
| `--mode edit` | `accept-edits`；cwd 必須是 git worktree（非主 checkout）否則 exit 2；**L1（無 bwrap）下 KC worktree 根有 `.ai-core` symlink → 一律 `symlink_escape` 拒派**，改用 plan 或先裝好 bwrap（L2） |
| `--bg` | `setsid nohup timeout` 背景；回傳 `wait` 指令→以 Monitor（until final 出現）或背景 Bash 完成通知喚醒，再 `result JOB` |
| `--conversation ID` | 續聊；舊 job 的 driver＋account＋session_id 三者一致才續，否則 exit 2 |
| `--small` | 額度 <10% 時宣告小任務仍可派（=0% 仍拒） |
| `--hub 中心` | 帶入本次派工的中心，按該中心查上限並寫入 meta。從 pick 帶回的中心原樣傳入，省略時查呼叫窗。 |
| `--task T` | 綁定 FOS task 名，記入 meta |
| `--json-schema F` | 結構化輸出（agy `--json-schema`）；結果在 `result.json` 的 `structured` |

## Step 2：防護（agy 不受 Claude Code hooks 約束 → 強制點在啟動那刻）

$$L1=\text{逐檔 deny}\{\texttt{read\_file(abs)},\texttt{file(abs)}\}_{\text{repo}\,\cup\,\texttt{\textasciitilde/.ai-core}^{plan}\,\cup\,\text{家目錄憑證}}\cup\{\texttt{mcp(*)}\}\cup\begin{cases}\texttt{command(*)} & \neg bwrap\\ \text{bwrap 遮罩}+\texttt{command(git commit*|git push*|claude*)} & L2\end{cases}$$

- 掃描範圍：plan＝repo ∪ `--ai-core` 點名的子路徑（其中密庫／金鑰設定仍逐檔擋）；沒掛進沙盒的不掃，指過去的連結在沙盒裡是斷的（∵ 整個 `~/.ai-core` 超過掃描上限就全部拒派）；L1＝repo ∪ 整個 `~/.ai-core`；**edit＝只掃 repo，不加 `~/.ai-core` 也不加 job 目錄**（add-dir 在 accept-edits 下可寫）；長任務 prompt 在 edit 模式改放 worktree 根 git exclude 檔、跑完即刪。
- 擋名單：`.env` 家族、金鑰／雲端憑證檔名（`*.pem`、`service-account*.json`、`*.tfvars`、`kubeconfig` 等）、`~/.ai-core/.gitignore` SecretHygiene 段的密庫檔名（`* API Key*.md`、`* Token.md` 等，執行時讀該檔，由 `git check-ignore` 判定；沒有 git 或判不出來就拒派）、命中規則的整個目錄與連結背後的實體（工作目錄在裡面、或 `--ai-core` 點名它 → 拒派）、`secrets/` 目錄、含帳密／token 的 `.git/config`（一般 config 不擋，否則 git 不能用）；家目錄另擋固定清單（`.ssh`、`.aws`、`.codex`、`.gemini`、`.config/gws*`、`.gh-accounts`、`.gws-accounts`、`.gwscli-accounts`、keyrings、瀏覽器設定檔等）與其他 agy 帳號 HOME。
- 目錄 symlink 指向掃描根外 → 跟隨掃描（去重防迴圈），symlink 路徑與實體路徑都擋；**L1 edit 模式 worktree 內有指向外部的 symlink → 拒派（`symlink_escape`）**，因為寫入擋不住。
- **L2（bwrap 可用）**：白名單沙盒＝全機唯讀、真實家目錄、`/mnt`、`/media` 與實體不在家目錄的 `~/.ai-core` 換成空 tmpfs（repo 內連到那裡的連結在沙盒裡是斷的），只掛回 repo（含 worktree 共用 `.git`，唯讀）、job 目錄、agy 執行檔與工具鏈（`.local/bin` 等）、plan 模式 `--ai-core` 點名的路徑；可寫只有 edit 的 worktree 與 agy 帳號 HOME；`--unshare-pid` 看不到其他行程；`GIT_CONFIG_GLOBAL=/dev/null`；終端 `command(*)` 明確 allow（headless 無法跳確認），git commit／push 另由唯讀 `.git` 擋死，git log／status 可用。Codex 用同一沙盒再加自己的 permission profile（CodexGuard，見 formula；沒有 bwrap 就拒派），直接下 `codex exec` 沒有這層防護，h31 一樣要求 ModelFit 行。
- 萬用字元 deny 無效 → 一律逐檔絕對路徑；`.agy-delegate-deny` 在 repo 根（非 git 目錄則 cwd 往上到 `$HOME`）→ 整 repo 拒派（exit 2）。
- 限制：家目錄、`/mnt`、`/media` 以外的資料（例如自建的 `/data`）沙盒裡仍看得到；只擋啟動時已存在且名稱像機敏的檔；新產生或名稱不像的擋不到 → 機敏 repo 放 `.agy-delegate-deny`。`dist`／`build`／`.cache`／媒體目錄只擋 `.env` 家族與金鑰類檔名（其他名稱像機敏的檔放行；內容只是十六進位雜湊的 `*.key` 只在 `audio`／`videos`／`images` 媒體目錄不擋，`dist`／`build` 內照擋）。檔案 symlink 指向掃描根外或指向已擋檔 → 連結路徑本身也擋。

## Step 3：收回與驗收

$$\text{exit}=\begin{cases}0 & completed\\1 & failed\\2 & \text{需回頭問使用者}（no\_account,usage\_limit,auth\_required,repo\_denied,usage\_gate,conversation\_mismatch,worktree\_required,scan\_cap,scan\_refused,symlink\_escape,sandbox\_required）\end{cases}$$

- 回本窗只放摘要（text 前 3000 字＋job 路徑）；全文在 `~/.ai-core/jobs/ext-delegate/{id}/result.json`（全保留不刪）。
- **不信自報**：edit 模式回收後 Claude 必跑 `git status`／`git diff` 逐檔驗收，合格才由 Claude 自己 commit；agy、Codex 等外派沙盒不得 commit／push／開 PR。
- **外家改本 repo 的 FOS**（含薄殼）：碰到 `.claude/skills/` 或 `.claude/hooks/`，派工端代開 PR，依 `skill-update/references/fos-route.formula.md` 送 Claude（Opus）審完整變更。未過退原外家續改，通過才由 Claude rebase、快轉併入 `dev` 後關 PR。開 PR 與全面送審靠自律。
- `denied_actions` 非空 → 轉成待批或改由 Claude 自己做。
- `cancel` 只對 meta 裡「啟動時間相符且 cmdline 含本 job 目錄」的行程送 SIGTERM（防 meta 遭改後誤殺他人）。

## 三情境

| 情境 | 用法 | 結果去向 |
|---|---|---|
| 一般模式 | 同窗派工 | 摘要回本窗 |
| 討論端 | 調研／第二意見（plan） | 摘要入 T1 turn；需開發照舊 session-send |
| 開發端 | `worktree_ledger keep` 後 `--mode edit` | Claude 驗 diff → commit → 本 repo FOS 走上述 PR 流程 → session-notify |

## 薄殼（agy 當討論端／開發端大腦）

> SSOT＝`references/agy-shell.formula.md`。座位仍是 Claude（sonnet 外殼），每輪大腦交 agy；中心端不做。

```bash
H=${CLAUDE_SKILL_DIR}/scripts/agy_shell.py
python3 $H bind {acs} --role discuss            # hydrogen-high；develop 預設 neon-high；可加 --model／--effort
python3 $H show {acs} --role develop            # bound=true → 本輪走薄殼
python3 $H turn {acs} --role develop --input {收件檔} --ccs $CLAUDE_CODE_SESSION_ID --turns {a–b} [--edit]  # ModelFit: ext:auto｜impl｜…
python3 $H unbind {acs} --role discuss
```

- `turn` 輸出 `draft`（develop＝T1 草稿；discuss＝本文＋註解尾段）→ 外殼照常 `develop-close --from-file`／plain 落檔；`send[]` 逐條 session-send。
- develop `changed_files` 不信自報：外殼 `git diff` 驗收後自己 commit。

## FORBIDDEN

- ❌ 無 ModelFit 行派工、把模型帳本 `ext.forbidden` 的類別外包
- ❌ 用 shell 字串拼 agy 指令（一律經本腳本 argv 陣列）
- ❌ 自動輪替帳號躲額度；`--dangerously-skip-permissions`
- ❌ 一般委派設 `AGY_DELEGATE_CANARY=1`（只供防護 canary 實測）
