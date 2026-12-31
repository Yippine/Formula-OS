---
name: prod-mode
description: "prod 分支模式：on 開 prod 並帶例外清單檔；off 依實況分段解除追蹤→回 dev 刪 prod；status／sync／host／adopt。"
argument-hint: "on|off|status|sync|host|adopt [--apply] [--delete-remote] [--host dev|prod] [--repo path]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [references/prod-mode.formula.md, ../squash-release/SKILL.md]
related: [session-prod-develop, session-prod-discuss, squash-release, squash-release-all, git-commit]
type: tool
context-cost: low
destructive: true
scope: tool
---

# Prod Mode
## 定義
> SSOT＝`references/prod-mode.formula.md`。`P=${CLAUDE_SKILL_DIR}/scripts/prod_share.py`；所有改動型子命令預設 dry-run，先預覽給使用者看再 `--apply`。
$$\text{ProdMode}=\text{prod 分支}＝\text{開發機}\leftrightarrow\text{正式機唯一通道}；\;\text{要互通的 ignore 檔由 }\texttt{.ai-core/config/prod-share.yaml}\text{ 決定、自動 -f}；\;\text{用完過濾壓回 main、刪 prod，清單留 main 下次重用}$$
## 規則
$$\text{mode}(repo)=prod\Leftrightarrow branch{=}prod\;（\text{只此一條，不存旗標；判定看 git 實況}）$$
## 架構
scripts：`prod_cardmerge.py`、`prod_final.py`、`prod_gate.py`、`prod_related.py`、`prod_scope.py`、`prod_share.py`、`tests`；references：`prod-mode.formula.md`；連線：references/prod-mode.formula.md、../squash-release/SKILL.md。
## 流程
## on
$$\texttt{python3 "\$P" on} \to \begin{cases}need\_release & \to \text{你：跑 /squash-release ＋ git push origin main 後重跑} \\ need\_push & \to \text{你：git push origin main} \\ blocked & \to \text{照 lines 回報（上一輪 prod 未退出／工作區髒）} \\ dry\text{-}run & \to \text{預覽給使用者}\to\texttt{--apply}\end{cases}$$
$$\texttt{--apply}=\text{零觸碰開 prod}（branch\;prod\;main\to symbolic\text{-}ref\to reset\;\text{-q}）\to\text{清單不存在則建（本機登記 dev）}\to\text{sync（git add -f）}\to\text{commit}\to\texttt{push -u origin prod}$$
## off（單一指令，依實況自判第幾步）
$$\texttt{python3 "\$P" off [--host dev|prod]} \to \text{第一行恆「prod 退出 第 k/2 步：…」、最後一行恆「下一步：…」，原樣轉述}$$

| 實況 | 動作 |
|---|---|
| 例外檔仍被追蹤 | 第 1/2 步：先問「正式機已收工並 push 了嗎？」→ y 才 `--apply`：pull → `git rm --cached` 例外檔（本機保留）→ commit → push prod |
| 已解除、main 還沒收到 | 只提醒「你跑 /squash-release ＋ git push origin main」，不動任何東西 |
| tree(main)＝tree(prod) 且已 push | 第 2/2 步：零觸碰切 dev（dev←main）→ 刪本機 prod；遠端 prod 須另問 y → `--delete-remote` |
| 本機為正式機（`--host prod` 或 hosts 登記） | 不 pull（防刪本機檔），只 fetch → 零觸碰切 main → 刪本機 prod；main 未收到則 wait |

## status · sync · host · adopt

- `status`：分支、模式、本機角色、清單解析（命中／缺／被 deny）、仍被追蹤的例外檔數、退出進度。
- `sync --apply`：prod 分支上把清單內新檔 `git add -f`（git-commit 在 prod 分支收尾時自動先跑）。
- `host`：查本機角色；未登記 → 問使用者「這台是開發機還是正式機？」→ `host --set dev|prod --apply`。
- `add --task|--session|--path {值} [--only …] [--reason …] --apply`：加一筆 share。
- `adopt`：唯讀盤點目前被追蹤的 ignore 檔，依實體分組草擬 share；首次收編用（各 repo 收編時機由使用者決定）。

## 與他 skill 的接點

- `squash-release`／`squash-release-all`：Preflight 呼叫 `guard`（例外檔仍被追蹤 → 擋「先 /prod-mode off」）；BatchMode 逐段 `filter-tree`（例外檔不進 main 歷史）。
- `session-prod-{discuss,develop}`（細則 SSOT＝上述 reference §六）：進場／取號前 `turn-sync --phase pre`＝只安全 pull（不 stash、不 commit、不推；本卡檔與遠端同檔衝突時暫時 commit→拉下合併→立即撤回，不留 commit）。turn 落檔、收尾、寫 plain、送件、收工（h3 Stop）、程序結束都不 commit。commit＋push 只在 /session-next、/task-next、開發機交接、使用者指定時跑 `session_views.py prod-sync {acs} --reason next|task-next|handoff|user --apply` 一次完成（跨機送件、回報、寫 turn 都不算交接，不得自行呼叫；handoff／task-next 在上一筆同步推出後 30 分鐘內自動延後）（CommitTimingLaw）。範圍：本卡與同 repo 其他 prod 卡（mode: prod 或列在 prod-share.yaml）連同其綁定 task／project 與 prod-share.yaml 合成一個 commit，未推的同步 commit 用 amend 併入，無異動不動作（PeerScopeLaw）。不進版控：響鈴帳 `.notify-*`、系統通知帳 `notifications.ndjson`、`*.lock`、卷軸整組（`SCROLL*`、`.SCROLL*`、`.scroll-snapshots/`）；跨機只同步 turn／plain／references、SESSION.md、SESSIONLIST.json、INBOX.marker、CALLBACKS.json（NoiseUntrackLaw）。平時同步也套 prod-share.yaml 的 deny 與機敏檔名規則（DenyApplyLaw）。推送後同輪才寫的 T1／回報狀態檔，由 develop-close 最後一步自動再收一次並推，轉正式機時工作區乾淨（PushLastLaw）。卡片 `SESSION.md` 設 `related_repos: ["{其他 repo 名}"]` 時，進場與交棒另安全 pull 各關聯 repo 的 prod（RelatedReposLaw）；欄位每次進場只追加新偵測、`off` 先提醒哪些卡還列著本 repo（`--unlink-related` 移除）。切分支前先 /git-commit，不靠 stash；歷史恆一條線，`pull.rebase=true`＋`merge.ff=only` 進場自動設（LinearLaw）。
- `git-commit`：分支＝prod → 收尾前 `sync --apply`。

## FORBIDDEN

- ❌ 例外檔仍被追蹤時 `git checkout`／`switch` 到 main（會刪本機檔；一律走 off）
- ❌ 正式機 `git pull` 到解除追蹤的 commit（會刪正式機檔；正式機一律 `off --host prod`）
- ❌ 未經使用者 y 刪遠端 prod、或代跑 `/squash-release`、`git push origin main`
- ❌ share 帶 `.env`／`* API Key.md` 等 SecretHygiene 檔（腳本強制 deny）
$$\delta(\text{prod-mode})=\text{on}(\text{need\_release}\mid\text{零觸碰開 prod}\to\text{sync}\to\text{push})\;\|\;\text{off}(\text{實況}\to 1\mid1.5\mid2\mid\text{正式機})\;\|\;\text{guard}/\text{filter-tree}\to\text{squash-release}\;\|\;\text{turn-sync}\to\text{session-prod-*}$$
