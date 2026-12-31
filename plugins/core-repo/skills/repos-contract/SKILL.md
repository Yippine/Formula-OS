---
name: repos-contract
description: "Entity Contract Layer 0：repo 實體憲法。EnsureCode/ResearchLaw/ReleaseLaw/.cache律。Auto-loaded by repo-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [repo-create, repo-update]
references: [ai-core-contract]
related: [repo-archive, repo-link, repo-read, repo-sort]
type: contract
context-cost: heavy
scope: core
---

# Repo Contract（Entity-Level Constitutional Law）
## 定義
$$\text{RepoContract}=\text{Schema}+\text{DirLaw}+\text{FormulaLaw}+\text{RepoSkeleton}+\text{VersionLaw}+\text{BranchSyncLaw}+\text{ReleaseLaw}+\text{CacheLaw}+\text{ResearchLaw}+\text{LinkLaw}$$
$$\text{entity}_{repo} = \text{他人開發的開源 repo，我調研 / 參考，判準：Ownership = 他人}$$
## 規則
$$R_1:\text{REPO.md 欄位／目錄／骨架}=\text{本檔唯一定義}\;\because\;\text{多處各寫必漂移}；\text{執行者}=\text{repo-create／repo-update 自律}$$
$$R_2:\text{代碼必落}\;\texttt{.cache/code/}\;\text{且先確保存在再分析（EnsureCodeLaw、CodePresentGate）}\;\because\;\text{無代碼的調研是臆測}；\text{執行者}=\text{h15 repo\_clone\_gate}$$
$$R_3:\text{納管四態與初次納管一律經 OnboardGate}\;\because\;\text{未納管 repo 不得被背景流程改動}；\text{執行者}=\text{repo-create}$$
$$R_4:\text{fork／分支同步機械執行（BranchSyncLaw）}\;\because\;\text{手動同步易漏分支}；\text{執行者}=\texttt{branch\_sync.py}$$
$$R_5:\text{research 不得覆蓋既有 REPO.md 人工段（ResearchLaw）}\;\because\;\text{保全律}；\text{執行者}=\text{repo-update 自律}$$
### Schema 律（REPO.md Frontmatter）

```yaml
name: "" # repo 顯示名稱
slug: "" # kebab-case，唯一識別符，對應目錄名
description: "" # 一句話描述
url: "" # 外部 repo URL，必填（GitHub / GitLab / 其他）
stars: 0 # GitHub stars；非 GitHub 時為 0
license: "" # 授權類型（MIT / Apache-2.0 / GPL-3.0...）
language: [] # 主要程式語言列表
tags: [] # 扁平 tag，不分層
checked_at: "" # AI 最後排查時間（ISO 8601 +08:00，YYYY-MM-DDThh:mm:ss+08:00）
latest_version: "" # flexible string（見 VersionLaw）
latest_released_at: "" # ISO 8601 日期
tracked_version: "" # 我們目前研究/使用的版本（同 flexible string）
version_lag: null # 落後版本數；無 tag/release 時為 null
default_branch: "" # 主要分支名稱（統一名稱，非 current_branch）
branches: [] # 分支列表；sync_scope=all 時只列 default（全清單見 .cache/branches.txt）
upstream: "" # 事實欄：fork 的上游 URL；repo-create／repo-update 以 gh api 偵測回寫（fork ∧ permissions.push），非 fork＝""
sync_scope: default # 意圖欄：default（僅 default_branch）| all（追全部有效分支，見 BranchSyncLaw／BotBranchLaw）；由 OnboardGate 使用者裁定，AI 不自改
sync_policy: ask # 常態處置：ask（上游已刪／分歧分支每次列表問）| auto（OnboardGate 一次授權後自動刪／強推，仍受安全底線）
references: []       # 單向引用（notes/memory；見 ai-core-contract RelationLaw）
related: []          # 雙向對等連結（任意實體；見 ai-core-contract RelationLaw）
```

