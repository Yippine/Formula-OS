---
name: repo-read
description: repo-read
desc-omitted: grammar
argument-hint: [slug-or-name]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [repos-contract]
related: [repo-code-clear, repo-code-fetch, repo-create, repo-to-json]
type: crud
context-cost: light
scope: core
---
# Repo Read
## 定義
$$\text{RepoRead} = \text{SlugResolve} \to \text{Read} \to \text{Render} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{純讀取}\Rightarrow\neg\text{寫入}；\;∵\;\text{讀取入口不得改實體}；\;\text{自律}$$
$$R_2:\;\text{slug 模糊比對}：\text{多候選}\Rightarrow\text{列清單選}；\;\text{唯一}\Rightarrow\text{直接用}；\;∵\;\text{使用者常只記部分名稱}；\;\text{自律}$$
$$R_3:\;version\_lag=null\Rightarrow\text{顯示「無 tag，不計算」}；\;∵\;\text{不以空值冒充 0}；\;\text{自律}$$
$$R_4:\;\text{slug}\;\nexists\Rightarrow\text{提示 repo-create}；\;∵\;\text{缺條目導引建立}；\;\text{自律}$$
## 架構
$$\texttt{repos-contract}\to\texttt{.ai-core/repos/\{slug\}/}\{\texttt{REPO.md},\texttt{references/*.formula.md}\}\to\text{Render}；\;\text{無腳本／hook}$$
## 流程
## Step 1: SlugResolve
$$\text{slug} = \begin{cases} \text{args}[0] & \text{直接使用（kebab-case 轉換）} \\ \varnothing & \to \texttt{git ls-files .ai-core/repos/} \to \text{列出所有 repos 供選擇} \end{cases}$$

$$\text{模糊比對}: \text{args}[0] \text{ 可為 name 或 slug 的部分字串} \to \text{找最近似的 slug}$$

$$(\text{多個候選}) \to \text{列出清單讓使用者選擇} \quad (\text{唯一候選}) \to \text{直接使用}$$
## Step 2: Read（並行）
$$\text{Read} = \text{REPO.md}_{frontmatter + body} \;\&\; \text{references/*.formula.md}_{列出全部}$$

$$\text{並行讀取}: \begin{cases} \texttt{.ai-core/repos/\{slug\}/REPO.md} & \text{必讀（frontmatter + body 骨架各節）} \\ \texttt{.ai-core/repos/\{slug\}/references/} & \text{列出所有 *.formula.md 清單} \end{cases}$$
## Step 3: Render
$$\text{Render} = \text{Identity} + \text{VersionInfo} + \text{Tags} + \text{BodySummary} + \text{Relations} + \text{NoteList}$$

顯示結構化摘要：

$$\text{VersionInfo} = \begin{cases} latest\_version & + & tracked\_version & + & version\_lag \\ latest\_released\_at & & checked\_at & \end{cases}$$

$$version\_lag = \begin{cases} \mathbb{Z}_{\geq 0} & \to \text{顯示「落後 n 版」} \\ null & \to \text{顯示「無 tag，不計算」} \end{cases}$$

$$\text{BodySummary} = \text{REPO.md body 摘要（截取各節首段）}$$

$$\text{Relations} = \{related\_projects,\; related\_repos,\; related\_tasks,\; related\_schedules\} \to \text{連結列表}$$

$$\text{NoteList} = \text{references/*.formula.md 調研筆記清單} + (\texttt{references/releases.md} \exists \to \text{標注「版本歷史已建立」})$$

輸出格式範例：

```
{name}

URL:      {url}
Fork:     Fork of {upstream}｜sync: {sync_scope}／{sync_policy}     [upstream ≠ "" ∨ sync_scope = all 時顯示]
Stars:    {stars}
License:  {license}
Language: {language}
Tags:     {tags}

版本狀況：
  最新版本:   {latest_version}  ({latest_released_at})
  追蹤版本:   {tracked_version}
  版本落差:   {version_lag} 版 / null
  最後查核:   {checked_at}

REPO.md 摘要：
  [3W 定位首段]
  [採用決策首段]

相關連結:
  {related_projects}
  {related_repos}
  {related_tasks}

references/:
  {*.formula.md 調研筆記清單（若有）}
  {releases.md（若有）← 版本歷史已建立}
```
## Step 4: Confirm
$$(\text{slug 存在}) \to \text{顯示 Render 結果}$$

$$(\text{slug 不存在}) \to \text{提示：此 slug 尚無記錄，請執行 repo-create \{slug\} 建立條目}$$
---
$$\delta(\text{repo-read}) = \text{SlugResolve} \to \text{Read}(REPO.md\|references/) \to \text{Render}(\text{Identity+VersionInfo+Tags+BodySummary+Relations+NoteList}) \to \text{Confirm}$$
