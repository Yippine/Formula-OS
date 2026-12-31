---
name: workload-run
description: "把任意重型任務掛上輕／重載燈號與資源閘執行；輕載暫停／限速／停止（WorkloadLaw RunLaw）。"
argument-hint: "--class C [--when heavy|any] [--on-light pause|throttle|stop] [--label L] -- cmd …｜status"
user-invocable: true
layer: 5
blocked-by: [self-management-contract]
blocks: []
references: [self-management-contract]
related: [workload-mode, workload-book]
type: tool
context-cost: light
scope: core
persona: fos
---
# workload-run（重型任務掛牌執行）
## 定義
$$\text{WorkloadRun}(job)=\text{登記}\to\text{等}(\text{磁碟足}\wedge(when{=}any\vee mode{=}heavy))\to\texttt{resgate run}(\text{資源燈})\to\text{監看 }mode：heavy{\to}light\Rightarrow on\_light，\;light{\to}heavy\Rightarrow\text{續跑}$$
- `--when heavy`（預設）＝只在重載跑，輕載 `pause`（SIGSTOP 整棵行程樹、進度保留）；`--when any`＝輕載也跑但 `throttle`（nice 15＋限 8 核）；`--on-light stop`＝輕載 SIGTERM、exit 76 交回佇列（須可續跑，釋放記憶體）。
- `--class` 同 resgate 類別（`ffmpeg`／`render`／`tts`／`comfyui`／`generic`…），`--mem/--vram/--host/--cpu/--prio/--key` 轉給 resgate。`--defer`＝輕載不等、直接 exit 76；`--disk-path P`＝寫入處另列磁碟閘（預設 `~`＋`/mnt/c`，執行中跌破門檻自動暫停）；可延後批次加 `--prio low`＝發片排隊滿 60 秒讓位凍結（PreemptLaw；批次自己造成的 CPU／溫度／記憶體壓力燈號不擋讓位），放得下即解凍（ResumeFitLaw）；`--timeout S`＝等候上限（exit 75）；`--stall S`＝讀寫零進度滿 S 秒判卡死終止（exit 79，ffmpeg／compress／image 預設 900，StallLaw）。
- 例（C 槽 AV1 批次）：`workload.py run --class ffmpeg --when heavy --label "Library AV1" -- python3 batch_av1.py …`。
## 規則
$$R_1:\;\text{吃硬體的重活}\Rightarrow\text{經 }\texttt{workload.py run}\vee\text{讀 }\texttt{profile}\text{ 的佇列 runner}；\;\neg\text{裸跑}；\;∵\;\text{時段燈只管得到掛牌的任務}；\;\text{自律}$$
$$R_2:\;\text{等候每 tick 印一行原因（QueueBeatLaw）}，\text{事件行 }\texttt{WORKLOAD\_\{WAIT,START,PAUSE,RESUME,THROTTLE,STOP,DONE\}}\text{ 供 chain\_guard／Monitor 監看}；\;∵\;\text{背景重活要有人看得到}；\;\text{執行者}=\texttt{workload.py run}$$
$$R_3:\;\text{背景長跑}\Rightarrow\text{包 }\texttt{chain\_guard.py run}\text{ 並掛監看（ChainOwnerLaw）}；\;∵\;\text{無人看的背景程式禁開}；\;\text{自律}$$
## 架構
`self-management-contract/scripts/workload.py run`（串 `resgate.py run`）｜受管任務 `~/.cache/fos-workload/jobs/`（`/workload-mode status` 列出）｜律文 `self-management-contract/references/workload-law.formula.md` §RunLaw
## 流程
```bash
WL="python3 ${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/workload.py"
[ "$ARGUMENTS" = status ] || [ -z "$ARGUMENTS" ] && { $WL status; exit 0; }
$WL run $ARGUMENTS
```
- tick＝60s（env `WORKLOAD_TICK`）；模式翻轉最多延遲一個 tick 生效。
$$\delta(\text{workload-run})=job\to\text{等}\to\texttt{resgate run}\to\text{監看}\to rc$$
