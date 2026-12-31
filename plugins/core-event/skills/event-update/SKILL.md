---
name: event-update
description: event-update
desc-omitted: grammar
argument-hint: [filepath | topic-keyword]
layer: 1
user-invocable: true
blocked-by: [events-contract]
blocks: []
references: []
related: [event-create]
type: crud
iteration: eternal
context-cost: medium
scope: core
---

# Event Update
## 定義
$$\text{EventUpdate} = \text{TargetResolve} \to (\text{Read} \;\&\; \text{Stat}) \to \text{ModeDetect} \to \text{MergeWrite} \to \text{Confirm}$$
## 規則
$$R_1: \text{同步欄位先改 Google 再落本地；本地欄位與正文一起走 entity\_fm.py replace} \;\because\; \text{手改同步欄位下一輪會被覆蓋}（\text{自律}）$$
## 架構
`event_sync.py update`（同步欄位）｜`entity_fm.py replace`（本地欄位和備註）｜呼叫 event-read／event-archive／event-sort
## 流程
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{event-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: 讀取（並行）
$$\text{Read}(\text{target}) \;\&\; \text{Bash:stat}(\text{target})$$
## Step 3: ModeDetect
$$\text{Mode} = \begin{cases}
\text{status} & \text{「改狀態」「done/cancelled」} \to \text{StatusUpdate 前置攔截} \\
\text{datetime} & \text{「改時間」} \to \text{DatetimeUpdate（同步路徑警告）} \\
\text{frontmatter} & \text{「補欄位」「fix frontmatter」} \\
\text{content} & \text{「補充內容」「修改」} \\
\text{both} & \text{無明確指定} \to \text{詢問使用者}
\end{cases}$$
> **DatetimeUpdate 警告**：修改 datetime 後，路徑 `yyMMdd/hhmmss` 可能與新 datetime 不一致。提示使用者是否需要移動檔案。
## Step 4: MergeWrite（AuthorityLaw：同步欄位先改 Google）
$$\text{欄位} \in \{title, datetime, end, duration, location, \texttt{\#\# 事件描述}\} \to \texttt{event\_sync.py update \{fos\_id|path\} --title/--start/--end/--duration/--location/--description [--apply]}；\;\text{改時間自動搬檔}$$

先讀 `ai-core-contract/references/entity-write.formula.md`，同步完成後重新定位主檔並取快照。本地欄位（related、references、task、tags）與備註及 modified 日期合併用 `replace` 寫回。

> status 由時間推導（planned／ongoing／done）、取消＝event-archive；手改 status 下一輪會被覆蓋。
## Step 5: Confirm
```
✅ Event updated

File:   {filepath}
Mode:   {status | datetime | frontmatter | content | both}
→ 若需重建索引 → event-sort
```

$$\delta(\text{event-update}) = \text{TargetResolve} \to \text{ModeDetect}(status \mid datetime \mid frontmatter \mid content) \to \text{MergeWrite}(\text{entity\_fm.py replace, modified=today})$$
