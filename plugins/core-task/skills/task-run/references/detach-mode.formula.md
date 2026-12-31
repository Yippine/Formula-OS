---
source: workflow-role-orchestrator（已封存並併入 task-run）
topic: task-run --detach 執行模式細則
---

# --detach 執行模式細則（SSOT；task-run Step 2 以 StrongRef 引用）

$$\texttt{--detach} = \text{DispatchPolicy（派給誰）} \times \text{三取二（[sub] 選型）} \times \text{YieldLaw（派完即讓）} \times \text{AcceptanceLaw（驗收信產物）} \times \text{MainVerdictLaw（裁決不可委派）}；\;\text{選角}=\text{AutoSelect（非本檔）}$$

## 一、DispatchPolicy（三分法派工）

$$\text{dispatch}(t) = \begin{cases}
\text{main 直做} & \text{短任務}（<\sim2\text{min}）\vee \text{需 main 判斷}（\text{架構裁決/規格取捨/使用者互動/記帳}） \\
\text{background [sub]} & \text{長任務} \wedge \text{機械執行} \wedge \text{規格已定}（\text{委派 overhead} < \text{本體}） \\
\text{執行委派} + \text{判定留 main} & \text{驗收類}（\text{跑測試/覆核委派；信不信由 main 讀產物裁定}）
\end{cases}$$

$$\text{派工 prompt}：\text{只轉達使用者原話旗標，禁覆寫 skill 預設模式（ai-core-contract §十 AuthorityOrderLaw）}$$

$$\text{MemoryFirstLine（試用）}: \text{[sub] 產出成品（文件、文案、程式、設定、圖影音）}\Rightarrow prompt \ni \text{「動手前先查記憶裡有沒有相關規則（含歸檔索引）」}；\;\text{純查找／機械搬運}\to\text{免}；\;∵\;\text{實測違規多半是沒去查：加這句後查記憶 11/24}\to\text{21/24}；\;\text{自律}$$

## 二、三取二定律（[sub] 選型）

$$\text{yield} \perp \text{ModelTier} \perp \text{context 繼承}\;\text{三者只能取二}:$$

$$\text{subtype} = \begin{cases}
\texttt{fork} & \text{yield} + \text{context 繼承}；\text{模型恆繼承 main（無法分級，成本高）} \\
\texttt{gp-async} & \text{yield} + \text{ModelTier}；\text{代價} = \text{全自包含 prompt（零 context 繼承）} \\
\texttt{sync Agent(model=)} & \text{ModelTier} + \text{context}；\text{犧牲 yield，僅限白名單短依賴}（<30\text{s 內必然消費}）
\end{cases}$$

$$\text{選型}: \text{worker 需大量對話脈絡} \to \texttt{fork}；\text{規格可自包含} \wedge \text{機械掃描/蒐證} \to \texttt{gp-async}(\text{sonnet/haiku 分級，ModelTier SSOT} = \text{workflows-contract §十六})$$

$$\text{ModelChoice＋StageCap}: \forall\,[sub]\;\text{模型}=\text{模型帳本類別}（\texttt{ai-core-contract/scripts/model\_choice.py show}；\text{預設 sonnet，opus 只給 arch／synthesis／aesthetic／security／fos-law／hard-impl}）；\;\text{單一子代理預估}>60\text{ 次工具呼叫}\vee>150k\text{ 上下文}\to\text{派工前拆段，每段產出落檔、下一段讀檔接續}（\text{SSOT}=\texttt{model-fit.formula.md}\;\text{StageCapLaw}）$$

$$\text{ExtNode}: \texttt{model\_choice.py pick \{類別\}}\text{ 回外家}\;\vee\;\text{使用者點名外家}\to\texttt{agy\_delegate.py --bg [--provider codex] [--mode edit 限 worktree] --model … --effort …}\;（\text{貼 pick 給的 ModelFit 行}）\;\text{代替 Agent [sub]}；\;\text{收回}=\texttt{agy\_delegate.py result JOB}\to\text{main 驗收（edit 必 git diff；節點有驗收指令或執行目標有評分指令}\to\text{main 自己重跑，}\neg\text{採信外包自報）}；\;\neg\text{直接 }\texttt{codex exec}（\because\text{沒有機敏遮罩與隔離}）；\;\text{失敗或額度見底}\to\texttt{pick --avoid \{家\}}\text{ 換下一家}；\;c\in ext.forbidden\to\text{非使用者點名不外包}$$

