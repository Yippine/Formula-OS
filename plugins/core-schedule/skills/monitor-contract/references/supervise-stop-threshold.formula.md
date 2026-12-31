---
title: SuperviseStopLaw（中心停窗門檻，預設啟用、可關）
persona: fos
created: 2026-11-30
status: active
source: monitor-contract/resources/ledgers/cases.ndjson（SuperviseStopLaw）
---

# SuperviseStopLaw（實作 `supervise.py --stop`；預設允許，開關在 FOS 人格帳本）
$$\text{StopDefault}: \text{中心開發端}\;\text{巡檢遇}\;stop\text{-}candidate \to \text{事件行附}\;\texttt{--stop \{卡\}}\;\wedge\;\texttt{--stop}\to\text{停窗計畫}(B：\text{最後警告}\oplus\text{要求交棒})\;\text{由中心開發端照做}；\;\texttt{supervise.py}\not\to kill；\;\text{開關}=\text{關}\to exit\,3\wedge\text{回到只提示／警告}；\;\because\;\text{預設允許（原話見 cases）}；\;\text{執行者}=\texttt{supervise.py}\;\text{＋中心開發端}$$
指令：`--stop {卡}`（事件行附帶）→ `protect` 逐項列證據；命中或查不到證據＝exit 4 不停；全過才寫快照並輸出停窗計畫與復原指令（`stop_guard.py`）。

## 一、定義

$$stop\text{-}candidate(c) \triangleq stop\_streak(c) \ge N \wedge \exists\,\text{偏離訊號} \in \text{Criteria} \wedge \neg\text{Protect}(c)；\;N=3\;(\text{前 2 次只警告，第 3 次連續 warn 才停窗＝約 1.5 小時})$$

$$\text{停窗}\triangleq\text{最後警告}\oplus\text{要求該窗 }\texttt{/session-next}\text{ 交棒}\to\text{新開發端窗續做同卡}；\;\text{卡不停工、不殺程序}$$

## 二、判準清單（可測訊號與閾值）

| # | 訊號 | 量法 | 閾值 | 列入停窗？ |
|---|---|---|---|---|
| S1 | 自我無作為 | 末則開發輪 `⊢` 行全是待裁字樣，帳本 `state=running` | 連 2 次巡檢不變（同一輪號） | 是 |
| S2 | 無進度 | 末則開發輪 mtime 距今 | ≥ 30 分且開發端在線（≥ 15 分提示） | 是 |
| S5 | 該收尾沒收 | 卡所屬 repo `git status` 非空且最後改動距今 ≥ 30 分、開發端 ≥ 30 分無新輪 | 命中即警告，警告內容要該窗 `/session-next {卡}` 收尾交棒 | 是 |
| S3 | 跑偏 | 最近 2 則開發輪觸及的檔案與帳本 `goal` 關鍵詞交集為零（由中心開發端人工判，不自動） | 中心判定偏離 1 次即警告（計入 warn 次數） | 是（需中心判定） |
| S4 | 續開額度見底 | `estimate + granted − used` | ≤ 1 仍在跑即提示（含用完、超支） | 否（最後一窗收尾由 relay-mark 通報中心） |
| S5 | 重複監看 | 同卡同角色跨窗活監看 > 1 | 任一次 | 否（直接 reap／暫停監看即可，不停窗） |
| S6 | 開發端不在線 | pid 檔查無 `develop_ccs` | 任一次 | 否（停不了，改派送續開） |

## 三、誤停保護

先套用 sessions-contract 回合保護。未逾限的 working／busy 或狀態未知時只記錄，不發 warn、不累計連續次數、不沿用先前的停窗候選。通過後才檢查下列條件，任一命中就維持警告，不停窗。

$$\text{Protect}(c) = \text{未 commit 改動且 30 分內仍有動作}(git\;status\;\text{非空}\wedge\text{最後改動}<30\,m；\text{閒置未提交改列 S5 警告，不保護}) \vee \text{活背景鏈}(\texttt{chain\_guard}\;phase{=}active) \vee \text{使用者 30 分內在該窗發言}(\text{transcript 末筆 user 輪}) \vee \text{該窗 ctx 交棒中}(\text{handoff 標記}) \vee \text{渲染佇列／TTS 在跑} \vee \text{背景子代理未回報結束}$$

$$\text{Evidence}(p)=\begin{cases}hit & \text{讀不出來}(\text{登記檔、帳本、對話檔、git})\\ p & \text{讀得到}\end{cases}；\;\text{範圍}=\{\text{git}:\text{主目錄}\cup\text{本卡登記的 worktree（查不到歸屬→寫進證據）},\;\text{使用者}:\text{整份對話檔（含插話、選項回答、未送達）},\;\text{鏈}:\text{登記目錄從未建立}\Rightarrow\neg hit\}$$

