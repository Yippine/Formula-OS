---
title: "ClimbLaw／SuperviseSeat：執行目標的爬山判定與監督座位"
persona: fos
created: 2026-12-23
ssot: true（monitor-contract SuperviseLaw 的爬山細則）
status: active
---

# 執行目標爬山機制

> 出處見 `resources/ledgers/cases.ndjson`。程式：`scripts/climb.py`（判定）、`scripts/supervise.py`（巡檢）、sessions-contract `goal_check.py`（驗收判準＝主分數）、`goal_progress.py`（完成項與提交）、`sv_supervise.py`（進場接點）。目標與額度正本見 sessions-contract `references/goal-ledger.formula.md`。

## 一、定義

$$\text{事件行指令的執行座位}=SuperviseSeat（goal\text{-}ledger）$$

$$\text{爬山}\triangleq\text{執行目標（中心帳本 }running\text{）}\times\text{討論端每 30 分巡檢}；\;aux=(\text{TASKLIST 完成數},\,\text{本卡實質 commit 數})$$

$$\text{進展}\iff\begin{cases}check>best & \text{有判準、max／min 型且未達標；只有 }aux\text{ 增加}\to\text{算橫移}\\ \exists i:aux_i>best_i & \text{沒設判準、pass 型（沒有坡度），或已達標（只剩收尾）}\end{cases}；\;check=\text{監督端實跑（GoalCheckLaw，}\neg\text{採信自報）}$$

$$\text{有進展}\ne\text{方向對}：\text{沒有分數可看（沒設判準、pass 型）時，提交再多也可能是無效優化}\Rightarrow\text{每累積 3 次進展由監督端核一次方向（}\texttt{CLIMB\_DIRECTION}\text{）；分數有變好或已達標}\to\text{不核}$$

$$\text{不算進展}：\{\text{多寫 turn},\,\text{多花 token},\,\text{只動帳務檔的 commit},\,\text{他窗 commit},\,\text{跳過（skipped）的項目}\}$$

## 二、SuperviseSeat（誰監督）

$$seat(h)=\begin{cases}\text{正式中心 }h\text{ 最新討論端}\to\texttt{hub-supervise} & \text{有待監督目標}\\ \emptyset & \text{其餘}\end{cases}；\;\text{最新}=\texttt{discuss\_last}\succ\texttt{discuss\_ccs}\text{ 末位}；\;|\{\text{活監督}\}_h|\le1；\;\text{一般卡、臨時中心、開發端}\neg\text{掛、繼承或重掛目標監督}$$

$$scope(h)=\{c\in\text{中心 }h\text{ 目標帳本}\mid state(c)\in\{running,budget\text{-}exhausted\}\wedge\neg\text{封存或結案}(c)\}；\;\text{卡端監看不影響範圍}；\;\text{待監督目標}=scope(h)\setminus\{\text{到期或爬山失效的卡}\}$$

$$\text{掛上}：\text{正式中心最新討論端 }\texttt{discuss-enter}\to supervise.register\;\text{照抄}；\;\text{目標在進場後才設}\vee\text{監督意外結束}\to\text{h7 ⟪監督⟫ 提示（每窗 30 分查一次）}；\;\text{換窗}\to monitors.inherit\;\texttt{--takeover}；\;\text{設目標時未確認中心最新討論端在線}\to\texttt{hint}\text{ 提醒開啟中心討論端}$$

$$\text{省 token}：\texttt{monitor.py --gate}\;\text{先跑腳本，exit 0 才叫醒模型}；\;\text{叫醒}\iff\text{爬山事件}\vee\text{額度通報尚未確認}\vee(\text{開發端不在線（末輪已逾 10 分）第 1 次起每隔一次}\vee warn\text{ 連 2 次起每隔一次})\wedge\text{爬山未失效／到期}$$

$$\text{三個連續次數分開數}：warn\_streak\,(\text{叫醒})\perp off\_streak\,(\text{不在線叫醒})\perp stop\_streak\,(\text{停窗門檻，只算停得了的警告})；\;\because\text{不在線沒有窗可停，但不能因此叫不醒人}$$

$$\text{HostLine}：\text{只有中心的事件後面附一行 }\texttt{SUPERVISE\_HOST}\text{（額度＝statusline-sync quota\_guard.py status；硬體＝self-management-contract resgate.py status；讀不到寫無資料）}；\;\text{一般卡不查額度}；\;\text{續開次數用完}\to\text{開發端自決（SelfExtendLaw），判停才回報中心開發端}$$

