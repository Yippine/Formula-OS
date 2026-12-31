---
name: plugin-create
description: plugin-create
desc-omitted: grammar
argument-hint: "[slug] [--scope core|tool|domain|personal] [--domain-tag {tag}] [--includes ...] [--build] [--target {repo-root}]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-read, plugin-update]
type: crud
context-cost: medium
scope: core
---

# Plugin Create
## 定義
$$\text{PluginCreate} = \text{NameResolve} \to \text{ScopeResolve} \to \text{IncludesResolve} \to \text{FileInit} \to \text{Build?} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{PLUGIN.md 依 Scope 與 includes 初始化，--build 才執行 Filter→Copy 管線}；\;∵\;\text{未指定 build 不應產生發布檔}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；產出 .ai-core/plugins/{slug}/PLUGIN.md，--build 複製 skills 至 target。

## Step 1: NameResolve
$$\text{slug} = \text{args}[0] \mid \text{互動詢問},\quad \text{ConflictCheck}: \exists\;\texttt{.ai-core/plugins/\{slug\}/} \to \text{中止} + \text{提示 plugin-update}$$

## Step 2: ScopeResolve
$$scope = \text{args}[\texttt{--scope}] \mid \text{互動詢問}\;(\text{ScopeLaw 四類判準表輔助})$$

$$scope = domain \Rightarrow domain\_tag\;\text{必填（單數單值）};\quad scope = personal \Rightarrow \{repo = R_{priv},\; marketplace\_entry = false\}\;\text{強制（}R_{priv}\;\text{見 plugins-contract NameResolutionLaw）}$$

## Step 3: IncludesResolve
$$\text{includes} = \begin{cases} \text{args}[\texttt{--includes}] & \text{顯式列表/glob} \\ \text{自動推導} & \text{掃}\;\texttt{.claude/skills/*/SKILL.md}\;\text{frontmatter}\;(scope \wedge domain\_tag\;\text{匹配}) \end{cases}$$

$$\text{同質律驗證}: \forall s \in \text{includes},\; scope(s) = scope(p) \wedge domain\_tag(s) = domain\_tag(p)；\text{違反} \to \text{列出不合格項} + \text{中止}$$

$$\text{excludes 優先級} > \text{includes}$$

## Step 4: FileInit
$$\texttt{.ai-core/plugins/\{slug\}/PLUGIN.md} \leftarrow \text{Schema 全欄位}\;(\text{欄位存在律}),\quad version = \texttt{0.1.0}$$

## Step 5: Build（--build 選用；BuildPipeline SSOT，plugin-update --build 引用）
$$\text{target} = \underbrace{\text{args}[\texttt{--target}] \succ R_{scope}\;(\texttt{.env}) \succ \text{互動詢問}}_{\text{NameResolutionLaw 解析優先級}},\quad R_{scope} = \begin{cases} \texttt{\$PLUGIN\_PUBLISH\_ROOT} & scope \in \{core,tool,domain\} \\ \texttt{\$PLUGIN\_PUBLISH\_ROOT\_PERSONAL} & scope = personal \end{cases}$$

$$\text{BuildPipeline} = \underbrace{\text{Filter}}_{\text{includes} \setminus \text{excludes}} \to \underbrace{\text{Copy}}_{\texttt{.claude/skills/\{s\}/} \to \texttt{\{target\}/plugins/\{slug\}/skills/\{s\}/}} \to \underbrace{\text{Sanitize}}_{\text{PrivatePatterns 逐檔動態清洗（SanitizeLaw 無痕）}} \to \underbrace{\text{Manifest}}_{\texttt{plugin.json}(name/version/description)} \to \underbrace{\text{MarketplaceUpsert}}_{marketplace\_entry \wedge scope \neq personal\;(\text{PersonalIsolationLaw})} \to \underbrace{\textbf{ExitGate}}_{\text{grep PrivatePatterns} = 0 \to \text{放行} \mid > 0 \to \textbf{ABORT} + \text{逐條回報}} \to \underbrace{\text{BuildManifest}}_{\texttt{.ai-core/plugins/\{slug\}/references/build-manifest.json}(\text{成員} + \text{content hash},\;\text{AutoVersionLaw 比對基準})}$$

$$\text{包內路徑律}: \text{Claude Code 安裝時複製 plugin 至 cache} \Rightarrow \text{包內互引恆用包內相對路徑，禁引用包外檔案；skill 指揮操作的使用者專案路徑（如 } \texttt{.ai-core/}\text{）不受限}$$

## Step 6: Confirm
$$\text{顯示}: \text{PLUGIN.md 摘要} + \text{includes 計數} + (\text{Build 時}: \text{清洗命中數} + \text{ExitGate 結果}) \to \text{使用者確認}$$

---

## δ(plugin-create)：Subagent 傳播摘要
$$\delta(\text{plugin-create}) = \text{NameResolve}(\text{ConflictCheck}) \to \text{ScopeResolve}(\text{ScopeLaw 四類};\;personal \Rightarrow \{repo{=}R_{priv},\;marketplace\_entry{=}false\}) \to \text{IncludesResolve}(\text{顯式}\mid\text{依 scope/domain\_tag 推導};\;\text{同質律驗證}) \to \text{FileInit}(\texttt{PLUGIN.md},\;version{=}\texttt{0.1.0}) \to \textbf{BuildPipeline}(\text{Filter}\to\text{Copy}\to\text{Sanitize}\to\text{Manifest}\to\text{MarketplaceUpsert}\to\text{ExitGate}\to\text{BuildManifest};\;\textbf{SSOT，plugin-update 引用}) \to \text{Confirm}$$
