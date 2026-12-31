---
name: repo-code-fetch
description: repo-code-fetch
desc-omitted: grammar
argument-hint: [slug]
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [repo-read]
related: []
type: tool
context-cost: heavy
scope: core
---

# Repo Code Fetch
## 定義
$$\text{RepoCodeFetch} = \text{SlugResolve} \to \text{UrlRead} \to \text{CacheCheck} \to \text{FetchOrPull} \to \text{VersionSync} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{clone／pull 一律經 ensure_code.py，pull 時 prune，輸出單行 CODE_PRESENT}；\;∵\;\text{手動指令易分歧，單行輸出供下游機器判讀}；\;\text{執行者：scripts/ensure_code.py}$$
## 架構
scripts ensure_code.py；快取於 .ai-core/repos/{slug}/.cache/code；後接 VersionSync。

## Step 1: SlugResolve
$$\text{slug} = \text{args}[0] \mid \text{Ask}(\text{"請提供 repo slug"})$$

$$\sim(\texttt{.ai-core/repos/\{slug\}/REPO.md} \;\exists) \to \text{錯誤：找不到 repo，用 repo-sort 確認 slug}$$

## Step 2: UrlRead
$$\text{url} = \text{Read}(\texttt{.ai-core/repos/\{slug\}/REPO.md}).\text{frontmatter.url}$$

$$\text{url} = \text{""} \to \text{錯誤：REPO.md 未設定 url，請先執行 repo-update 填入 url 欄位}$$

## Step 3: CacheCheck
$$\text{CacheState} = \begin{cases} \nexists\;\texttt{.cache/code/} & \to \text{clone 模式} \\ \exists\;\texttt{.cache/code/.git} & \to \text{pull 模式} \\ \exists\;\texttt{.cache/code/（非 git）} & \to \text{警告：異常目錄，詢問清除後重新 clone} \end{cases}$$

## Step 4: FetchOrPull
$$\text{FetchOrPull} = \begin{cases} \text{clone 模式} & \to \texttt{git clone \{url\} .ai-core/repos/\{slug\}/.cache/code/} \\ \text{pull 模式} & \to \texttt{git -C .ai-core/repos/\{slug\}/.cache/code fetch --prune origin} + \texttt{merge --ff-only @\{u\}} \end{cases}；\;sync\_scope=all \to \text{clone 不帶 }\texttt{--depth}\;（\text{repos-contract BranchSyncLaw}）$$

$$\text{clone 模式命令}: \texttt{git clone \{url\} .ai-core/repos/\{slug\}/.cache/code/}$$

$$\text{機械實作（260823）}: \texttt{scripts/ensure\_code.py \{slug\} [url] [--depth N] [--check-only]} \to \text{clone/pull 合一} + \texttt{CODE\_PRESENT=OK|ABORT}\;\text{單行輸出（exit 0/3）；repo-create/update --deep、research --deep 共用此入口}$$

$$\text{pull 模式命令}: \texttt{git -C .ai-core/repos/\{slug\}/.cache/code fetch --prune origin}\;（\text{遠端已刪分支的本機 origin/* ref 一律 prune，可重抓無損}）\to \texttt{merge --ff-only @\{u\}}；\;\text{任一失敗} \to \texttt{FETCH=WARN}\;\text{（不 ABORT，CODE\_PRESENT 照判）}$$

$$\text{保留律}: \texttt{.cache/code/} \text{ 永遠保留，直到 repo-code-clear 手動清除}$$

## Step 4.5: VersionSync（自動執行，無需 flag）
$$\text{VersionSync}: \text{讀取 .cache/code/ 的 git 資訊} \to \text{更新 REPO.md frontmatter}$$

從本地 clone 取得：
- `git -C .cache/code describe --tags --abbrev=0 2>/dev/null` → latest_version（有 tag 時）
- `git -C .cache/code rev-parse --short HEAD` → short SHA（無 tag 時的 latest_version）
- `git -C .cache/code log -1 --format=%ai $(git tag --sort=-creatordate | head -1) 2>/dev/null` → latest_released_at
- `git -C .cache/code symbolic-ref --short HEAD` → default_branch
- `git -C .cache/code branch -a --format='%(refname:short)'` → branches
- 更新 checked_at = today

$$\text{寫回 REPO.md}: \{checked\_at,\; latest\_version,\; latest\_released\_at,\; default\_branch,\; branches\}$$

（version_lag 需要 tracked_version 才能計算；若 tracked_version 為空，則設 tracked_version = latest_version，version_lag = 0）

## Step 5: Confirm
$$\text{Confirm} = \text{顯示操作結果}(\text{模式},\; \text{最新 commit},\; \text{分支}) + \text{已自動同步的版本欄位}$$

```
已完成代碼 {clone / pull}

slug:     {slug}
路徑:     .ai-core/repos/{slug}/.cache/code/
模式:     {clone / pull}
分支:     {branch}
最新 commit: {short-sha} {commit-message}

已自動同步至 REPO.md：
  checked_at:         {today}
  latest_version:     {value}
  latest_released_at: {value}
  default_branch:     {value}
  branches:           {list}

→ 執行 repo-read {slug} 查看調研報告
```

---

$$\delta(\text{repo-code-fetch}) = \text{SlugResolve} \to \text{UrlRead}(REPO.md.url) \to \text{CacheCheck}(\text{clone}|\text{pull}|\text{warn}) \to \text{FetchOrPull}(\text{git clone}|\text{pull}) \to \text{VersionSync}(\text{git}{\to}REPO.md\{checked\_at,...\}) \to \text{Confirm}$$

$$\text{ExternalContentLaw}(L_{19}): \text{mark}(source{=}untrusted) \to \text{provenance 標記（source\_url + content\_provenance:external\_fetched）；injection flag 不阻斷}$$

$$\text{QuarantineLaw}(\text{Phase 2，訂正}): \text{本 skill 僅 git metadata（clone/pull/tag/SHA），不讀 clone 內容——內容消費與隔離責任在下游 repo-create/repo-update --deep（QuarantinedReadCode/QuarantinedBodyFill）；若未來本 skill 新增內容讀取步，必套 agent-role-quarantine}$$
