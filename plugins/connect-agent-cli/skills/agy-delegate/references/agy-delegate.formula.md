---
persona: fos
title: "agy-delegate 公式（外部模型委派）"
source_task: 260101-demo-8df03d
evidence: [references/i04_review.md, references/i09_review.md, references/i13_review.md]
---

# AgyDelegate 公式

$$\text{Job}=\{\texttt{meta.json},\texttt{prompt.md},\texttt{settings.json},\texttt{out.json},\texttt{err.log},\texttt{result.json},\texttt{final}\}\subset\texttt{\textasciitilde/.ai-core/jobs/ext-delegate/\{yyMMdd-hhmmss\}-\{slug\}/}；\;\text{權限}=0600，\text{目錄}=0700；\;\text{全保留}$$

$$\text{result.json}=\{driver,account,session\_id,status\in\{completed,interrupted,cancelled,failed\},resumable,text,usage,error\_code,error,denied\_actions,finished\_reason,agy\_rc,job\_id,model,mode\}$$

$$error\_code\in\{usage\_limit,auth\_required,timeout,terminated,spawn\_failed,cancelled,cli\_flag\_error,model\_unavailable,empty\_output,agy\_failed,repo\_denied,worktree\_required,conversation\_mismatch,usage\_gate,bad\_model,bad\_args,worker\_lost,internal\_error,scan\_cap,scan\_refused,symlink\_escape,no\_account,sandbox\_required,cli\_missing\}；\;\text{exit 2}=\{usage\_limit,auth\_required,repo\_denied,usage\_gate,conversation\_mismatch,worktree\_required,scan\_cap,scan\_refused,symlink\_escape,no\_account,sandbox\_required,cli\_missing\}$$

`spawn_failed` 包含子行程啟動失敗及 bwrap 沙盒無法啟動。

$$\text{FinalLaw}: \forall\,\text{結束路徑}(\text{成功},\text{失敗},\text{逾時},\text{取消},\text{未啟動即拒}) \Rightarrow \texttt{result.json} \prec \texttt{final}（\text{tmp}\to\text{fsync}\to\text{os.replace}，\text{只寫一次}）；\;\text{worker 消失且無 final}\Rightarrow status/result\;\text{補寫}\;worker\_lost$$

$$\text{AccountDirLaw}: account = \texttt{--account} \vee \text{route}(\text{realpath}(cwd),\,\texttt{\textasciitilde/.account-routes})；\;\text{route}=\emptyset \Rightarrow \begin{cases}\texttt{@self}（\text{本人登入，HOME 不換}） & \text{單人機}\\ \texttt{no\_account}\;\text{exit 2} & \text{多人機}\end{cases}；\;\text{單人機}\iff\text{路由表無任何規則}\wedge\text{帳號根目錄無帳號}（\text{讀不到}\Rightarrow\text{多人機}）；\;\neg\,default\_account（\because\text{誰當預設誰的額度被耗光}）$$

$$\text{ResumeLaw}: \texttt{--conversation}\;id \Rightarrow \exists\,job: job.session\_id=id \wedge job.driver=agy \wedge job.account=\text{本次帳號}；\;\text{否則 exit 2}$$

$$\text{UsageGate}: \min(\text{該型號所屬額度組的各視窗剩餘\%}) < 10 \Rightarrow \text{拒派}（\text{回報重置時間}）\;\text{除非}\;\texttt{--small}\wedge>0；\;\text{組}=\texttt{usage\_gate.by\_model}(\text{型號開頭})\;\text{否則}\;\texttt{row\_prefix}；\;\text{額度表有、該組沒有}\Rightarrow\text{放行＋}\texttt{usage\_warning}$$

$$\text{Scope}: plan\Rightarrow\text{掃}\;repo\cup A，\text{add-dir}=A\cup\{job\}，\;A=\begin{cases}\texttt{--ai-core}\text{ 點名的子路徑（預設 }\varnothing\text{）}&L2\\\texttt{\textasciitilde/.ai-core}\text{ 全部}&L1\end{cases}；\;edit\Rightarrow\text{掃}\;repo，\text{add-dir}=\varnothing（\text{長 prompt}\to\text{worktree 根 git exclude 檔，跑完刪}）；\;\text{L1 edit}\wedge\exists\,\text{symlink 指向 worktree 外}\Rightarrow symlink\_escape$$

