---
name: repo-sort
description: repo-sort
desc-omitted: grammar
argument-hint: "[--tag <tag>] [--sort-by <field>] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [repo-link, repos-contract]
related: []
type: crud
context-cost: light
scope: core
---

# Repo Sort
## 定義
$$\text{RepoSort} = \text{Scan} \to \text{Parse} \to \text{Filter} \to \text{Sort} \to \text{Render} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{掃描須全量（Law 10），索引由腳本產生而非手寫}；\;∵\;\text{抽樣掃描會漏 repo，手寫索引會漂移}；\;\text{執行者：scripts/build-index.py}$$
## 架構
scripts build-index.py；讀 .ai-core/repos/，產出排序清單與索引。

## Step 1: Scan（Law 10 全量律）
$$\text{ActiveFiles} = \text{Glob}(\texttt{.ai-core/repos/*/REPO.md},\; \overline{archived/})$$

$$\text{ArchivedFiles} = \text{Glob}(\texttt{.ai-core/repos/archived/*/REPO.md})$$

$$\text{AllFiles} = \text{ActiveFiles} \cup \text{ArchivedFiles},\quad \forall f: f.\text{archived} = (f \in \text{ArchivedFiles})$$

$$\sim(\text{AllFiles} \neq \emptyset) \to \text{提示：尚無任何 repo 條目，用 repo-create 新增}$$

## Step 2: Parse
$$\text{每個 REPO.md 提取 frontmatter}: \{name,\; slug,\; stars,\; tags,\; checked\_at,\; latest\_version,\; tracked\_version,\; version\_lag,\; url\}$$

$$\text{欄位缺失律}: \text{欄位不存在} \to \text{以預設值替補} \quad \{stars \leftarrow 0,\; \text{其餘} \leftarrow ""\}$$

## Step 3: Filter
$$\text{DisplayPool} = \begin{cases}
\texttt{--archived} & \to \text{ArchivedFiles only} \\
\texttt{--all} & \to \text{AllFiles} \\
\text{no flag} & \to \text{ActiveFiles only}
\end{cases}$$

$$\text{--tag} \; t \Rightarrow \text{DisplayPool} \leftarrow \{r \mid t \in r.tags\}$$

## Step 4: Sort
$$\text{預設排序}: \text{stars 降冪} \succ \text{checked\_at 降冪}$$

$$\text{--sort-by} = \begin{cases} checked\_at & \text{依最後排查時間降冪} \\ stars & \text{依 stars 降冪} \\ name & \text{依名稱字母升冪} \\ quadrant & \text{stars 高低} \times \text{版本新鮮度 四象限} \end{cases}$$

**quadrant 模式**（stars × currency）：

$$\text{Stars}(r) = \begin{cases} \text{high} & r.stars \geq 1000 \\ \text{low} & r.stars < 1000 \end{cases}$$

$$\text{Currency}(r) = \begin{cases} \text{high} & r.version\_lag = 0 \vee r.version\_lag = null \\ \text{low} & r.version\_lag > 0 \end{cases}$$

$$\text{Quadrant} = \begin{cases} \text{Q1: 高星 + 版本新鮮} & \to \text{主力候選} \\ \text{Q2: 高星 + 版本落後} & \to \text{需升版評估} \\ \text{Q3: 低星 + 版本新鮮} & \to \text{小眾持續觀察} \\ \text{Q4: 低星 + 版本落後} & \to \text{停止追蹤} \end{cases}$$

## Step 5: Render
$$\text{Render}: \text{依排序結果列表，archived 標注}$$

```
## Repos（{N} active）

- {name} [{stars}★] [{latest_version}] — {url}
  tags: {tags} | lag: {version_lag} | checked: {checked_at}
```

$$\text{archived 律}: \texttt{--archived} \to \text{only archived} \mid \texttt{--all} \to \text{active + archived（archived 以 [archived] 標注）}$$

$$\text{version\_lag 顯示}: \begin{cases} null & \to \text{"lag: —"（無 tag）} \\ 0 & \to \text{"lag: 0（最新）"} \\ n > 0 & \to \text{"lag: +n"} \end{cases}$$

## Step 6: GenerateIndex（Law 10 IndexLaw）
$$\text{index.json} \perp \text{display flag},\quad \text{全量寫入 AllFiles（active + archived）}$$

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total_active": 0,
  "total_archived": 0,
  "entries": [{ "slug": "", "name": "", "archived": false,
    "stars": 0, "tags": [], "checked_at": "", "latest_version": "", "url": "" }]
}
```

> 寫入 `.ai-core/repos/index.json`

## Step 7: Confirm
```
Summary: {N} active  ·  {N} archived
```

$$\delta(\text{repo-sort}) = \text{Scan}(\text{全量 active+archived}) \to \text{Parse} \to \text{Filter}(\text{DisplayPool}[--archived|--all|\text{no flag}]) \to \text{Sort}(stars \mid checked\_at \mid name \mid \text{QuadrantMatrix}(\text{stars} \times \text{currency})) \to \text{Render} \to \text{GenerateIndex}(\texttt{repos/index.json})$$
