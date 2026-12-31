---
name: plugin-sort
description: plugin-sort
desc-omitted: grammar
argument-hint: "[--archived | --all]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-read, plugin-create]
type: crud
context-cost: light
scope: core
---
# Plugin Sort
## 定義
$$\text{PluginSort} = \text{Scan} \to \text{Quadrant} \to \text{Display}$$
## 規則
$$R_1:\;\text{純讀取}：\text{display-only}\Rightarrow\neg\text{寫入}；\;∵\;\text{排序入口不得改實體}；\;\text{自律}$$
$$R_2:\;\text{Scan}=\text{active}\cup\text{archived}\;\text{always}，\text{filter 只在 display 層}；\;∵\;\text{flag 不得影響掃描全量}；\;\text{自律}$$
$$R_3:\;\text{GroupBy}=scope\;\text{預設}；\;\text{使用者指他軸（frontmatter 可比較欄位）}\Rightarrow\text{改用}；\;∵\;\text{軸自適應}；\;\text{自律}$$
$$R_4:\;\text{no flag}\to\text{active only}\;\mid\;\texttt{--archived}\to\text{only archived}\;\mid\;\texttt{--all}\to\text{兩者}；\;∵\;\text{archived 以目錄位置表達}；\;\text{自律}$$
## 架構
$$\text{plugins-contract}\to\texttt{.ai-core/plugins/*/PLUGIN.md}\cup\texttt{archived/*/PLUGIN.md}\to\text{Group}\to\text{Display}；\;\text{無腳本／hook}$$
## 流程
## Step 1: Scan（全量掃描，filter 留待 display 層）
$$\text{Scan} = \text{glob}(\texttt{.ai-core/plugins/*/PLUGIN.md} \cup \texttt{.ai-core/plugins/archived/*/PLUGIN.md})\;\text{always}$$
## Step 2: Group（預設 scope 單軸；status 欄位已移除，archived 改以目錄位置 .ai-core/plugins/archived/ 表達）
$$\text{GroupBy} = scope\;\{core, tool, domain, personal\}$$

$$\text{軸自適應}: \text{預設}\;scope；\text{使用者語境指定他軸時改用之（軸取值取自 PLUGIN.md frontmatter 任一可比較欄位，如 } version,\; modified\text{）}$$
## Step 3: Display
$$\text{Display} = \begin{cases} \text{no flag} & \to \text{active only} \\ \texttt{--archived} & \to \text{only archived} \\ \texttt{--all} & \to \text{active + archived} \end{cases}$$

$$\text{每筆顯示}: slug + scope/domain\_tag + version + \text{includes 計數}$$
---
## δ(plugin-sort)：Subagent 傳播摘要
$$\delta(\text{plugin-sort}) = \text{Scan}(\text{全量 active+archived}) \to \text{Group}(\text{預設}\;scope，\text{軸自適應 frontmatter 可比較欄位}) \to \text{Display}(\text{no flag}{=}active \mid \texttt{--archived} \mid \texttt{--all})\quad(\text{純讀取，display-only})$$
