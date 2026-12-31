---
name: repo-code-clear
description: "刪 .ai-core/repos/{slug}/.cache/code/ 釋放空間，其餘不動。Trigger: 清除 repo 代碼, 刪除 clone, 清空 repo 快取"
argument-hint: [slug]
disable-model-invocation: true
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [repo-read]
related: []
type: tool
context-cost: light
destructive: true
scope: tool
---
# Repo Code Clear
## 定義
$$\text{RepoCodeClear} = \text{SlugResolve} \to \text{CacheCheck} \to \text{ConfirmCheck} \to \text{Clear} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{僅 user 手動觸發}\;(\texttt{disable-model-invocation})；\;∵\;\texttt{rm -rf}\;\text{不可逆}；\;\text{frontmatter}$$
$$R_2:\;\text{未輸入 yes}\Rightarrow\text{中止，不執行刪除}；\;∵\;\text{不可復原需明示確認}；\;\text{自律}$$
$$R_3:\;\text{刪除範圍}=\texttt{.cache/code/}，\texttt{REPO.md／research／snapshots}\;\text{不受影響}；\;∵\;\text{只釋放可重取的 clone}；\;\text{自律}$$
$$R_4:\;\texttt{REPO.md}\;\nexists\Rightarrow\text{錯誤}；\;\text{快取}\;\nexists\Rightarrow\text{提示無需清除}；\;∵\;\text{不對不存在目標動手}；\;\text{自律}$$
## 架構
$$\texttt{.ai-core/repos/\{slug\}/.cache/code/}\to\texttt{rm -rf}；\;\text{重取}=\text{repo-code-fetch}；\;\text{上游 repo-read}；\;\text{無腳本／hook}$$
## 流程
$$\text{不可逆警告}: \text{此 skill 執行刪除，disable-model-invocation = true，僅限 user 手動觸發}$$
## Step 1: SlugResolve
$$\text{slug} = \text{args}[0] \mid \text{Ask}(\text{"請提供 repo slug"})$$

$$\sim(\texttt{.ai-core/repos/\{slug\}/REPO.md} \;\exists) \to \text{錯誤：找不到 repo，用 repo-sort 確認 slug}$$
## Step 2: CacheCheck
$$\text{CacheExist} = \begin{cases} \exists\;\texttt{.ai-core/repos/\{slug\}/.cache/code/} & \to \text{繼續} \\ \nexists\;\texttt{.ai-core/repos/\{slug\}/.cache/code/} & \to \text{提示：快取不存在，無需清除} \end{cases}$$
## Step 3: ConfirmCheck
$$\text{ConfirmCheck} = \text{顯示警告} + \text{等待使用者確認}$$

```
警告：即將刪除 .ai-core/repos/{slug}/.cache/code/

受影響：.cache/code/（git clone 代碼，不可復原）
不受影響：REPO.md、research/、snapshots/

確認刪除？（輸入 yes 繼續）
```

$$\text{user 未確認} \to \text{中止操作，不執行刪除}$$
## Step 4: Clear
$$\text{Clear} = \texttt{rm -rf .ai-core/repos/\{slug\}/.cache/code/}$$

$$\text{刪除範圍}: \texttt{.cache/code/}（\text{僅代碼目錄，.cache/ 父目錄保留}）$$
## Step 5: Confirm
$$\text{Confirm} = \text{顯示已釋放} + \text{提示可用 repo-code-fetch 重新取得}$$

```
已清除代碼快取

slug:   {slug}
已刪除: .ai-core/repos/{slug}/.cache/code/
保留:   REPO.md、research/、snapshots/

→ 執行 repo-code-fetch {slug} 重新 clone 代碼
```
---
$$\delta(\text{repo-code-clear}) = \text{SlugResolve} \to \text{CacheCheck}(\text{exists?}) \to \text{ConfirmCheck}(\text{user-only},yes) \to \text{Clear}(\texttt{rm -rf .cache/code/}) \to \text{Confirm}$$