巡檢把待送事件、`SUPERVISE_ID` 與計數寫在同一份卡狀態。監看程序輸出 `WAKE` 並完成 flush 後才確認該編號。逾時、中斷或換窗後，尚未確認的事件沿用原編號補送，接收端可據此去重。直接執行巡檢時以成功輸出為確認。最後一張執行中的卡到期或失效，也要先確認終止事件，`--idle` 才收監看。

## 三、ClimbLaw（狀態機；只有巡檢計數，間隔 ≥ 20 分）

先依 sessions-contract 的回合保護核對開發端。working 或 busy 在期限內、狀態未知時只記原因，跳過本次計數、到期通報及舊事件，不因零逐字稿觸發催辦。思考期限屆滿後依原門檻處理。

| 連續無進展 | 事件 | 監督端動作 |
|---|---|---|
| 2 次、開發端沒動作 | `CLIMB_WAKE` | 喚醒開發端接續目標 |
| 2 次、逐字稿近期有動作且通過回合保護 | `CLIMB_NUDGE` | 要求寫出試過什麼、下一步換哪種做法 |
| 3 次 | `CLIMB_RESTART` | 要求 `/session-next`；新窗從最佳提交起跑（沒設判準＝最後一次提交），交接附已失敗做法、不重走 |
| 重啟 2 次後又 3 次 | `CLIMB_FAILED` | 核證據後 `set-state … stopped`；推播開發端停手、提交收尾、不再續開；目標停轉後監督會自己結束 → 另掛一次性監看（`monitor.py create recheck-{acs} --every 15m --count 1 --goal …`）複查，仍在跑 → 請中心開發端退役該窗；回報使用者，不再喚醒 |
| 過截止時間 | `CLIMB_EXPIRED` | 回報使用者現況，結束監督 |
| （有進展但沒有分數）累積 3 次 | `CLIMB_DIRECTION` | 對照目標原文看最近提交與 T1：方向對 → 不出聲，能打分就補 `check-set --why`；做偏或反覆改同一處 → 指出偏在哪、回到哪一項，推播開頭標「方向指正 k」（k 由 turns/ 已有次數＋1，換窗不歸零）；已有 2 次指正仍偏 → `set-state … stopped` |

| 驗收判準（有設才有；同一狀況只報一次，當次不計停滯） | 事件 | 監督端動作 |
|---|---|---|
| 評分檔與鎖定時不同 | `CLIMB_TAMPERED` | 看改動：放寬考題 → 要求還原；正當更新 → 自己 `check-set --why` 重設 |
| 跑不出結果（逾時、指令失敗、沒有 SCORE） | `CLIMB_CHECK_BROKEN` | 推播開發端先修執行環境；判準寫錯才由監督端重設 |
| 分數比最好的提交差且未達標（工作樹乾淨才算；回到最佳前只報一次，同一提交也只報一次，之後照計停滯；pass 型的修復提交仍算進展） | `CLIMB_REGRESS` | 推播開發端先查原因，修不回來就退回最佳提交、換做法、一次只改一小段；只提醒，不自動退回 |
| 達標（同一判準只報一次） | `CLIMB_MET` | 推播開發端做完剩餘項目，T1 寫 `+ goal: 清空（達成）` |

$$\text{不計停滯}：\{\text{活背景鏈},\,\text{子代理 10 分內有寫入},\,\text{用量上限或服務錯誤},\,\text{分數算不出}\}；\;\text{背景工作在跑}\to\text{判準也不跑，等它跑完再量}；\;\text{重活判準排不到資源閘（}queued\text{）}\to\text{還沒評分，不計停滯，連 3 輪排不到}\to\texttt{CLIMB\_QUEUED}\text{（看誰占著閘，}\neg\text{改判準）}；\;\text{一輪判準總時間}>270s\to\text{其餘卡留到下輪先量，同一張連 3 輪量不到}\to\texttt{CLIMB\_CHECK\_BROKEN}；\;\text{橫移}=\text{T1 新增 }\texttt{+ climb: 排除 …｜換做法 …}\;(\text{有新證據、尚無產出})\vee(aux\uparrow\wedge check\text{ 持平})\Rightarrow\text{不計停滯，連續}\le3$$

