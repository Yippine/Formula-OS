---
name: plugin-update
description: plugin-update
desc-omitted: grammar
argument-hint: "[slug] [--includes ...] [--excludes ...] [--build] [--target {repo-root}]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-create, plugin-read]
type: crud
context-cost: medium
scope: core
---
# Plugin Update
## 定義
$$\text{PluginUpdate} = \text{Locate} \to \text{Mode} \to \text{Apply} \to \text{Build?} \to \text{AutoVersion} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{slug}\;\nexists\Rightarrow\text{中止＋提示 plugin-create}；\;∵\;\text{update 不創建實體}；\;\text{自律}$$
$$R_2:\;scope\;\text{變更屬結構性}\Rightarrow\text{登帳 minor，X 待使用者裁決}；\;∵\;\text{MAJOR 人審 Gate}；\;\text{自律}$$
$$R_3:\;\text{membership 異動}\Rightarrow\text{同質律重驗}；\;∵\;\text{包內成員須同質}；\;\text{自律}$$
$$R_4:\;\texttt{--build}\Rightarrow\text{引用 plugin-create BuildPipeline}\wedge\text{ExitGate 把關}；\;∵\;\text{封裝流程單一 SSOT}；\;\text{自律}$$
$$R_5:\;\text{無異動}\Rightarrow\text{version 不變（冪等）}；\;X\;\text{永不由 AI 自升}；\;∵\;\text{VersionLedgerLaw}；\;\texttt{fos\_version.py}$$
## 架構
$$\texttt{PLUGIN.md}\;\&\;\texttt{references/version-ledger.ndjson}\;\&\;\texttt{build-manifest.json}\to\text{Build}(\text{plugin-create Step 5})\to\texttt{fos\_version.py}（\text{formula-os-release}）；\;\text{無 hook}$$
## 流程
## Step 1: Locate
$$\text{slug} = \text{args}[0] \to \texttt{.ai-core/plugins/\{slug\}/PLUGIN.md}，\quad \nexists \to \text{中止} + \text{提示 plugin-create}$$
## Step 2: Mode（依 args 自動判定，可並用）
$$\text{Mode} = \begin{cases} \text{meta} & \text{欄位更新（description/repo...，scope 變更屬結構性} \to \text{MAJOR 人審 Gate）} \\ \text{membership} & \texttt{--includes/--excludes}\;\text{異動（同質律重新驗證）} \\ \text{build} & \texttt{--build}\;\text{重封裝（引用 plugin-create Step 5 BuildPipeline SSOT）} \end{cases}$$
## Step 3: Apply
$$\text{寫入 PLUGIN.md} + \text{modified 同步更新}$$
## Step 4: Build（--build 時）
$$\text{執行 BuildPipeline}(\text{plugin-create Step 5}) \to \text{ExitGate 把關} \to \text{新 build-manifest}$$
## Step 5: AutoVersion（VersionLedgerLaw，X 以外人工零介入）
$$\text{AutoVersionLaw → VersionLedgerLaw（i74 261105，SSOT＝formula-os-release }\texttt{scripts/fos\_version.py}\text{）}: \text{有實質變更} \to \text{級別}=\max(\text{版本帳本未消化項},\;0.x\text{ 破壞相容 commit}\to Y,\;\texttt{--bump}) \to \begin{cases} \text{預設（修正／細節要求）} & \to Z{+}1 \\ \text{帳本 minor（使用者願景／構想落地＝新能力或行為改變）} & \to Y{+}1,\,Z{=}0 \\ \text{使用者裁決（帳本 verdict=user 或 }\texttt{--bump major}\text{）} & \to X{+}1 \\ \text{新增／移除 skill} & \to \text{只提示「Y 候選」，AI 判斷是否補帳} \\ \text{無異動} & \to \text{version 不變（冪等）} \end{cases}；\;\text{帳本}\;\texttt{.ai-core/plugins/\{slug\}/references/version-ledger.ndjson}\;\text{只追加，發布後追加 release 列消化}；\;X\;\text{永不由 AI 自升}$$
## Step 6: Confirm
$$\text{顯示}: \text{變更 diff 摘要} + \text{version 遞增結果} + \text{ExitGate 結果} \to \text{使用者確認}$$
---
## δ(plugin-update)：Subagent 傳播摘要
$$\delta(\text{plugin-update}) = \text{Locate}(\nexists \to \text{提示 plugin-create}) \to \text{Mode}(\text{meta}\;[scope\;\text{變更}\to\text{登帳 minor；X 待使用者裁決}]\;\mid\;\text{membership}\;[\text{同質律重驗}]\;\mid\;\text{build}) \to \text{Apply}(\text{modified 同步}) \to \text{Build?}(\text{引用 plugin-create BuildPipeline SSOT}) \to \textbf{AutoVersion}(\text{VersionLedgerLaw}: \text{預設 }Z{+}1\;\mid\;\text{帳本 minor／0.x 破壞}\to Y{+}1\;\mid\;X\;\text{只認使用者裁決}\;\mid\;\text{無異動}\to\text{冪等}) \to \text{Confirm}$$
