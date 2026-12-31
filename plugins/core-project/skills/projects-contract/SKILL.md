---
name: projects-contract
description: "Entity Contract Layer 0：project 實體憲法。PROJECT.md schema/目錄律/.cache symlink律。Auto-loaded by project-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [project-create, project-update]
references: [ai-core-contract]
related: [project-archive, project-link, project-read, project-sort]
type: contract
context-cost: heavy
scope: core
---

# Project Contract（Entity-Level Constitutional Law）
## 定義
$$\text{ProjectContract} = \text{Schema} + \text{DirLaw} + \text{FormulaLaw} + \text{VersionLaw} + \text{CacheLaw} + \text{LinkLaw}$$
$$\text{entity}_{project} = \text{己方主導的構想 / 規劃 / 實作，判準：Ownership = 我}$$
## 規則
$$R_1: \text{PROJECT.md}\;\text{欄位與目錄結構}=\text{本檔唯一定義}\;\because\;\text{多處各寫必漂移}；\text{執行者}=\text{project-create／project-update 自律}$$
$$R_2: \text{Ownership}=\text{我}\;\text{才算 project，他人 repo 屬 repos}\;\because\;\text{實體邊界不清則查詢錯置}；\text{執行者}=\text{自律}$$
$$R_3: \text{.cache}\;\text{只放可重生內容，雙向連結成對寫入}\;\because\;\text{單向連結致孤兒}；\text{執行者}=\text{project-link}$$
### Schema 律（PROJECT.md Frontmatter）

$$\text{Frontmatter} = \text{identity} + \text{status} + \text{location} + \text{tech} + \text{temporal} + \text{version} + \text{branch} + \text{relations}$$

```yaml
name: "" # 專案顯示名稱
slug: "" # kebab-case，唯一識別符，對應目錄名
description: "" # 一句話描述
status: idea # idea | planning | active | shipped | archived
url: "" # 己方 GitHub repo URL；無 repo 時為 ""
local_path: "" # 本機 repo 絕對路徑；無時為 ""
language: [] # 主要程式語言列表
tags: [] # 扁平 tag，不分層
created: "" # ISO 8601 日期（YYYY-MM-DD）
latest_version: "" # flexible string：SemVer tag / git tag / null
latest_released_at: "" # ISO 8601 日期
total_releases: 0 # GitHub releases 數量；無時為 0
default_branch: main # 主要分支名稱（統一名稱，非 current_branch）
branches: [] # 所有分支列表
references: []       # 單向引用（notes/memory；見 ai-core-contract RelationLaw）
event: null          # 選填 {fos_id}：綁 calendar 事件（時間唯一來源；同 tasks-contract TimeLaw）
related: []          # 雙向對等連結（任意實體；見 ai-core-contract RelationLaw）
```

$$\text{欄位存在律}: \forall f \in \text{Frontmatter},\; f \text{ 永遠存在},\; \text{空時} = \{\text{""} \mid [] \mid 0 \mid \text{null}\}$$
$$\text{Card 律}: \text{所有欄位永遠存在} \Rightarrow \text{web card 元件可無條件解構 frontmatter}$$


### DirLaw 律（目錄結構）

$$\text{Dir}_{project} = PROJECT.md + plans/ + research/ + \texttt{.cache/}$$

```
.ai-core/projects/{slug}/
├── PROJECT.md        ← 固定名稱，formula 格式（SKILL.md 同模式）
├── plans/            ← *.formula.md（PRD、架構、roadmap）
├── research/         ← *.formula.md（技術調研筆記）
└── .cache/           ← gitignored
    └── code          ← symlink → local_path（project-code-link 建立）
```

$$\text{Scaffold 律}: \begin{cases} \text{必建（create 時）} & \to \{PROJECT.md,\; .cache/\} \\ \text{按需建（首次寫入時 mkdir -p）} & \to \{plans/,\; research/\} \end{cases}$$
$$\text{DomainIndexLaw}: \text{project} \to \text{無 T2（SSOT 域索引）；有 per-entity 目錄，可 glob 枚舉}$$

> **T3 域 dump**：`project-to-json --all` 按需生成 `.ai-core/projects/index.json`（小寫，derived，非 SSOT）供 web UI 消費。此為 DomainIndexLaw T3 標準路徑。

$$\text{按需律根據}: \text{Git 不追蹤空目錄，空目錄無意義；AI 首次寫入時自動 mkdir -p}$$
$$\text{Archive 律}: project\text{-}archive \to \texttt{.ai-core/projects/archived/\{slug\}/},\quad \text{Archive} \neq \text{Delete}$$


### FormulaLaw 律（格式規範）

