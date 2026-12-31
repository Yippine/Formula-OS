# ResourceAdmissionLaw：全機共用資源閘 resgate

> 消費方：所有重運算腳本（render／tts／comfyui／mix／qg6／depth／rembg／upscale）、委派端（video-create BatchLaw、task-run --detach）、hook h32（Phase B）。實作＝`self-management-contract/scripts/resgate.py`（隨 core-foundation 出貨，只用標準庫）。∵ 派工前要有一層加總全機記憶體；案例與日期＝`resources/ledgers/cases.ndjson`。

$$\boxed{\text{ResourceAdmissionLaw}}: \forall\;job \in \text{Heavy} \to \texttt{resgate}(\text{申報 }mem,vram,host,cpu) \to \text{FIFO 排隊} \to \text{加權准入} \to \text{受限執行} \to \text{峰值記帳}；\;\textbf{禁}\;\text{裸跑重指令}\;\vee\;\text{自願鎖慣例（flock /tmp/render.lock）}$$

## 一、偵測→推導（跨設備，禁寫死本機數字）

$$\text{probe}: platform \in \{linux, wsl, macos, windows\}；\;cpus = \min(\text{affinity}, \text{cgroup cpu.max})；\;ram_{lim} = \min(MemTotal, \text{cgroup memory.max})\;|\;\texttt{hw.memsize}\;|\;\texttt{GlobalMemoryStatusEx}；\;gpu = \texttt{nvidia-smi}\;|\;\texttt{rocm-smi}\;|\;\text{Apple}(unified)；\;host_{wsl} = \texttt{Win32\_OperatingSystem}(3s)；\;\text{快取 }600s \wedge boot\_id$$

$$\text{derive}: ram = ram_{lim} - \max(2G, 15\%)；\;cpu = cpus - 2；\;vram = VRAM_{max} - \max(2G, 12\%)\;(\text{桌面保留，config }vram\_reserve\text{ 覆寫}；\text{無 GPU}=0；unified \Rightarrow vram \to ram)；\;host = host_{tot} - ram_{lim} - \max(6G, 12\%)；\;max_{heavy} = \text{clamp}(\lfloor ram/8G \rfloor, 1, 4)$$

$$\text{覆寫} = \texttt{\textasciitilde/.ai-core/personas/fos/ledgers/resgate.yaml}\;\{mode, budget.\{ram,vram,host,cpu\}, max\_heavy, gpu\_heavy\_max(=1), total\_heavy\_max(\text{預設不設；CPU＋GPU 車道合計}), vram\_reserve, gpu{:}off, limiter, workers\_cap, classes.\langle c\rangle, thresholds, watch, calibrate, hard\_factor, swap\_max\}；\;\text{明示值}\succ\text{自動降級}$$

$$\boxed{\text{SafeDegrade}}: \text{probe 任一失敗} \vee \text{config 讀不懂} \vee mode{=}safe \vee platform{=}windows \Rightarrow max_{heavy}=1,\;workers \leq 2；\;\text{申報 VRAM} \wedge \neg GPU \Rightarrow gpu{=}0\;(\text{CPU 路線})+exclusive；\;host\;\text{未知} \Rightarrow \text{host 類序列}；\;\text{狀態目錄壞} \Rightarrow \text{全機一把序列鎖}；\;\text{寧慢不疊}$$

## 二、准入（純函式 `admit`；加即時檢查＝`admit_live`，准入端與讓位規劃共用）

$$\text{admit}(me) = \neg red \wedge \begin{cases} running = \varnothing & \Rightarrow \text{恆准（單獨進場，防死等；超量亦然）} \\ \text{否則} & \Rightarrow \neg\text{前方重工作在等}(prio, seq) \wedge \neg yellow \wedge |heavy| < max_{heavy} \wedge \neg singleton\text{ 衝突} \wedge \sum mem \leq ram \wedge \sum vram \leq vram \wedge |gpu\text{ 工作}| < gpu\_heavy\_max \wedge \sum host \leq host \wedge \sum cpu \leq cpu \wedge mem \leq avail - \max(1G, 5\%) \wedge host \leq host_{free}^{watch} - \max(6G, 12\%) \end{cases} \wedge \underbrace{vram \leq VRAM_{free}^{live} - reserve}_{\text{即時剩餘，場上無工作亦查；comfyui／all 例外}}$$

