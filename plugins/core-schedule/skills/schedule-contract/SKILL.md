---
name: schedule-contract
description: "Entity Contract Layer 0：schedule（OS 排程登記簿＋同步器）憲法。Auto-loaded by schedule-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [schedule-create, schedule-update]
references: [ai-core-contract, skills-contract]
related: [schedule-archive, schedule-link, schedule-read, schedule-sort]
type: contract
context-cost: medium
scope: core
---

# Schedule Contract（Entity-Level Constitutional Law）
## 定義
排程主檔的原稿是讀取時的完整位元組。最後寫入者由宿主、對話編號及寫入時間識別。
$$\text{ScheduleContract} = \text{EntityLaw} + \text{NamingLaw} + \text{FormatLaw} + \text{TimeFieldLaw} + \text{Schema律} + \text{TierLaw} + \text{SyncLaw} + \text{LinkLaw} + \text{PacemakerLaw} + \text{StaggerLaw} + \text{ReconcileLaw}$$
$$\text{entity}_{schedule} \triangleq \text{「牆鐘或事件到點 → 自動發動某個命令」的宣告；判準：無人在場也要跑}$$

> **歷史註記**：261102前文件中的 `schedule-*`、`.ai-core/schedule/{period}/` 指已廢的期程實體（資料已轉 parent task，skill 在 `skills/archived/`）；`schedule-os-*`、`.ai-core/schedule-os/` 才是本實體舊名。舊 turn 與記憶不改寫。
## 規則
## EntityLaw：登記簿＋同步器，不是排程器本體

$$\text{SSOT}(\text{宣告}) = \texttt{.ai-core/schedule/\{slug\}.md} \;\xrightarrow{\text{sync}}\; \text{OS 原生排程}(\text{Windows Task Scheduler} \mid \text{systemd user timer} \mid \text{crontab})$$

- 真正「按時叫醒」的永遠是 OS（無常駐 in-process scheduler）；schedule 只負責宣告、比對、翻譯、同步。
- 真相分工：期望＝登記簿（SSOT）；實況＝OS observe＋ledger。兩側不一致＝drift，由 sync 呈現，禁靜默改任一側。
- 範圍＝本機所有 AI Core 自家排程（Windows／WSL user＋system／crontab／hook）；第三方與系統內建不登，只當背景負載。
- 事件觸發（hook）與未來 bot 只登記不同步：讓「所有會自己動的東西」在同一張清單可見。

## NamingLaw：不可數名詞用單數

$$\text{contract 名} = \text{實體名} \oplus \texttt{-contract}；\;\text{schedule 不可數，目錄與 contract 皆單數（同 memory、audio）}；\;\text{與 Claude Code 內建 schedule（雲端 routines）區隔＝本實體只管本機 OS 排程}$$

## FormatLaw：宣告用 YAML，機器狀態用 JSON

$$\text{宣告（人手會改）} = \text{YAML frontmatter（每筆一檔 md）}；\;\text{觀測狀態（機器產生）} = \text{JSON（不落登記簿）}$$

- 選型證據與命名、每筆一檔、cron 字串等理由見 `references/format-selection.md`：宣告層 YAML 為業界多數，JSON 只在 agent 自管狀態層；每筆一檔、人手說明寫正文。
- 引號律：字串值一律加引號（腳本寫入自動處理）。`*` 開頭未加引號＝YAML alias 錯誤；`yes/no/on/off` 未加引號＝布林。

## TimeFieldLaw：實體名 schedule，`cron:` 欄位填 cron 字串，兩者不衝突

$$\text{實體名}(schedule) \;\perp\; \text{時間欄位格式}(\texttt{cron: "0 */2 * * *"})$$
$$\text{時間欄位} = \begin{cases} \texttt{cron} & \text{牆鐘（幾點幾分）：首選} \\ \texttt{every} & \text{相對間隔（上次跑完後 N 時，如 systemd OnUnitActiveSec）：cron 無法表達時才用} \\ \texttt{trigger.event} & \text{事件（SessionStart 等 hook）：無牆鐘} \end{cases} \quad cron \oplus every\;\text{互斥}$$
$$\text{Translate}(cron) = \begin{cases} \text{systemd} & \texttt{OnCalendar}（逐欄展開逗號清單） \\ \text{Windows} & \text{每個時刻一個獨立 CalendarTrigger（禁 Daily+Repetition）} \\ \text{crontab} & \text{原樣} \end{cases}$$

- 禁 Daily+Repetition ∵ 首發時刻機器睡著＝當天整段 repetition 消失。
- 不支援即報錯不近似：Quartz 方言（L/W/#/?）、日與週同時受限（cron OR 語意 ≠ 平台 AND）、`@reboot`（改 `trigger.on_boot`）。