## 三、YieldLaw（結構性讓出，非 MUST 條文）

$$\text{派工節點} = \text{turn 的結構終端} \Rightarrow \text{派工後只允許狀態回報收尾，禁止同步等待節點} \Rightarrow \text{讓出為結構必然}$$

- 喚醒鏈：worker 完成 → task-notification（原生）+ h2 seam → 喚醒 turn 消費產物；n 路未齊 → 續 yield。
- 讓出期間使用者插話＝主軌，main 即時接住，不以「等 worker」推遲。
- 例外白名單：依賴鏈下一步 <30s 內必然需要該產物 → 允許 sync，須在 def.md 標注理由。

## 四、AcceptanceLaw（產物制驗收，兩層）

$$\text{accept}(r) = \text{Verify}(\underbrace{\text{File-Bus 實檔} \wedge \text{exit code} \wedge \text{行數/欄位 spot-check}}_{\text{地面真相}}) \gg \neg\text{Trust}(\text{worker 敘述轉述})\;\xrightarrow{\text{過}}\;\text{UI 驗收}$$

- 委派不保真為實測常態（計數/行號瑕疵、**結論級誤判**）：產物制不只防「沒做說做了」，還防「做了但結論錯」。
- 覆核可委派（獨立 [sub] 逐 claim CONFIRMED/REFUTED），最終裁定留在 main，且 main 須讀實檔。

## 五、MainVerdictLaw（跨路矛盾裁決 = main 判斷權）

$$\exists\;\text{worker}_i.\text{結論} \times \text{worker}_j.\text{證據}\;\text{矛盾} \to \text{裁決權} \in \text{main（持全路產物視野）}，\textbf{禁止}\text{委派任何單路 [sub] 自裁}$$

- ∵ 單路 [sub] 只有自己的證據面，無跨路視野；裁決＝比對證據等級（第一手 clone ≻ web 轉述 ≻ 敘述）。

## Pipeline DSL 模板

```python
# 派工 turn（結構終端：∥ fan-out 後即收尾）
(-t T):  task-read({T}) -> dispatch-plan(三分法分類 + 三取二選型) ->
         ∥{ {work-i}(自包含 prompt > {T}/agents/{item-id}-{work-i}.md)[sub, {subtype}, {model?}] } -> yield
~(-t T): dispatch-plan -> ∥{ {work-i}(> agents 語意路徑)[sub] } -> yield

# 喚醒 turn（task-notification 驅動，可多輪）
on-wake: read-artifacts({T}/agents/*.md ∪ File-Bus) ->
         ~(all-terminal) -> yield |
         acceptance-review(逐 claim 覆核 > {T}/agents/{item-id}-acceptance.md)[sub] ->
         main-verdict(讀實檔裁定 + 跨路矛盾裁決) -> deliver({T}/references)
```

## PhaseReady Gate

$$\text{PhaseReady}(\text{acceptance}) \Leftrightarrow \forall i:\;\text{work}_i.\text{status} \in \{completed, failed\}；\quad \text{PhaseReady}(\text{main-verdict}) \Leftrightarrow \text{acceptance.status} = completed$$

## Output Spec

```
content output:
  task-based:  .ai-core/tasks/{T}/references/{item-id}_r{nn}_detach-report.formula.md
  ad-hoc:      .ai-core/notes/{domain}/references/{topic}-detach.md
  workers:     .ai-core/tasks/{T}/agents/{item-id}-{work}.md（WriteObligation，agents-contract）

tracking files（由 task-run 管理，role MUST NOT 寫入）:
  .ai-core/tasks/{T}/workflows/{item-id}_{name}.{def.md, log}（name 依 TARGET；AutoSelect 則依前兩節點）
```

## Output Mode / Completion Gate

$$\text{completion\_gate}: \text{main-verdict} = done \wedge \forall\text{worker 產物經實檔核對}；\quad \text{中途 turn 只出狀態回報（yield 紀律），結論恆在最終 turn}$$

## 適用情境

