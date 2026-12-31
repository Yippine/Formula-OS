---
name: statusline-sync
description: "將隨 skill 分發的 statusline 範本一次安裝到 ~/.claude（全域 user 層 statusLine，專案無關），並可 --purge 清除各 repo 殘留的專案層副本。"
argument-hint: "[--purge <repo-root>...] [--template <path>]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [statusline.template.sh, plan-multipliers.json]
scripts: [quota_status.py, quota_guard.py, quota_pace.py, quota_baseline.py, quota_usage.py, quota_plan.py, quota_wake.py, quota_wake_step.py, quota_backtest.py]
related: [gitignore-sync, skills-sync, ai-core-sync]
type: tool
context-cost: medium
scope: tool
---
# statusline-sync
## 定義
$$\text{statusline-sync} = \text{SrcRead} \to \text{GlobalDiff} \to \text{DryRun} \to \text{Confirm} \to \text{GlobalWrite} \;[\to \text{Purge}]$$

> **260908 D2 語意翻案**：舊版「同步到各 repo + 路徑代換」已廢。腳本改讀 statusLine 輸入 JSON 的官方欄位 `.workspace.project_dir` / `.workspace.current_dir`，本身專案無關，因此**只需安裝在 `~/.claude`**，user 層 `statusLine` 設定即覆蓋所有專案；專案層副本反而會遮蔽全域版並隨路徑硬編漂移，屬應清除之殘留。
## 規則
### FORBIDDEN
- ❌ 寫入任何專案的 `.claude/statusline.sh` 或專案層 `statusLine` 鍵（舊語意，已廢）
- ❌ 範本內出現硬編 repo 路徑或 `{{PROJECT_ROOT}}` placeholder
- ❌ 無備份直接 purge

---

$$\delta(\text{statusline-sync}) = \text{SrcRead}(\text{隨 skill 範本，零代換}) \to \text{GlobalDiff}(\Delta_{script} \times \Delta_{settings}\;@\;\texttt{\textasciitilde/.claude}) \to \text{DryRun} \to \text{Confirm} \to \text{GlobalWrite}(\text{一份全域，user 層 statusLine 覆蓋所有專案}) \;[\to \text{Purge}(\text{備份} \to \text{刪專案副本+鍵，不 commit})]$$
## 架構
references/ statusline.template.sh、plan-multipliers.json（各方案每週額度倍率）｜scripts/ quota_status.py（唯讀額度查詢）、quota_guard.py（額度守門）、quota_pace.py（三家節奏與每週報表）、quota_usage.py（每卡每模型用量）、quota_plan.py（用完模式）、quota_wake.py（重置時叫醒中心）、quota_wake_step.py（叫醒的純判斷）、quota_backtest.py（額度公式批量驗收）｜tests/ test_quota.py、test_quota_guard.py、test_quota_pace.py、test_quota_plan.py、test_quota_wake.py、test_quota_backtest.py｜hook h3｜呼叫 statusline.template.sh
## 流程
## SrcRead
$$\text{src} = \text{args}[\texttt{--template}] \mid \texttt{\${CLAUDE\_SKILL\_DIR}/references/statusline.template.sh} \quad \text{（隨 skill 分發；plugin 安裝即隨附，無 placeholder、零代換）}$$

$$\text{StateResolver}:\ \text{依 XpkgLocateLaw 定位現行包的 }\texttt{hooks/state\_paths.py}\xrightarrow{\text{預覽來源及差異後，同一次 GlobalWrite 複製}}\texttt{\textasciitilde/.claude/statusline-state-paths.py}；\;\text{statusline 與 resolver 同目錄，快照位置取 resolver 的 account}$$

$$(\sim\exists\;\text{src}) \to \text{Error「範本檔缺失，skill 安裝不完整」+ 終止}$$

$$\text{範本附加行為（relay 261012）}: \text{範本另寫 }\texttt{\$\{CLAUDE\_CONFIG\_DIR:-\textasciitilde/.claude\}/state/ctx-\{session\_id\}.json}\;\{session\_id,\;used\_percentage,\;model,\;ts\}\text{，供 session\_budget.py／task-next／h3 讀取；}\textbf{寫入失敗不影響 statusline 顯示}\text{}$$