$$\text{欄位存在律}:\forall f\in\text{Frontmatter},\;f\text{ 永遠存在},\;\text{空時}=\{\text{""}\mid[]\mid0\mid\text{null}\}；\;\Delta_{repo\setminus project}=\{stars,\,license,\,checked\_at,\,tracked\_version,\,version\_lag\}$$
$$\text{缺欄律}:\text{舊 REPO.md 缺}\;\{upstream,\,sync\_scope,\,sync\_policy\}\to\text{視為}\;\{\text{""},\,default,\,ask\}\;(\texttt{branch\_sync.py}\text{ 預設})\to\text{下次 repo-update 補齊（}upstream\text{ 自動偵測；後兩欄經 OnboardGate），不批改全庫}；\;\text{非 schema 欄（如手加 }fork／branch\_count\text{）}\to\text{下次寫入時移除}$$

### ManageModeLaw 律（納管四態 SSOT）

$$\text{Mode}(repo) = \underbrace{\text{fork?}}_{upstream \neq \text{""}} \times \underbrace{sync\_scope}_{\{all,\,default\}} = \begin{cases} \text{fork＋全分支} & \text{要改碼／怕上游下架，且分支本身有用（version-*、長期功能分支）} \\ \text{fork＋主分支} & \text{要改碼／怕下架，但分支多為雜訊或只用預設分支} \\ \text{全分支（不 fork）} & \text{不改碼，但要參考 version-* 等分支；本機 clone 抓全即可} \\ \text{主分支（不 fork）} & \text{只參考或低活躍（預設）} \end{cases}$$
$$\text{推導律}:\text{Mode 不另存欄位，由 }(upstream,\,sync\_scope)\text{ 直接讀出}；\;\text{fork}\wedge auto\_star\to\text{AutoStarLaw}；\;\text{全分支恆套 BotBranchLaw（只算有效分支）}$$

### OnboardGate 律（初次納管一次性 user gate）

$$\text{觸發}:\text{repo-create}\;\vee\;\text{repo-update 遇缺}\;\{sync\_scope,\,sync\_policy\}\;\text{任一}\;(\because\text{既有條目已補齊，缺欄＝尚未過 gate 的新條目})$$
$$\text{既有條目律}:\text{2026-10-18 前已存在之 REPO.md 已一次設為 }sync\_policy{=}auto（\text{缺 }sync\_scope\text{ 者補 }default）\text{，不再補問}$$
$$\text{Gate 內容（一次問完，直接給建議不空問）}:\{\text{rec 四態之一（ManageModeLaw）＋一句理由},\;\text{有效分支數／排除數},\;\text{rec }sync\_policy\}\to\text{使用者一次裁決}\to\text{寫入 frontmatter}；\;\text{之後 repo-update 依記錄執行，不再逐次問（安全底線例外）}$$
$$\text{PolicyExplain}:\text{問 }sync\_policy\text{（上游已刪分支要不要自動刪、分歧分支要不要自動強推）必附白話差別}：ask＝\text{「每次同步遇到上游已刪或對不上的分支，列出來問你一次」}｜auto＝\text{「上次同步時就長這樣、確定沒有你改過的分支，直接刪／覆蓋；其餘照樣問你」}$$
$$\text{沉默律}:\text{未回}\to\{sync\_scope{=}default,\;sync\_policy{=}ask\}；\;\text{fork 屬對外動作，只認明示同意}$$

### AutoStarLaw 律（自動按讚）

$$\text{AutoStar} \Leftarrow \texttt{.ai-core/personas/fos/ledgers/repos.json}.auto\_star = true；\;\text{缺檔／缺鍵}=false（\text{plugin 安裝者預設不受影響}）$$
$$auto\_star\to\{\text{OnboardGate 同意 fork 時},\;\text{BranchSync --apply 且 }upstream\neq\text{""}\}\to\texttt{gh api user/starred/\{upstream\}}\;（204\text{＝已按讚}\to\text{不動}）\;\text{否則}\;\texttt{gh api -X PUT user/starred/\{upstream\}}；\;\text{輸出 }starred\in\{already,starred,failed\}；\;\text{對象＝上游原作者 repo}\;\because\;\text{GitHub 的 fork 不會自動按讚}$$

