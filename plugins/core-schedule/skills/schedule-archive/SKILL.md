---
name: schedule-archive
description: "封存 schedule 條目至 archived/（不動 OS）。User-only。"
argument-hint: "[slug]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [schedule-contract]
related: [schedule-update]
type: crud
context-cost: light
destructive: true
scope: core
---
# Schedule Archive
## 定義
$$\text{ScheduleArchive} = \text{Locate} \to \text{OSCheck} \to \text{Confirm}(\text{user}) \to \text{Move} \to \text{Done}$$
## 規則
$$R_1: \text{Move}\Leftarrow\text{Confirm}(\text{user})\wedge\texttt{--yes}；\;∵\;\text{destructive 動作須使用者當次同意}；\;\text{自律（schedule.py archive）}$$
$$R_2: \text{platform} \in \{windows\text{-}task, systemd\text{-}user, crontab\} \to \text{警告：封存只動登記簿；OS 端仍會跑}$$
$$R_3: \text{要停 OS 端} \to \text{先 schedule-update status=paused} \to \text{使用者手動停用或 sync --apply}$$
$$R_4: archive \neq delete；\;\text{related 對端不刪（歷史連結保留）}$$
## 架構
`schedule-contract/scripts/schedule.py archive` → `.ai-core/schedule/archived/{yyMMdd}/{slug}.md`；前置 `schedule-update`（status=paused／sync），相鄰 `schedule-sort --archived`
## 流程
## Step 1–2: Locate → OSCheck
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" archive {slug}          # 預覽：顯示目的地與 OS 端是否仍掛著
```
## Step 3–4: Confirm → Move
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" archive {slug} --yes    # → .ai-core/schedule/archived/{yyMMdd}/{slug}.md，status=archived
```
$$\delta(\text{schedule-archive}) = \text{Locate} \to \text{OSCheck}(\text{警告 OS 仍掛}) \to \text{Confirm}(\text{user}) \to \text{Move}(\texttt{archived/\{yyMMdd\}/}) \to \text{Done}$$