$$\text{QuotaSnapshot}: \text{範本另寫帳號層 }\texttt{state/quota.json}\;\{five\_hour,\,seven\_day:\{used\_percentage,\,resets\_at,\,ts\},\;samples,\;seen\}；\;\text{只採}\;\texttt{total\_api\_duration\_ms}\;\text{變大的窗（}\because\text{閒置窗重畫會重送舊額度，檔案時間新}\ne\text{資料新）}；\;\text{查詢＝}\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/scripts/quota\_status.py [--json]}\text{（唯讀；過期 exit 3，}\neg\text{當成用量正常）}$$

$$\text{QuotaGuardLaw}: \text{額度怎麼管}\ne\text{規則，隨時間場合浮動}\Rightarrow\text{只記臨時帳本（型別 }\texttt{quota-mode}\text{）}；\;mode=\{burn\text{ 趕快用掉}\mid save\text{ 省著用}\mid even\text{ 平均用}\}+until+quote\text{（使用者原話）}[+\,at,\,pause[],\,last[]]；\;\varnothing\vee now\ge until\Rightarrow\text{只報用量，}\neg\text{提醒}\wedge\neg\text{停卡（程式}\neg\text{內建門檻）}$$

$$\text{登記}: \texttt{quota\_guard.py set --mode burn|save|even --until "MM/DD HH:MM" --quote 原話 [--at five\_hour:60=卡,卡] [--last 卡]}\mid\texttt{clear}\mid\texttt{pause 卡 --until … --quote 原因}\mid\texttt{resume 卡}\mid\texttt{status}；\;\text{中心手動停卡必 }\texttt{pause}\text{（}\because\text{沒登記}\Rightarrow\text{停滯偵測照催）}$$

$$\text{事件}: \texttt{tick}\to\{\underbrace{over}_{\ge at},\,\underbrace{exhaust}_{save\text{：會用完}},\,\underbrace{left}_{burn\text{：這輪會剩}},\,\underbrace{full}_{burn\text{：每週滿}},\,\underbrace{pace,\,unread,\,week}_{even\text{：偏離節奏、查不到、看週報}},\,blind,\,\underbrace{resume}_{\text{暫停到期}}\}\text{，每日上限與停卡到期只由排程通知，其餘報到 }\texttt{ack}\text{ 為止}；\;\text{只判定，}\neg\text{送訊息／殺窗（由中心討論端 }\texttt{session-send}\text{ 停與續）}；\;\text{歷史}＝\texttt{history}$$

每日上限與停卡到期沿用 `cap:`、`resume:` 事件鍵。`quota-watch` 不再為這兩類事件喚醒。由 `quota_wake` 經 `center_notice` 投遞個人中心討論端，只有待送鈴才寫監看喚醒檔，不轉叫開發端。收件失敗才重送內容，已入收件依 QuotaWakeLaw 確認原收件人，已讀並回應或已 ack 均不補鈴。`quota-watch` 只在排程已登記送達時靜默：超過 20 分鐘沒送達、補叫仍沒醒、或排程超過 15 分鐘沒跑，改由它回報到 ack。停復工交辦仍由中心討論端送出，做完才 ack。

$$\text{QuotaCapLaw}: \texttt{quota\_guard.py cap --daily 14.3 --quote 原話}\text{（Claude、Codex、agy 各按本機日曆日累積，重置首日算一份，午夜加一份）}\mid\texttt{cap claude=25 codex=16 --quote 原話}\text{（臨時上限，當日優先；最晚到當天 24:00，跨日拒收，隔天回到每日累積）}\mid\texttt{cap --off}；\;\text{已用}\ge\text{上限}\Rightarrow\texttt{QUOTA\_CAP}\text{（中心停卡或停派並 pause 到放寬時刻；Codex、agy 由 model\_choice 自動略過）}$$