### DirLaw 律（目錄結構；含 FormulaLaw）

```
.ai-core/repos/{slug}/
├── REPO.md           ← 固定名稱，formula 格式（完整視圖 SSOT，永不被特定調研覆蓋）
├── references/       ← 調研筆記（*.formula.md，--research 建立）+ releases.md（--release 建立）
├── resources/        ← 非 md 資源（圖表、截圖、PDF 等）
└── .cache/           ← gitignored
    └── code/         ← 實際 clone（非 symlink，區別於 project 的 symlink）
```

$$\text{Scaffold 律}:\begin{cases}\text{必建（create 時）}&\to\{REPO.md,\;.cache/code/\}\\\text{按需建（AI 首次寫入時自動 mkdir -p）}&\to\{references/,\;resources/\}\;\because\;\text{Git 不追蹤空目錄}\end{cases}$$
$$\text{DomainIndexLaw}:\text{repo}\to\text{無 T2（SSOT 域索引）；有 per-entity 目錄，可 glob 枚舉}$$

> **T3 域 dump**：`repo-to-json --all` 按需生成 `.ai-core/repos/index.json`（小寫，derived，非 SSOT）供 web UI 消費。此為 DomainIndexLaw T3 標準路徑。

$$\text{Archive 律}: repo\text{-}archive \to \texttt{.ai-core/repos/archived/\{slug\}/},\quad \text{Archive} \neq \text{Delete}$$
$$\text{FormulaLaw}:\texttt{.ai-core/repos/}\;\text{所有 md 均為 formula 格式，無純 NL 文件}；\;REPO.md\parallel SKILL.md（\text{固定名稱，frontmatter + formula body，無需額外 REPO.formula.md}）；\;\texttt{references/releases.md}=\text{混搭（formula 骨架 + markdown 事實）}$$

### RepoSkeleton 律（REPO.md Body 骨架模板）

$$\text{RepoBody} = \underbrace{3W}_{\text{定位}} + \underbrace{Market}_{\text{場景}} + \underbrace{TechStack}_{\text{技術}} + \underbrace{Arch}_{\text{架構}} + \underbrace{DataFlow}_{\text{流程}} + \underbrace{API}_{\text{入口}} + \underbrace{Comparison}_{\text{比較}} + \underbrace{Decision}_{\text{決策}}$$
$$\text{骨架律}:\text{Skeleton}=\text{DNA（最小生成規則；核心節 MECE，永不刪除）}\odot\text{thought-sphere 填充（特化＋側重＋子節微調）}$$

`repo-create` 生成 REPO.md body 時依此骨架（--deep 模式下基於 .cache/code 實地分析後填充）：

```
# {Name}

$$\text{Repo}_{core} = 3W(\text{What/Why/How}) + Decision(\text{採用理由 + 替代方案比較})$$

## 3W 定位
$$\text{3W} = What(\text{做什麼}) + Why(\text{解決何問題}) + How(\text{核心機制})$$
[thought-sphere 填充]

## 場景與市場
$$\text{Market} = \text{目標客戶} + \text{產業} + \text{典型用途} + \text{熱門程度}$$
[thought-sphere 填充]

## 技術棧
$$\text{TechStack} = \text{語言} + \text{框架} + \text{依賴} + \text{運行環境}$$
[thought-sphere 填充]

## 架構分析
[thought-sphere 自由分析：模組劃分、設計模式、擴展點]

## 資料流程
[mermaid 或 formula 描述]

## 使用者操作流程
[mermaid 或 formula 描述]

## API 入口
[主要 class/function/endpoint + 使用範例]

## 交叉比對
[與 .ai-core/projects/ + repos/ 的相符、依賴、競品關係]

## 競品比較
[vs 同類方案]

## 採用決策
[採用理由 + 替代方案比較 + 當前調研結論]
```

