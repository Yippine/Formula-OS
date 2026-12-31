---
name: monitor-contract
persona: fos
description: "monitor 實體憲法：本窗喚醒監看（時間＋目標旗標）。Auto-loaded by monitor-*。"
compatibility: "Claude Code only"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [monitor-create, monitor-update]
references: [ai-core-contract, skills-contract, schedule-contract]
related: [monitor-archive, monitor-link, monitor-read, monitor-sort]
type: contract
context-cost: light
scope: core
---

# Monitor Contract（Entity-Level Constitutional Law）

## 定義
$$\text{entity}_{monitor} \triangleq \text{「本窗在場時，到點把本窗叫醒去做某件事」的宣告}；\;\text{判準：窗關了就不必再跑}$$
## 規則
> 來源：使用者回饋。

$$\text{EntityLaw}: monitor \ne schedule；\;\begin{cases}schedule & \text{無人在場也要跑（OS 排程，跨重開機，登記簿進 git）} \\ monitor & \text{本窗活著才有意義（叫醒本窗 Claude，窗死即止，登記簿在 }\texttt{\textasciitilde/.claude/state/monitor/\{ccs\}.json}\text{，不進 git）}\end{cases}$$

$$\text{Six}: \{create,\,read,\,update,\,archive,\,link,\,sort\}；\;on/off \equiv \texttt{update --state active|paused}（\text{狀態轉移，不另立原子}）；\;archive \ne delete（\text{移入 }\texttt{archived/\{ccs\}.json}）$$

$$\text{Schema} = \{name\;(\text{窗內唯一，英數 }\_.\text{-}),\;goal,\;kind\in\{every,at\},\;every\_s \mid at[],\;count,\;until,\;owner\{acs,role\},\;state\in\{active,paused,done,archived\},\;done\_why,\;handoff\_to,\;links[],\;task\_id,\;pid,\;fires,\;last\_fire\}$$

$$\text{LedgerLaw}: \text{登記簿}＝\text{監看帳本}（\text{擴充既有，不另立帳本 skill}）；\;\text{卡級視圖}＝\bigcup_{ccs}\{e \mid e.owner.acs{=}acs\}\;(\texttt{sort --acs}／\texttt{inherit})；\;\text{一筆}＝\text{目標}(goal)\oplus\text{終點}(until\mid count)\oplus\text{所屬}(owner)\oplus\text{結局}(done\_why,\,handoff\_to)$$

$$\text{HubMirrorLaw}: \texttt{create／update／until／archive}\to\text{鏡像到中心帳本 monitors[]（goal\_ledger.py monitor-mirror）}；\;\text{每窗一檔＝執行期正本}；\;\text{無中心}\to\texttt{hub\_ledger: none}$$

### ToolLaw（時間旗標 → 用哪個工具）
$$\text{Launch}(e) = \begin{cases}
kind{=}every \wedge every \le 25\,m & \to \texttt{Monitor}(\text{loop：每次到點一行 WAKE；29 分印 REARM 退出}) \\
kind{=}every \wedge every > 25\,m & \to \texttt{Bash run\_in\_background}(\text{sleep：睡到點印 WAKE 退出，一次一喚醒}) \\
kind{=}at & \to \texttt{Bash run\_in\_background}(\text{同上；準點、無 30 分上限})
\end{cases}$$

$$\text{CronLaw}: \neg\texttt{CronCreate}\;\text{作為預設}：\text{只在本窗閒置時觸發、重複排程可晚到週期一半（上限 30 分）、只活在本 session，且 KC 把 Cron 設 ask，背景窗會卡確認框（記憶 261110）}$$

$$\text{RebootLaw}: \text{重開機}\Rightarrow\text{監看程序全滅、不會自己回來}\to\text{系統定時器（statusline-sync }\texttt{quota\_wake.py tick}\text{）比對開機代號，開機 5 分後查一次 }\texttt{boot\_rehang.py}\text{；有斷掉且還沒到期者才叫中心一次}\to\text{各窗自己 }\texttt{update \{name\} --rearm}\text{（換過窗走 inherit）}$$

$$\text{MultiLaw}: \text{一窗可同時掛多支（各自 task id）}；\;\text{選定一律用名稱}；\;\text{停止}=\texttt{update --state paused}\;\vee\;\texttt{archive}\;\to\;\text{程序 ≤5 s 讀登記簿自退}（\text{不依賴 TaskStop}）；\;\text{要立刻收}\to\text{對回傳 }stop\_task\_id\text{ 呼叫 TaskStop}$$