## Schema 律（`{slug}.md` frontmatter）

```yaml
slug: heartbeat-pulse-systemd   # kebab-case＝檔名，Immutable
title: "中文顯示名"
status: active                  # active | paused | archived
tier: global                    # global | project（TierLaw）
platform: systemd-user          # windows-task | systemd-user | systemd-system（需 sudo，只出計畫）| crontab | hook | bot
os_ref: "aicore-pulse.timer"    # OS 端原生名（工作名稱／timer 單元／hook 檔路徑）
cron: "0 * * * *"               # 與 every 擇一；字串必加引號
every: null                     # "30min" | "1h" | "6h" …
trigger: {on_boot: "5min", catch_up: true, wake: false, event: null, condition: null}
timezone: "{locale.json timezone}"
command: "…"                    # OS 端實際執行字串（原樣）
command_post: []                # systemd ExecStartPost 等後置
cwd: "{KC_ROOT}"                # 相對路徑解析基準（實際條目寫絕對路徑）
llm: false                      # 是否會叫醒 LLM（含經包裝腳本間接叫；心跳律：脈搏必 false）
weight: "L"; p95: "30s"; idempotent: true   # StaggerLaw：L|M|H 取最壞／p95 未實測填保守估計／重跑安全
catch_up_window: "4h"           # 補試時間範圍（create 依體量預設 L 4h／M 6h／H 12h）；wake_source: true＝只叫醒對帳器，不佔格
blocked_by: []; follows_from: null   # 先後關係（同 task 語意）：blocked_by＝前者做完才跑（硬依賴）／follows_from＝排在誰後面、不等它（備援）
jitter_waiver: null             # 人定作息錨點落 :00／:30 的理由（JitterLaw 豁免）
sla: soft                       # hard＝漏跑即病（需 OS 層保證）| soft＝可由 hook 補
ledger: {path: ".claude/state/heartbeat.log", match: "regex"}   # 「上次真的跑了沒」的證據來源
drives: []                      # 被發動對象：bot:{slug} | skill:{name} | script:{path} | hook:{path}
created: ""; modified: ""; references: []; related: []
```

$$\text{trigger 語意}: on\_boot=\text{開機後延遲}；catch\_up=\text{錯過要不要補（對帳器＋OS Persistent／StartWhenAvailable）}；wake=\text{喚醒睡眠機器（WakeToRun）}$$

## TierLaw：雙層＋判準

$$\text{tier}(s) = \begin{cases} global & \text{「換一個 repo，此排程原樣還有意義嗎？」是} \to \texttt{\textasciitilde/.ai-core/schedule/} \\ project & \text{否（綁該 repo 檔案樹／服務）} \to \texttt{\{repo\}/.ai-core/schedule/} \end{cases}；\;\text{同 slug：} project \succ global$$

KC 的 `.ai-core` 即 `~/.ai-core`（symlink），在 KC 內兩層合一只算 global。

## SyncLaw：預設 dry-run

$$\text{Sync} = \text{Observe}(\text{唯讀}) \to \text{Diff}(\text{宣告} \leftrightarrow \text{實況}) \to \text{Plan} \to \text{Apply}\;\text{iff}\;\texttt{--apply}$$

- 機械層：`scripts/schedule.py`（CLI）＋`cron_expr.py`（cron 翻譯）＋`os_adapters.py`（observe／plan）＋`entry_check.py`（validate／diff）。
- `--apply` 只在使用者明確同意當次後下；Windows 需 admin、`systemd-system` 需 sudo → 只輸出計畫（PowerShell／sudo 指令）交使用者執行。
- 登記簿新增拒絕同名，更新與封存須在鎖內比對原稿。缺署名或原稿已變更時停止，重新讀取後合併；OS 排程只有 `sync --apply` 會動。