$$\text{QuotaSplitLaw}: \texttt{quota\_guard.py plan}\Rightarrow reserve\text{（只從其他中心或未指定中心的每日累積上限扣一天份的指定比例。Claude 再從這筆預留扣回預留中心自本機今日 00:00 起估計已用的週額度百分點（含 `config/quota-remote.json` 登記主機上同帳號用量，`quota_remote.py`），最低為 0。無法換算時與 Codex、agy 一樣維持原預留。週帳只放寬：預留中心本週到今天應得份額減本週已用若更小，改保留該值；缺遠端樣本、換算率或中心帳本時不套用）}、prefer\text{（只重排既有候選）}、wait\text{（等審閱，不推進）}$$

$$\text{QuotaPaceLaw}: \text{三家（Claude、Codex、agy）每天看}=\texttt{quota\_guard.py status}\text{，每週看}=\texttt{quota\_pace.py week}；\;\text{月費與節奏}=\text{帳本 }\texttt{ai-plans}\;\{usd,\,pace\_as\_usd,\,source\}\text{（使用者人格；改方案只改帳本）}；\;\text{應用到}=\min(100,\,\text{週已過比例}\times100\times\tfrac{\text{倍率}(pace\_as\_usd)}{\text{倍率}(usd)})；\;\text{查不到}\ne0\%；\;\text{用完}\Rightarrow\text{改派別家，}\neg\text{停卡}\wedge\neg\text{代使用者升級}$$

指定中心查額度上限可用 `quota_guard.py status --hub {中心}` 或 `quota_pace.py now --hub {中心} [--json]`。週報並列三家各自重置窗的實測峰值與 Codex 週窗內的驗收通過件數、重工次數、Claude 協調輪數。統計沿用 `quota_baseline.py snapshot`，來源缺欄時保留缺值與原因。

$$\text{QuotaUsage}: \texttt{quota\_usage.py [--hours N] [--json]}＝\text{對話檔}\times\text{官方單價}\to\text{每卡、每模型占比與每週百分點（估算）}；\;\text{對話檔＝唯一來源，}\neg\text{另立帳本}$$

$$\text{QuotaWeekSplit}: \texttt{quota\_usage.py --week [--json]}\to\text{本輪週額度按中心的占比與百分點（含遠端主機近 7 天、換算率併入遠端花費；卡依中心帳本歸戶）；只顯示，估算值}$$

$$\text{QuotaPlan}: \texttt{quota\_plan.py --until "MM/DD HH:MM" [--coupon …] [--rate N] [--first 卡] [--last 卡]}\to\{\text{上限},\,\text{照現在速度},\,\text{幾輪},\,\text{按券時間比較},\,\text{先開},\,\text{先停}\}；\;\text{每輪折算取自 }\texttt{quota-history}；\;\text{只建議，}\neg\text{開窗／停卡／按券}$$

$$\text{掛載}: \text{最新中心討論端一支}\;\texttt{monitor.py create quota-watch --every 10m --gate "python3 …/quota\_guard.py tick" --until …}\;（\text{平常靜默；換窗由 monitor-contract InheritLaw 交接}）；\;\text{開發端不掛}$$

$$\text{QuotaWakeLaw}: \text{額度用完}\Rightarrow\text{靠模型重掛的監看一起停}\Rightarrow\text{重置喚醒必由系統排程做}(\text{電腦重開過也由它查一次斷掉、還沒到期的監看，有才叫中心補掛})：\texttt{quota\_wake.py tick}\text{（systemd 每 2 分，登記名 }\texttt{quota-wake-systemd}\text{，判斷不用模型）}；\;\text{三家重置時間取快照或用量報表 }resets\_at\text{，按券改變就跟著改}；\;\text{Claude 要不要叫在重置前記下}=\{\ge90\%\mid\text{會用完}\mid burn\mid even\mid\text{停卡到期}\}；\;\text{Codex、agy 每週或 5 小時已用至少 90％、週上限到重置時放寬也叫；三家每日上限在本機午夜放寬或停卡在午夜附近到期就叫}；\;\text{停卡在別的時刻到期：過寬限期由同一排程叫中心排續做順序；每筆只叫一次，已 ack 跳過，Claude 額度正滿則等重置，前一則未確認則等}；\;\text{每次重置只叫一次、睡過頭醒來補叫、送失敗重送、中心沒讀到就補按鈴（算叫醒＝對話檔裡讀到這則通知後又有模型回應）}；\;\text{看下次}=\texttt{status}\text{，演練}=\texttt{drill [--to 卡]}；\;\neg\text{另掛一次性定時器等重置}$$

