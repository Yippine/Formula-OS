---
name: repo-to-json
description: repo-to-json
desc-omitted: grammar
argument-hint: [slug | --all | --tag <tag>]
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [repo-read]
related: []
type: conversion
context-cost: medium
scope: core
---

# Repo To JSON
## 定義
$$\text{RepoToJSON} = \text{ScopeResolve} \to \text{Read} \to \text{Transform} \to \text{Write} \to \text{IndexGen} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{轉出 JSON 欄位依 REPO.md 轉換，--all 時另產 index}；\;∵\;\text{索引與單檔不一致會使下游讀取失準}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，讀 REPO.md 寫 JSON 與 index。

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases} slug & \to \text{單一 .ai-core/repos/\{slug\}/REPO.md} \\ \texttt{--all} & \to \text{glob 全部 .ai-core/repos/*/REPO.md（含 archived/ 若加 --archived）} \\ \texttt{--tag \{t\}} & \to \text{glob 全部，過濾 frontmatter tags ∋ t} \\ \text{否則} & \to \text{詢問} \end{cases}$$

## Step 2: Read
讀取 REPO.md 的 frontmatter（所有 22 欄位）：

$$\text{Fields} = \{name,\; slug,\; description,\; url,\; stars,\; license,\; language,\; tags,$$
$$checked\_at,\; latest\_version,\; latest\_released\_at,\; tracked\_version,\; version\_lag,$$
$$default\_branch,\; branches,\; upstream,\; sync\_scope,\; sync\_policy,\; related\_projects,\; related\_repos,\; related\_tasks,\; related\_schedules\}$$

## Step 3: Transform
將 frontmatter 轉換為 JSON 結構：

```json
{
  "name": "",
  "slug": "",
  "description": "",
  "url": "",
  "stars": 0,
  "license": "",
  "language": [],
  "tags": [],
  "checked_at": "",
  "latest_version": "",
  "latest_released_at": "",
  "tracked_version": "",
  "version_lag": null,
  "default_branch": "",
  "branches": [],
  "upstream": "",
  "sync_scope": "default",
  "sync_policy": "ask",
  "related_projects": [],
  "related_repos": [],
  "related_tasks": [],
  "_generated_at": "{ISO 8601 now}"
}
```

$$\texttt{\_generated\_at} = \text{ISO 8601 當下時間（非 frontmatter 欄位，供快取驗證用）}$$

$$\text{型別律} = \begin{cases} \text{string 欄位空值} & \to \texttt{""} \\ \text{array 欄位空值} & \to \texttt{[]} \\ \texttt{stars} & \to \text{integer}，\text{預設} 0 \\ \texttt{version\_lag} & \to \text{integer or null}，\text{無版本差距資料時為 } \texttt{null} \end{cases}$$

## Step 4: Write
$$\text{OutputPath} = \texttt{.ai-core/repos/\{slug\}/REPO.json}$$

$$(\texttt{REPO.json} \exists) \to \text{直接覆寫（衍生檔，無需確認）}$$

每個 slug 各寫入獨立的 JSON 檔案。

## Step 5: IndexGen（--all 或 --tag 模式）
$$\text{IndexGen}: \text{合併所有本次生成的 JSON} \to \text{寫入 index 檔案}$$

$$\text{index 路徑} = \begin{cases} \texttt{--all} & \to \texttt{.ai-core/repos/index.json} \\ \texttt{--tag} & \to \texttt{.ai-core/repos/filtered-\{tag\}.json} \end{cases}$$

index 格式：
```json
{
  "_generated_at": "",
  "_scope": "--all | --tag:{t}",
  "_count": 0,
  "items": [{...REPO frontmatter...}, ...]
}
```

## Step 6: Confirm
```
✅ JSON exported

Files:   .ai-core/repos/{slug}/REPO.json（或多個）
Index:   .ai-core/repos/index.json（--all 或篩選模式）
Count:   {N} 個 repos 已匯出
```

$$\delta(\text{repo-to-json}) = \text{ScopeResolve}(slug \mid \texttt{--all} \mid \texttt{--tag}) \to \text{Read}(\text{frontmatter}) \to \text{Transform}(\text{JSON}) \to \text{Write}(\texttt{REPO.json}) \to \text{IndexGen}^{?} \to \text{Confirm}$$