$$\text{HiddenWindowLaw}: \text{windows-task}.\text{command} \ni \text{主控台程式（powershell／pwsh／cmd／wsl／bash／python）} \Rightarrow \texttt{wscript.exe //B //Nologo "\{state\}\\run-hidden.vbs" \{原指令\}}$$

- 理由：主控台程式當工作動作會冒視窗搶走打字焦點；`-WindowStyle Hidden` 仍閃一下，`conhost --headless` 吞結束碼（Last Run Result 恆 0）→ 皆不採用。`run-hidden.vbs` 隱藏執行＋等待＋回傳子行程結束碼。
- 機械層：`wake_setup.wrap_hidden()`（冪等、GUI 程式不包）；`schedule.py new --platform windows-task` 自動包、`wake-setup --apply` 與 SessionStart 叫醒寫出啟動器；`validate` 對未包的主控台指令出警告。

## LinkLaw：雙向 related ＋ 單向 drives

$$\text{Link}(S,T) = \begin{cases} T \in \text{notes}\cup\text{memory}\cup\text{info} & \to S.references \mathrel{+}= T \\ T \in \text{task/project/repo/schedule/session/plugin} & \to S.related \mathrel{+}= T \;\times\; T.related \mathrel{+}= S \\ T \in \{bot{:}, skill{:}, script{:}, hook{:}\} & \to S.drives \mathrel{+}= T\;\text{（單向；bot 實體未建＝預留）} \end{cases}$$

## StaggerLaw：15 分鐘格子（試行值，兩週後依實測 p95 修正）

$$\text{SlotLaw}(1\,\text{格}{=}15\,min；\text{每格一支啟動}；L{:}1 \mid M{:}2 \mid H{:}\max(4,\lceil(p95{+}15)/15\rceil)\,\text{格，佔用內不准他者啟動}；blocked\_by \mid follows\_from \Rightarrow \text{豁免}) \wedge \text{JitterLaw}(minute \notin \{00,30\}) \wedge \text{ExclusionLaw}(\text{IgnoreNew} \wedge \text{LLM} \Rightarrow \text{全機鎖}) \wedge \text{RetryLaw} \wedge \text{LedgerLaw}(\text{必填} \Rightarrow \texttt{sort --check}；\text{create 衝突即擋})$$

> **StrongRef**：What＝七律完整公式、Weight 判準、佔格算法與豁免／When＝登記新排程、改時刻、排時段或跑 `sort --check` 前／**MUST** 讀取 `references/stagger-law.formula.md` 套用。

## ReconcileLaw：錯過在固定範圍內補一次

$$\text{多來源叫醒} \to \texttt{schedule.py reconcile}（\text{預設 dry-run}）\to due \wedge \text{全機鎖空閒} \wedge \text{格子沒人佔} \to \text{補一支} \to \text{帳本去重}；\;\text{逾範圍} \vee \neg idempotent \vee catch\_up{=}false \Rightarrow skip$$

> **StrongRef**：What＝due 公式、欄位、叫醒來源、跳過原因／When＝設定補跑或判讀帳本前／**MUST** 讀取 `references/reconcile-law.formula.md` 套用。

**安裝後開發者要做什麼**：跑一次 `schedule.py wake-setup --apply`（裝每小時叫醒；無 systemd 自動改 crontab，都沒有只靠 hook）；WSL 再把它印出的 PowerShell 以系統管理員身分貼一次（Windows 喚醒觸發需管理員）。之後用 `schedule-create` 建排程即套用格子與補跑。

## PacemakerLaw：與心跳三層節律器相容

$$\text{心跳} = \text{Windows Scheduler（主）} \succ \text{systemd timer（備）} \succ \text{h13 逸搏（保底）}；\;schedule = \text{三層的統一登記與比對}，\text{不取代任一層}$$
$$\delta(\text{ScheduleContract}) = \text{Entity}(\text{登記簿}\oplus\text{同步器};\;\text{OS 才是排程器}) + \text{Format}(\text{宣告 YAML 一檔一筆}\mid\text{狀態 JSON}) + \text{TimeField}(cron \oplus every \mid event) + \text{Tier}(global \mid project;\;\text{換 repo 測試}) + \text{Sync}(\text{dry-run 預設};\texttt{--apply}) + \text{Link}(related \leftrightarrow \mid drives \to) + \text{Stagger}(\text{Weight} \to \text{Slot（15 分鐘格）} \wedge \text{Lock}) + \text{Reconcile}(\text{叫醒} \to due \to \text{補一支} \to \text{去重})$$
## 架構
主檔由 `schedule.py` 呼叫 `ai-core-contract/scripts/entity_fm.py`，帳本和 OS 同步另走原流程。
scripts：`cron_expr.py`、`entry_check.py`、`os_adapters.py`、`reconcile.py`、`schedule.py`、`stagger_check.py`、`tests`、`wake_setup.py`；references：`format-selection.md`、`reconcile-law.formula.md`、`stagger-law.formula.md`；連線：ai-core-contract、skills-contract。
## 流程
新增走 `create`，設定與連結走 `replace`，封存走 `move`。雙向連結逐檔提交，若一端失敗，核對兩端後重跑連結補齊。
$$\text{流程}=\text{依各律 }R_i\text{ 執行；由 skill 與 hook 消費，不單獨執行}$$
