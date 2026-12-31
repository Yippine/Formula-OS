---
title: "GoalBudgetLaw／GoalLedgerLaw：執行目標額度與中心監看帳本"
persona: fos
created: 2026-11-30
ssot: true（sessions-contract §二十一 RelayCapLaw 的執行目標細則）
status: active
---

# 執行目標（goal）額度與中心監看帳本

> 主律見 `SKILL.md` §二十一 RelayCapLaw。程式：卡端 `scripts/sv_goal.py`（RELAY.json）、中心帳本 `scripts/goal_ledger.py`。顯示名「執行目標」＝RELAY.json `goal`（內部鍵不改名）。出處見 `resources/ledgers/cases.ndjson`（law=goal-ledger.formula）。

## 一、GoalBudgetLaw

`bind` 限本卡現任開發端。`relay-goal` 改目標限本卡或所屬中心現任開發端，追加次數仍依 GrantLaw。所屬中心現任開發端可執行所有合法轉態。目標所屬正式中心最新討論端（以 `discuss_last` 為準，未填取 `discuss_ccs` 末位）可帶 `--why` 重設判準，並可執行監督用 `set-state`（`stopped`、`awaiting-decision`、`closed-incomplete`）。`grant` 與 `archive` 仍由中心開發端執行。`prune` 按中心檢查正式中心開發端。寫入時核對本窗綁定與卡上登記，缺少座位或已交棒就拒絕。

續開由 `relay-mark` 在卡鎖內保存操作編號及待辦，中心以同一編號一次記下自動加開與耗用。卡端保存計數、預定輪號後才發布交棒件並登記收件。既有計數不符時先核對。中斷時以原座位和清單重試，已發布的交棒只補登。若需在成功回應遺失後重試，首次就傳 `--operation-id`（32 位小寫十六進位），重試沿用同一編號。去重範圍為卡端保留的接續歷史。

$$\text{GoalBudgetLaw}: goal\neq\varnothing\Rightarrow cap=estimate+granted；\;used=\text{relay-mark 成功落檔次數}；\;estimate=\text{中心開發端核定 }N\succ\text{新目標初估 }N\succ\texttt{relay.max\_auto}；\;N\text{ 不受預設 5 次限制}；\;\text{無進展斷路照常}$$

$$\text{一般卡}\wedge goal\neq\varnothing\Rightarrow\begin{cases}\text{達標}&\to\texttt{+ goal: 清空（達成）}\\used<cap&\to\text{持續迭代、交棒續開}\\used\ge cap\wedge\text{最後一窗未達標}&\to\neg spawn\wedge\texttt{budget-exhausted}\wedge\text{通報中心開發端一次（送失敗可重試）}\end{cases}；\;\neg\text{自行加開}；\;\neg\text{問使用者}$$

$$\text{一般卡初估}：\text{新設 }\texttt{bind --budget N}\vee(estimate=\varnothing\wedge used=granted=0\to\texttt{+ goal-budget: N})；\;\text{中心核定或覆寫}=\texttt{relay-goal \{acs\} --keep --budget N --apply}；\;\{\text{追加、維持、換題、新交辦}\}\not\Rightarrow\text{重置額度}$$

$$\text{GrantLaw}: \text{中心開發端決定}\begin{cases}\text{追加} & \texttt{goal\_ledger.py grant \{acs\} N --why … --apply}\;(\equiv\texttt{relay-goal \{acs\} --grant N})\to granted\mathrel{+}=N\wedge\text{running}\wedge\text{推播停下的一般卡續做}\\ \text{不追加} & \texttt{goal\_ledger.py set-state \{acs\} closed-incomplete --why … --apply}\end{cases}；\;\text{已達成或從未設定}\to\text{拒絕加開}；\;\text{復原沿用已用次數}$$

$$\text{SelfExtendLaw}：\text{中心卡}\vee goal=\varnothing\Rightarrow\text{次數用完仍由開發端自決 }go\,|\,wait\,|\,stop；\;\text{中心卡有目標}\wedge go\to\text{自動 grant 1，標 auto、爬山不重置}$$

∵ 一般卡專注迭代，中心開發端統一分配續開次數｜執 `relay-mark --apply` → `goal_ledger.on_exhausted`（`budget_report` 記送達結果，響鈴失敗沿用原 `callback-goal-{acs}`）→ 中心開發端評估。`grant` 的 `wake` 沿用 session-send，待送鈴照常送鈴，推播失敗只補送，勿重跑 grant。

