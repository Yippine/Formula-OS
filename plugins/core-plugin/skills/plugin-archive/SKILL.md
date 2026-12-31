---
name: plugin-archive
description: plugin-archive
desc-omitted: grammar
argument-hint: "[slug] [--target {repo-root}]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-create, plugin-read]
type: crud
context-cost: light
destructive: true
scope: core
---

# Plugin Archive
## 定義
$$\text{PluginArchive} = \text{Locate} \to \text{ConfirmGate} \to \text{Move} \to \text{PublishCleanup} \to \text{Report}$$
## 規則
$$R_1\;\text{Archive} \neq \text{Delete}：\text{實體保全於 archived/，發布面撤下}$$
$$R_2:\;\text{ConfirmGate（User-only）未確認恆中止}；\;\because\;\text{發布面撤下影響已安裝使用者}；\;\text{自律（Step 2）}$$
$$R_3:\;\text{PublishCleanup 逐項確認，}\texttt{marketplace.json}\text{ 移 entry 須明示}；\;\because\;\text{已安裝使用者將失去更新源}；\;\text{自律（Step 4）}$$
## 架構
無腳本／hook；純流程 skill：`.ai-core/plugins/{slug}/` → `archived/{slug}/`，發布面 `marketplace.json`。
## Step 1: Locate
$$\text{slug} = \text{args}[0] \to \texttt{.ai-core/plugins/\{slug\}/}，\quad \nexists \to \text{中止}$$

## Step 2: ConfirmGate（User-only，必經）
$$\text{顯示}: \text{PLUGIN.md 摘要} + \text{發布面影響（marketplace entry / 包目錄 / 已安裝使用者）} \to \text{等待明確確認，未確認恆中止}$$

## Step 3: Move
$$\texttt{.ai-core/plugins/\{slug\}/} \to \texttt{.ai-core/plugins/archived/\{slug\}/}，\quad\text{modified 同步}$$

> status 欄位已移除；封存態恆以目錄位置（archived/）為準，不再寫入 frontmatter 欄位。

## Step 4: PublishCleanup（target 可達時，逐項確認）
$$\begin{cases} \texttt{marketplace.json} & \to \text{移除 entry（已安裝使用者將失去更新源，明示後執行）} \\ \texttt{\{target\}/plugins/\{slug\}/} & \to \text{保留（git 歷史即封存）} \mid \texttt{--purge}\;\text{時移除} \end{cases}$$

## Step 5: Report
$$\text{回報}: \text{封存路徑} + \text{發布面處置結果} + \text{可逆說明（archived/ 移回即復活）}$$

## δ(plugin-archive)：Subagent 傳播摘要
$$\delta(\text{plugin-archive}) = \text{Locate} \to \textbf{ConfirmGate}(\text{User-only，顯示發布面影響，未確認恆中止}) \to \text{Move}(\texttt{.ai-core/plugins/\{slug\}/} \to \texttt{archived/\{slug\}/}，封存態以目錄位置為準) \to \text{PublishCleanup}(\texttt{marketplace.json}\;\text{移 entry};\;\text{包目錄保留}\;\mid\;\texttt{--purge}\;\text{移除}) \to \text{Report}\quad(\text{Archive} \neq \text{Delete};\;destructive)$$
