---
name: plugin-link
description: plugin-link
desc-omitted: grammar
argument-hint: "[slug] [--to {entity-ref}]"
layer: 2
user-invocable: true
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-create, plugin-read]
type: crud
context-cost: light
scope: core
---

# Plugin Link
## 定義
$$\text{PluginLink} = \text{Locate} \to \text{TargetResolve} \to \text{BiLink} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{notes／memory 為 references 單向，其餘實體為 related 雙向，已存在連結不重複寫入}；\;∵\;\text{違反 RelationLaw 會造成連結不對稱與重複}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，依 ai-core-contract RelationLaw 寫 plugin／target 連結。

## Step 1: Locate
$$\text{slug} = \text{args}[0] \to \texttt{.ai-core/plugins/\{slug\}/PLUGIN.md}，\quad \nexists \to \text{中止}$$

## Step 2: TargetResolve
$$\text{target} = \text{args}[\texttt{--to}] \mid \text{互動詢問}；\quad \text{典型}: \{project\;(\text{發布用 project，Ownership=我}),\; task\;(\text{驅動本 plugin 的任務}),\; note\}$$

> 連結對象為 project 而非 repo：發布產出物屬己方主導的 project（Ownership=我）；repo 實體專指他人開源專案。具體 project 名不寫入 skill（語意層），由執行時解析。

## Step 3: BiLink（RelationLaw，見 ai-core-contract 五）
$$\text{BiLinkLaw}: \begin{cases} T \in \texttt{.ai-core/notes/} \mid \texttt{.ai-core/memory/} & \to \text{plugin}.references \mathrel{+}= [T] \;\wedge\; T.related \mathrel{+}= [\text{plugin}] \\ \text{其餘實體} & \to \text{plugin}.related \mathrel{+}= [T] \;\wedge\; T.related \mathrel{+}= [\text{plugin}] \end{cases}$$

$$\text{冪等}: \text{已存在連結} \to \text{skip（不重複寫入）}$$

## Step 4: Confirm
$$\text{顯示}: \text{雙向寫入結果} \to \text{使用者確認}$$

---

## δ(plugin-link)：Subagent 傳播摘要
$$\delta(\text{plugin-link}) = \text{Locate} \to \text{TargetResolve}(\texttt{--to}\;\mid\;\text{互動}) \to \text{BiLink}(\text{RelationLaw}: notes/memory \to references\;\text{單向};\;\text{其餘} \to related\;\text{雙向};\;\text{冪等}) \to \text{Confirm}$$