## 二、GoalLedgerLaw

$$\text{GoalLedgerLaw}: \text{帳本}=\texttt{hub-monitor-\{hub\}.json}\;(\text{hub-cards 卡檔旁優先；只有舊址 sessions/ 有檔才退回})；\;\text{維護者}=\text{中心開發端}；\;state\;\text{唯一正本}=entries[\{repo\}{:}\{acs\}]；\;\text{hub cards}=\texttt{Goal}\;\text{欄文字}；\;\text{額度計數存 RELAY.json goal\_budget 並鏡像}；\;\text{找不到中心}\to\texttt{hub\_ledger: none}$$

```json
{"version":1,"hub":"personal","updated":"ISO","standing":["{acs}"],
 "entries":{"{repo}:{acs}":{"acs":"…","repo":"KC","goal":"文字","goal_turn":23,
   "state":"running","kind":null,"source":"manual","state_turn":23,
   "budget":{"estimate":5,"granted":0,"used":2},
   "goal_log":[{"ts":"…","op":"set|append","goal":"…","by":"…"}],
   "history":[{"ts":"…","from":null,"to":"running","by":"…","why":"…"}],
   "links":["task:{名}"],
   "monitors":[{"id":"…","ccs":"…","role":"develop","until":"…","goal":"…","created":"…","status":"active|ended"}],
   "updated":"ISO"}},
 "archived":[{"…同 entries 條目…":"","archived":"ISO"}]}
```

| state | 意義 | 進入 | 續開 |
|---|---|---|---|
| `running` | 執行中 | 設定／追加；grant；改判（含 `--kind iterate`） | 依額度 |
| `awaiting-decision` | 只剩待裁（審核式） | `set-state … --kind review`；RELAY goal 移除、帳本與 Goal 欄保留（未結束，不封存） | 擋到使用者回覆 |
| `budget-exhausted` | 次數用完仍未達標 | 一般卡由 relay-mark 直接通報，中心卡依 SelfExtendLaw | 一般卡等中心 grant，中心卡可重判 |
| `closed-incomplete` | 不加開、未完成 | `set-state`（記原因）→ 同輪封存 | 擋到使用者回覆 |
| `achieved-unconfirmed` | 已達成待確認 | `+ goal: 清空（達成）` → 同輪封存 | 不擋（回一般上限） |
| `confirmed` | 使用者確認 | `confirm` → 封存條目就地補記 | — |
| `stopped` | 目標停止 | 另行核證據後 `set-state stopped` → 同輪封存 | 擋到使用者回覆 |
| `superseded` | 被新目標取代 | `+ goal: 新文字` 而舊目標未確認 → 封存 | — |

`superseded` 為增修：換題時舊目標既非達成也非放棄，無此態只能誤記或覆蓋（違 Archive≠Delete）。「維持」只是 T1 動作語法，不是狀態。

$$\text{TransitionLaw}: \forall\;\text{轉態}\to history\mathrel{+}=\{ts,from,to,by,why\}；\;\text{confirmed}\Leftarrow\texttt{confirm}\wedge from\in\{\text{achieved-unconfirmed, awaiting-decision, closed-incomplete, stopped}\}\;(\texttt{--force}\text{ 越過})；\;\text{清除}=\text{封存}$$

$$\text{GoalArchiveLaw}: state\to\{\text{achieved-unconfirmed, closed-incomplete, stopped, confirmed, superseded}\}\Rightarrow\text{同輪 }entries\to archived[]\wedge\text{清 Goal 欄}\wedge\text{清 RELAY goal}\Rightarrow\text{續開回 }\texttt{relay.max\_auto}\text{（退出追加續開）}\wedge\text{監督因無目標結束}；\;\texttt{entry\_of}=\text{現行}\succ\text{最近封存（擋續開與討論端退場照看得到結局）}；\;\text{復原}=\texttt{set-state running}\vee\texttt{grant}；\;\text{awaiting-decision、budget-exhausted 未結束}\to\neg\text{封存}$$

$$\text{停窗交棒（hub-acs }\phi_9\text{）}:\;\text{快照與交棒計畫}\to\text{沿用同卡目標}\wedge\neg\text{自動轉態}；\;state\to stopped\Rightarrow\text{另走有權席位的目標轉態與 GoalArchiveLaw}$$