$$\text{DynamicConcurrency}: max_{heavy}^{eff} = \begin{cases} max_{heavy} & green \wedge \forall\,\text{餘裕}\{ram,host,cpu,disk\} > 30\%（\text{不看顯存；記憶體另有總量＋即時 memfree（∵ 餘裕門檻過嚴會把併發 2 無謂壓成 1）}） \\ \max(1, \lfloor max_{heavy}/2 \rfloor) & green\;\text{其餘} \\ 0 & yellow \vee red \end{cases}；\;\texttt{status}\text{ 顯示「目前允許併發」}；\;\text{h31 同用}；\;vramfree\;\text{排隊時打 ComfyUI /free（佇列空、30s 節流）}$$

> 輕工作（`light`）可插隊；`prio: high` 排前。租約存活＝持有 fd 的 flock（行程死→核心自動釋放；不靠 PID，因 PID 命名空間不同）。狀態＝`~/.cache/fos-resgate/`（機器全域、跨視窗、跨 repo，不在 repo 內）。

## 三、執行與記帳

$$\text{run}: limiter{=}systemd \Rightarrow \texttt{systemd-run --user --scope}\;\{MemoryMax = \max(declared, eff) \times 1.5,\;MemorySwapMax{=}1G,\;CPUWeight/IOWeight \propto prio\}；\;\text{否則純排隊}(\text{rlimit 需 config 明示})；\;\text{子行程}\;oom\_score\_adj{=}{+}500,\;nice；\;env \ni RESGATE\_\{WORKERS,GPU,MODE,TICKET\}$$

$$\text{Calibrate}: peak = \text{cgroup memory.peak}\;|\;\text{ru\_maxrss} \to \texttt{peaks.ndjson}；\;n_{key} \geq 3 \Rightarrow eff = \max(256M, p95 \times 1.2)\;\text{取代申報量做准入}；\;\text{來源}=\begin{cases} cgroup（\text{整棵行程樹總和，resgate run}） & \to \text{可上可下} \\ rusage（\text{單一行程最大值，腳本內建租約}） & \to \text{只准上修}（\text{多 worker 會低估，下修＝重開超量疊加}） \end{cases}$$

$$\text{OverBudgetClamp}: eff_k > budget_k\;(k\in\{mem{\to}ram,\,vram,\,host\}) \Rightarrow eff_k \leftarrow budget_k \wedge \text{票標 over\_budget（status ⚠申報超預算已夾）}；\;\text{夾後＝場上清空時單獨進場，}\neg\text{無限等}（\text{∵ 申報量超過預算則永遠排不到、同車道後票被 FIFO 擋死}）$$

## 四、watch 常駐（可獨立 daemon；`run`／`acquire` 首次自動拉起，閒置 600s 自退）

$$\text{每 }5s: \{avail, cached, swap, PSI_{some,full}, VRAM_{used}, GPU_{util}, cpu_{busy}（/proc/stat 差值；缺則 load_1）/cpus, disk_{free}(\text{狀態目錄}\cup\$HOME), host_{free}(30s；\text{逾時則每輪追查})\} \to \texttt{\textasciitilde/.ai-core/self/resgate/\{yyMMdd\}.ndjson} \oplus \texttt{light.json}$$

$$\boxed{\text{LightLaw（全相對量，跨設備免手調）}}: light = \begin{cases} red & PSI_{full}>5 \vee avail<8\% \vee host<8\% \vee swap_{free}<10\% \vee \Delta swap>35\%\,swap_{tot} \vee VRAM_{free}<\max(1G,6\%) \vee disk<3\% \vee host\text{ 查詢連續逾時}\geq 3 \vee cpu_{busy}>0.7\,cpus \vee dmesg\text{ 錯誤}\geq 10/10min \\ yellow & PSI_{some}>10 \vee avail<20\% \vee host<15\% \vee \Delta swap>15\%\,swap_{tot} \vee \dot{swap}\cdot 60 > 5\%\,swap_{tot}/\min \vee VRAM_{free}<\max(2G,12\%) \vee disk<10\% \vee cpu_{busy}>0.35\,cpus \vee dmesg\text{ 錯誤}\geq 1/10min \\ green & \text{其餘（缺訊號不亮燈）}\end{cases}$$