$$\text{Use When}: \begin{cases}
\geq 2\;\text{條獨立長任務可平行} \vee \text{使用者要 main 保持可對話} & \to \texttt{--detach}\text{（升級舉證：並行爭用/長任務佔時/context 隔離 三者之一）} \\
\text{單線深度分析} & \to \text{workflow-role-research（deep），不必 --detach} \\
\text{fan-out} > 4 \vee \text{無 human 消費節點} & \to \text{評估 [wjs]（OrchestrationLaw: role} \prec \text{workflow} \prec \text{[sub]} \prec \text{[wjs]）}
\end{cases}$$

$$\text{ResourceFit（ResourceAdmissionLaw）}: \forall\;\text{派工 prompt} \ni \text{「ResourceFit: heavy|light｜理由」}（\text{與 ModelFit 同型}；heavy＝\text{會跑渲染／TTS／ComfyUI／ffmpeg 編碼／混音／深度／去背／放大}）；\;|\text{在場 heavy}| \leq \texttt{resgate}\;allowed_{heavy}（max_{heavy}\text{ 依設備推導，watch 即時燈號收斂：紅}=0，\text{綠但餘裕}\leq 50\%\Rightarrow\text{減半}）；\;\text{超量}\to\texttt{h31}\;\text{擋（帳上 pre 無 stop、6 h 內計數；RESGATE\_ALLOW=1 逃生）}$$

> 委派重活（含生圖／生影片／ASR／OCR／人聲抽取／放大／3D 與遊戲建置／大型 build／壓縮）前先跑 `resgate.py status`：紅燈排隊（不派）、黃燈降併發、綠燈照派（DelegateGate，見 resgate.formula.md）。

$$\boxed{\text{QueueNoIdleLaw}}: \text{重活排隊}\vee\text{等前一支重活} \to \begin{cases}\text{拆鏈} & \text{不依賴該重活產物的輕步驟（腳本、分鏡、字幕切句、lint、文案、審稿、他片輕階段）立即先做；}\neg\;\texttt{while kill -0 \{重活\}}\text{ 把整條鏈串在一支重活後} \\ \text{閘只放重節點前} & \texttt{resgate.py wait}\;\text{只包在重指令前（CPU 重活加 }\texttt{--cpu N}\text{）；排隊輸出（每 60s 心跳）導到 log，不丟 }\texttt{/dev/null} \\ \text{等待即轉做} & \text{等待中開發端轉做 TASKLIST 其他無依賴 item；}\neg\text{以背景輪詢空等收工} \\ \text{等滿 10 分} & \text{T1 一行：在等什麼重活／resgate 原因／預估結束（ps etime＋進度檔）；超過該類 p95 兩倍視為卡死 → 查因（舊版程式、未限核）而非續等} \end{cases}；\;\text{閒置判定看實際新產出檔時間，}\neg\text{回報文字}；\;\text{影片鏈實作＝}\texttt{videos-contract/scripts/video\_chain.py}\;(\text{ChainDagLaw：輕步驟依賴滿足即跑、重步驟交內建租約、}\texttt{CHAIN\_HEAVY\_ONLY}\text{ 事件提示轉做他項})，\text{他領域多步鏈比照其 DAG 形狀}$$

> 腳本層的 resgate 租約才是主防線（擋得住記憶體）；ResourceFit 只是讓委派端少派，免得 heavy 子代理在閘前排隊空轉、白燒 token。多部影片：輕階段全平行、重階段數量交給 resgate（videos-contract BatchLaw）。

$$\boxed{\text{ChainOwnerLaw}}: \texttt{--detach}\;\text{或任何 nohup／setsid 背景鏈} \Rightarrow \texttt{chain\_guard.py run --acs A --label L --log 檔 -- 指令}（\text{擁有者＝本開發端}）\wedge\text{同輪 Monitor 掛 }\texttt{chain\_guard.py follow --id}（\text{鏈跑完／閒置自行結束，}\neg\text{重掛，UntilLaw}）；\;\text{子代理開的鏈擁有者＝派它的開發端}；\;\text{交棒前鏈未完} \to \text{relay 寫鏈 id，新開發端 develop-enter 自動接手}；\;\text{等待} \Rightarrow \texttt{chain\_guard.py wait --what --check --deadline}（\text{WaitDeadlineLaw，}\neg\text{無期限空等}）\to\text{StrongRef}(\texttt{sessions-contract/references/chain-owner.formula.md})$$