$$\text{thought-sphere 互動律}:\begin{cases}\text{可以}&\to\text{側重特定節、加子節、調整呈現順序、跳過不適用節（需標明原因）}\\\text{不可以}&\to\text{刪除核心節}\;\because\;\text{骨架是 DNA 非填空表}\end{cases}$$

### VersionLaw 律（版本追蹤）

$$\text{latest\_version} = \begin{cases} \text{SemVer tag（如 v0.3.5）} & \exists\;\text{GitHub releases} \\ \text{git tag} & \exists\;\text{tag},\;\nexists\;\text{releases} \\ \text{short SHA（7 位）} & \nexists\;\text{tag} \\ \text{""} & \text{尚未調研} \end{cases}$$
$$version\_lag = \begin{cases} \mathbb{Z}_{\geq 0} & \exists\;\text{tag/release，可計數} \\ null & \nexists\;\text{tag，無法計算} \end{cases}$$
$$\text{repo-update 自動更新}: \{checked\_at,\; latest\_version,\; latest\_released\_at,\; tracked\_version,\; version\_lag,\; default\_branch,\; branches\}$$

更新方式：GitHub API（`/repos/{owner}/{repo}/releases/latest`）或 `git ls-remote --tags`。

$$\text{UpstreamMetaLaw}: upstream \neq \text{""} \to \{stars,\,license,\,latest\_version,\,latest\_released\_at\}\;\text{查上游}（\text{fork 的 stars／release 無意義}）；\;url\;\text{仍為 fork（clone 來源）}$$

### BranchSyncLaw 律（fork／全分支同步；機械實作＝`repo-update/scripts/branch_sync.py`）

