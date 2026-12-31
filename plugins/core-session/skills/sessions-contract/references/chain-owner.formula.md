---
title: ChainOwnerLaw／WaitDeadlineLaw（背景鏈擁有權＋等待期限）
persona: fos
created: 2026-11-25
source: 使用者回饋→ UntilLaw（監看的終點）
---

# ChainOwnerLaw／WaitDeadlineLaw（SSOT；實作 `sessions-contract/scripts/chain_guard.py`）

$$\text{ChainOwnerLaw}: \forall\;\text{背景鏈}\,c\;(\text{影片生成／渲染／重渲佇列／批次／長 ffmpeg／TTS 等 nohup・setsid 程序}) \Rightarrow \text{register}(c.acs,\,c.owner{=}\text{開發端 ccs},\,c.pids,\,c.log) \wedge \exists\,\text{owner 窗掛 Monitor}(c.log)$$

$$\text{Start}: \text{新鏈} \to \texttt{chain\_guard.py run --acs A --label L --log 檔 -- 指令}（\text{包裝程序登記＋每 60 s 心跳＋查擁有者}）；\;\text{已在跑的外部鏈} \to \texttt{register --pid …}；\;owner=\varnothing \Rightarrow \text{拒絕開鏈}$$

$$\text{Guard}(\text{check}) = \begin{cases}
pids\;\text{全死} & \to status{=}ended \\
owner\;\text{在線} & \to \text{靜默} \\
owner\;\text{離線} \wedge \text{ACS develop\_ccs 在線且} \ne owner & \to \text{移交給它（交棒）＋告警；它下次 Stop 由 H3-CHAIN 要求掛監看} \\
owner\;\text{離線} \wedge \text{無在線開發端} & \to orphan：\text{告警}+\texttt{notify-run \{acs\} --to develop}（\text{既有 resume／spawn 流程}）\\
phase{=}drained\;(\text{log 末筆＝收尾事件：非 ONE\_ 的 }\texttt{*\_END｜*\_DONE｜*\_IDLE｜*\_EMPTY}\text{、CHAIN\_PAUSE；可 --end-mark 自訂}) & \to status{=}idle：\text{靜默，不告警} \\
phase{=}quiet\;(\text{log 逾 stale（預設 45 分）}\wedge\text{程序樹只剩 shell／sleep}) & \to status{=}idle＋\text{告警一次（可能卡住）} \\
idle \wedge \text{log 又有新事件} & \to status{=}running＋\text{告警}＋\texttt{notify-run --to develop}（\text{喚該卡開發端重掛 follow}） \\
\text{log 逾 stale 但程序樹仍在做事} & \to \text{卡住告警}
\end{cases}；\;\text{同鏈同類 30 分只一次}$$

$$\text{Hooks}: \text{run 包裝（60 s）} \cup \text{h3 Stop（任何窗收工，120 s 節流，背景）} \cup \text{h13 SessionStart} \cup \text{pulse（每小時兜底）}；\;\text{告警帳}=\texttt{\textasciitilde/.claude/state/chain-guard/alerts.ndjson}+\text{ACS 目錄 }\texttt{chain-guard.ndjson}+\text{個人中心開發端（claim\_watch.alarm，2 h 去重）}$$

$$\text{Adopt}: \texttt{develop-enter} \to \text{本卡活鏈（含 idle，只轉擁有權）改由本窗擁有，輸出 }chains[]\text{（只列 }phase{=}active\text{），next 首句要求同輪 Monitor 掛 }\texttt{chain\_guard.py follow --id I}（\text{印全部大寫事件行}\supseteq\texttt{ONE\_*}\text{，鏈 ended｜idle 自行結束）}；\;\text{H3-CHAIN}: \text{本窗擁有 }phase{=}active\text{ 的鏈} \wedge \neg(\text{transcript 有 Monitor／背景 Bash 盯該鏈 log}\vee\text{30 分內 attach}) \to \text{擋一次（Law 5 第二次放行）}$$

$$\text{UntilLaw（鏈監看的終點，併入本律；週期監看的同名律見 monitor-contract）}: \text{監看}(c)\text{ 只在 }phase(c){=}active\text{ 時成立}；\;phase\in\{ended,drained,quiet\}\Rightarrow\underbrace{\texttt{reap\_monitors}}_{\text{check／run 每 60 s：Claude 工具殼開的 tail -f 盯的全是非 active 登記鏈 → SIGTERM}}\wedge\underbrace{\neg\text{重掛}}_{\text{h44 R3b：dead 擋、非登記 log 無終點擋}}\wedge\underbrace{\neg\text{H3-CHAIN}}_{\text{不要求}}；\;status{=}idle\notin\text{活鏈}（\text{monitor acs-idle、claim\_watch、develop-enter 同口徑}）；\;\neg\;\text{「30 分到期重掛」不看鏈相位}；\;\text{鏈再動}\to\text{chain\_guard 喚人，開發端不必自己守}$$

$$\text{WaitDeadlineLaw}: \text{開發端等待} \Rightarrow \texttt{wait --what 等什麼 --check 指令(0=等到) --deadline +Nm\textbar ISO}；\;\neg\text{三者齊} \to \text{拒絕}；\;now > deadline \wedge \neg check \to \text{逾期告警}；\;\neg\;\text{無條件／無期限空等}（\text{含 }\texttt{while kill -0}\text{ 串整條鏈，見 task-run QueueNoIdleLaw}）$$

> 模擬：`CHAIN_GUARD_DIR={暫存} CHAIN_GUARD_DRY=1 CHAIN_GUARD_TICK=3 chain_guard.py run --owner {不存在的 ccs} …` → `dry-alerts.ndjson` 見 handover／orphan＋wake（notify-plan 唯讀決策），全程不響鈴、不開窗；驗完刪暫存目錄。單測：`scripts/tests/test_chain_guard.py`。