> 碎片／健康燈（resgate_health.py）：frag＝/proc/buddyinfo Normal 區 order≥4 空閒 KB；dmesg 錯誤＝page allocation failure＋dxg 資源／逾時類（-22／-75 為探測常態雜訊不計，-512＝呼叫被中斷，不計；dmesg 無權限→journalctl -k→unknown 不亮燈）；**碎片不亮燈**（∵ frag 與實際 page allocation failure 不相關：MemFree 被頁快取吃低即會掉到數百 KB，而 GFP_KERNEL 可回收快取），改為 frag<red.frag_kb（256KB）且頁快取≥1G → watch 觸發 resgate_evict（evict_gap 節流，不論燈號）；燈號只看直接症狀 dmesg 錯誤（wsl_err），kind=health 只凍結不終止。load_ratio 預設黃 0.35×／紅 0.7×（∵ 舊制倍數在多核機永不觸發）；**口徑＝實際忙碌核數 cpu_busy**（/proc/stat 兩次讀數差，缺才退回 load1；∵ WSL load 把短命行程／D 狀態都算入，嚴重高估）。門檻在 resgate.yaml 的 thresholds.{yellow,red}.{load_ratio,wsl_err}＋red.frag_kb（釋放快取觸發線）。

$$\Delta swap = swap_{used} - \underbrace{\min_{\text{watch 起始以來}} swap_{used}}_{\texttt{baseline.json}}（\text{舊頁殘留不算壓力}）；\;\dot{swap}=\text{前後兩筆取樣差}；\;\neg PSI（\text{macOS／Windows／舊核心}）\Rightarrow \text{退回絕對 }swap>25\%\,/\,50\%$$

$$\boxed{\text{SoftYellowLaw}}: yellow \wedge \text{原因全為 CPU（load>）} \Rightarrow \text{不硬擋}：\begin{cases} cpu_{busy}+\text{申報核數} \leq red.load\_ratio\times cpus \vee \text{已排隊}\geq 600s & \to \text{准入（max\_heavy 減半）} \\ \text{否則} & \to \text{排隊} \end{cases}；\;\texttt{wait}\;\text{未帶 }\texttt{--cpu}\text{ 不因 CPU 黃燈擋}，\texttt{--cpu [N]}\text{ 以紅燈線＋N 核判（等滿 600s 只看紅線）}；\;\text{記憶體／顯存／swap／主機原因之黃燈仍硬擋}$$

> ∵ 桌面卡死主因是記憶體（主機可用／頁快取／swap）與顯存，不是 CPU；若 CPU 黃燈也停收一切新工作，在跑重活自身與卷軸腳本／測試的負載都算進去，佇列會全餓死。

$$\boxed{\text{LaneLaw}}: lane(t)=\begin{cases}gpu & vram_t\geq 2G \\ cpu & \text{其餘（含 NVENC 小顯存編碼）}\end{cases}；\;max\_heavy\;\text{只數 cpu 車道重工作}，\;gpu\_heavy\_max\;\text{只數 gpu 車道}；\;RAM\;\text{由總量＋即時 memfree、顯存由總量＋即時剩餘把關}；\;exclusive\;\text{仍全域}；\;\text{動態減半（餘裕}\le 50\%\text{）不看顯存}$$

$$\boxed{\text{BypassLaw}}: \begin{cases}\texttt{RESGATE\_DISABLE} & \text{只在 pytest（}\texttt{PYTEST\_CURRENT\_TEST}\text{）直通；正式執行照常取租約並印警告} \\ \texttt{wait}\;\text{在租約內（}\texttt{RESGATE\_TICKET}\text{）} & \text{立即放行（租約已是准入，防雙重排隊）} \\ \text{h32} & \text{指令或其執行的 .sh 含 }\texttt{RESGATE\_DISABLE=}\text{／hwguard／}\texttt{flock render.lock}\text{／外層 }\texttt{resgate wait}\text{＋內建租約腳本} \to \text{擋（}\texttt{RESGATE\_ALLOW}\text{ 不解除）}\end{cases}；\;\text{內建租約腳本直接跑，裸重指令包 }\texttt{resgate.py run}$$