$$\text{BranchSync}(slug) \Leftarrow upstream \neq \text{""} \vee sync\_scope = all；\;\text{否則僅}\;\exists\,\texttt{.cache/code} \to \texttt{git fetch --prune origin}$$
$$\text{Steps} = \text{Detect} \to \text{Diff} \to \text{Sync} \to \text{PruneGate} \to \text{Fetch} \to \text{Record}；\;\text{順序：GitHub fork 端（Sync/PruneGate）} \prec \text{本機 clone（Fetch）}$$
$$\begin{cases}
\text{Detect} & upstream=\text{""} \wedge url \in \text{GitHub} \to \texttt{gh api repos/\{o\}/\{r\} --jq '.fork,.parent.html\_url,.permissions.push'} \to fork \wedge push \Rightarrow \text{回寫 }upstream（\text{只寫 REPO.md，不動遠端}） \\
\text{Diff} & sync\_scope=all：\texttt{git ls-remote --heads}\;\{upstream,\,url\}\;\text{各一次} \to \{changed,\;added（\text{上游有 fork 無}）,\;gone（\text{fork 有上游無}）\}；\;sync\_scope=default \to \text{只比 default\_branch} \\
\text{Sync} & changed \to \texttt{gh repo sync \{o/r\} -b <br>}（\text{exit 0＝成功，不解析 stdout}）；\;\text{ff 失敗＝diverged} \to \text{進 gate，}\neg\texttt{--force}；\;added \to \texttt{gh api -X POST repos/\{fork\}/git/refs}（\text{可逆，自動建；失敗 WARN}） \\
\text{PruneGate} & gone \setminus \{default\_branch\} \to \text{先判 MassDeleteHold}；\;\text{未 HOLD}\to\text{依 SyncPolicyLaw；要問者整批列表}\;\textbf{一次問使用者}（\text{全刪／全留／勾選}） \\
\text{Fetch} & \text{CloneOriginLaw}：\texttt{.cache/code}\;origin \equiv url（\text{fork 模式即 fork，不另建第二個 clone 目錄}；\text{不符}\to\texttt{remote set-url}\;\text{自動校正並回報 }origin\_fixed）；\;\exists\,\texttt{.cache/code} \to \texttt{git fetch --prune origin}（\text{本機 origin/* 殘留 ref 一律 prune，可重抓無損}）；\;\text{失敗}\to\texttt{FETCH=WARN} \\
\text{Record} & \texttt{.cache/sync-state.json}\;\{br: \text{上游 tip sha}\} + \texttt{.cache/branches.txt}；\;\text{Confirm 輸出 synced/added/gated/pruned 計數}
\end{cases}$$

$$\text{SyncPolicyLaw}:sync\_policy=\begin{cases}ask&\to\text{PruneGate／ForceGate 每次整批列表問一次}\\auto&\to\text{OnboardGate 已一次授權}\to\text{自動刪 gone、自動強推 diverged，但僅限}\;check=recorded；\text{其餘仍進 gate}\end{cases}$$
$$\text{安全底線（policy 無關，恆成立）}:default\_branch\;\text{永不刪／強推}\;\wedge\;(tip\neq\text{sync-state 記錄}\vee\text{無記錄}\Rightarrow\text{必問})\;\wedge\;\text{MassDeleteHold}$$
$$\text{判準律（是否含使用者 commit）}:check=\begin{cases}recorded&tip=\text{sync-state 記錄}\\changed\text{-}since\text{-}sync&\text{有記錄}\wedge tip\neq\text{記錄}\to red\\\text{NoRecordCompare}&\text{無記錄}\to\text{主動比對}\;\texttt{compare \{上游\}:\{base\}...\{tip\}}（gone\;base{=}default\_branch，diverged\;base{=}\text{同名上游分支}）\to\begin{cases}compared\text{-}clean&\text{多出的 commit 無一為 fork 擁有者所寫}\to ask（\text{列出詢問是否刪}）\\own\text{-}commits&\text{有 fork 擁有者的 commit}\to red\\unverifiable&\text{比對失敗}\vee\text{超過 250 個 commit}\to red\end{cases}\end{cases}；\;ahead>0\;\text{不足為證}\;\because\;\text{squash 合併後被刪的上游分支一律 ahead>0}$$
$$\text{PruneGate 列項}:\{\text{分支名},\;\text{fork tip SHA（留底可重建）},\;\text{最後 commit 作者／日期},\;check\}；\;\texttt{pending\_gate.\{prune,force\}.\{ask,red\}}；\;red\to\text{標紅「可能含你的 commit／無法確認」}$$
$$\text{MassDeleteHold}:|gone_{\text{上游已刪}}|>50\%\cdot|\text{fork 全部分支}|\Rightarrow\textbf{HOLD}（\text{exit 3，}result{=}HOLD）：\text{不刪、不同步，全部保留}\to diagnosis\{\text{上游改名（full\_name 不符）},\;\text{歷史重寫（預設分支對上次記錄 diverged／behind）},\;\text{預設分支改名},\;\text{archived},\;\text{正常大整理（抽樣被刪分支多已併入預設分支）},\;\text{查詢出錯（0 分支／API 失敗）}\}\to\text{連同判斷依據報告使用者，供 gate 裁決}$$
$$\text{BotBranchLaw（無旗標、自動）}:sync\_scope=all\to\text{有效分支}=\{b\mid\neg\text{Bot}(b)\wedge\neg\text{Merged}(b)\}\cup\{default\_branch\}$$
$$\text{Bot}(b) \Leftrightarrow b \sim \texttt{mergify/|dependabot/|renovate/|release-please--|revert-N-|pot\_|l10n\_|gh-readonly-queue/|pre-commit-ci|snyk-|backport-N-to-|whitesource/|imgbot/|all-contributors/}\;（\text{自動化工具產生之短命分支；SSOT＝}\texttt{branch\_sync.py BOT}）$$
$$\text{Merged}(b) \Leftrightarrow tip(b) \preceq default\_branch\;（\text{已完整併入，無獨有 commit}）\wedge \neg\text{LongLived}(b)；\;\text{LongLived}=\texttt{version-*|release/*|develop|stable|hotfix/*|v<N>…}\;\text{恆保留}；\;\text{需完整本機 clone，否則略過本判準}$$
$$\text{排除效果}: \text{fork 端}\to\text{不同步／不建立；fork 既存者歸入 gone（reason=bot|merged）走 SyncPolicy}；\;\text{本機 clone}\to\text{寫負向 refspec}\;\texttt{\textasciicircum refs/heads/<pattern>}\;\text{並刪既存 tracking ref（可重抓無損）}；\;sync\_scope=all \wedge \text{shallow} \to \texttt{fetch --unshallow}$$
$$\text{誤排風險}: \text{人類以機器人前綴命名分支（如手開 }\texttt{revert-12-x}\text{）會被排除；Merged 判準只看祖先關係，squash 合併者不視為 Merged（偏保守，多留不多刪）}$$
$$\textbf{FORBIDDEN}:\text{自動刪 default\_branch}\mid\text{任何}\;\texttt{--force}（\text{唯一例外＝SyncPolicyLaw 放行的 diverged，經}\;\texttt{branch\_sync.py}）\mid\texttt{git push --mirror}\mid\text{未經 PruneGate 刪 fork 分支}；\;\text{刪除}=\texttt{gh api -X DELETE repos/\{fork\}/git/refs/heads/<br>}\;\text{逐條記成敗}$$

### ReleaseLaw 律（版本歷史文件）

$$\text{ReleaseLaw}: \texttt{--release} = \text{DataFetch} \to \text{Analyze}(\text{軌跡 + 版本信號}) \to \texttt{references/releases.md}$$
$$\text{DataFetch 策略（優先序）}: \begin{cases}
P_1: & \text{GitHub API}\;\texttt{GET /repos/\{o\}/\{r\}/releases?per\_page=10} \to \text{結構化 release body} \\
P_2: & \nexists\;\text{releases} \to \texttt{git ls-remote --tags} \to \text{解析 tag 清單 + commit 日期} \\
P_3: & \nexists\;\text{tags} \to \text{WebFetch}(\texttt{CHANGELOG.md} \vee \texttt{HISTORY.md}) \to \text{解析版本節（含 Unreleased）} \\
P_4: & \nexists\;\text{changelog} \to \text{GitHub API}\;\texttt{GET /repos/\{o\}/\{r\}/pulls?state=closed\&per\_page=30} \\
& \quad\quad\quad\to \text{parse}(title + merged\_at + labels) \to \text{按週分組} \to \text{VirtualSprintEntry} \\
P_5: & \text{PRs} < 5 \to \text{GitHub API}\;\texttt{GET /repos/\{o\}/\{r\}/commits?per\_page=100} \\
& \quad\quad\quad\to \text{parse conventional commit types（feat/fix/refactor/docs/perf/security）} \\
& \quad\quad\quad\to \text{group\_by(week} \vee \text{batch-of-20)} \to \text{VirtualSprintEntry} \\
P_6: & \text{全部失敗} \to \text{記錄「無正式版本歷史」+ SHA 追蹤說明}
\end{cases}$$

$$\textbf{NeedCloneLaw}: P_1 \sim P_5 \text{ 皆透過 GitHub HTTP API，}\nexists\;\text{clone 需求；EnsureCode 不觸發}$$
$$\text{releases.md 結構}:\text{公式導言}+\text{Entry（新}\to\text{舊）}+\text{版本軌跡總覽（必有）}；\;\text{版本軌跡總覽}=\text{Formula}(\text{版本節奏公式})+\text{Table}(\text{版本/週期}\times\text{日期}\times\text{主題}\times\text{關鍵指標})；\;\text{已存在}\to\text{Prepend 最新版/最新 Sprint 條目，保留既有記錄}$$

**VersionEntry Template**（P1/P2/P3 正式版本，每版必照此格式）：

```
## v{version}（{date}）「{主題名稱}」

**使用者視角**：{切實影響段落，繁體中文，2-4 句}

**統計**：{commits · PRs · insertions · issues closed · contributors}（若無此數據則省略）

**版本信號**：{里程碑標記 + 核心方向一句話}

**核心亮點**：
- {bullet list}

**完整 Changelog**：`{tag_from}...{tag_to}`（若無則省略）
```

**VirtualSprintEntry Template**（P4/P5 無正式版本，以週或批次為單位）：

```
## {date_range}（{YYYY-MM-DD}–{YYYY-MM-DD}）「{最大功能命名}」

**使用者視角**：{本週/批次切實影響，繁體中文，說明資料來源（PRs / commits）}

**統計**：feat {N} · fix {N} · refactor {N} · PR {N} · commits {N}

**核心亮點**：
- {top 5：PR title 或 feat commit 為主，附 PR# 或 SHA}
```

$$\text{觸發}:repo\text{-}create(\texttt{--release})+repo\text{-}update(\texttt{--release})；\;\text{NL}:\text{"整理 release"}\mid\text{"版本歷史"}\mid\text{"release 文件"}\to\texttt{--release}$$

### EnsureCodeLaw 律（代碼確保；含 CacheLaw）

$$\text{EnsureCode}(slug) = \begin{cases} \exists\;\texttt{.cache/code/.git} & \to \texttt{git -C .cache/code fetch --prune origin} + \text{ff-only default} \\ \exists\;\texttt{.cache/code/（非 git）} & \to \text{警告：異常目錄，詢問清除後重新 clone} \\ \nexists\;\texttt{.cache/code/} \wedge url \neq \text{""} & \to \texttt{git clone \{url\} .cache/code/} \\ \nexists\;\texttt{.cache/code/} \wedge url = \text{""} & \to \text{WebSearch}(\text{slug 推導 GitHub repo}) \to \begin{cases} \text{單一結果} & \to \text{自動 clone} \\ \text{多個結果} & \to \text{UserHint 選擇後 clone} \end{cases} \end{cases}$$
$$\text{使用方}:\texttt{--deep}\vee\texttt{--research}\to\text{EnsureCode 必執行（適用 repo-create / repo-update，二者可並用）}；\;\text{repo-code-fetch}=\text{同一套 clone／fetch 的 standalone tool，不觸發分析}$$
$$\text{CacheLaw}:\texttt{.cache/code/}=\text{實際 clone（非 symlink）}，\text{永遠保留，直到 repo-code-clear 手動清除}；\;sync\_scope=all\to\text{clone 不帶 }\texttt{--depth}$$

`.gitignore` 規則：`.ai-core/repos/*/.cache/`

### CodePresentGate（結構性 ABORT 閘 — 根除「未 clone 即寫 body」）

$$\textbf{Gate}: \texttt{--deep} \vee \texttt{--research} \xrightarrow{\text{body 重寫前強制檢查}} \text{Assert}\big(\exists\;\texttt{.cache/code/.git} \wedge |\text{ls .cache/code/}| > 1\big)$$
$$\sim\text{Assert} \to \textbf{ABORT}: \text{禁止寫 / 完成 REPO.md body 8 節分析；回報「代碼未就位，EnsureCode 未成功，請先 clone」} + \text{halt}$$
$$\textbf{ProvenanceLaw}（--deep/--research body 出口檢查）: \forall\;\text{節} \in \{架構分析,\;資料流程,\;API 入口\} \to \exists\;\geq 1\;\text{引用} = \texttt{.cache/code/<實檔路徑>:<行號?>}$$
$$\sim\text{Provenance} \to \text{該節視為未挖掘（thought-sphere 臆測）} \to \textbf{Gate fail} \to \text{回報缺引用節，禁止標記完成}$$
$$\because\;\text{結構性 Gate(ABORT)}\succ\text{語言 MUST（後者被 Sonnet 視為可選潤飾而跳過）；body 必錨定 .cache/code 實檔，杜絕公開知識臆造}$$
$$\textbf{MechanicalGate}=\underbrace{\texttt{ensure\_code.py}\;(slug\,[url])\to\texttt{CODE\_PRESENT=OK|ABORT}}_{\text{repo-code-fetch/scripts，唯一合法 clone/pull 入口，exit 3=ABORT}}\oplus\underbrace{\text{h15\_repo\_clone\_gate.py (PreToolUse Bash)}}_{\texttt{git clone}\text{ 目的地}\notin\texttt{.cache/code}\Rightarrow\text{deny}}；\;\textbf{FORBIDDEN}:\text{clone 至 scratchpad}/\texttt{/tmp}/\text{cwd（產物制：不落 .cache/code = 未做）}$$

### ResearchLaw 律（--research 行為與 REPO.md 保全律）

$$\text{ResearchLaw}: \texttt{--research <topic>} = \text{EnsureCode} \to \text{DeepAnalyze}_{全景+topic} \to \text{REPO.md 保全} + \text{references/\{topic\}.formula.md}$$
$$\text{REPO.md 保全律}: \begin{cases} \texttt{--deep}（無 \texttt{--research}） & \to \text{REPO.md body 全節重寫（完整視圖）} \\ \texttt{--research <topic>}（無 \texttt{--deep}） & \to \text{REPO.md body 修訂（全景保全，topic 節加深）} + \texttt{references/\{topic\}.formula.md} \\ \texttt{--deep + --research <topic>} & \to \text{REPO.md body 全節重寫} + \text{深度 references/\{topic\}.formula.md（代碼深度分析）} \end{cases}$$
$$\text{不可違反}: \text{REPO.md} \neq \text{特定調研文件；特定面向深度} \to references/\text{，全景} \to REPO.md$$
$$\text{references/\{topic\}.formula.md 結構}: \begin{cases} frontmatter & \{created = today,\; topic,\; slug\} \\ body & \text{topic 的完整深度展開（基於 .cache/code 實地分析）} \end{cases}$$
$$\text{NL 觸發律}: \text{"深入研究 XXX"} \mid \text{"調研 auth 機制"} \mid \text{"分析 API 設計"} \to \texttt{--research <topic>}$$

### LinkLaw 律（雙向連結；總則見 ai-core-contract 五、RelationLaw）

$$\text{BiLinkLaw}: \begin{cases}
T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{repo}.references \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{repo}] \\
\text{其餘實體} & \to \text{repo}.related \mathrel{+}= [T] \times T.related \mathrel{+}= [\text{repo}]
\end{cases}$$
## 架構
本檔為 Layer 0 契約；機械端＝h15 repo_clone_gate hook、repo-code-fetch/scripts/ensure_code.py、repo-update/scripts/branch_sync.py；被 repo-create／repo-update／repo-link／repo-read／repo-sort 載入。
## 流程
repo-* 動手前載入本契約 → 依 R_1 驗欄位與目錄 → --deep／research 先走 R_2 確保代碼 → 同步走 R_4 → 寫回守 R_5。
## δ(RepoContract)：Subagent 傳播摘要

$$\delta(\text{RepoContract})=\text{Schema}(\text{20 fields})+\text{Dir}(REPO.md+.cache,\;references/resources\text{ 按需})+\text{全 formula}+\text{RepoSkeleton}(\text{8 sections})+\text{Version}+\text{Release}(P_1{\sim}P_5\text{ HTTP-only，}P_6=\text{無歷史})+\text{EnsureCode}(\texttt{--deep}\vee\texttt{--research}\text{ 前置})\to\text{CodePresentGate}+\text{Research}(\text{REPO.md 保全})+\text{ManageMode}(\text{四態})+\text{OnboardGate}(\text{初次一次問})+\text{BranchSync}(\text{PruneGate 一次問，安全底線恆成立})+\text{BotBranch}(\text{自動排除})+\text{AutoStar}(\texttt{personas/fos/ledgers/repos.json}.auto\_star)$$