$$\text{QuotaBacktestLaw}: \text{改額度公式或單價}\Rightarrow\text{必跑 }\texttt{quota\_backtest.py --against \{改前版本\}}\text{（同一批歷史，分數不可變差），}\neg\text{人工逐筆核對}；\;\text{五項}=\{\text{預估準度},\text{每輪折算},\text{計算守恆},\text{官方單價},\text{重置喚醒}\}；\;\text{沒檢查（exit 3）}\neq\text{過}；\;\text{按券、停工、進行中的輪不計入預估；走完的輪全是同一種結果時報沒檢查；預估只驗 5 小時那一窗會不會用完，每週那一窗沒驗}$$

$$\text{範本維護律}: \texttt{references/statusline.template.sh} = \text{SSOT}；\;\texttt{\textasciitilde/.claude/statusline.sh} \text{ 有更動時維護者手動同步回本檔（非執行期讀取）}$$

## GlobalDiff
$$\Delta_{script} = \begin{cases} \sim\exists\;\texttt{\textasciitilde/.claude/statusline.sh} & \to \text{NewFile} \\ \text{diff}_{script,resolver} = \emptyset & \to \text{已同步} \\ \text{diff}_{script,resolver} \neq \emptyset & \to \text{Overwrite（顯示 diff）} \end{cases}$$

$$\Delta_{settings} = \texttt{\textasciitilde/.claude/settings.json}.\texttt{statusLine} \stackrel{?}{=} \{\texttt{"type": "command"},\; \texttt{"command": "bash \textasciitilde/.claude/statusline.sh"}\} \to \{\text{Create} \mid \text{Merge（僅動 statusLine 鍵）} \mid \text{已同步}\}$$

## DryRun → Confirm → GlobalWrite
```
📋 statusline-sync Plan（全域一次）
src (template): {src}
dst:            ~/.claude/

📄 statusline.sh 與 statusline-state-paths.py: {NewFile | Overwrite（含 diff）| 已同步}
⚙️  settings.json:  {Create | Merge statusLine 欄位 | 已同步}
🧹 purge:           {n 個 repo 待清（--purge 給定時）| —}

確認執行？ [y/N]
```

$$\text{Gate}: \sim\text{confirm} \to \text{abort}；\;\Delta_{script} = \Delta_{settings} = \text{已同步} \wedge \sim\texttt{--purge} \to \text{回報「已是最新」+ 終止}$$

$$\text{GlobalWrite} = \text{Write}(\texttt{statusline.sh},\,\texttt{statusline-state-paths.py})\ @\ \texttt{\textasciitilde/.claude} \to \texttt{chmod +x statusline.sh} \;+\; \text{Read-Modify-Write}(\texttt{\textasciitilde/.claude/settings.json},\;\text{僅 statusLine 鍵，禁整檔覆蓋})$$

## Purge（--purge <repo-root>...）
$$\forall r \in \text{args}[\texttt{--purge}]: \text{Backup}(\texttt{\textasciitilde/.claude/backups/statusline-\{yyMMdd\}/}) \to \text{Unlink}(r\texttt{/.claude/statusline.sh},\; r\texttt{/.claude/statusline-script.sh}) + \text{PopKey}(r\texttt{/.claude/settings\{,.local\}.json}.\texttt{statusLine})$$

$$\text{PurgeLaw}: \text{只刪 statusLine 相關兩類檔與一個鍵，其餘 settings 欄位／hooks 原樣保留；不 commit 目標 repo（由其擁有者自決）}$$