$$\text{QueueBeatLaw}: \text{排隊中（acquire／wait）每 60s 印一行「排隊中 N 分：原因」（原因數字跳動不算改變）}；\;\text{呼叫端不得把排隊輸出丟棄後空等}$$

$$yellow \Rightarrow \text{停收新工作}；\;red \Rightarrow \text{每 15s 凍結一支最晚進場、非 high 的 run 工作（cgroup.freeze｜SIGSTOP），至少留一支前進}；\;green \geq 60s \Rightarrow \text{逐支解凍}$$

$$\boxed{\text{EscalateLaw}}: \begin{cases} red_{vram} & \to \text{ComfyUI }\texttt{POST /free}(\text{可連且佇列空，30s 節流}) \xrightarrow{\text{持續 }30s} \text{終止} \\ red_{mem\,|\,host} & \xrightarrow{\text{持續 }60s\text{（凍結無效）}} \text{終止} \\ (yellow \vee red) \wedge (host< \vee avail<) \wedge cached \geq 1G & \to \texttt{resgate\_evict.py}（\$HOME\cup/tmp\text{ 近 3 天 }\geq 20M\text{ 檔 posix\_fadvise DONTNEED，免 root，120s 節流}） \end{cases}$$

$$\text{終止} = \text{最晚進場、非 high 的 run 工作（顯存紅時申報 VRAM 者先）}\xrightarrow{\text{解凍}}\texttt{SIGTERM}\xrightarrow{10s}\texttt{SIGKILL}；\;\text{票記 killed}；\;\text{間隔}\geq 30s；\;\text{每次凍結／解凍／終止／釋放}\to \texttt{\textasciitilde/.cache/fos-resgate/alerts.ndjson}\oplus\text{ndjson 日誌}，\texttt{status}\text{ 列最近警報}$$

> ∵ 凍結的行程仍佔顯存與記憶體，對顯存爆滿無效；Windows 端記憶體枯竭也不會觸發 WSL 內的 OOM killer——故 watch 自己終止，保機器優先於保工作。門檻與秒數皆可經 `thresholds`／`watch` 覆寫。

$$\text{防永久凍結}: watch\;\text{啟動先解凍遺留}；\;run\;\text{發現自己被凍而 watch 已死} \Rightarrow \text{自解凍}；\;\texttt{resgate thaw}\;\text{手動}；\;\text{常駐}＝\text{systemd 使用者服務 }\texttt{fos-resgate-watch}（idle\_exit{=}0）$$

## 五、呼叫方式

```bash
R=${CLAUDE_PLUGIN_ROOT:-$FOS_SSOT_ROOT/.claude}/skills/self-management-contract/scripts/resgate.py
python3 $R run --class render --mem 6G -- python3 render.py ...     # 結束碼＝cmd；--timeout 逾時回 75
python3 $R status            # 預算／燈號／目前允許併發／排隊與執行中工作／最近警報／校準值
python3 $R wait --vram 6G --mem 4G --timeout 1800   # shell 守門：綠燈且資源足 → 0，逾時 → 3（取代任務自寫 hwguard.sh）
python3 $R wait --mem 4G --cpu 4                     # CPU 重活：忙碌核數＋4 超過紅燈線才等；等滿 10 分鐘只看紅線
python3 $R probe --json      # 偵測事實＋推導預算
python3 $R windows [--json]  # 各視窗的子代理／背景指令／監看／背景鏈、脫離視窗的程序、計時器，附記憶體與 CPU
```

```python
from resgate import acquire          # 腳本內建：拿不到模組 → 退 flock 序列鎖（Phase B 共用 shim）
with acquire("tts", mem="3G", oom=True) as lease:
    workers, use_gpu = lease.workers, lease.gpu
```

## 六、接入層（Phase B）

