---
persona: fos
title: WorkloadLaw（重型任務輕／重載排程；原 VideoRenderLaw／RenderWindowLaw）
law: WorkloadLaw ⊃ WindowClock ⊃ BookLaw ⊃ ForceOverride ⊃ ForceExpiryLaw ⊃ PresenceLaw ⊃ IdleBoostLaw ⊃ PresenceProbeCheck ⊃ LightProfile ⊃ RunLaw ⊃ RevoiceGate ⊃ MultiDiskGate ⊃ PreemptLaw ⊃ ResumeFitLaw ⊃ StallLaw
source: 使用者時段需求；中心要求同一紅綠燈管控所有重活；PresenceLaw 失效修復（逐案原話與日期見 resources/ledgers/cases.ndjson）
impl: self-management-contract/scripts/workload.py（唯一判定處）；轉接 videos-contract/scripts/{video_render,render_window}.py；測試 scripts/tests/test_workload*.py
ssot: true
---

# WorkloadLaw（SSOT）

目的：降低高階模型消耗、防止上下文汙染；所有吃硬體的重活（影片渲染、整部重配音、AV1／圖片批次壓縮、批次生圖……）共用同一套「何時可以重跑」判定。

## 分工：兩盞燈

$$\text{能不能跑}(job,t)=\underbrace{mode(t)}_{\text{WorkloadLaw：時段燈 light｜heavy}}\wedge\underbrace{admit(job)}_{\text{ResourceAdmissionLaw：資源燈 green｜yellow｜red（resgate.py）}}$$

$$mode\perp admit；\;mode=\text{使用者意圖（何時全力跑）}，\;admit=\text{機器現況（記憶體／顯存／CPU）}；\;\texttt{workload.py run}\text{ 串接}\Rightarrow(\neg mode\vee\neg admit)\to wait$$
- 族名 `workload-*`：`workload-mode`（燈號）、`workload-book`（預約）、`workload-run`（掛牌執行）；`video-render`／`render-window` 為指路 stub。

## 時段（WindowClock）

$$mode(t)=\begin{cases}b.mode & \exists b\in bookings:\;b.start\le t<b.end\\ force & force\in\{light,heavy\}\\ light & weekend(t)\wedge window.weekend=light\\ light & L_s\le t<L_e\;(\text{預設 06:00–18:00；}L_s>L_e\text{ 表跨午夜})\\ light & auto\_light\;(\text{PresenceLaw})\\ heavy & auto\_heavy\wedge\text{時段／週末輕載}\;(\text{IdleBoostLaw；排在週末／時段之前、force／預約之後})\\ heavy & \text{otherwise}\end{cases}\qquad t\in\text{Asia/Taipei}$$

$$\text{預設邊界（平日）}:\;\text{05:59}{=}heavy,\;\text{06:00}{=}light,\;\text{17:59}{=}light,\;\text{18:00}{=}heavy；\;\text{週六日}=light\text{（全天，不自動重載）}$$
- 可調：`workload.py window HH:MM-HH:MM [--weekend light|weekday]`（state.window；weekday＝週末比照平日時段）。
$$light\to heavy\Leftarrow\text{使用者親下 }\texttt{heavy}\vee\text{預約}\vee\text{IdleBoostLaw（使用者不在電腦前）}；\;\text{為趕工自動升}=\varnothing$$

## 預約（BookLaw）

$$book(m,s,e)\Rightarrow bookings\mathrel{+}=\{id,m,s,e,note\}；\;s<e\wedge e>now；\;\text{重疊}\Rightarrow\text{拒（exit 2）}\vee\texttt{--replace}；\;\text{到期自動略過並於下次寫入時清除}$$

- 預約起訖是改寫點：預約中以預約為準，除非預約開始後使用者再手動改；預約重載不受 PresenceLaw 降載（使用者明示）。
- 時間寫法：ISO（無時區＝台北）、`HH:MM`（下一次出現）、結束可寫 `3h`／`90m`。`status` 顯示「下次切換」與最近 3 筆預約。

## 旗標（ForceOverride）與狀態檔

$$\text{ForceExpiryLaw（改寫點模型）}:\;R(now)=\min\big(\{t>now:\;sched(t^-)\ne sched(t)\}\cup\{b.start,b.end>now\}\big)\;(sched=\text{不含 force／預約／自動升降})；\;force\leftarrow m\Rightarrow force\_until=R(now)；\;now\ge force\_until\Rightarrow\text{視同 auto}；\;\texttt{--sticky}\Rightarrow\text{不到期}$$