$$\text{FormulaLaw}: \text{.ai-core/projects/} \to \text{所有 md 均為 formula 格式，無純 NL 文件}$$
$$PROJECT.md \parallel SKILL.md: \begin{cases} \text{固定名稱（非 *.formula.md）} \\ \text{內容為 formula 格式（frontmatter + formula body）} \\ \text{無需額外 PROJECT.formula.md} \end{cases}$$
$$\text{plans/*.formula.md + research/*.formula.md}: \text{formula 格式，AI 在骨架內自由建立}$$


### ProjectSkeleton 律（PROJECT.md Body 骨架模板）

$$\text{ProjectBody} = \underbrace{Value}_{\text{為何存在}} + \underbrace{Unique}_{\text{差異化}} + \underbrace{Scope}_{\text{範疇定義}} + \underbrace{Landing}_{\text{落地場景}} + \underbrace{Path}_{\text{實現路徑}} + \underbrace{Milestone}_{\text{里程碑}}$$
$$\text{骨架律}: \text{Skeleton} = \underbrace{\text{DNA（最小生成規則）}}_{\text{MECE：核心節永不刪除}} \odot \underbrace{\text{thought-sphere 填充}}_{\text{特化 + 側重 + 子節微調}}$$

`project-create` 生成 PROJECT.md body 時依此骨架，thought-sphere 在骨架內特化填充：

```
# {Name}

$$\text{Project}_{core} = Value(\text{為誰，解決什麼，為何非此不可}) + Unique(\Delta_{this} > \Delta_{existing})$$

## 價值核心
$$\text{Value} = \text{目標對象} + \text{核心問題} + \text{不可替代性}$$
[thought-sphere 填充：此方案存在的根本理由]

## 差異化驗證
$$\text{Unique} = \Delta(\text{this}) - \max(\text{existing solutions}) > 0$$
[thought-sphere 填充：與現有方案的差距，不是復刻]

## 範疇定義
$$\text{Scope} \in \{Full\text{-}System,\; PoC,\; MVP,\; Tech\text{-}Breakthrough,\; Tool/Lib\}$$
[thought-sphere 選擇並說明：完整系統 / 概念設計 / MVP Demo / 技術突破 / 工具函式庫]

## 落地場景
$$\text{Landing} = \text{目標使用者} + \text{產業 / 領域} + \text{典型用途}$$
[thought-sphere 填充]

## 實現路徑
$$\text{Path} = \text{技術選型} + \text{架構方向} + \text{核心挑戰}$$
[thought-sphere 填充]

## 里程碑
$$\text{Milestone} = Phase_1(\text{驗證假設}) \to Phase_2(\text{核心功能}) \to Phase_3(\text{完整系統})$$
```

$$\text{thought-sphere 互動律}: \begin{cases} \text{可以} & \to \text{側重特定節、加子節、調整呈現順序、跳過不適用節（需標明原因）} \\ \text{不可以} & \to \text{刪除核心節（MECE 保證），骨架是 DNA 非填空表} \end{cases}$$


### VersionLaw 律（版本追蹤）

$$\text{latest\_version} = \begin{cases} \text{SemVer tag（如 v1.2.3）} & \exists\;\text{GitHub releases} \\ \text{git tag} & \exists\;\text{tag},\;\nexists\;\text{releases} \\ \text{short SHA（7 位）} & \nexists\;\text{tag} \\ \text{""} & \text{尚無版本} \end{cases}$$
$$\text{project-update 自動更新}: \{latest\_version,\; latest\_released\_at,\; total\_releases,\; default\_branch,\; branches\}$$

更新方式：讀取 `local_path` 的 git 資訊（`git tag --sort=-creatordate`、`git branch`）。


### CacheLaw 律（.cache 管理）

$$\text{Cache}_{project}: \texttt{.cache/code} = symlink \to local\_path$$
$$\text{project-code-link}: \begin{cases} local\_path \neq \text{""} & \to \texttt{ln -sf \{local\_path\} .ai-core/projects/\{slug\}/.cache/code} \\ local\_path = \text{""} & \to \text{跳過，待設定後再呼叫} \end{cases}$$
$$\text{保留律}: \texttt{.cache/} \text{ 永遠保留，直到 project-code-link --reset 重置}$$

`.gitignore` 規則：`.ai-core/projects/*/.cache/`


### LinkLaw 律（雙向連結）

$$\text{LinkLaw}: \text{見 ai-core-contract 五、RelationLaw}$$
$$\text{BiLinkLaw}: \begin{cases}
T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{project}.references \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{project}] \\
\text{其餘實體} & \to \text{project}.related \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{project}]
\end{cases}$$
## 架構
本檔為 Layer 0 契約，無腳本／hook；被 project-create／project-update／project-link／project-read／project-sort 載入。
## 流程
project-* 動手前載入本契約 → 依 R_1 驗 PROJECT.md 欄位與目錄 → 依 R_3 寫 .cache 與連結。
## δ(ProjectContract)：Subagent 傳播摘要

$$\delta(\text{ProjectContract}) = \text{Schema}(\text{16 fields}) + \text{Dir}(PROJECT.md + .cache,\; plans/research\text{ 按需}) + \text{Formula}(\text{全 formula}) + \text{Skeleton}(Value+Unique+Scope+Landing+Path+Milestone) + \text{Version}(\text{flexible string}) + \text{Cache}(\text{symlink})$$