$$\text{ClientShim}: \texttt{resgate\_client.py}\;(\text{SSOT＝本 skill scripts/；各消費 skill 存逐字副本，}\texttt{tests/test\_resgate\_client.py}\;\text{驗同步})：\;\text{RESGATE\_TICKET 已在}\to\text{直通（防巢狀死鎖）}\mid \text{RESGATE\_DISABLE=1}\wedge\text{pytest}\to\text{直通（正式執行忽略，BypassLaw）}\mid \neg resgate.py \to \text{全機序列鎖}$$

| 腳本 | 類別／申報 | 備註 |
|---|---|---|
| `video-create/scripts/render.py` | stills＝browser 2G；full／--only＝render（--workers N → (1+N)G）；--splice-from＝ffmpeg | workers 由租約配給；`--threads`＞RESGATE_THREADS |
| `video-create/scripts/qa.py` | ffmpeg 4.5G（faces.py 子行程直通） | `--threads` 解碼 |
| `video-create/scripts/faces.py`／`depth_layers.py` | rembg 3G／depth 4G | 獨立執行時取租約 |
| `text-to-speech/scripts/tts_segments.py` | tts 3G（只 Kokoro；KOKORO_DEVICE=cuda 加 VRAM 2G） | edge-tts 雲端不取 |
| `image-create/scripts/comfyui_generate.py` | comfyui（singleton、VRAM all、主機 24G） | 取代 per-job gpu.lock |
| `video-soundtrack/scripts/mix.py`／`qg6.py`／`stems.py` | audio 4G／2G／6G＋VRAM 4G | |
| `video-upscale/scripts/upscale.py` | run＝upscale 8G＋VRAM 10G（無 GPU → 拒絕）；crops／join＝ffmpeg | |

$$\text{h32 ResourceGate（PreToolUse Bash）}: \text{裸 }\{hyperframes\;render, chrome\;--headless, ffmpeg\;\text{編碼}\} \wedge \neg\texttt{resgate run} \to \text{擋}；\;red \wedge \text{重指令（含內建閘腳本）} \to \text{擋}；\;\text{ComfyUI server 啟動不擋（常駐服務）}；\;\text{出錯放行}；\;\texttt{RESGATE\_ALLOW=1}$$

$$\text{ResourceFit（h31）}: \text{派工 prompt「ResourceFit: heavy|light｜理由」}；\;|\text{在場 heavy}| \geq max_{heavy} \to \text{擋}（\text{SSOT＝task-run/references/detach-mode.formula.md}）$$

$$\text{NestedLeaseLaw}: \texttt{run}\wedge\texttt{RESGATE\_TICKET} \to \text{直通不排隊}；\;\texttt{run}\wedge\text{腳本檔含 }\texttt{RESGATE\_SELF\_LEASE}\text{ 標記（重活全經 resgate\_client 依實際引擎申報）} \to \text{直通並印原因}（\texttt{--wrap-self-lease}\text{ 強制外層包}）；\;\text{只 import resgate\_client 不算}$$

$$\text{TermKillExplain}: rc\in\{143,241,-15\}\wedge limiter=systemd\wedge peak\geq0.95\,cap \to \text{印限額殺說明}（\text{∵ scope OOMPolicy=stop 以 SIGTERM 收尾，被殺成無聲失敗}）$$

$$\text{CalibTolerantLaw}: \texttt{peaks.ndjson}\text{ 逐行容錯（NUL／截斷行略過）}；\;\text{單一壞行不得讓全機校準靜默失效}$$

類別預設（首跑保守，之後自校準）：render 6G／8cpu（每 worker 1G＋基底 1G）｜ffmpeg 4.5G（依實測 peaks p95×1.2）｜tts 3G｜audio 4G｜comfyui 1G＋VRAM all＋主機 24G（singleton）｜depth 4G｜rembg 3G｜upscale 4G＋VRAM 4G｜browser 2G｜light 512M（非重工作）。

## DelegateGate（委派端必讀）

