---
name: schedule-update
description: "改 OS 排程登記欄位；--sync 比對並同步 OS（預設 dry-run）。"
argument-hint: "[slug] [key=value ...] [--sync] [--apply]"
user-invocable: true
layer: 2
blocked-by: [schedule-contract]
blocks: []
references: [schedule-contract]
related: [schedule-read, schedule-create]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Schedule Update
## 定義
$$\text{ScheduleUpdate} = \text{Locate} \to \text{ModeSelect}(\text{fields} \mid \text{sync}) \to \text{Apply}(\Delta) \to \text{Confirm}$$
## 規則
$$R_1: \text{值以 YAML 解析}；\;slug,\;created\;\text{Immutable}；\;\text{validate 未過不寫入}$$
$$R_2: \Delta \cap \{cron, every, weight, p95, blocked\_by, follows\_from\} \neq \varnothing \to \texttt{sort --check}\;(\text{15 分鐘格子；FAIL 不進 sync，}\texttt{set}\;\text{也會當場警告})$$
$$R_3: \texttt{--apply} \Leftarrow \text{使用者原話同意}；\;\text{派工 prompt 不得自行加 --apply}；\;\text{Windows 需 admin} \mid \texttt{systemd-system}\;\text{需 sudo} \to \text{輸出指令交使用者（寫 `/tmp/cmd-{用途}-{後綴}.sh`，回報絕對路徑；不寫 repo `tmp/`）}$$
$$R_4: \text{改 OS 前} \to \text{備份原設定}(\texttt{schtasks /query /xml} \mid \text{複製 unit 檔}) \to \text{改} \to \text{真環境讀回}(\texttt{sync}\;\text{dry-run} = in\_sync)$$
$$R_5: status = paused \to \text{sync 跳過（不自動停用 OS 端；停用須 --apply 明示）}$$
## 架構
`schedule-contract/scripts/schedule.py`（set／sync／sync --apply／sort --check）→ `.ai-core/schedule/{slug}.md` 與 OS 端（schtasks／systemd／crontab）；相鄰 `schedule-read`、`schedule-create`
## 流程
## Mode A：fields（改登記簿）
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" set {slug} cron='"0 */2 * * *"' status=paused 'trigger={"catch_up": true}' trigger.wake=true
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" set {slug} weight=H p95='"5min"' idempotent=true 'blocked_by=["{要等它做完的 slug}"]' follows_from='"{備援的前者 slug}"' catch_up_window='"4h"'   # LedgerLaw
```
## Mode B：sync（OS 對齊，SyncLaw）
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" sync [slug]            # 預設 dry-run：observe → diff → plan
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" sync {slug} --apply    # 使用者當次明確同意才下
```
## Confirm
```
✅ schedule 已更新：{slug}（{fields}）
sync：{state}；{N} 筆待同步（dry-run）
```
$$\delta(\text{schedule-update}) = \text{Locate} \to \text{Mode}(\texttt{set}\;k{=}v \mid \texttt{sync}[\texttt{--apply}]) \to \text{Validate} \to \text{StaggerCheck}(\text{時刻／體量變動}) \to \text{Backup} \to \text{Confirm}$$