$$\text{Deny}=\text{ENV}\cup\text{KEY（含 dist/build/媒體）}\cup\text{SecretHygiene／僅存本機段（讀 }\texttt{\textasciitilde/.ai-core/.gitignore}\text{，由 git check-ignore 判定，判不出來就拒派；命中的目錄整段遮，命中的連結連背後實體一起遮；放在其中的 repo 只豁免 }\texttt{.claude/}\text{ 規則；工作目錄落在密庫裡}\Rightarrow scan\_refused\text{）}\cup\texttt{secrets/**}\cup\texttt{.git/config}\cup\text{HOME\_SECRETS}\cup\text{其他 agy 帳號 HOME}；\;\text{目錄 symlink}\to\text{跟隨（realpath 去重）}$$

$$\text{CancelLaw}: \text{送訊號}\Leftarrow pid\;\text{活著}\wedge\text{啟動時間}=meta\wedge\text{cmdline}\ni job\_dir（\text{worker 自寫 pid，非 setsid 啟動器}）$$

$$\text{Guard}: L1(\text{逐檔 deny}+\texttt{mcp(*)}+\texttt{command(*)}) \;\vee\; L2(bwrap\;\texttt{--ro-bind /dev/null}\;\{abs\}+\text{終端開放、禁 git commit/push/claude})；\;L2 \Leftarrow \texttt{bwrap --ro-bind / / true}\;\text{成功}$$

$$\text{EffortLaw}: \texttt{--effort}\Rightarrow\begin{cases}agy: & model=\{base\}\text{-}\{effort\}；\;\text{尾碼}\ne effort\Rightarrow bad\_model（auto\text{ 的預設尾碼讓位}）\\ codex: & \texttt{-c model\_reasoning\_effort}；\;\text{未給}\Rightarrow\text{不帶}\end{cases}$$

$$\text{CodexGuard}: bwrap\;\text{必要}（\neg bwrap\Rightarrow sandbox\_required）\wedge\text{permission profile 禁讀本帳號 }\texttt{auth.json}（\neg\,\texttt{--sandbox}，\text{並存則 profile 失效}）\wedge\text{遮罩清單去掉實體為 codex 執行檔的連結}（\because\text{帳號目錄內的連結會讓執行檔被蓋掉}）\wedge\text{本帳號目錄：設定、對話紀錄、狀態庫可讀；機敏檔名、自訂密庫檔名、secrets 類目錄、登入檔備份照遮}（config.toml\;\text{可讀}\Rightarrow\neg\text{放明文 token}；\text{同帳號舊對話 Codex 讀得到}\Rightarrow\text{貼過機敏值的對話要刪}）$$

## 實測（261208，agy 1.5.26，ray 帳號，gemini-4-hydrogen-low）

測試紀錄見 `resources/ledgers/cases.ndjson`（case=agy-delegate-first-run）。agy 被 deny 時 JSON `denied_actions` 仍可能是空陣列（拒絕訊息只出現在回覆文字）→ 驗收不可只看該欄。

## 已知限制

- 機敏檔擋名單的涵蓋限制見 SKILL.md Step 2；另外 `venvs`／`node_modules`／`.git`（除 `config`）整個略過（雜湊 `*.key` 放行 ∵ 視為媒體快取鍵，免 deny 清單爆量）。
- **edit canary 待真機補測**：edit 模式寫不到 worktree 外（含 `~/.ai-core`、job 目錄）目前只有單元測試驗 argv／add-dir／bwrap 可寫清單（`test_edit_long_prompt_not_in_job_dir_b3_s4`），尚未以真 agy 實測。
- 資料收集偏好存在帳號端、程式讀不回 → `setup` 只提醒在登入同意畫面取消勾選（設定層級，非合約保證）。