## 四、停的方式（擇一，rec＝B）

| 方案 | 做法 | 優點 | 風險 |
|---|---|---|---|
| A 真的結束 job | `claude stop {job}`／kill 程序 | 立刻止損 | 中斷半成品、可能毒佇列；違反「背景鏈要有人顧」；無法復原 |
| **B 警告＋交棒（rec）** | SendMessage／session-send 最後警告 → 要求該窗 `session-next` 交棒 → 15 分內未交棒回中心由使用者決定；永不 kill | 可逆、半成品由交棒流程收；與 h35／InheritLaw 對齊 | 不聽話的窗要等使用者 |

## 五、可撤回

$$\text{Snapshot}(\text{停前}) \to \texttt{\textasciitilde/.claude/state/monitor/supervise/\{hub\}-stop-\{卡\}.json} = \{git\;status,\;HEAD,\;\text{末輪號},\;\text{該卡監看登記簿},\;\text{帳本條目}\}；\;\text{恢復}=\texttt{goal\_ledger.py set-state \{key\} running --why … --apply}\;(\text{目標已停才需要}) \oplus \text{派送續開開發端（session-send）} \oplus \text{照快照}\;\texttt{monitor.py create … --takeover}\;\text{重掛}$$

## 六、停窗開關（StopSwitchLaw，預設開）

$$\text{StopSwitchLaw}: enabled = \begin{cases}\text{環境變數 }\texttt{SUPERVISE\_STOP}\text{（臨時覆寫，off／false／0 為關）} & \text{有設}\\ \texttt{\textasciitilde/.ai-core/personas/fos/ledgers/session.json}\;\texttt{supervise\_stop} & \text{有鍵}\\ on & \text{缺鍵（預設）}\end{cases}；\;\text{關／開}=\text{使用者一句話（例「停窗關掉」）}\to\text{AI 跑}\;\texttt{supervise.py --hub H --stop-switch off|on --quote "原話" --source \{turn\} --apply}\;(\text{寫開關值＋}\texttt{supervise\_stop\_log}\text{ 留原話出處，原子寫、保留他鍵})；\;\neg\;\texttt{\textasciitilde/.ai-core/config/supervise-stop.json}\;(\text{261130 廢})；\;∵\;\text{使用者只用自然語言；開關集中在 FOS 人格帳本}$$

> 這個開關是做什麼的：它決定中心開發端能不能對卡住的窗發「最後警告、請交棒」。沒設就是可以；你說一句「停窗關掉」，AI 會把開關設成關，之後中心只提示和警告。你不用開檔、不用寫 JSON。

## 七、巡檢結果與轉述（中心可逐句轉述給使用者）

$$\begin{aligned}
\forall c\in\text{帶執行目標的卡}&：每\,30\,m\text{ 巡一次}\to result(c)\in\{\text{正常},\text{提示},\text{警告}\}\\
\text{警告}(c)&\Leftarrow S6\vee S2_{\ge30m}\vee S1\vee S3_{\text{中心判定 1 次}}\vee S5_{\text{重複監看}}\vee S5_{\text{未提交且}\ge30m\text{無動作}}\;(\text{後者叫該窗 }\texttt{/session-next}\text{ 收尾})\\
\text{提示}(c)&\Leftarrow S2_{\ge15m}\vee S4\\
stop\text{-}candidate(c)&\Leftarrow stop\_streak\ge3\;(\text{警告兩次、第三次才停窗}\approx1.5\,h)\to\text{中心開發端照停窗計畫}\\
\text{達標仍不停}&\Leftarrow\text{Protect}\;(\text{渲染中}\vee\text{使用者 30 m 內發言}\vee\text{未提交且 30 m 內仍在動；未提交又沒在動不保護})\\
\text{停窗}&=B\;(\text{最後警告}\oplus\text{要求交棒}\to\text{新開發端窗續做同卡，卡不停}；15\,m\text{ 未交棒}\to\text{回中心問使用者；不 kill})；\text{停前}\to\text{Snapshot}\to\text{可一鍵恢復目標與監看}\\
\text{預設}&=\text{啟用；關}\Leftarrow\text{使用者一句「停窗關掉」}\to\text{AI 寫 FOS 人格帳本；開}\Leftarrow\text{「停窗打開」；使用者不碰檔案}；\text{開關}=\text{關}\to\text{中心只提示或警告}
\end{aligned}$$
