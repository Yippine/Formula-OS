---
name: monitor-create
persona: fos
description: "掛具名喚醒監看：時間旗標（間隔或時刻）＋目標旗標（叫醒後做什麼）。"
compatibility: "Claude Code only"
argument-hint: '{name} --every 10m|--at HH:MM[,..] --goal "…" [--until acs-idle:{卡,…}|cmd:{指令}] [--count N] [--link T]'
user-invocable: true
layer: 2
blocked-by: [monitor-contract]
blocks: []
references: [monitor-contract]
related: [monitor-create, monitor-read, monitor-update, monitor-archive, monitor-link, monitor-sort]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Monitor Create
## 定義
$$D=\text{掛具名喚醒監看：}\texttt{create}(\text{name＋時間旗標＋目標旗標})\to\text{Launch 背景程序}\to\text{叫醒後做 goal}$$
## 規則
$$R_1:\;name\;\text{窗內唯一}；\;\text{同名在跑}\to\text{拒絕（改名／--replace／monitor-update）}；\;∵\;\text{name 是唯一選取鍵}；\;\text{執行者＝monitor.py}$$
$$R_2:\;goal\;\text{寫成可直接執行的一句指令}；\;∵\;\text{WAKE 時無對話脈絡，只靠 goal 行動}；\;\text{執行者＝自律}$$
$$R_3:\;\text{時間旗標→工具：≤25 分間隔走 Monitor，其餘走 Bash 背景；不用 Cron}；\;∵\;\text{見 }\texttt{monitor-contract}\;\text{ToolLaw}；\;\text{執行者＝monitor.py 輸出 launch.tool}$$
$$R_4:\;\text{週期監看必帶終點：}\texttt{--until acs-idle:\{卡,…\}}\;(\text{監督各卡完成＝球都在使用者就停})\vee\texttt{cmd:\{指令\}}\vee\texttt{--count N}；\;\text{開發端不監看自己的卡}；\;∵\;\text{使用者不在座時無終點巡查只會空轉燒 token}；\;\text{執行者＝monitor.py UntilLaw＋h44}$$
$$R_5:\;\text{每卡每角色跨窗只留一個活監看：他窗已有}\to\text{拒；新接手的窗照進場 }\texttt{monitors.inherit[].recreate}\text{（含 }\texttt{--takeover}\text{）重掛，舊窗那筆自動結束；輸出 }peers[]\text{＝同卡另一端的監看（目標不同並存，終止條件相同拒）}；\;∵\;\text{多開監看＝同一件事叫醒多次燒 token}；\;\text{執行者＝monitor.py SeatLaw}$$
## 架構
$$A=\{\texttt{monitor-contract/scripts/monitor.py create｜update},\ \text{Monitor／Bash 背景工具}\}；\;\text{依賴}\ \texttt{monitor-contract}$$
## 流程
$$\text{MonitorCreate} = \text{Register} \to \text{Launch} \to \text{Bind} \to \text{Confirm}$$
### Step 1: Register
```bash
python3 "${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py" create {name} --every {10m|2h}|--at {05:30[,07:00]|ISO} --goal "{叫醒後做什麼}" [--until acs-idle:{卡,…}|cmd:{指令}] [--count N] [--link acs:{id}] [--replace] [--takeover]
```
### Step 2–3: Launch → Bind
$$\text{Launch}=\text{照輸出 }launch\text{ 呼叫工具}（R_3）：\begin{cases}tool{=}Monitor & \to \texttt{Monitor(command, description, timeout\_ms)} \\ tool{=}Bash & \to \texttt{Bash(command, run\_in\_background=true, description)}\end{cases}\;\to\;\texttt{update \{name\} --task-id \{回傳 id\}}$$
> 時間旗標→工具的判準（≤25 分間隔走 Monitor，其餘走 Bash 背景；不用 Cron）見 `monitor-contract` ToolLaw。
### Step 4: Confirm
$$\text{一行：}\{name\}｜\{when\}｜\text{下次 }\{next\}｜\text{目標 }\{goal\}$$
$$\delta(\text{monitor-create}) = \texttt{create}(\text{name＋時間＋目標}) \to \text{Launch}(launch.tool) \to \texttt{update --task-id} \to \text{Confirm}$$