$$\text{改寫點}=\{\text{平日 06:00}\to light,\;\text{平日 18:00}\to heavy,\;\text{週六 00:00}\to light,\;\text{預約起}\to b.mode,\;\text{預約訖}\to sched\}；\;\text{值}=\text{最後寫入者}：\text{預約開始後才手動改}\Rightarrow\text{手動勝至下一改寫點}；\;\texttt{book m FROM}\;(\neg TO)\Rightarrow TO=R(FROM)$$

$$\text{state}=\texttt{\textasciitilde/.ai-core/config/render-window.json}（\text{沿用舊路徑，舊呼叫端零遷移；env WORKLOAD\_STATE｜RENDER\_WINDOW\_STATE 覆寫}）；\;\text{缺檔／壞檔}\Rightarrow auto；\;\text{讀改寫經 }\texttt{.lock}\text{ flock}$$

## 使用者在用電腦自動降載（PresenceLaw）

$$force=auto\wedge\text{排程判 heavy}\wedge\left(\text{連續活動}\ge180s\vee\text{全螢幕}\right)\Rightarrow auto\_light；\;\text{解除}\Leftarrow idle\ge600s\wedge\neg\text{全螢幕}；\;\text{活動}:=idle\le120s$$

- 3 分鐘進／10 分鐘出（遲滯防抖）；取樣斷檔 >3 分鐘計時重來；`auto_light` 最後取樣後 2 小時失效。
- 範圍：只降排程重載（升載見 IdleBoostLaw）；手動 `force heavy`、預約不被降；任何 `force` 清除 `auto_light`；`auto_light_enabled:false` 關閉。
- 取樣：`workload.py presence`（powershell.exe 經 WSL 互通取 `GetLastInputInfo`，逾時 8s；env `RW_POWERSHELL` 可替換供測試）；`profile` 與 `run` 監看每輪順帶取樣；即時偵測需外部每 60s 呼叫（佇列 runner／看守迴圈順帶呼叫，本律不自建 cron／systemd）。

## 使用者不在電腦前自動升載（IdleBoostLaw）

$$auto\_heavy\Leftrightarrow effective\_force=auto\wedge sched\in\{\text{時段輕},\text{週末輕}\}\wedge idle\ge600s\wedge\neg fs\wedge\Delta t_{tick}\le300s；\;\text{解除}\Leftarrow idle\le120s\vee fs\vee probe=\varnothing\;(\text{立即})；\;effective\_force=\begin{cases}auto & now\ge force\_until\\force & \text{otherwise}\end{cases}$$

- 升慢降快：人走 10 分鐘才升、一次活動即降，受管任務下一 tick（60s）讓位；預約 light／`force light` 不升；`auto_light_enabled:false` 同關升降。

## 取樣不靜默（PresenceProbeCheck）

$$\forall\,tick:\;\text{恆取樣並記 }presence.\{last\_idle\_s,last\_fs\}\;(\text{force}\ne auto\text{ 也記，只是不切 auto\_light，記 }skip)；\;probe=\varnothing\Rightarrow presence.probe\_error\{t,why\}\wedge\texttt{presence}\text{ 印 stderr }\texttt{PRESENCE\_PROBE\_FAIL}\wedge exit\,4；\;\because\text{取樣與切換分離，失敗必報錯，不得靜默跳過（逐案見 cases.ndjson）}$$

## 輕重內容（LightProfile）

$$light=\texttt{nice -n 15}\wedge\texttt{taskset -c}\,(\text{末 8 核，避開 core 0})\wedge\text{整部重新配音延後}；\;heavy=\text{全速}$$

可調：state.profile.{light|heavy}.{nice,cpus,defer_tts}；GPU 仍由 resgate 單卡租約管。

## 掛牌執行（RunLaw）

$$\texttt{run}(job)=\text{登記 jobs/}\{id\}\to\underbrace{\text{等}(disk\_ok\wedge(when{=}any\vee mode{=}heavy))}_{\text{每 tick 一行原因（QueueBeatLaw）}}\to\texttt{resgate.py run --class}\ldots\texttt{--}\,[\text{light}\Rightarrow nice{+}taskset]\,cmd\to\text{每 tick 監看 }mode$$

$$mode:heavy\to light\Rightarrow\begin{cases}pause & \text{SIGSTOP 整棵行程樹（預設，when=heavy；進度保留，BOINC／HTCondor SUSPEND 同法）}\\ throttle & \text{taskset -a＋renice 降到輕載規格（預設，when=any）}\\ stop & \text{SIGTERM，exit 76 交回佇列（任務須可續跑）}\end{cases}；\;light\to heavy\Rightarrow\text{SIGCONT｜放寬核數（nice 非特權調不回，維持到結束）}$$