$$\text{清掃殘留目標}: \texttt{prune}：\text{卡已結案／封存而目標仍在帳上}\to\text{closed-incomplete 封存}\wedge\text{記 }state\_turn\wedge\text{清 RELAY goal}；\;\text{舊制殘留的已結束條目}\to\text{移進 }archived[]\text{（狀態不改、不收監看）}；\;\text{本機沒有該 repo}\not\Rightarrow\text{已結案}；\;\text{不在中心卡檔但對話進行中}\to\text{只列 }uncarded$$

$$\text{ClosedCardLaw}: \text{卡已封存／結案}\Rightarrow\text{監督自動略過（}\neg\text{等 prune）}\wedge\text{可由帳本條目鍵 }\texttt{set-state}\text{／}\texttt{confirm}\text{（卡檔已無此卡時只准改成已結束狀態；同名多筆須帶 repo 前綴；前綴對不到帳本條目}\to\text{確認是同一 repo 的目錄名才沿用卡檔定位，否則拒絕）}；\;\text{監看補建的無狀態空條目}\ne\text{目標}\Rightarrow\neg\text{改狀態}$$

∵ 260101-demo-d94d80 封存後每輪仍報「開發端不在線」且帳本改不動（261223 中心回報）｜執 `supervise.card_ended`＋`goal_ledger.locate_entry`

∵ 使用者回饋｜執 `goal_ledger.ARCHIVE_STATES`＋`prune`

$$\text{KindLaw}: \text{部分完成、剩下卡人審}\to\text{中心開發端判}\begin{cases}iterate & \text{維持 running，推播開發端先優化再人審}\\ review & \to\text{awaiting-decision}\end{cases}；\;\texttt{set-state \{acs\} \{state\} --kind iterate|review --why …}$$

## 三、GoalMountLaw

$$\text{GoalMountLaw}: source\in\begin{cases}standing & \text{帳本 }\texttt{standing[]}\text{（缺鍵＝預設發片卡）：任務一律掛進執行目標，隨追加更新}\\ goal & \texttt{-w goal}／\texttt{-w rsi}\text{（顯式或 AutoBind）委派任務本身＝執行目標，做到達標}\\ iterate & \text{舊制 }\texttt{-w iterate}\text{ 綁的目標：照舊有效，不再新增}\\ manual & \text{中心開發端自主判斷是否列為執行目標}\end{cases}$$

$$\text{GoalBindLaw}: (\text{顯式 }\texttt{-w goal}／\texttt{-w rsi}\vee\text{AutoBind})\wedge\text{本窗}=\text{該 ACS 開發端}\Rightarrow\text{開工前 }\texttt{bind}：\begin{cases}\text{無目標}&\to\text{設定（}source{=}goal\text{，必附 }\texttt{--budget N}\text{）}\\\text{同文字}&\to\text{不動}\\\text{不同文字}&\to\text{追加}\end{cases}；\;\text{已有目標}\to\neg\text{收 }\texttt{--budget}\wedge\neg\text{代替 }\texttt{+ goal:}\text{ 確認}；\;\{\text{卡住, 額度用完, 剛達成的同一目標, 非本卡開發端}\}\to\texttt{refused}；\;\text{全部 item 驗證完成}\to\texttt{+ goal: 清空（達成）}$$

$$\text{AutoBind（AI 自選 goal／rsi）}=\texttt{bind … --auto}：\begin{cases}\text{已有目標（已收掉的卡端殘留不算）}&\to\text{沿用，}\neg\text{追加}\\\text{寫入後生效總額}>\texttt{relay.max\_auto}\vee\text{剩餘}=0\vee\text{任一子目標在本卡曾以未達成收掉且其後未續做（看 history；經確認或被取代仍算）}\vee\text{另有未結束目標}&\to\texttt{refused}\\\text{其餘}&\to\text{照 GoalBindLaw}\end{cases}；\;\text{選用條件 SSOT}=\texttt{task-run/references/composition-grammar.formula.md}\text{ ModeLaw}$$
∵ 綁定若能改額度或把剛達成的目標重設，續開上限就形同虛設；AI 自綁更窄，避免自己替自己加題加次數｜執 `goal_atoms.bind`＋`task-run` WorkModeGate

$$\text{AppendLaw}: \text{追加交辦}\to\text{收件開發端判}\begin{cases}\text{相關} & \texttt{+ goal: 追加 \{子目標\}}\to goal{=}\text{舊；子目標},\;\text{額度不重置}\\ \text{不相關} & \texttt{+ goal: 維持}\\ \text{換題} & \texttt{+ goal: 新文字}\to\text{舊 superseded}\end{cases}；\;standing\wedge\texttt{清空}\to\text{只記子目標完成（op=sub-done），本體續行}$$