### WakeLaw（被叫醒之後）
$$\texttt{WAKE \{name\} \#n HH:MM:SS｜目標：\{goal\}｜連結：\{links\}｜下次 …} \to \text{照 goal 做事（連結＝脈絡入口）}；\;\texttt{REARM \{name\}} \to \texttt{update \{name\} --rearm} \to \text{依 launch 重掛} \to \texttt{update --task-id}；\;\texttt{DONE}／\texttt{OFF} \to \text{不重掛}$$

### UntilLaw（何時停）
$$\text{Until}: kind{=}every \Rightarrow until \vee count\;(\text{缺則 create 拒})；\;until\in\{\texttt{acs-idle:\{卡,…\}}\;(\text{各卡最新交辦之後已有開發端 ai 輪}\wedge\neg\text{活背景鏈}＝\text{球在使用者}),\;\texttt{cmd:\{判定指令\}}\;(\text{exit 0})\}；\;\text{每次叫醒前先判}\to\text{達成}\Rightarrow\texttt{DONE}\text{（通知使用者一次、不重掛，}\texttt{--rearm}\text{ 拒）}$$

$$\text{SelfWatch}: owner.role{=}develop \wedge \texttt{acs-idle}\ni owner.acs \Rightarrow \text{create 拒}；\;\text{Handoff}: owner\text{（session-mode 綁定卡＋角色）不再是本窗}\Rightarrow\text{程序自退 }\texttt{OFF}\text{、}\texttt{--rearm}\text{ 拒}；\;\text{手寫巡查}\to\text{h44 PatrolGate 擋，改走 monitor-create}$$

### SeatLaw（換窗與雙端）
$$\text{OneSeat}: \forall (acs,role)\;|\{e: live(e)\}| \le 1\;\text{跨窗（本窗內多支不管）}；\;\text{他窗已有活監看}\Rightarrow\text{create 拒}\;\vee\;\texttt{--takeover}（\text{限現任窗：develop\_ccs}\vee\text{discuss\_last（缺時取 discuss\_ccs 末位）；本窗那筆寫入成功後才結束舊窗}）；\;live(e)\equiv state{=}active\wedge(\text{程序在跑且啟動時刻＝登記時的 }pid\_start\text{（重開機後編號會被別的程式拿走）}\vee(pid{=}\emptyset\wedge\text{建立}\le120\,s))$$

$$\text{Inherit}: \texttt{develop-enter}／\texttt{discuss-enter} \to \texttt{inherit --acs --role} \to monitors.inherit[].recreate\;(\text{照抄 create … --takeover}) \to \text{現任窗同輪按名稱重掛，僅交接同名一般監看，失敗下次進場補接} \to \text{舊窗那筆 }state{=}done,\,handoff\_to{=}\text{新窗}\;(\text{接手後逾程序寬限仍未啟動，下次進場再列；舊程序 ≤5 s 讀登記簿自退；未接手前舊窗先偵測交棒則 ≈60 s 自退並標 }handed\_at\text{，6 h 內仍可繼承，終止條件未到則延到 72 h、同名已重掛即失效；監督類另有同名活筆時舊窗 }\texttt{--rearm}／\texttt{--state active}\text{ 拒})；\;\text{多討論端}\Rightarrow\text{只由最新討論端持有}$$

$$\text{Peer}: role_1\ne role_2 \Rightarrow \text{並存}（\text{開發端等渲染}\perp\text{討論端盯開發端}）；\;\text{create 回 }peers[]\text{（同卡他角色活監看，讓本端察覺）}；\;norm(until_1){=}norm(until_2)\;(\text{acs-idle 卡名去空白排序}) \Rightarrow \text{create 拒（目標相同只留一個）}$$

$$\text{OldDev}: \text{一卡一開發端}——\text{已被接手／交棒的舊開發端窗掛 Monitor 或 Bash 背景}\to\text{h35 擋}；\;\text{使用者在舊窗下指令}\to\text{不開例外，h35 訊息附 }\texttt{session\_views.py send}\text{ 把原話轉新開發端}$$

$$\text{ChainBoundary}: \text{盯背景鏈 log（渲染／重渲）走 }\texttt{chain\_guard.py follow --id}\text{（事件驅動、非週期，不經 monitor-create）}；\;\text{終點同 UntilLaw}=\text{鏈 ended｜佇列跑完（收尾事件）｜閒置}\Rightarrow\text{follow 自行結束}\wedge\text{chain\_guard 收掉殘留 tail}\wedge\text{h44 R3b 擋重掛}\wedge\text{H3-CHAIN 不要求}；\;\text{閒置鏈}\notin\texttt{acs-idle}\text{ 的「活背景鏈」}；\;monitor\text{ 實體只管「定時叫醒做事」，可用 }\texttt{link chain:\{label\}}\text{ 掛鉤脈絡}；\;\text{SSOT}=\texttt{sessions-contract/references/chain-owner.formula.md}\text{ UntilLaw}$$

$$\text{QuotaPause}: \text{額度臨時帳本登記停住的卡（}\texttt{quota-mode}\text{ 的 }pause{:}\{卡\}\text{，到門檻或中心手動停；SSOT＝statusline-sync QuotaGuardLaw）}\wedge now<until\Rightarrow\text{supervise 判 }ok\text{、不催、不計爬山；RelayStallWatch 不派急件}；\;\text{過 }until\text{ 自動恢復監督}$$

### SuperviseLaw（正式中心最新討論端監督執行目標；爬山判定 SSOT＝`references/climb-law.formula.md`；出處見 resources/ledgers/cases.ndjson）

$$\text{定義}: supervise \triangleq \text{正式中心最新討論端每 30 分讀該中心目標帳本（}\texttt{hub-monitor-\{hub\}.json}\text{，goal\_ledger 寫、本包只讀）}\;state\in\{running,\,budget\text{-}exhausted\}\;\text{的每卡} \to \text{訊號} \to verdict\in\{ok,\,hint,\,warn\}\;(+\,stop\text{-}candidate\;\text{只標記})；\;\text{巡檢先套用 sessions-contract 回合保護，執行中未逾限或狀態未知只記原因，不催、不計次、不列停窗候選}$$

$$\text{Signals}: \{\text{末則開發輪距今}\;(\ge 15\,m\to hint,\;\ge 30\,m\to warn),\;develop\_ccs\;\text{在線}\;(\text{pid 檔＋啟動時刻；}running\wedge\neg\text{在線}\to warn\text{，第 1 次就叫醒}),\;\text{自我無作為}\;(\text{末輪 }⊢\text{ 全是待裁}\wedge running\to warn),\;\text{RELAY 額度}\;(estimate{+}granted{-}used\le1\wedge running\to hint),\;\text{重複監看}\;(\text{同卡同角色跨窗 }>1\to warn),\;\text{過期監看}\;(\to hint)\}；\;\text{另掃：中心卡討論端舊制 }\texttt{acs-idle}\text{ 監看}\to hint\;(\text{已由 hub-supervise 取代})$$

$$\text{規則}: \text{正式中心最新討論端進場}\wedge\text{有待監督目標} \to \texttt{discuss-enter}\text{ 要求同輪照 }supervise.register\text{ 掛監督}\;(\texttt{hub-supervise}\text{ 涵蓋該中心全部有效目標卡}；\texttt{--every 30m --gate}\text{ 平常靜默}；until{=}\text{無要監督的卡／到期／爬山失效})；\;\text{一般卡、臨時中心、開發端均不掛}；\;\text{預設路徑只提示／警告}；\;\text{stop-candidate}\to\text{事件行附 }\texttt{--stop \{卡\}}\;(\text{StopSwitchLaw：預設開，出 B 計畫＝最後警告＋要求交棒、}\neg\text{kill；FOS 人格帳本 }\texttt{session.json supervise\_stop=off}\to\text{拒 exit 3})；\;\texttt{--reap-stale --apply}\;\text{只收程序已死逾 }\max(2\,every,1\,h)\vee\text{終止條件已達}；\;∵\;\text{帶目標的開發端卡待裁卻不動、舊窗重複監看、過期監看都是無人看見的空轉}；\;\text{執行者}=\texttt{supervise.py}\oplus\texttt{climb.py}\oplus\texttt{sv\_supervise.py}\oplus\text{h7 ⟪監督⟫}\oplus\text{h44（monitor.py 放行）}$$

$$\text{ExitLaw（續開雙重保險，結論）}: \texttt{inherit}\to\texttt{create --takeover}\;\text{結束舊筆}\;\oplus\;\text{舊窗迴圈 ≈60 s 偵測交棒自退（HandoffLaw）}\;\oplus\;\text{h35 擋舊開發端再掛}；\;\neg\text{要求舊窗自己收}；\;\text{CoverLaw}: covering(e)\equiv live(e)\vee\text{叫醒後}\le10\,m；\;\text{正式中心最新討論端}\wedge\neg covering(e)\wedge\text{有待監督目標}\Rightarrow\text{進場或 h7 提示補掛}；\;\text{本中心無待監督目標才收工}；\;∵\;\text{窗退出時背景程序多隨窗結束，倖存者由 HandoffLaw 自退；殘留 active 筆由 takeover 或 }\texttt{--reap-stale}\text{ 收帳；雙重關閉無害（handoff\_rows 只動 active／orphaned 筆，冪等）}$$

```bash
S="${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/supervise.py"
python3 "$S" --hub {hub} [--json|--events] [--hub-acs {中心卡}]   # 一次巡檢；--events＝SUPERVISE_WARN｜HINT｜OK｜IDLE_END 行
python3 "$S" --hub {hub} --reap-stale [--apply]                  # 收確定過期監看（預設預覽）
python3 "$S" --hub {hub} --idle --seat discuss      # 終止判定（monitor until cmd: 用）
python3 "$S" --hub {hub} --gate                    # 計一次巡檢：有狀況 exit 0 才叫醒
python3 "$S" --hub {hub} --enter --acs {正式中心卡} --ccs {本窗}  # 進場：need／register／via=inherit
python3 "$S" --hub {hub} --stop {卡}                              # 停窗計畫（預設開；--stop-switch off|on --apply 切換）；設計＝references/supervise-stop-threshold.formula.md
```

## 架構
### 腳本
```bash
M="${CLAUDE_SKILL_DIR}/../monitor-contract/scripts/monitor.py"
python3 "$M" create {name} --every 10m|--at 05:30[,07:00] --goal "{叫醒後做什麼}" [--until acs-idle:{卡,…}|cmd:{指令}] [--count N] [--link acs:{id}]
python3 "$M" until {name}
python3 "$M" read {name}
python3 "$M" update {name} [--state active|paused|done] [--done-why …] [--goal …] [--every …|--at …] [--count N] [--task-id ID] [--rearm]
python3 "$M" archive {name}|--all
python3 "$M" link {name} acs:{id} task:{id} chain:{label} file:{path} schedule:{slug} [--unlink]
python3 "$M" sort [--by next|name|created|fires] [--state S] [--all-windows] [--archived] [--acs {卡}]
python3 "$M" create … --takeover          # 新窗接手同卡同角色舊窗監看
python3 "$M" inherit --acs {卡} --role develop|discuss   # 進場用；develop-enter／discuss-enter 自動呼叫
```

| 元件 | 位置 | 關係 |
|---|---|---|
| 登記簿（帳本） | `~/.claude/state/monitor/{ccs}.json`、`archived/` | 每窗一檔；卡級視圖靠 owner 欄跨窗聚合 |
| 進場交接 | `sessions-contract/scripts/sv_develop.py` `monitor_enter`（discuss-enter 共用） | 輸出 `monitors{inherit,peers}`＋next 首句 |
| 擋點 | h44 PatrolGate（手寫巡查）、h35（舊開發端 Monitor／背景）、create 內 OneSeat／Peer／SelfWatch／UntilLaw | 機械擋 |

> 輸出皆 JSON；`launch` 非空＝照其 `tool`／`command`／`description`／`timeout_ms`（或 `run_in_background:true`）呼叫工具，拿到 task id 後 `update --task-id`。單測：`tests/test_monitor.py`（暫存登記簿 `MONITOR_STATE_DIR`，秒級）。
## 流程
$$\delta(\text{monitor-contract}) = \text{EntityLaw}(\text{窗內喚醒}\ne\text{OS 排程}) \oplus \text{Six}(on/off\subset update) \oplus \text{ToolLaw}(\le 25m\to\text{Monitor}；else\to\text{Bash 背景}) \oplus \text{CronLaw}(\neg\text{預設}) \oplus \text{MultiLaw}(\text{名稱選定，登記簿自退}) \oplus \text{WakeLaw}(\text{WAKE→做 goal；REARM→重掛}) \oplus \text{UntilLaw}(\text{週期必帶終點；達成→DONE；交棒→OFF；開發端}\neg\text{看自己}) \oplus \text{SeatLaw}(\text{每卡每角色一個；inherit→--takeover；他角色並存、同終點拒；h35 擋舊開發端})$$