$$\forall\,\text{委派／派工重活（生圖｜生影片｜TTS｜ASR｜渲染｜放大｜人聲抽取｜OCR｜3D／遊戲建置｜大型 build｜壓縮）}：\;\text{先}\;\texttt{resgate.py status}\to\begin{cases}red&\text{排隊：不派，轉做輕活或寫延後，等綠再派（h32 亦擋）}\\yellow&\text{降併發：只派 allowed\_heavy 支，prompt 寫「ResourceFit: heavy」讓 h31 計數}\\green&\text{照派，餘裕}\leq50\%\text{減半}\end{cases}$$

清單正本＝`tasks/260101-demo-245d0a/references/i236-resource-heavy-tasks.md`；新增重活腳本＝`from resgate_client import lease`（副本同步見 test_resgate_client COPIES）並補進 h32 GATED_SCRIPTS。

## FORBIDDEN

$$\neg\{\text{重運算腳本不經 resgate 直接跑},\;\text{委派端自定「同時幾部」}(\text{數量由 resgate 推導}),\;\text{任務暫存腳本自寫硬體守門}(\text{hwguard.sh／evict\_cache.py 類}\to\texttt{resgate.py wait｜run｜acquire}),\;\text{BypassLaw 所列繞閘}\}；\;\neg(\text{外層 }\texttt{resgate.py wait}\text{ 疊內建租約腳本})\;\because\text{雙重排隊＋TOCTOU：wait 只看燈不取租約，放行後仍可能被搶}$$

$$\text{生圖}\Rightarrow\text{先 }\texttt{resgate.py wait --vram}\wedge\text{ComfyUI server 帶 }\texttt{--reserve-vram}；\;\neg\{\text{本機硬體數字寫進任何 skill},\;\text{以 PID 判斷租約存活},\;\text{狀態放 repo 內}\}$$

> 限額修正：cgroup MemoryMax（實體 RSS）＝申報×1.5 對 CUDA／PyTorch 載模型太小會被無聲殺掉（systemd 路徑；RLIMIT_AS 僅 limiter=rlimit 時才用），故①GPU 類（申報 vram）cap 係數取 `gpu_hard_factor`（預設 2.5）②GPU 類不套 RLIMIT_AS③被限額殺掉（rc -9／137／247）一律印原因到 stderr（上限、峰值、調高 --mem 建議）。

## PreemptLaw（發片優先讓位）

SSOT＝`workload-law.formula.md` §發片優先；實作＝`resgate_watch._plan_preempt`（預設 `preempt_after` 60s、`unpreempt_after` 120s、`preempt_retry` 600s 加倍延後）；能否進場與准入端共用 `resgate_policy.admit_live`，燈號以「凍結後取樣」重判（SelfLightLaw）；負載紅燈下讓位成立時取代該輪的保護性凍結。

## 八、溫度、供電與突然升載

$$\boxed{\text{PowerLaw}}: \begin{cases} red & gpu_{margin}\leq 0°C\;(\text{驅動無此讀數}\to temp\geq 88°C) \vee throttle\ni\{HwThermalSlowdown, HwPowerBrake\} \\ yellow & gpu_{margin}\leq 5°C\;(temp\geq 83°C) \vee surge\geq 0.6\;(\text{維持 }surge\_hold=30s)\end{cases}；\;surge=\Delta_{5s}(cpu_{busy}/cpus + P_{gpu}/P_{limit})$$

$$red_{power} \Rightarrow \text{一次凍結全部可凍結的重活（不留一支），不終止}；\;\because\text{停止運算即降溫降載，殺掉只會丟進度}；\;\text{PowerResume：供電類原因消失滿 }resume\_after\wedge\text{場上無重活前進}\wedge light\text{ 非記憶體／顯存紅}\Rightarrow\text{解凍一支}（\because\text{凍住的工作仍佔記憶體，會自己撐住黃燈，永遠等不到綠燈}）；\;\text{其餘紅燈照 §四}$$

> 處置放常駐監控（每 5 秒取樣、能凍結）；hook（h32）只在有工具呼叫時觸發，只負責擋新重活；15 分鐘巡檢只看趨勢。surge 門檻未經真實停機案例校準。WSL 讀不到 CPU 溫度與整機功耗；毫秒級瞬間電流 5 秒取樣也看不到——本節不保證能避免電源跳脫。

