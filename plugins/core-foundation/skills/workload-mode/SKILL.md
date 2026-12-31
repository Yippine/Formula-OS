---
name: workload-mode
description: "重型任務輕／重載燈號：light｜heavy｜auto｜status｜window（原 video-render；WorkloadLaw）。"
argument-hint: "light | heavy | auto | status | window HH:MM-HH:MM [--weekend light|weekday]"
user-invocable: true
layer: 5
blocked-by: [self-management-contract]
blocks: []
references: [self-management-contract]
related: [workload-book, workload-run, video-render]
type: tool
context-cost: light
scope: core
persona: fos
---
# workload-mode（重型任務輕／重載燈號）
## 定義
$$\text{WorkloadMode}(arg)=\begin{cases}\texttt{force light｜heavy｜auto} & arg\in\{light,heavy,auto\}\\\texttt{window }span & arg=window\\\texttt{status} & arg=status\vee\varnothing\end{cases}$$
- 管所有吃硬體的重活（渲染、整部重配音、AV1／圖片批次壓縮、批次生圖）「何時可以全力跑」；資源夠不夠另由 resgate 資源燈管（兩燈正交，見律文〈分工〉）。
- 預設（auto）：平日 06–18 輕、其餘重；週末全天輕；使用者連續用電腦 ≥3 分鐘（或全螢幕）自動降輕，閒置 10 分鐘回復（PresenceLaw）；平日白天／週末使用者閒置 ≥10 分鐘（非全螢幕）自動升重載、一回到電腦立即回輕（IdleBoostLaw）——不用手動切，手動指令只當覆寫；硬碟低於 30GB 暫停重活。
- `heavy`／`light`＝手動改寫目前的值，撐到下一個改寫點（平日 06:00 改回 light、18:00 改回 heavy、週末起點、預約起訖）自動回 `auto`；`--sticky` 常駐至 `auto`（ForceExpiryLaw）｜`window 06:00-18:00`＝改平日輕載時段（`--weekend weekday` 週末比照平日）｜`status`＝一行模式＋下次切換＋預約＋受管任務。
- 預約未來時段 → `/workload-book`；把重活掛上燈號執行 → `/workload-run`。
## 規則
$$R_1:\;\text{判定與狀態檔唯一處}=\texttt{workload.py}；\;\text{優先序 預約}\succ force\succ\text{週末}\succ\text{平日時段}\succ auto\_light；\;∵\;\text{單點判定免各任務自算時段而打架}；\;\text{執行者}=\texttt{workload.py}$$
$$R_2:\;\text{重載入口}=\text{使用者親下 }heavy\vee\text{預約}\vee\text{IdleBoostLaw（偵測到人不在電腦前）}；\;\neg\text{為趕工自動升}；\;∵\;\text{輕載只為保日常使用，人不在就該全力跑}；\;\text{執行者}=\texttt{workload.py presence}$$
$$R_3:\;\texttt{presence}\text{ 取不到閒置時間}\Rightarrow\texttt{PRESENCE\_PROBE\_FAIL}\text{＋exit 4}，\neg\text{靜默印「?」}（\text{PresenceProbeCheck}）；\;∵\;\text{261130 自動降載失效一整晚沒人發現}；\;\text{執行者}=\texttt{workload.py presence}$$
## 架構
`self-management-contract/scripts/workload.py`（`mode`／`profile`／`status`／`force`／`window`／`disk`／`presence`）｜狀態檔 `~/.ai-core/config/render-window.json`（沿用舊路徑）｜律文 `self-management-contract/references/workload-law.formula.md`｜舊名 `/video-render`、`/render-window` 為 stub；`videos-contract/scripts/video_render.py` 為轉接
## 流程
```bash
WL="python3 ${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/workload.py"
set -- $ARGUMENTS
case "$1" in
  light|heavy|auto) $WL force "$1" ;;
  window)           shift; $WL window "$@" ;;
  status|"")        $WL status ;;
  *) echo "用法：/workload-mode light|heavy|auto|status|window HH:MM-HH:MM"; exit 2 ;;
esac
$WL disk || true
```
- 回報只給 `status` 輸出（外加磁碟警告），不另寫檔、不開待裁。已在跑的受管任務下一個 tick（60s）吃新模式；影片佇列下一片吃新模式。
$$\delta(\text{workload-mode})=arg\to\texttt{workload.py}\{force\mid window\mid status\}\to\text{一行狀態}$$