- 結束碼：cmd 原值｜75＝等候逾時（`--timeout`）｜76＝輕載延後（`--defer` 或 stop）｜79＝卡死終止（StallLaw）｜3 不用（磁碟不足改為等候，`--ignore-disk` 略過）。

$$\text{StallLaw}:\;state\in\{running,throttled\}\wedge\neg frozen\wedge\Delta(rchar{+}wchar)_{tree}=0\;\text{連續}\ge stall\Rightarrow\texttt{WORKLOAD\_STALL}\to\text{SIGTERM（30s 後 SIGKILL）}\to exit\,79；\;stall=\texttt{--stall}\succ\{ffmpeg,compress,image:900s\}\succ0；\;\because\text{卡死的重活佔著名額與租約}$$
- 暫停中的工作仍持有 resgate 租約（記憶體未釋放）：需要釋放資源者用 `--on-light stop`＋可續跑批次。
- 受管任務一覽＝`status`（`~/.cache/fos-workload/jobs/`，死行程自動除名）。
$$\text{重活}\Rightarrow\texttt{run}\vee\text{自帶 }\texttt{profile}\text{ 的佇列 runner}；\;\text{AV1／圖片批次壓縮}=\texttt{--class ffmpeg --when heavy}$$

## 重配音閘（RevoiceGate）

整部重新配音吃滿顯卡 ⇒ 只在 heavy 跑：light 時 `RW_DEFER_TTS=1`，runner 遇需重配音的片 exit 76 進 `queue2.light-defer`；heavy 時排回佇列首。

## 硬碟閘（MultiDiskGate，原 DiskGate）

$$paths=\text{env 單一路徑（舊行為）}\succ\texttt{WORKLOAD\_DISK\_PATHS}\succ state.disk\_paths\succ[\sim,\;\texttt{/mnt/c}]\;\cup\;\texttt{run --disk-path}；\;\text{同分割區去重}；\;\exists p:\;free(p)<min(p)\Rightarrow\text{暫停重活}$$

- 門檻預設 30GB；env `VIDEO_RENDER_DISK_MIN_GB`｜`WORKLOAD_DISK_MIN_GB`／state.`disk_min_gb`（數字或每碟 `{"/mnt/c": 50, "*": 30}`）。
- `/mnt/c` 必看：WSL 的 ext4.vhdx（稀疏碟，寫入即長大）與 Windows 暫存都在 C 槽，C 槽滿＝WSL 寫不進去而崩潰；壓縮批次輸出在 C 槽桌面時另加 `--disk-path`。
- 進場前：`profile` 輸出 `RW_DISK_PAUSE=1`（runner 暫停排渲）、`run` 等候；執行中（MidRunDiskGate）：任一碟跌破 ⇒ SIGSTOP 整棵行程（WORKLOAD_PAUSE …磁碟…），回到門檻以上 ⇒ 續跑（仍輕載且 on_light=pause 則維持暫停）；`disk` 逐碟列、任一不足 exit 3＋stderr（`/disk-clean`）。
$$light_{disk\%}(\text{黃}<10\%,\text{紅}<3\%)\subseteq\{state\_dir,\$HOME\}；\;\texttt{/mnt/c}\to\text{本閘絕對 GB}\;(\because\text{C 槽 1.9TB 已用 91\%，納入百分比會長期黃燈、卡死佇列})$$

## 發片優先（PreemptLaw，resgate watch 執行）

$$\text{freeze}(L),\;L.preempted\Leftarrow\exists\,W\in waiting:\;wait(W)\ge 60s\wedge contend(L,W)\wedge prio(L)<prio(W)\wedge L.freezable\wedge\neg\text{enter}(W)\wedge\text{enter}(W\mid L\text{ 凍結})；\;contend(a,b)=lane(a)=lane(b)\vee total\_heavy\_max\ne\varnothing\;(\because\text{設了總數，CPU 與顯示卡的重活共用名額})$$

$$\text{enter}=\texttt{admit\_live}\;(\text{與准入端同一函式：排隊順序}\wedge\text{燈號}\wedge\text{開機保留}\wedge\text{名額與總量}\wedge\text{即時主機／顯存／記憶體})；\;\neg\text{另抄條件}；\;\because\text{凍結不釋放 RAM／顯存，看守少看一項就是凍了人卻沒人進得來、兩邊都停}$$