$$\text{RedNotice}: red\;\text{連續 }red\_notice\_after=60s \Rightarrow \text{警報 red\_top（用量最高的視窗）}\oplus\text{通知個人中心開發端（同 key 2 小時一次）}；\;\text{未經 resgate 的程序只點名，watch 不凍不殺}$$

$$\text{PowerBackoff}: red_{power}\text{ 在 }power\_window=7200s\text{ 內第 }n\geq 2\text{ 段（相隔 }\geq power\_gap=30s\text{ 才算新的一段）}\Rightarrow \text{紅燈消失後等 }\min(60\cdot 4^{n-1},\,power\_wait\_max=1800)s\text{ 才解凍，期間不收新重活（}\texttt{power.json}\to\texttt{light\_only\_until}\text{，排隊中者每輪重讀；watch 重啟由此檔接續次數與等待）}\oplus\text{立即通知中心（不等 60s）}；\;\because\text{每次解凍又觸發＝電源或散熱撐不住}$$

$$\text{NoticeLaw}: \text{通知}=\texttt{sessions-contract/scripts/center\_notice.py}：\text{內容寫進中心收件}\oplus\text{響鈴（離線則開窗，獨立 systemd scope）}\oplus\text{叫醒中心的 hub-supervise 監看}；\;\text{結果記 }alerts：notify\_sent｜notify\_failed；\;\neg\texttt{claim\_watch.alarm}\;(\because\text{預設乾跑仍回 True，且只響鈴不帶內容})$$

## 九、不正常關機後恢復（resgate_boot.py）

$$kind = \begin{cases} same & ts_{last}\geq btime \\ wsl\text{-}restart & boot_{win}\leq ts_{last} \\ crash & boot_{win}>ts_{last}\wedge\exists\,\text{事件 41}>ts_{last} \\ reboot & boot_{win}>ts_{last}\wedge\neg\text{事件 41} \\ unknown & \text{問不到 Windows（原生 Linux／macOS 無事件來源}\to reboot\text{，不限制）}\end{cases}；\;kind\in\{crash,unknown\}\Rightarrow \text{通知中心}\oplus\underbrace{\text{只收輕工作}}_{boot\_light\_only=600s}\to\underbrace{total\_heavy\_max=1}_{boot\_single=3600s}\to\text{解除}$$

> watch 啟動時判一次（同 boot_id 不重做；中途被中斷者重判），結果 `{state}/boot.json`；事件 41 含使用者長按電源，不等於硬體故障。

## 十、視窗盤點（resgate_windows.py）

$$\text{WindowsView}: \text{每 }60s\text{ 現算（事實＝程序表＋jobs/state.json＋monitor／chain-guard 登記），}\neg\text{另立帳本}（\because\text{存檔會漂移}）；\;\text{摘要}\to light.json.cc\oplus\text{取樣紀錄}，\text{明細}\to\texttt{windows.json}$$

$$owner(p)=\text{視窗子孫}\succ\texttt{CLAUDE\_CODE\_SESSION\_ID}\;(\text{脫離程序；該窗已關＝無主})\succ\text{systemd 單位}；\;\text{environ 只取這一個變數}；\;\text{命令列只留程式名＋腳本檔名（參數可能帶金鑰）}；\;\text{記憶體＝RSS 合計（共用頁重複計）}，\text{短命程序的 CPU 會漏算}$$

## 十一、零星核心配置失敗不擋小型工作（SmallJobLaw）

$$yellow\wedge reasons\subseteq\{wsl\_err, load\}\wedge pgalloc\_fail<3\wedge dxg\_err=0\wedge \text{核數放得下紅燈線} \Rightarrow \text{放行 }\{\neg heavy\wedge vram=0\wedge host=0\wedge mem\leq 1G\}；\;\text{重活照擋}；\;red\Rightarrow\text{全擋}$$

> 261224 實測來源：兩筆 `page allocation failure: order:4 (GFP_NOFS)` 的呼叫堆疊都是 `v9fs_dir_readdir_dotl → p9_fcall_init`，即 WSL 列 Windows 磁碟（9p，msize=65536）目錄時要一塊 64KB 連續記憶體，與渲染用量無直接關係；一次失敗原本會停全機測試 10 分鐘。
