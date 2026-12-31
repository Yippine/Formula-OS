---
name: workflow-role-goal
description: "Workflow 角色：達標（做到目標達成為止）。開工前綁執行目標＋續開次數、能打分先設驗收判準→每段只改一小段跑 iterate→量分數→變差就退→達標清空；討論端監督方向。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, workflow-role-iterate, sessions-contract, monitor-contract]
related: [task-run, workflow-role-iterate, workflow-role-review, workflow-role-complete, workflow-role-refine, goal-ledger, session-next]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] [--budget N] [--check \"指令\"] [--dir pass|max|min] [--target X] \"要達成的目標\""
persona: fos
scope: core
---
# Workflow Role: Goal（達標＝做到目標達成為止）
## 定義
$$\text{Name}=\texttt{goal}\mid\text{達標}；\;\text{Goal}(G)=\text{Bind}(G,N)\to\text{Check}\to\big(\text{Pick}_{一小段}\to\texttt{iterate}\to\text{Measure}\to\{\text{留}\mid\text{退}\}\big)^{*}\to\text{Close}$$

$$\text{人審}=\text{達標後}；\;\text{停}=\text{達標}\vee\text{續開次數用完}\vee\text{監督端判失效}；\;\text{執行目標}=\text{必綁，中心核定 }N；\;\text{與 }\texttt{review}／\texttt{iterate}／\texttt{rsi}\text{ 的邊界、選用、互轉 SSOT}=\texttt{task-run/references/composition-grammar.formula.md}\text{ ModeLaw}$$

> 根因、改定義、套用過去現在未來的做法全在 `workflow-role-iterate`，本 role 只加「外圈」。目標與額度 SSOT＝`sessions-contract/references/goal-ledger.formula.md`；監督與停滯判定 SSOT＝`monitor-contract/references/climb-law.formula.md`。出處見 `resources/ledgers/cases.ndjson`。
## 規則
$$R_1:\;\text{選定 goal（顯式，或自選且過 AutoBind，此時 bind 加 --auto）且有 ACS 時限現任開發端，開工前必 }\texttt{bind --goal G --budget N}：N=\text{中心開發端核定續開次數（新目標可先初估，不受預設 5 次限制）}；\;\text{一般卡最後一窗未達標}\to\text{停止續開、通報中心決定是否追加，不必問使用者}；\;\text{中心卡依 SelfExtendLaw}；\;\text{已有目標}\to\text{追加、額度不重置}；\;\because\text{沒有上限的續開會空轉}；\;\text{執 }\texttt{goal\_atoms.bind}\text{（新設沒給 N 即報錯）}$$

$$R_2（\text{有 ACS 的開發端；開工前分兩層驗收}）:\;\text{整張卡}=\begin{cases}\text{沿用} & \text{已有判準}\\\texttt{goal\_ledger.py check-set \{acs\} --cmd "指令" --apply} & \text{能打分}\\\texttt{check-set \{acs\} --unscorable "理由" --apply} & \text{否則（}\neg\text{覆蓋已鎖判準）}\end{cases}；\;\text{每個 item}\to\text{iterate ItemAcceptLaw（整卡無法打分仍逐項判）}；\;\neg\text{湊必過指令}；\;\because\text{判準事後補＝照成果出考題}；\;\text{執 }\texttt{goal\_check.py}\oplus\text{ItemAcceptGate（只查已設者）}\oplus\text{自律}$$

$$R_3:\;\text{一段}=\text{一個 item 或一個缺口}=\text{至少一個提交}；\;\text{判準變差}\to\text{先查原因，修不回來就用新提交還原到最佳點，換做法}；\;\neg\text{同一做法重試第 3 次}；\;\because\text{一次改一小段才知道分數是誰造成的}；\;\text{執 }\texttt{climb.py}\text{（}\texttt{CLIMB\_REGRESS}\text{）}\oplus\text{自律}$$

$$R_4:\;\text{開發端只管做到，}\neg\text{自評方向}：\text{方向、停滯、失效由討論端監督判}；\;\text{收到指正}\to\text{先回應再續做}；\;\text{收到停手}\to\text{提交收尾、不續開}；\;\because\text{自己打分會高估}；\;\text{執 }\texttt{supervise.py}$$

$$R_5:\;\text{全程不卡人審（同 iterate AutoIterateLaw）}；\;\text{不可逆}\vee\text{對外送出}\vee\text{原話互斥}\to\text{只拆該子項待裁，其餘續做}；\;\because\text{目標不該為一個子項停住}；\;\text{自律}$$
## 架構
| 元件 | 位置 | 關係 |
|---|---|---|
| 外圈（綁定、額度、判準） | `goal-ledger` skill → `sessions-contract/scripts/goal_ledger.py` | `bind`、`check-set`、`check-run` |
| 內圈（一段怎麼做） | `workflow-role-iterate` | 每段呼叫一次；要先審方案的子項改走 `workflow-role-review` |
| 監督 | `monitor-contract/scripts/{supervise,climb}.py` | 討論端每 30 分；有時限、換窗交接、失效即停 |
| 換窗 | `session-next` | 扣一次額度，新窗從最後提交續做 |
## 流程
```python
(-t T): task-read({T})
  -> Frame(目標原話 > G; 缺口 > TASKLIST items;
       開工前拆分: 每個執行項寫一個可驗結果、預估工具呼叫量、必要依賴、交接產物;
       預估單段超過 StageCapLaw（ai-core-contract/references/model-fit.formula.md）門檻
       -> 先拆本次要做的項 -> tasklist_io.py add 登記 -> 待選)
  -> 有 ACS 時由現任開發端綁一次（task-run 已綁則沿用，無 ACS 略過卡端綁定及判準）
     goal_ledger.bind({acs}, --task T, --goal "$G", --budget N, --budget-why 理由, --apply)
     # 目標原話 G 作單一參數，無新原話才省略 --goal。已有目標只追加差額，不重設次數
     # 成功且結果為 set／appended／kept 才續行，refused 依 why 停下
  -> (已有判準 ? 沿用 : goal_ledger.check-set({acs}, --cmd 指令 [--dir, --target] | --unscorable 理由, --apply))
  -> *(Pick(離目標最近的一個缺口)
       -> ItemAcceptLaw(確認該項驗收方式已登記)
       -> workflow-role-iterate(該缺口)                       # 只這一段
       -> Commit
       -> Measure(check-run | 完成條件)
       -> (變差 ? 查因 | 還原到最佳提交＋T1「+ climb: 換做法 …」 : 記進度),
       until: 達標 | 一般卡次數用完 | 中心卡自決停下 | 監督端停手)                    # 達用量門檻 → session-next，新窗接同一圈
  -> item_check.py evidence({acs})                          # 只處理 pending；passed 沿用既有證據
  -> workflow-role-complete(G 對照成果)[sub]
  -> (達標 ? T1「+ goal: 清空（達成）」 : 如實回報差距)＋📣 通知
```

$$\text{無 ACS（單窗 AdHoc）}\Rightarrow\neg\text{帳本、}\neg\text{監督、}\neg\text{續開}：\text{本窗內跑同一圈，到用量門檻就停並回報差多少}；\;\text{討論端}\Rightarrow\neg\text{執行，轉交開發端}$$

$$\text{未達標就停}\Rightarrow\text{如實寫}：\{\text{做到哪},\,\text{差多少},\,\text{試過哪些做法},\,\text{建議加開或收掉}\}；\;\neg\text{寫成達成}；\;\text{建議}=\text{就這個目標二選一並附理由（收到停手也要寫，是否追加由中心開發端決定）}，\neg\text{只列下次可試的做法或只寫等指示}$$

```bash
/task-run -t my-task -w goal --budget 5 "全部測試通過且無略過"
/task-run -w goal --budget 3 --check "python3 score.py" --dir max --target 90 "把稽核分數拉到 90"
```

## Output Spec

各段照 iterate 的 Output Spec；外圈只寫 TASKLIST 狀態與 T1 的 `+ goal:`、`+ climb:` 行，不另寫報告。

$$\text{done}\Leftarrow(check=\varnothing\vee met)\wedge\texttt{evidence}.pending\text{ 逐項處理完}\wedge\text{complete}(G)\text{ 無高槓桿缺口}\wedge\texttt{+ goal: 清空（達成）}\wedge\text{📣 通知已出}$$

$$\delta(\text{workflow-role-goal})=\text{Bind}(G,N\text{ 由中心核定})\to\text{Check}(\text{能打分才設，鎖定})\to(\text{一小段 }\texttt{iterate}\to\text{提交}\to\text{量}\to\text{變差即退})^{*}\to\text{Close}(\text{達標清空}\mid\text{如實回報差距})；\;\text{方向由討論端監督，開發端不自評}$$
