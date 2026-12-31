---
name: plugin-read
description: plugin-read
desc-omitted: grammar
argument-hint: "[slug] [--target {repo-root}]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-create, plugin-update]
type: crud
context-cost: medium
scope: core
---
# Plugin Read
## 定義
$$\text{PluginRead} = \text{Locate} \to \text{Parse} \to \text{Reconcile?} \to \text{Display}$$
## 規則
$$R_1:\;\text{純讀取}：\forall\,\text{呼叫}\Rightarrow\neg\text{寫入}；\;∵\;\text{讀取入口不得改實體}；\;\text{自律}$$
$$R_2:\;\text{slug}=\text{args}[0]\to\texttt{PLUGIN.md}；\;\nexists\Rightarrow\text{glob 枚舉列表供選}；\;∵\;\text{缺參導引而非報錯}；\;\text{自律}$$
$$R_3:\;\text{Reconcile}=\text{includes}\times\text{build-manifest}\times\text{包實況}；\;\text{漂移}\Rightarrow\text{列 diff＋提示 plugin-update --build}；\;\text{target 不可達}\Rightarrow\text{跳過並標注}；\;∵\;\text{SSOT 意圖與封裝實況會分歧}；\;\text{自律}$$
$$R_4:\;\text{personal}\wedge\exists\,\text{entry}\in\texttt{marketplace.json}\Rightarrow\text{PersonalIsolationLaw 警告}；\;∵\;\text{personal 不得外露}；\;\text{自律}$$
## 架構
$$\text{plugins-contract}\to\texttt{PLUGIN.md}\;\&\;\texttt{references/build-manifest.json}\;\&\;\texttt{marketplace.json}\to\text{Reconcile}\to\text{plugin-update --build}；\;\text{無腳本／hook}$$
## 流程
## Step 1: Locate
$$\text{slug} = \text{args}[0] \to \texttt{.ai-core/plugins/\{slug\}/PLUGIN.md}；\quad \nexists \to \text{glob 枚舉}\;\texttt{.ai-core/plugins/*/}\;\text{列表供選}$$
## Step 2: Parse
$$\text{讀取}: \text{PLUGIN.md frontmatter + body} + \texttt{.ai-core/plugins/\{slug\}/references/build-manifest.json}\;(\exists\;\text{時})$$
## Step 3: Reconcile（target 可達時執行，否則跳過並標注）
$$\text{對帳三方}: \underbrace{\text{includes}(\text{PLUGIN.md})}_{\text{SSOT 意圖}} \times \underbrace{\text{build-manifest}}_{\text{上次封裝}} \times \underbrace{\texttt{\{target\}/plugins/\{slug\}/}}_{\text{包實況}} \to \begin{cases} \text{一致} & \to \checkmark \\ \text{漂移} & \to \text{列 diff} + \text{提示 plugin-update --build} \end{cases}$$

$$\text{marketplace 對帳}: marketplace\_entry \overset{?}{=} \exists\;entry \in \texttt{marketplace.json}；\quad scope = personal \wedge \exists\;entry \to \textbf{違反 PersonalIsolationLaw 警告}$$
## Step 4: Display
$$\text{顯示}: \text{識別欄位} + version + scope/domain\_tag + \text{includes/excludes 計數} + \text{對帳結果}$$
---
## δ(plugin-read)：Subagent 傳播摘要
$$\delta(\text{plugin-read}) = \text{Locate}(\text{slug}\;\mid\;\text{glob 枚舉}\;\texttt{.ai-core/plugins/*/}) \to \text{Parse}(\text{PLUGIN.md} + \texttt{references/build-manifest.json}) \to \text{Reconcile}(\text{三方對帳}: \text{includes}\times\text{build-manifest}\times\text{包實況} \to \text{漂移列 diff};\;personal \in \texttt{marketplace.json} \to \text{PersonalIsolationLaw 警告}) \to \text{Display}\quad(\text{純讀取，無副作用})$$
