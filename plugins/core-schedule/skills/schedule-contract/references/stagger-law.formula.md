# StaggerLaw（錯峰慣例）完整公式

> 調研來源：`.ai-core/tasks/260101-demo-584966/agents/i03-research.md`、`i05-i07-catchup-research.md`（systemd／Windows／K8s／Airflow／Google SRE 官方文件內化）。**1 格＝15 分鐘**。
> **數值為試行值**：試行兩週後以實際時長修正 `p95` 與門檻，再固化。

## 一句話

$$\text{StaggerLaw} = \text{一天切成 15 分鐘一格，每格只放一支排程的啟動；輕佔 1 格、中佔 2 格、重佔}\;\max(4,\lceil(p95{+}15\,min)/15\,min\rceil)\;\text{格；佔用範圍內不准別的排程啟動}$$

## Weight（體量分級）

$$\text{Weight}(job)=\begin{cases}
L & \hat t_{p95}\le 2\,\text{min}\;\wedge\;\neg\text{LLM}\;\wedge\;\text{單一資源輕度（清理、索引、心跳）}\\
M & 2<\hat t_{p95}\le 15\,\text{min}\;\vee\;\text{少量 LLM（haiku／sonnet 單輪無工具）}\;\vee\;\text{IO／網路密集（git fetch、同步、抓取、備份）}\\
H & \hat t_{p95}>15\,\text{min}\;\vee\;\text{帶工具的 agent 輪次（opus 調研、--deep、睡眠整理、批次生成）}\;\vee\;\text{記憶體／GPU 重（>2 GB、影片、OCR）}
\end{cases}；\;weight=\text{最壞情況}（\text{閘控條目取 due 時的體量}）$$

## SlotLaw（15 分鐘格子，時段規則）

$$slot(t)=\lfloor t/15\,\text{min}\rfloor；\quad slots(job)=\begin{cases}1 & L\\2 & M\\\max(4,\lceil(\hat t_{p95}+15\,\text{min})/15\,\text{min}\rceil) & H\end{cases}$$

$$\forall\,prev\neq next:\;slot(next)\in[slot(prev),\,slot(prev)+slots(prev))\;\Rightarrow\;\text{FAIL}；\quad\text{豁免}: next.follows\_from=prev\;\vee\;prev\in next.blocked\_by$$

- 排程可在格內任一分鐘啟動（仍避開 :00／:30），佔用**從所在格的開頭**起算。例：06:50 的重量排程落在 06:45 那格，佔 4 格＝06:45–07:45。
- 例外只有上面的先後關係（`follows_from` 同家族備援、`blocked_by` 串鏈）與 `wake_source`（只負責叫醒對帳器的來源，不佔格）。
- `every`（相對間隔）與事件觸發沒有牆鐘，`--check` 列 relative，靠 ExclusionLaw 防疊跑。

## 先後關係（與 task frontmatter 同語意）

| 欄位 | 排程裡的意思 | 例 |
|---|---|---|
| `blocked_by: [slug]` | 前者本輪沒跑完（成功），本排程不啟動 | 抓資料 → 做報表 |
| `follows_from: slug` | 排在前者後面、不等它；同家族備援，靠鎖與內部閘保證不疊跑 | 日間心跳 follows_from 夜間錨點 |

$$\exists\,\text{真依賴（輸出餵輸入）}\Rightarrow blocked\_by\;(\text{串鏈})\succ\text{時間差}；\;\text{只是排在後面／備援}\Rightarrow follows\_from$$

- 串鏈的 OS 實作：systemd `OnSuccess=`／Windows 由前者腳本結尾呼叫後者；登記簿先宣告，`--check` 對 `blocked_by` 豁免。

## JitterLaw（避開整點半點）

$$minute\notin\{00,30\}\;\wedge\;\text{systemd: RandomizedDelaySec}\in[60,120]\,s\;\wedge\;\text{FixedRandomDelay}=true；\;\text{人定作息錨點} \to \texttt{jitter\_waiver: "理由"}$$

- **為何避開**：整點半點是系統、Office、第三方預設會選的時刻，機器醒來那幾分鐘特別擠。
- **為何還要小隨機延遲**：固定分鐘只防平常準時的碰撞；機器睡著錯過時，OS 層補跑會在醒來那刻一起觸發。
- `--check` 把落在 :00／:30 列為警告；格子衝突才算 FAIL。

## ExclusionLaw（互斥）

$$\text{self-overlap}=\text{Forbid}\;(\text{systemd 單實例；Windows }\texttt{IgnoreNew})\;\wedge\;\text{LLM}(job)\Rightarrow\texttt{flock -n \$AICORE\_LLM\_LOCK}\;(\text{預設 /tmp/aicore-llm.lock；取不到＝本輪跳過並記 ledger，不排隊})$$

- 持鎖者為包裝 shell；LLM 子程序以 `9>&-` 不繼承鎖 fd。對帳器補跑前探測同一把鎖，忙就整輪延後。

## CatchUpLaw（補跑有界）

$$\text{補跑}=\text{單一對帳器（reconcile-law）}；\;\text{逾補試時間範圍}\vee\neg idempotent\Rightarrow skip\succ\text{double-run}；\;\text{錯過多次只補一次}$$

> **StrongRef**：What＝對帳器判定公式、欄位、叫醒來源與跳過原因／When＝設定 `catch_up`、`catch_up_window` 或判讀補跑紀錄前／**MUST** 讀取 `reconcile-law.formula.md` 套用。

## RetryLaw（重試）

$$retries\le 2\;\wedge\;\text{exp backoff + full jitter}\;\wedge\;429\Rightarrow\max(\texttt{retry-after},backoff)\;\wedge\;\text{spend-cap 429}\Rightarrow\text{不重試}\;\wedge\;\text{timeout}=2\times\hat t_{p95}$$

## LedgerLaw（登記必填）

$$\text{每筆必填}\;\{weight,\;p95,\;llm,\;idempotent\}\;\oplus\;\text{會補跑者}\{catch\_up\_window\}\;\oplus\;\text{選填}\{blocked\_by,\;follows\_from\}\;\Rightarrow\;\texttt{sort --check}\;\text{機械檢查 SlotLaw／JitterLaw／缺欄}$$

- `p95` 格式同 `every`（`90s`／`5min`／`1h`）；未實測填保守估計並在正文註明。
- `schedule-create` 缺必填或格子衝突直接擋並附可用時段；舊登記檔缺欄由 `sort --check` 警告。
- 第三方與系統任務不入登記簿，排時段時人工避開其已知時刻。