$$\text{重置}\iff\Delta(\text{目標輪（使用者最新交辦）},\,\text{最近一次加開或由停轉 }running\text{ 的時間（只認變新）})\;(\text{一般卡追加或換題、中心卡自行加開（auto）}\not\Rightarrow\text{重置})；\;deadline=\text{首次監督}+8h\;(\texttt{SUPERVISE\_DEADLINE\_H})，\;\text{存每卡狀態檔}\Rightarrow\text{交棒不延長}$$

$$\text{空窗順延}：t-seen>90m\;(\text{停電、監督斷掉})\wedge deadline>seen+90m\Rightarrow deadline\mathrel{+}=(t-seen-30m)，\;\text{每輪爬山累計}\le24h\;(\text{截止必會到})；\;\text{讀取時即算入，同一段不補兩次}；\;\{expired,failed,\text{帳本非 }running\}\Rightarrow\neg\text{復活}$$

補空窗與額度停住順延都以狀態檔的 `seen`、`last_tick` 中較新的時間為起點，只有一筆時就用該筆。

$$\because\;\text{局部最佳解的三種解法}=\{\text{限次橫移},\,\text{重新開場},\,\text{記住走過的路}\}\leftrightarrow\{\text{橫移}\le3,\,\texttt{CLIMB\_RESTART},\,\text{已失敗清單}\}；\;\text{門檻}=\text{建議值}\;(\text{無文獻直接支持})；\;\neg\text{保證全域最佳}$$

## 四、EvidenceLaw（驗收）

$$\text{驗收條件於設目標時寫定：能用指令判定}\to\texttt{check-set}\text{ 鎖定（sessions-contract GoalCheckLaw），不能}\to\text{人確認}；\;\text{判達成／失效者}=\text{監督端核證據（測試有沒有被改鬆、成果是否屬實）}\ne\text{開發端自評}$$

## 五、ModelWatchLaw（模型降級）

| kind | 對話紀錄的系統事件 | 開發端收工閘（H3-MODEL，同一事件擋一次） | 監督端 |
|---|---|---|---|
| `degraded` | `model_refusal_fallback`、`model_consent_fallback` | 停止新工作 → `/session-next`，T1 寫明降級起點 | `CLIMB_DEGRADED`：確認已交棒 |
| `refused` | `model_refusal_no_fallback`（被拒答、模型沒換） | 同一步不重送；如實寫出並列 ⊢ 待裁，先做其他項目 | `CLIMB_DEGRADED`：告訴使用者卡在哪一步 |
| `transient` | `model_fallback`（過載，只換當輪）、子代理內的換模型 | 這段產出重新核對後才算數，不交棒 | 不叫醒 |

$$\text{使用者自己 }\texttt{/model}\text{ 切換}\Rightarrow ok\;(\text{沒有系統事件})；\;\text{新窗進場}：\texttt{develop-enter}\to model\_watch\{model,\,since,\,still\_degraded\}\Rightarrow\text{先複查降級起點之後本卡的 commit，再接新工作}$$

$$streak=\text{最近連續降級的開發窗數}；\;streak\ge2\Rightarrow\neg\text{續開}\wedge\texttt{awaiting-decision}\wedge\text{如實告訴使用者}；\;\neg\text{改寫用字以避開安全過濾}\;(\text{交辦只求如實、清楚})$$

$$\text{CauseLaw}: \forall e\in\{\text{degraded},\text{refused}\}：\texttt{model\_watch.py review}\;(\text{看觸發前對話})\to\texttt{cause --why 起因 --next 下次作法}；\;\text{執行者}=\text{討論端}\;(\text{開發窗回看}=\text{把觸發內容帶進自己的窗，只給它時間、分類、過去的起因})；\;\text{片段先遮罩金鑰}；\;\texttt{--same}=\text{同窗同分類一併記}；\;\text{看不到被攔下的原文}\to\text{註明推測}；\;\text{作法}\in\{\text{不做該步},\,\text{換成不需要那類內容的步驟},\,\text{交使用者}\}；\;\text{同一安全分類再出現}\to\text{建議自動附上過去的起因（跨卡）}$$

$$\text{StuckLaw}: \text{同窗被拒}\ge2\Rightarrow\text{觸發內容留在對話裡，無關步驟也會被擋}\Rightarrow\texttt{/session-next}\;\text{換新窗只做其他項目}；\;\text{被拒那一步}\to\text{⊢ 待裁}$$

∵ 降級模型的產出不算目標成果；不查起因就會一再踩到同一處｜執 `scripts/model_watch.py`＋`hooks/stop_model_watch.py`＋`supervise.model_line`＋`sv_supervise.model_enter`
