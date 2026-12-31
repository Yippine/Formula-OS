---
name: project-to-json
description: project-to-json
desc-omitted: grammar
argument-hint: [slug | --all | --status <status> | --tag <tag>]
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [project-read]
related: []
type: conversion
context-cost: medium
scope: core
---

# Project To JSON
## 定義
$$\text{ProjectToJSON} = \text{ScopeResolve} \to \text{Read} \to \text{Transform} \to \text{Write} \to \text{IndexGen} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{轉出 JSON 欄位依 PROJECT.md 轉換，--all 時另產 index}；\;∵\;\text{索引與單檔不一致會使下游讀取失準}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，讀 PROJECT.md 寫 JSON 與 index。

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases} slug & \to \text{單一 .ai-core/projects/\{slug\}/PROJECT.md} \\ \texttt{--all} & \to \text{glob 全部 .ai-core/projects/*/PROJECT.md（含 archived/ 若加 --archived）} \\ \texttt{--status \{s\}} & \to \text{glob 全部，過濾 frontmatter status = s} \\ \texttt{--tag \{t\}} & \to \text{glob 全部，過濾 frontmatter tags ∋ t} \\ \text{否則} & \to \text{詢問} \end{cases}$$

## Step 2: Read
讀取 PROJECT.md 的 frontmatter（所有 20 欄位）：

$$\text{Fields} = \{name,\; slug,\; description,\; status,\; url,\; local\_path,\; language,\; tags,$$
$$created,\; latest\_version,\; latest\_released\_at,\; total\_releases,$$
$$default\_branch,\; branches,\; related\_projects,\; related\_repos,\; related\_tasks,\; related\_schedules\}$$

## Step 3: Transform
將 frontmatter 轉換為 JSON 結構：

```json
{
  "name": "",
  "slug": "",
  "description": "",
  "status": "",
  "url": "",
  "local_path": "",
  "language": [],
  "tags": [],
  "created": "",
  "latest_version": "",
  "latest_released_at": "",
  "total_releases": 0,
  "default_branch": "",
  "branches": [],
  "related_projects": [],
  "related_repos": [],
  "related_tasks": [],
  "_generated_at": "{ISO 8601 now}"
}
```

$$\texttt{\_generated\_at} = \text{ISO 8601 當下時間（非 frontmatter 欄位，供快取驗證用）}$$

$$\text{型別律} = \begin{cases} \text{string 欄位空值} & \to \texttt{""} \\ \text{array 欄位空值} & \to \texttt{[]} \\ \texttt{total\_releases} & \to \text{integer}，\text{預設} 0 \end{cases}$$

## Step 4: Write
$$\text{OutputPath} = \texttt{.ai-core/projects/\{slug\}/PROJECT.json}$$

$$(\texttt{PROJECT.json} \exists) \to \text{直接覆寫（衍生檔，無需確認）}$$

每個 slug 各寫入獨立的 JSON 檔案。

## Step 4.5: IndexGen（--all 或 --status/--tag 模式）
$$\text{IndexGen}: \text{合併所有本次生成的 JSON} \to \text{寫入 index 檔案}$$

$$\text{index 路徑} = \begin{cases} \texttt{--all} & \to \texttt{.ai-core/projects/index.json} \\ \texttt{--status / --tag} & \to \texttt{.ai-core/projects/filtered-\{condition\}.json} \end{cases}$$

index 格式：
```json
{
  "_generated_at": "",
  "_scope": "--all | --status:{s} | --tag:{t}",
  "_count": 0,
  "items": [{...PROJECT frontmatter...}, ...]
}
```

## Step 5: Confirm
```
✅ JSON exported

Files:   .ai-core/projects/{slug}/PROJECT.json（或多個）
Index:   .ai-core/projects/index.json（--all 或篩選模式）
Count:   {N} 個 projects 已匯出
```

---

$$\delta(\text{project-to-json}) = \text{ScopeResolve}(\text{slug}|\text{--all}|\text{--status}|\text{--tag}) \to \text{Read}(PROJECT.md\;18\text{-fields}) \to \text{Transform}({\to}JSON) \to \text{Write}(PROJECT.json) \to \text{IndexGen}?(\text{--all}|\text{filter}{\to}index.json) \to \text{Confirm}$$
