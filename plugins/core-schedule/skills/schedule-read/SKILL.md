---
name: schedule-read
description: "讀 OS 排程登記＋實況：有沒有在跑、上次何時、是否漂移。"
argument-hint: "[slug?] [--no-live]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [schedule-contract]
related: [schedule-sort, schedule-update]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---

# Schedule Read
## 定義
$$\text{ScheduleRead} = \text{Locate} \to \text{Observe}(\text{唯讀}) \to \text{Dashboard}$$
## 規則
$$R_1:\;\text{全程唯讀：Observe 只列帳本與 OS 狀態，不改任何排程}；\;∵\;\text{讀取不得有副作用}；\;\text{執行者：自律}$$
## 架構
連線：schedule-contract。

## Step 1: Locate

$$(\text{slug}) \to \texttt{.ai-core/schedule/\{slug\}.md}（\text{含 project 層}）；\;\sim(\text{slug}) \to \text{全部 active}$$

## Step 2: Observe（唯讀，預設帶 --live）

```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" list --live [--json]
```

$$\text{Live} = \{\text{OS 端 last\_run／next\_run／last\_result}\} \oplus \{\text{ledger 帳本最後一筆（真的有跑的證據）}\} \oplus \text{sync}(\text{in\_sync} \mid \text{drift} \mid \text{missing})$$

$$\text{判活律}: \text{有沒有在跳} \Leftarrow \text{ledger\_last}\;（\text{OS last\_run 只代表「試過」，last\_result}\neq 0 \text{ 即未真跑）}$$

## Step 3: Dashboard

```
⏰ schedule：{N} 筆
  [active] {slug}  {platform}  {cron|every|event}  {title}
      sync={state}  last_run={ts}  result={hex}  ledger_last={ts}
      ⚠ {drift issue}
→ /schedule-update {slug} --sync   產同步計畫（dry-run）
```

$$\delta(\text{schedule-read}) = \text{Locate} \to \texttt{schedule.py list --live}(\text{OS 唯讀}\oplus\text{ledger}) \to \text{Dashboard}(\text{判活依 ledger，非 last\_run})$$
