---
name: event-archive
description: "封存 event 至 events/archived/。User-only。"
argument-hint: "[filepath | yyMMdd/hhmmss-topic | topic-keyword]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [events-contract]
related: []
type: crud
iteration: eternal
context-cost: light
destructive: true
scope: core
---

# Event Archive
## 定義
$$\text{EventArchive} = \text{TargetResolve} \to \text{UserConfirm} \to \text{StatusUpdate} \to \text{ArchiveMove} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{封存前 status}\in\{done,cancelled\}\wedge\text{使用者 UserConfirm 後才移動}；∵\;\text{封存為破壞性（destructive），planned／ongoing 不得入 archived}；\text{自律（Step 2／3）}$$
$$R_2:\;\text{封存一律經 event\_sync.py archive（先 Google 後本地）；僅無 gcal 舊 md 才用 entity\_fm.py move}；∵\;\text{Google 為權威，本地單向移會與日曆分叉}；\text{event-sync 腳本＋h42}$$
## 架構
`event-sync/scripts/event_sync.py archive`（--apply）；目的目錄＝`.ai-core/events/archived/{yyMMdd}/`；前置＝event-read 解析目標。
## Step 1: TargetResolve

$$\text{Target} = \text{args} \mid \text{event-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: UserConfirm

```
⚠️  即將封存：{filepath}
確認？(y/N)
```

## Step 3: StatusUpdate（前置）

封存前，若 status 仍為 `planned` 或 `ongoing`，確認改為：

$$\text{status} \in \{done,\; cancelled\} \quad \text{（若使用者未指定 → 詢問）}$$

## Step 4: ArchiveMove

$$\text{ArchiveDir} = \texttt{.ai-core/events/archived/\{yyMMdd\}/}$$

```bash
python3 "${CLAUDE_SKILL_DIR}/../event-sync/scripts/event_sync.py" archive {fos_id|filepath} --apply
# 先刪 Google（事件轉 cancelled）成功後，md 標 cancelled 並移 archived/{yyMMdd}/；唯讀日曆擋；Formula OS 離線 → gcal.pending: archive
```

只有確認從未同步且無 gcal 的舊主檔才改走本地流程。先讀 `ai-core-contract/references/entity-write.formula.md`，建立封存父目錄，以 `move` 帶上第 3 步的狀態草稿。同步失敗或待送時保留原有同步流程。

## Step 5: Confirm

```
✅ Event archived

From:   {original_path}
To:     .ai-core/events/archived/{yyMMdd}/{filename}
Status: {done | cancelled}
```

$$\delta(\text{event-archive}) = \text{TargetResolve} \to \text{UserConfirm} \to \text{StatusUpdate}(done \mid cancelled) \to \text{ArchiveMove}(\texttt{events/archived/\{yyMMdd\}/})$$