$$\text{SelfLightLaw}:\;\text{enter}(W\mid L\text{ 凍結})\text{ 的燈號}=\texttt{light\_of}(\text{凍結後取樣})：\;cpu\_busy-\min(cpu_L^{申報},cpu_L^{實測})\,(\ge0)；\;\text{略過 }psi\_*\text{ 門檻}；\;lane(L)=gpu\Rightarrow\text{略過 }gpu\_margin/gpu\_temp\text{ 門檻}；\;\{avail,vram,host,disk,swap\text{（含相對基線的增量）}\}\text{ 照現況}；\;\because L\text{ 自己造成的黃／紅燈，凍了就消，不可拿來判定「凍了沒用」}$$

$$prio:\;\text{發片鏈（渲染／配音／辨識，resgate\_client 租約）}=normal\wedge\neg freezable；\;\text{可延後批次（壓縮等）}=\texttt{workload.py run --prio low}\;(\text{經 resgate run}=freezable)$$
$$\text{ResumeFitLaw}:\;budget\ne\varnothing\Rightarrow\text{thaw}(L)\Leftarrow\neg\exists\,W\in waiting:(contend\wedge prio(W)>prio(L)\wedge\text{enter}(W\mid L\text{ 續凍}))\wedge(\text{fit}(L\mid running\setminus\{L\})\vee\neg progressing)\;\text{滿 120s}；\;\text{fit}\ni cpu\_busy+cpu_L\le\text{紅燈線}\;(\because\text{一解凍就亮紅燈又被凍}=\text{來回抖})；\;\because\text{進不來的等候票與執行中的較高序票都不該擋解凍}$$

$$\text{NoStall}:\;L.preempted\wedge\neg red\wedge\Delta(\text{前進中的重活})=\varnothing\;\text{滿 120s}\wedge(\text{fit}(L)\vee\neg progressing)\Rightarrow\text{thaw}(L)\;\text{（不問等候票）}；\quad\text{NoFlap}:\;\text{解凍時 }W\text{ 仍在等}=\text{白讓一次}\Rightarrow W\text{ 隔 }preempt\_retry\cdot2^{n-1}\,(600s\text{ 起})\text{ 才可再要求讓位}；\;\text{停滯保底解凍時，判得進卻整段沒進場的其他 }W\text{ 同計白讓}；\;\text{每次讓位重新計滿 120s}$$

$$red\Rightarrow\neg\text{freeze}_{preempt}\wedge\neg\text{thaw}_{preempt}\;(\text{例外一：紅燈原因全是 }load>\wedge\text{扣掉 }L\text{ 後非紅}\Rightarrow\text{照凍，並取代該輪的保護性凍結}；\;\text{例外二：}\neg progressing\wedge\text{非記憶體／顯存紅}\Rightarrow\text{照解})；\quad|\{L\mid L\text{ 為 }W\text{ 而凍}\}|\le1$$

- 讓位凍結票不佔併發名額（CPU 車道與總數）與核數（記憶體、顯存仍計，凍結不釋放）；綠燈解凍規則不碰讓位票；high 永不被讓位。設定 `watch.preempt:false` 關閉，`preempt_after`／`unpreempt_after`／`preempt_retry` 可調。

## 套用點（ApplyPoint）

- 影片佇列 runner 每片開渲前 `eval "$(video_render.py profile)"`（轉接 workload.py，輸出鍵不變）；現行實作 `.ai-core/tasks/260101-demo-245d0a/work/room-v5-rollout/fix/{queue_runner2.sh,queue2_watch.sh,presence_loop.sh}`。
- 其他重活：`python3 <skills>/self-management-contract/scripts/workload.py run --class C [--when heavy] -- cmd`。
- 腳本缺 ⇒ 轉接 exit 78、runner 視為 heavy＝舊行為；本律不解除 CHAIN_PAUSE（暫停優先）。

## AI 端（ModelLoad）

$$light\Rightarrow\text{開發端不為渲染鏈事件開高階模型 triage}\wedge\text{重活代理}\le 1；\;heavy\Rightarrow\text{重活代理}\le 2$$

## FORBIDDEN

$$\text{時段判定}=\texttt{workload.py}\;(\text{唯一，各腳本不自算 06／18、週末或預約})；\;force\,heavy\Rightarrow\text{結束後 }force\,auto\;(\neg\text{為趕工自動升})；\;\neg(\text{解除 CHAIN\_PAUSE}\vee\text{繞過 resgate})；\;\neg\text{裸跑重活（不經 run／profile）}；\;light\Rightarrow\text{重配音 exit 76 延後，}\neg\text{直接刪 .key}$$
