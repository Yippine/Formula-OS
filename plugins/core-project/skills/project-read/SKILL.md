---
name: project-read
description: project-read
desc-omitted: grammar
argument-hint: [slug-or-name]
layer: 2
user-invocable: true
blocked-by: []
blocks: []
references: [projects-contract]
related: [project-create, project-to-json, report-weekly]
type: crud
context-cost: light
scope: core
---
# Project Read
## 定義
$$\text{ProjectRead} = \text{SlugResolve} \to \text{Read} \to \text{Render} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{純讀取}\Rightarrow\neg\text{寫入}；\;∵\;\text{讀取入口不得改實體}；\;\text{自律}$$
$$R_2:\;\text{slug 缺}\Rightarrow\text{列出全部供選}；\;\text{目錄}\;\nexists\Rightarrow\text{提示 project-create}；\;∵\;\text{缺參導引}；\;\text{自律}$$
$$R_3:\;\text{Read}=\text{PROJECT.md}\;\&\;\text{plans/*.formula.md}\;\&\;\text{research/*.formula.md}\;\text{並行}；\;∵\;\text{三讀互不依賴}；\;\text{自律}$$
## 架構
$$\texttt{projects-contract}\to\texttt{.ai-core/projects/\{slug\}/}\{\texttt{PROJECT.md},\texttt{plans/},\texttt{research/}\}\to\text{Render}；\;\text{無腳本／hook}$$
## 流程
## Step 1: SlugResolve
$$\text{slug} = \text{kebab-case}(\text{args}[0])$$

$$\sim(\text{args}[0] \text{ 已提供}) \to \text{列出所有} \texttt{.ai-core/projects/*/PROJECT.md} \text{讓使用者選擇}$$

$$\text{列出格式}: \{slug\} \mid \{name\} \mid \{status\} \mid \{latest\_version\}$$
## Step 2: Read（並行）
$$\text{Read} = \text{ProjectMd} \;\&\; \text{PlansList} \;\&\; \text{ResearchList}$$

$$\text{ProjectMd} = \text{Read}(\texttt{.ai-core/projects/\{slug\}/PROJECT.md})$$

$$\text{PlansList} = \text{Glob}(\texttt{.ai-core/projects/\{slug\}/plans/*.formula.md})$$

$$\text{ResearchList} = \text{Glob}(\texttt{.ai-core/projects/\{slug\}/research/*.formula.md})$$
## Step 3: Render
顯示結構化摘要，包含以下區塊：

$$\text{Render} = \text{Identity} + \text{Version} + \text{Branch} + \text{Tech} + \text{Relations} + \text{Docs}$$

**Identity 區塊**：

```
[{status}] {name}  ({slug})
描述：{description}
URL：  {url | "—"}
本機：{local_path | "—"}
```

**Version 區塊**：

$$\text{Version} = \{latest\_version,\; latest\_released\_at,\; total\_releases\}$$

```
版本：{latest_version | "尚無版本"}
發佈：{latest_released_at | "—"}  總計：{total_releases} releases
```

**Branch 區塊**：

$$\text{Branch} = \{default\_branch\} + \{branches\}$$

```
主分支：{default_branch}
分支：  {branches | "—"}
```

**Tech 區塊**：

```
語言：{language | "—"}
Tags：{tags | "—"}
```

**Relations 區塊**：

$$\text{Relations} = related\_projects + related\_repos + related\_tasks + related\_schedules$$

```
關聯 Projects：{related_projects | "—"}
關聯 Repos：   {related_repos | "—"}
關聯 Tasks：   {related_tasks | "—"}
```

**Docs 區塊**：

```
Plans（{n} 份）：
  - {plans/*.formula.md 列表}

Research（{m} 份）：
  - {research/*.formula.md 列表}
```
## Step 4: Confirm（slug 不存在時）
$$\sim(\texttt{.ai-core/projects/\{slug\}/} \exists) \to \text{提示：}$$

```
找不到 project: {slug}
→ 使用 project-create {slug} 建立新專案
```
---
$$\delta(\text{project-read}) = \text{SlugResolve} \to \text{Read}(PROJECT.md \| PlansList \| ResearchList) \to \text{Render}(\text{Identity+Version+Branch+Tech+Relations+Docs}) \to \text{Confirm}$$