$$\text{SuggestLaw}: \text{中心送件（session\_views send，src 為中心）自動於末段附 }\texttt{+ 執行目標建議：}\{set,append,none\}\text{（}\texttt{sv\_goal.goal\_suggest\_mark}\to\texttt{goal\_ledger.suggest}\text{）；非中心互送不附；}\;\text{最後判定}=\text{收件開發端}；\;\text{中心 30 分監督可覆核（set-state／standing）}$$

## 四、MonitorMirror＋GoalEndLaw

$$\text{MonitorMirror}: \texttt{monitor.py create／update(state 變)／until 達成／archive／背景程序自行結束（交棒、時點用完、終止條件、次數滿）}\to\texttt{goal\_ledger.py monitor-mirror}\to monitors[]\;(\text{同 id＋ccs 覆寫})；\;\text{每窗一檔仍是執行期正本}$$

$$\text{GoalEndLaw}: state\to\{\text{achieved-unconfirmed, awaiting-decision, closed-incomplete, stopped, confirmed, superseded}\}\Rightarrow\text{同輪收該卡 active 監看（}\texttt{hub-supervise}\text{ 依全中心待監督目標獨立判定；develop}\cup\text{discuss，}\texttt{monitor.py update --state done --done-why goal-\{state\}}）\wedge\text{目標結束前就開著的現任討論端可 }\texttt{discuss-retire}\;(\{\text{achieved-unconfirmed, awaiting-decision, confirmed}\}\to\neg\text{收：等本人確認時要留窗可回；其餘仍須輸出已帶走或已核對})；\;\text{budget-exhausted 不收}$$

∵ 球在使用者時監看只會空響；`acs-idle` 的 DONE 判定本已成立，GoalEndLaw 把它提前到轉態當下｜執 `goal_ledger.end_monitors`＋`sv_discuss_retire.plan`

## 五、CLI（寫入預設乾跑，`--apply` 才寫；原子寫＋flock）

`list [--hub H] [--state S] --json`｜`show {acs}`｜`set-state {acs} {state} --why … [--kind iterate|review] [--source S] --apply`｜`grant {acs} N --why … --apply`｜`confirm {acs} [--force] --apply`｜`prune [--hub H] --apply`｜`sync [--hub H] --apply`｜`standing list|add|rm [--hub H] [--acs A] --apply`｜`suggest {acs} --text …`｜`monitor-mirror …`｜`bind {acs} [--task T] [--goal 文字] [--budget N] [--auto] --apply`｜`link {acs} task:{名}|acs:{名} [--unlink] --apply`｜`sort [--hub H]`｜`archive {acs} --why … --apply`（≡ `set-state closed-incomplete`）｜`check-set {acs} --cmd 指令 [--dir pass|max|min] [--target X] [--file P]… [--no-lock P]… [--timeout 秒] [--why …] --apply`｜`check-run {acs}`（唯讀實跑）。六原子入口＝`goal-ledger` skill。

## 六、GoalCheckLaw（驗收判準：人審 → 機器實跑）

$$\text{GoalCheckLaw}: check=(cmd,\,dir,\,target,\,files,\,timeout)\in entry；\;dir=\begin{cases}pass & \text{離開碼 }0=\text{過（只有過與不過）}\\ max\,|\,min & \text{輸出最後一行 }\texttt{SCORE: 數字}\text{ 對 }target\text{（必附；離開碼須為 }0\text{）}\end{cases}；\;timeout\le200s\;(\text{太久}\to\text{挑能代表成果的子集};\;\text{收工時同步實跑，超過預設 }90s\to\text{develop-close 加長 timeout})；\;cmd\text{ 會進 git 追蹤的帳本}\Rightarrow\neg\text{內嵌金鑰（改用環境變數）}$$

$$\text{SetFirst}: \text{能用指令判定成果的目標}\Rightarrow\texttt{bind}\to\texttt{check-set}\to\text{開工}；\;\text{不能}\to\texttt{check-set --unscorable 理由 --apply}\to\text{由人確認}$$

