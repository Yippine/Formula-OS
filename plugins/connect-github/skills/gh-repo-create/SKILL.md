---
name: gh-repo-create
description: gh-repo-create
desc-omitted: grammar
argument-hint: "[description] [--batch]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [repo-create]
related: []
type: tool
context-cost: medium
scope: domain
domain_tag: github
---

# Gh Repo Create
## 定義
$$\text{GhRepoCreate} = \text{InputParse} \to \text{NameGen} \to \text{MetaInfer} \to \text{JsonOutput}$$
## 規則
$$R_1:\;\text{輸入解析後以 {owner} 命名律產生 repo 名，僅輸出 JSON，不自行建立遠端}；\;∵\;\text{命名與中繼推斷同實際建立分離，避免誤建}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，輸出 JSON 供後續 repo 建立類 skill 使用。

## Step 1: InputParse
$$\text{Mode} = \begin{cases} \text{Batch} & \text{args 含多筆描述（表格 or 清單 or 多行）} \\ \text{Single} & \text{default，單筆描述} \end{cases}$$

$$\text{Input} = \begin{cases} \varnothing & \to \text{Ask}(\text{請描述你的專案}) \\ \text{描述 / 表格 / 清單} & \to \text{proceed} \end{cases}$$

## Step 2: NameGen（{owner} 命名律）
$$\text{RepoName} = \text{Word}_1[\text{-Word}_2[\text{-Word}_3]]$$

$$\text{Word}_i = \text{PascalCase（每字首字大寫）}$$

$$\text{Style} = \begin{cases} \text{Compound（無 hyphen）} & \text{兩概念完全融合，視覺上是一個詞（e.g. Example-App, Checkinly, OpenCode）} \\ \text{Hyphenated（有 hyphen）} & \text{概念清晰可分，以 - 相連（e.g. Smart-Care, Example-App）} \end{cases}$$

$$|\text{Words}| \leq 3,\quad \text{prefer} \leq 2,\quad |\text{Words}| = 4 \to \text{重新生成}$$

## Step 3: MetaInfer（業界最佳判斷）
$$\text{gitignore} = f(\text{TechStack 推斷})$$

$$f = \begin{cases} \text{Node / React / Vue / Next.js / TS} & \to \texttt{"Node"} \\ \text{Python / FastAPI / Django / Flask} & \to \texttt{"Python"} \\ \text{Java / Spring} & \to \texttt{"Java"} \\ \text{PHP / Laravel} & \to \texttt{"PHP"} \\ \text{Go} & \to \texttt{"Go"} \\ \text{Rust} & \to \texttt{"Rust"} \\ \text{C\#/.NET} & \to \texttt{"VisualStudio"} \\ \text{不明確 or 多語言} & \to null \end{cases}$$

$$\text{license} = g(\text{Intent 推斷})$$

$$g = \begin{cases} \text{開源工具 / 教學 / demo / 個人作品} & \to \texttt{"MIT"} \\ \text{寬鬆但保護貢獻者品牌} & \to \texttt{"Apache-2.0"} \\ \text{強 copyleft / 衍生必須開源} & \to \texttt{"GPL-3.0"} \\ \text{企業內部 / 商業 / 不對外開放} & \to null \end{cases}$$

## Step 4: JsonOutput
$$\text{欄位順序（固定）}: owner \to name \to description \to visibility \to readme \to gitignore \to license$$

**Single 模式輸出**：

```json
{
  "owner": "{owner}",
  "name": "{NameGen 結果}",
  "description": "{英文精煉描述，≤100 字元（絕對上限 350）}",
  "visibility": "public",
  "readme": true,
  "gitignore": "{MetaInfer 結果 or null}",
  "license": "{MetaInfer 結果 or null}"
}
```

**Batch 模式輸出**：

```json
[
  { "owner": "{owner}", "name": "...", "description": "...", "visibility": "public", "readme": true, "gitignore": "...", "license": "..." },
  { "owner": "{owner}", "name": "...", "description": "...", "visibility": "public", "readme": true, "gitignore": "...", "license": "..." }
]
```

$$\text{description 律}: \text{英文} + \leq 100 \text{ 字元（精煉首選）},\quad \text{上限} = 350 \text{ 字元}$$

$$\text{可覆蓋律}: \text{使用者對任何欄位有意見} \to \text{立即依指示更新並重新輸出完整 JSON}$$

---

$$\delta(\text{gh-repo-create}) = \text{InputParse(single|batch)} \to \text{NameGen(命名律)} \to \text{MetaInfer(業界最佳判斷)} \to \text{JsonOutput(固定欄位順序)}$$
