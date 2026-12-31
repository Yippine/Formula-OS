---
name: project-create
description: project-create
desc-omitted: grammar
argument-hint: [slug-or-name]
layer: 2
user-invocable: true
blocked-by: [projects-contract]
blocks: []
references: []
related: [project-read, project-update]
type: crud
context-cost: medium
scope: core
---

# Project Create
## 定義
$$\text{ProjectCreate} = \text{NameResolve} \to \text{ConflictCheck} \to \text{DirScaffold} \to \text{ProjectMdInit} \to \text{CacheSetup} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{slug 目錄已存在}\Rightarrow\text{先警告並詢問，不得靜默覆寫既有 PROJECT.md}；\;∵\;\text{防誤蓋既有專案}；\;\text{執行者：自律＋projects-contract}$$
## 架構
無腳本／hook；純流程 skill。

## Step 1: NameResolve

$$\text{Name} = args[0] \mid \text{Ask（若未提供）}$$

$$\text{slug}: \text{kebab-case},\; \leq 40 \text{ 字元},\; \text{全小寫英數與橫線}$$

$$\text{name}: \text{顯示名稱，從 args 推導（Title Case）或與 slug 相同}$$

## Step 2: ConflictCheck

$$(\texttt{.ai-core/projects/\{slug\}/} \exists) \to \text{警告} + \text{詢問：繼續（補充現有）或取消？}$$

## Step 3: DirScaffold

$$\text{Scaffold 律}: \begin{cases} \text{必建（主檔見第 4 步）} & \to \{PROJECT.md,\; .cache/\} \\ \text{按需建（首次寫入文件時 mkdir -p）} & \to \{plans/,\; research/\} \end{cases}$$

```bash
mkdir -p ".ai-core/projects/{slug}/.cache"
```

## Step 4: ProjectMdInit
先讀 `ai-core-contract/references/entity-write.formula.md`，以 `create` 新建 PROJECT.md。第 2 步選擇補充時，從原稿保留未變欄位與正文，用 `replace` 合併。

依 projects-contract Schema 律與 ProjectSkeleton 律建立 PROJECT.md（formula 格式）。

$$\text{空值律}: \text{string} \to \text{""} \mid \text{list} \to [] \mid \text{number} \to 0$$

**PROJECT.md 模板（formula 格式）：**

```markdown
---
name: "{Name}"
slug: "{slug}"
persona: {ray | hub-{名} | fos}  # PersonaTagLaw：使用者本人內容＝ray；AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current，$H 見檔末〈跨包 hook 定位〉）；舊檔缺欄讀成 fos
description: ""
status: idea
url: ""
local_path: ""
language: []
tags: []
created: "{YYYY-MM-DD}"
latest_version: ""
latest_released_at: ""
total_releases: 0
default_branch: main
branches: []
references: []
related: []
---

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

[thought-sphere 選擇並說明]

## 落地場景

$$\text{Landing} = \text{目標使用者} + \text{產業 / 領域} + \text{典型用途}$$

[thought-sphere 填充]

## 實現路徑

$$\text{Path} = \text{技術選型} + \text{架構方向} + \text{核心挑戰}$$

[thought-sphere 填充]

## 里程碑

$$\text{Milestone} = Phase_1(\text{驗證假設}) \to Phase_2(\text{核心功能}) \to Phase_3(\text{完整系統})$$

[thought-sphere 填充：依 Scope 調整 Phase 數量與內容]
```

AI 依 args 已知資訊盡量填充骨架各節；未知部分保留 [thought-sphere 填充] 提示。

## Step 5: CacheSetup

$$\text{CacheSetup} = \begin{cases} local\_path \neq \text{""} & \to \textbf{MUST}\ \text{project-code-link}(\{slug\},\; local\_path) \\ local\_path = \text{""} & \to \text{跳過，.cache/ 空置} \end{cases}$$

$$\text{阻塞律}: local\_path \neq \text{""} \Rightarrow \text{project-code-link 執行完成後才進入 Confirm（不可跳過）}$$

## Step 6: Confirm

$$\text{ConfirmMsg} = \begin{cases} local\_path \neq \text{""} & \to \text{顯示 .cache/code symlink 已建立} \\ local\_path = \text{""} & \to \text{提示：有本機 repo 時執行 project-code-link \{slug\} \{path\}} \end{cases}$$

```
✅ Project created

Path:      .ai-core/projects/{slug}/
Files:     PROJECT.md
Dirs:      .cache/（plans/ research/ 按需建立）
Status:    idea

[local_path 已設定時顯示]
→ .cache/code → {local_path}（symlink 已建立）

[local_path 空時顯示]
→ 有本機 repo？執行：project-code-link {slug} {local_path}

→ 新增規劃文件：project-update {slug} --add-plan {topic}
```

$$\delta(\text{project-create}) = \text{NameResolve} \to \text{ConflictCheck} \to \text{DirScaffold}(PROJECT.md + .cache/) \to \text{ProjectMdInit}(\text{ProjectSkeleton}) \to \text{CacheSetup}(local\_path \neq \text{""} \Rightarrow \textbf{MUST}\ project\text{-}code\text{-}link) \to \text{Confirm}$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