2026-12-30 00:00 至 2027-01-06 00:00（臺北時間），設定、追加及收結執行目標時，只將評分指令覆蓋情況記入使用者層 `.ai-core/personas/fos/ledgers/closeout-trial.ndjson`。理由可用 `goal_ledger.py show {acs}` 查看。缺指令與理由時仍可收結，已有判準照常實跑。

$$\text{LockLaw}: files=(\text{指令引用的檔}\cup\texttt{--file})\setminus\texttt{--no-lock}\;(\texttt{--no-lock}=\text{指令雖引用、但正是要改的成果，}\neg\text{評分檔}；\;\text{記內容雜湊；沒引用任何檔}\to\text{提示補 }\texttt{--file})；\;\text{第一次誰都可設；已設後 本卡開發端}\to\texttt{refused}，\;\text{本卡討論端／所屬正式中心最新討論端／所屬中心開發端 }\texttt{--why}\text{ 重設}；\;\text{雜湊不符}\to\texttt{changed}：\neg\text{跑}\wedge\neg\text{計分}$$

$$\text{RunLaw}: \text{實跑}\in\{\text{討論端巡檢},\,\text{標達成前}\}\;(\neg\text{採信自報})；\;\text{地點}=\text{本卡保留的施工 worktree（最後提交者）}\succ\text{repo 根（由帳本條目的 repo 決定，}\neg\text{看 cwd；不是 git repo}\to broken）；\;state\in\{ok,\,changed,\,broken,\,queued,\,none\}$$

$$\text{評分資源閘}: load(check)=\begin{cases}\text{宣告} & \texttt{--res light}\,|\,\texttt{--res class=…,mem=6G,vram=15G}\\ \text{沒宣告} & \text{指令與它引用的腳本、本地模組出現重活特徵（起服務、瀏覽器、顯卡、影音、模擬）}\to\text{重（申報整張顯卡）；否則輕；目錄只在跑測試時展開，掃描}\le 2s\text{；碰到上限在 load 註明沒掃完}\end{cases}；\;\text{重}\to\text{先取資源閘租約才開跑，}timeout\text{ 從開跑起算}；\;\text{輕}\to\text{直接跑}；\;\texttt{check-set}\text{ 回傳的 }load\text{ 判錯了}\Rightarrow\text{用 }\texttt{--res}\text{ 改；同一條指令重設沒帶 }\texttt{--res}=\text{沿用；}\texttt{--res auto}=\text{改回自動判定}；\;\text{判為重}\to\texttt{check-set}\text{ 提示收工的 Bash 逾時下限}=timeout+\text{排隊上限}+11s$$

$$queued=\{\text{排不到},\,\text{閘出錯},\,\text{被閘終止或暫停太久}\}=\text{還沒評分}：\neg 0\text{ 分}\wedge\neg\text{通過}\to\begin{cases}\text{收工} & \text{擋「達成」，寫明不是沒過；晚點再收或 }\texttt{GOAL\_CHECK\_QUEUE\_S}\text{ 等久一點}\\ \text{巡檢} & \text{不計停滯，下輪再量}\\ \text{項目驗收} & \text{不寫證據、不改狀態}\end{cases}；\;\text{逾時}\to\text{先請腳本自己收尾 }10s\text{ 再強制結束}$$

一般 T1 與摘要入帳輪都在寫入前驗收一次，落帳時比對預檢快照。目標或判準變動就拒絕清空，保留目標。

$$\text{AchieveGate}: \{\texttt{+ goal: 清空（達成）},\;\texttt{relay-goal --clear},\;\texttt{set-state achieved-unconfirmed}\}\wedge check\ne\varnothing\wedge\neg(state=ok\wedge met)\Rightarrow\text{擋}\to\texttt{+ goal: 維持}\text{ 續做}\,|\,\text{請討論端重設}；\;\{\text{沒設判準},\,\text{常設型目標}\}\to\text{不擋}；\;\text{判準過}\ne\text{使用者確認}\;(\texttt{confirm}\text{ 照舊})$$

$$\text{已知限制}：\text{換新目標文字會一併放下舊判準}\;(\text{舊目標記 superseded，看得到})$$

∵ 人審堆積是瓶頸，能機器判定的不該等人；自己做又自己改考題，分數就失去意義（出處見 cases.ndjson）；評分本身會起整套服務，不排隊就會在紅燈時搶顯存｜執 `goal_check.py`＋`goal_exec.py`＋`sv_goal._achieve_gate`；巡檢如何用分數＝`monitor-contract/references/climb-law.formula.md` 第三節
