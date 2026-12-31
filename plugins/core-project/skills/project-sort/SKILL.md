---
name: project-sort
description: project-sort
desc-omitted: grammar
argument-hint: "[--status <status>] [--tag <tag>] [--sort-by <field>] [--archived | --all]"
layer: 2
user-invocable: true
blocked-by: []
blocks: []
references: [project-link, projects-contract]
related: [entities-sync]
type: crud
context-cost: light
scope: core
---
# Project Sort
## 定義
$$\text{ProjectSort} = \text{Scan} \to \text{Parse} \to \text{Filter} \to \text{Sort} \to \text{Render} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Scan}=\text{active}\cup\text{archived}\;\text{全量}，\text{flag 只決定 DisplayPool}；\;∵\;\text{Law 10 全量律}；\;\text{自律}$$
$$R_2:\;\texttt{index.json}\perp\text{display flag}，\text{恆全量寫入}；\;∵\;\text{IndexLaw}；\;\text{自律}$$
$$R_3:\;\text{sort 預設 status 序，同 status 依 created 降冪}；\;∵\;\text{次序確定可重現}；\;\text{自律}$$
$$R_4:\;\texttt{--status}\mid\texttt{--tag}\Rightarrow\text{只縮小 DisplayPool，不改掃描與 index}；\;∵\;R_1,R_2；\;\text{自律}$$
## 架構
$$\texttt{projects-contract}\to\texttt{.ai-core/projects/*/PROJECT.md}\cup\texttt{archived/}\to\texttt{projects/index.json}；\;\text{下游 project-link／entities-sync}；\;\text{無腳本／hook}$$
## 流程
## Step 1: Scan（Law 10 全量律）
$$\text{ActiveFiles} = \text{Glob}(\texttt{.ai-core/projects/*/PROJECT.md},\; \overline{archived/})$$

$$\text{ArchivedFiles} = \text{Glob}(\texttt{.ai-core/projects/archived/*/PROJECT.md})$$

$$\text{AllFiles} = \text{ActiveFiles} \cup \text{ArchivedFiles},\quad \forall f: f.\text{archived} = (f \in \text{ArchivedFiles})$$
## Step 2: Parse
$$\forall f \in \text{Files}: \text{Meta}(f) = \text{frontmatter} \to \{name,\; slug,\; status,\; url,\; language,\; tags,\; created,\; latest\_version,\; total\_releases,\; default\_branch\}$$
## Step 3: Filter
$$\text{DisplayPool} = \begin{cases}
\texttt{--archived} & \to \text{ArchivedFiles only} \\
\texttt{--all} & \to \text{AllFiles} \\
\text{no flag} & \to \text{ActiveFiles only}
\end{cases}$$

$$\text{--status} \in \text{args} \Rightarrow \text{DisplayPool} \leftarrow \{f \mid f.status = \text{arg\_status}\}$$

$$\text{--tag} \in \text{args} \Rightarrow \text{DisplayPool} \leftarrow \{f \mid \text{arg\_tag} \in f.tags\}$$
## Step 4: Sort
$$\text{sort-by} = \begin{cases} \text{status（預設）} & active \succ shipped \succ planning \succ idea \succ archived \\ \text{created} & \text{created 降冪} \\ \text{name} & \text{name 升冪（字母序）} \\ \text{quadrant} & \text{優先度} \times \text{動能 四象限} \end{cases}$$

$$\text{次序}: \text{status 相同時依 created 降冪排列}$$

**quadrant 模式**（預設軸：priority × momentum）：

$$\text{Priority}(p) = \begin{cases} \text{high} & p.status \in \{active,\; planning\} \\ \text{low} & p.status \in \{idea,\; shipped\} \end{cases}$$

$$\text{Momentum}(p) = \begin{cases} \text{high} & p.total\_releases > 0 \wedge \text{latest\_version} \neq "" \\ \text{low} & p.total\_releases = 0 \vee \text{latest\_version} = "" \end{cases}$$

$$\text{Quadrant} = \begin{cases} \text{Q1: 高優先 + 高動能} & \to \text{核心推進中} \\ \text{Q2: 高優先 + 低動能} & \to \text{需重啟 / 加速} \\ \text{Q3: 低優先 + 高動能} & \to \text{考慮聚焦} \\ \text{Q4: 低優先 + 低動能} & \to \text{候封存} \end{cases}$$
## Step 5: Render
```
## Project Portfolio

### 🟢 Active（N）
- {name} [{status}] [{latest_version}] — {url | "（無 repo）"}
  tags: {tags} | lang: {language} | releases: {total_releases}

### ✅ Shipped（N）
- {name} [{status}] [{latest_version}] — {url | "（無 repo）"}
  tags: {tags} | lang: {language} | releases: {total_releases}

### 📋 Planning（N）
- {name} [{status}] — {url | "（無 repo）"}
  tags: {tags} | lang: {language}

### 💡 Idea（N）
- {name} [{status}] — {url | "（無 repo）"}
  tags: {tags}
```

$$\text{archived 象限}: \texttt{--archived} \to \text{only archived} \mid \texttt{--all} \to \text{加顯示 Archived 區塊}$$
## Step 6: GenerateIndex（Law 10 IndexLaw）
$$\text{index.json} \perp \text{display flag},\quad \text{全量寫入 AllFiles（active + archived）}$$

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total_active": 0,
  "total_archived": 0,
  "entries": [{ "slug": "", "name": "", "status": "", "archived": false,
    "created": "", "modified": "", "tags": [], "language": "", "url": "" }]
}
```

> 寫入 `.ai-core/projects/index.json`
## Step 7: Confirm
```
─────────────────────────────────────────────────────
Summary: 共 {N} 個 projects

  🟢 Active:   {N}
  ✅ Shipped:  {N}
  📋 Planning: {N}
  💡 Idea:     {N}
  🗄 Archived: {N}（用 --archived 顯示）
```

$$\delta(\text{project-sort}) = \text{Scan}(\text{全量 active+archived}) \to \text{Parse} \to \text{Filter}(\text{DisplayPool}[--archived|--all|\text{no flag}]) \to \text{Sort}(status \mid created \mid name \mid \text{QuadrantMatrix}(\text{priority} \times \text{momentum})) \to \text{Render} \to \text{GenerateIndex}(\texttt{projects/index.json}[archived])$$
