---
title: "prod 模式 SSOT（r03 定案實作版）"
source: "ACS 260101-demo-af0e36（develop 002／004／006／008；使用者 D141.x、D3.1–D3.2、D5.1）"
created: 2026-10-21
---

# prod 模式 SSOT

## 一、元件

| # | 元件 | 落點 |
|---|---|---|
| S1 | 例外清單 | `{repo}/.ai-core/config/prod-share.yaml`（各分支都追蹤；只有 prod 執行 -f） |
| S2 | `/prod-mode` | `.claude/skills/prod-mode/`（`scripts/prod_share.py`＋`tests/`） |
| S3 | `/session-prod-{discuss,develop}` | `extends: session-{discuss,develop}`，只寫 Δprod |
| S4 | squash-release ProdGuard＋逐段過濾 | `prod_share.py guard`／`filter-tree` |
| S5 | git-commit ProdShareHook | prod 分支收尾前 `sync --apply` |
| S6 | 一般版提示 | `develop-enter`／`discuss-enter` 回 `prod`；h7 每輪 ⟪prod 開發機|正式機⟫ |

## 二、清單 schema

```yaml
hosts: {DESKTOP-KAQBBU5: dev}          # 主機名稱 → dev｜prod
share:
  - task: vendor-his-integration      # tasks/{slug} ∪ tasks/archived/*/{slug}
    only: [references/, TASK.md]
    reason: "正式機需比對驗收清單"
  - session: 260101-000000-demo-topic   # sessions/{id} ∪ sessions/archived/{id}
  - path: .ai-core/notes/work/resources/x.docx         # glob（相對 repo 根）
deny: [".ai-core/config/.env"]          # 恆勝 share；另疊加 SecretHygiene 檔名規則
```

$$\text{Resolve}=\bigcup\text{entity}\to\text{現存檔}\setminus deny\setminus\text{SecretHygiene}；\;\text{未命中}\to missing（warn）$$

## 三、判定（r03：只看 git 實況）

$$\text{mode}=prod\Leftrightarrow branch{=}prod；\;\text{TrackedExc}(ref)=\{p\in tree(ref)\mid \texttt{check-ignore}(p)\}\setminus tree(origin/main)$$

$$\text{prod.auto}\in\texttt{session.json}（\text{預設 true；}\texttt{\textasciitilde/.ai-core}\text{ 為底、repo 覆寫}）：false\Rightarrow\text{一般版在 prod 分支不問、不套 prod 規則}；\neg\text{影響 /prod-mode、/session-prod-*、ProdGuard、每輪標記}$$

## 四、進出

$$\text{On}=\{dev\equiv main\}\wedge\{main=origin/main\}\wedge\neg prod\to\text{零觸碰開 prod}\to\text{sync}\to\text{commit}\to\text{push -u}$$

$$\text{Off}=\begin{cases}1 & \text{TrackedExc}\neq\varnothing\to\text{pull}\to\texttt{rm --cached}\to\text{commit}\to\text{push prod} \\ 1.5 & \text{TrackedExc}=\varnothing\wedge tree(main)\neq tree(prod)\to\text{只提醒 squash＋push main} \\ 2 & tree(main)=tree(prod)\wedge main=origin/main\to\text{SafeSwitch}(dev\leftarrow main)\to\texttt{branch -D prod}\to[\text{y}]\;\texttt{push --delete prod} \\ host{=}prod & \neg\text{pull}\to\text{fetch}\to\text{filter}(HEAD)=tree(origin/main)\;?\;\text{SafeSwitch}(main):wait\end{cases}$$

$$\text{SafeSwitch}(b,r)=\texttt{branch -f }b\;r\to\texttt{symbolic-ref HEAD}\to\texttt{reset -q}\to\texttt{status --untracked-files=no}=\varnothing$$

## 五、squash-release

$$\text{ProdGuard}=\texttt{guard --src \{src\}}：\text{TrackedExc}(src)\neq\varnothing\to\textbf{ABORT}「\text{先 /prod-mode off}」$$

$$\text{BatchMode}：tree_i=\texttt{filter-tree}(seg_i,\,main)\;（\text{I1 E2：中段例外檔不進 main 歷史}）；\;\text{最終樹已解除追蹤}\Rightarrow\text{Verify tree 相等照常成立}$$

## 六、session-prod-*

$$\text{Δprod}=\{\text{BranchGuard}(branch{=}prod),\;\text{HostResolve}(\texttt{--host}\succ hosts\succ\text{問一次}),\;\text{SyncWrap}(\text{turn 寫前 pull、寫後不 commit，交接時機 prod-sync 一次推}),\;\text{HandoffClean}(\text{收尾 commit＋push 至無異動}),\;\text{SeatHost}(\{role\}\_host),\;\text{CrossNotify}\}$$

$$\text{CrossNotify}：\{to\}\_host\neq\text{本機}\to\neg\text{門鈴}\wedge\neg\text{spawn}\wedge\neg\text{resume}\to\text{T1 末行「你：到\{開發機|正式機\}執行 /session-prod-\{to\} \{acs\}」}（P1/P3）$$

$$\text{TurnNo}：mode{=}prod\to\text{取號前 EnterCommitLaw}；\text{push 被拒}\to\text{SafePull 重拉重推一次}（P2）$$

$$\textbf{EnterCommitLaw}（\text{＝PullFirstLaw}）: \texttt{turn-sync --phase pre}\;(\text{進場＋每次取號前})=\neg\text{OpInProgress}\to\text{SafePull}（\text{只拉：}\neg commit\wedge\neg push\wedge\neg stash）；\;\text{唯本卡未提交檔與遠端同檔（overlap）}\to\text{暫時 commit 本卡}\to\text{SafePull}\to\text{立即 soft 撤回，合併內容留工作區（淨 0 commit）}；\;\neg\texttt{--autostash}\;(\because\text{autostash rebase 一旦中斷會留下半套 rebase＋暫存})$$
$$\text{Own}=\{\texttt{.ai-core/sessions/\{acs\}/}\}\cup\{\texttt{.ai-core/tasks/\{task\}/}\mid\text{無其他未封存 ACS 綁同一 task}\}；\;\text{Foreign}=\text{其餘未提交檔（別卡、程式碼、已暫存）}\to\text{不收、原樣保留、列 foreign（T1 一行）}；\;\text{CommitOwn}=\texttt{commit --only -- Own}\;(\text{不碰 index 中別卡已暫存內容})$$
$$\text{SafePull}=\text{fetch}\to\begin{cases}origin\preceq HEAD & \to\text{noop} \\ \text{else} & \to\text{本地 commit 以 merge-tree 記憶體內重放到 origin/prod}\to\texttt{read-tree -m -u}\;(\text{同 checkout，別卡檔原樣})\to\text{移分支（線性歷史）}\end{cases}；\;\text{別卡檔與遠端同檔}\vee\text{重放衝突}\to\text{什麼都不動}\to pull\_failed\{reason\}；\;\text{OpInProgress}(\text{rebase／merge 未完成})\to\neg\text{commit}\wedge\neg\text{pull}\to\text{回報人工處理}$$

$$\textbf{ProdTrailLaw}: \text{turn 落檔後同程序才寫的中繼檔}\;(\texttt{CALLBACKS.json／.notify-*／SCROLL*})\to\text{不當場推：留在工作樹，下次 prod-sync 一併收（CommitTimingLaw）}$$
$$\textbf{HandoffCleanLaw}: \text{兩端進場}=\text{EnterCommitLaw（先拉最新）}；\;\text{交接時機（CommitTimingLaw）}\wedge mode{=}prod\to\texttt{prod-sync}=\text{CommitOwn}\cup\text{其他 prod 卡 ACS 目錄（逐卡 commit --only）}\to\text{SafePull}\to\text{push 至無落後}\to\begin{cases}clean & \to\text{T1 不加行} \\ dirty\vee pull\_failed\vee push\_failed & \to\text{T1 仍不加行；develop-close 回傳 }\texttt{prod\_handoff.self\_fix}\to\text{開發端自行處理（本窗改的 /git-commit＋push；runtime 檔補 .gitignore）}，\text{處理不了只記內部帳 }\texttt{.claude/state/handoff-issues.ndjson}\end{cases}；\;\text{程式碼}\neg\text{代收（本窗改的由本窗 /git-commit）}$$

$$\textbf{RelatedReposLaw}: \texttt{SESSION.md}\;related\_repos{:}\,[\text{名稱}\mid\text{絕對路徑}]\to\text{EnterCommitLaw}\wedge\text{HandoffCleanLaw 之後}\;\forall r\in related\_repos：\text{Resolve}(r)=\text{本 repo 同層目錄}\succ\texttt{AI\_CORE\_REPOS\_DIR}\to\begin{cases}branch{=}prod\wedge\text{遠端有 prod} & \to\text{SafePull}(r)\;（\text{只拉不 commit／push 他 repo；別卡未提交檔原樣}） \\ \text{找不到}\vee\neg prod & \to skip\;\text{附原因}\end{cases}\to\text{結果列 }\texttt{enter\_sync.related}／\texttt{prod\_handoff.related}；\;\text{他 repo 失敗}\neg\text{擋本卡}；\;\text{不需旗標、不需使用者提醒}$$

$$\textbf{RelatedReposLaw 補}: \text{AutoFill}：related\_repos\;\text{缺欄}\to\text{進場偵測（SESSION.md＋TASK.md＋近 40 個 turn 逐字提到的同層 repo 名}\wedge\text{該 repo 有 prod 分支）}\to\text{寫入前言}；\text{已有欄}\neg\text{覆寫}；\;\text{NotOnProd}：\text{關聯 repo 不在 prod}\to\neg\text{切}\wedge\neg\text{拉}，\text{回傳 }\texttt{decide}\{\text{背景},\text{現況（分支＋未提交異動清單）},\text{建議（乾淨}\to\text{切；有異動}\to\text{先 commit／stash／還原）}\}\to\text{開發端 T1 }\vdash\text{待裁}\;（\text{中心六類＝⚖️ 待裁：要你選，AI 不能替你動你的分支}）；\;\text{同意}\to\texttt{prod\_related.py switch --repo}\;（\text{有異動}\to refused\;\text{列出，絕不強切}）$$

$$\textbf{DirtyAnalysisLaw}: \text{有異動}\to\texttt{decide.analysis}：\forall f\in dirty\to\begin{cases}\text{機制狀態檔（self／config／SCROLL／CALLBACKS／*.ndjson…）} & \to mechanical（\text{建議一併 commit}） \\ \text{路徑在某 ACS／唯一綁定 task 目錄}\vee\text{某卡近 30 個 turn 逐字提到（根目錄裸檔名須帶 repo 名）} & \to \text{該卡}\times\begin{cases}wip & \text{active}\wedge develop\_ccs\wedge\le 24h\;（\text{半成品}\to\text{不建議切：等收工}\vee\text{stash}）\\ done & \text{concluded／archived}\vee\text{task completed} \\ idle & \text{其餘（多半忘了 commit）}\end{cases}\to\text{建議 /git-commit} \\ \text{其餘} & \to unknown（\text{請使用者釐清：留／暫存／丟}）\end{cases}；\;\text{現況}=\text{分卡列檔＋依據}，\text{建議}=\text{分組步驟}；\;\texttt{switch}：\text{有異動}\wedge\neg\texttt{--stash}\to\text{不切、回同一份分析}；\;\texttt{--stash}\Leftarrow\text{使用者回「先暫存再切 prod」}\to\text{標名 stash（含未追蹤）}\to\text{切}\to\text{回傳還原指令}$$

$$\textbf{CommitTimingLaw}: \text{commit＋push}\Leftarrow\{\texttt{/session-next},\;\texttt{/task-next},\;\text{開發機交接},\;\text{使用者指定}\}\to\texttt{session\_views.py prod-sync \{acs\} --apply}（\text{內部＝}\texttt{prod\_final.py}：\text{本卡}\cup\text{同 repo 他 prod 卡}\to\text{一個 commit，未推則 amend}\to\text{SafePull}\to\text{push}；\text{無異動無待推}\to noop）；\;\text{h3 Stop}\;\texttt{tail-sync}\wedge\text{程序結束}\;\texttt{prod\_trail\_flush}\to\neg commit；\;\text{進場撞同檔}\to\text{EnterCommitLaw}；\;\text{驗收}=\text{修後 1 小時內 prod repo 自動 commit}=0$$
$$\texttt{--reason}\in\{next,task\text{-}next,handoff,user\}\;\text{必填，缺}\to refused；\;handoff\vee task\text{-}next\wedge\text{上一筆同步 commit 已推}\wedge<30\text{ 分}\to deferred；\;\text{跨機送件／回報／寫 turn}\neq\text{交接}$$

$$\textbf{PeerScopeLaw＋NoiseUntrackLaw}: \texttt{prod-sync}\;\text{範圍}=\{\text{本卡}\}\cup\{\text{同 repo 他 prod 卡}=\text{mode: prod}\cup\texttt{prod-share.yaml}\;share\;\text{列名}\}\times\{\text{ACS 目錄},\,\text{綁定 task／project 目錄}\}\cup\texttt{config/prod-share.yaml}\;（\text{使用者要轉正式機}\to\texttt{prod-sync \{任一 prod 卡\} --reason user}\;\text{一次收齊}）；\;\text{雜訊檔}\{\texttt{.notify-*},\,\texttt{*.lock},\,\texttt{SCROLL*}\cup\texttt{.SCROLL*}\cup\texttt{.scroll-snapshots/**}\}\to\neg\text{版控}（\texttt{.ai-core/sessions/}\;\text{本就 gitignore，髒源是同步 }\texttt{add -f}\text{ 強收整個卡片目錄；響鈴帳跨機不響鈴無用、卷軸是每台機器的閱讀畫面，可由 turns 重建，回覆另成 writer turn 同步}；\text{已追蹤者下次同步 staged 刪除＝停止追蹤，檔留磁碟}）；\;\text{跨機須知}=\{\text{turns},\,\text{plain},\,\text{references},\,\texttt{SESSION.md},\,\texttt{SESSIONLIST.json},\,\texttt{INBOX.marker},\,\texttt{CALLBACKS.json},\,\texttt{.session-check-offset}\}\;\text{照收}\;\text{提交}=\texttt{commit\_scoped}（\text{index 無範圍外暫存}\to\text{直接提交 index}；\text{否則}\;\texttt{--only}\oplus\text{排除雜訊}）$$

$$\textbf{DenyApplyLaw}: \texttt{prod-sync}／\texttt{handoff}\;\text{收卡片目錄（}\texttt{add -f}\text{）後}\;\texttt{drop\_noise}\;\text{一併套}\;\texttt{prod-share.yaml}\;deny\cup\text{SecretHygiene 檔名}（\neg\text{只在 on／sync 生效}）；\;\texttt{notifications.ndjson}\;(\text{h7 系統通知帳，去重編號被 gitleaks 誤判})\in\text{雜訊檔}\to\neg\text{版控}$$

$$\textbf{IndexOnlyFilterLaw}: \texttt{filter\_tree}\;\text{暫存 index 讀自舊段 commit}\to\texttt{git rm --cached -f}（\text{工作區／HEAD 與舊段不同屬常態，}\neg\text{一致性檢查；只動暫存 index，工作區與真 index 不變}）$$

$$\textbf{PushLastLaw}: \texttt{prod-sync}\;\text{推成功}\to\text{留記號}\;\texttt{.git/prod-settle/\{acs\}}（\neg\text{版控}）\to\texttt{develop-close}\;\text{寫完 T1＋回報中心＋響鈴後最後一步}\;\texttt{prod\_settle}：\text{有記號}\to\text{消記號＋}\texttt{final\_sync}\;\text{再收狀態檔並推}；\;\text{本輪結束工作區乾淨，中心}\neg\text{代推}；\;\text{無記號}\to\text{不動作（不違 CommitTimingLaw：只延續使用者本輪已要求的那次推送）}$$

$$\textbf{FinalSyncLaw（出口時機依 CommitTimingLaw；本律只定 amend／合併範圍）}: \text{本卡 Own}\cup\text{同 repo 他 prod 卡 ACS}\to\text{一個 commit}（\text{HEAD 為未推同步 commit}\to\text{amend}）\to\text{SafePull}\to\text{push}；\;\text{無異動}\wedge\text{無待推}\to noop（\neg fetch）；\;\text{本窗 /git-commit 的程式碼 commit 隨同一次 push}；\;\text{既有大量同步 commit 不改寫歷史（prod 兩台共用，改寫需 force push；/prod-mode off 時 squash 進 main）}$$

$$\textbf{GateSelfLaw}: \text{交棒前同步失敗／未提交檔等機械閘}=\text{開發端自己的事}\to\neg\text{「⊢ 你」}\wedge\neg\text{任何使用者可見處}；\;\textbf{LockRetryLaw}: \texttt{prod\_share}\text{ 一切 git 呼叫撞 index.lock／ref 鎖}\to\text{退避重試約 31 秒}，\neg\text{報錯}$$

$$\text{Mark}：T1\text{ 首行}\;⟨develop|model|ccs8|prod·\{開發機|正式機\}⟩\;（\text{turn-write 自動補}）；\;h7\;\text{每輪一行}⟪prod⟫$$

$$\text{Generic}：\texttt{/session-\{r\}}\wedge branch{=}prod\wedge auto\wedge\neg\texttt{SESSION.md mode}\to\text{首次問一次}\{\text{prod（推薦）},\text{一般}\}\to\texttt{prod-mark}\;\text{記住}$$

$$hub\perp prod：hub(acs)\wedge branch(cwd\_repo){=}prod\to\text{中心職責暫停}；\;mode{=}prod\;\text{之 ACS 拒設臨時中心}（v1）$$

$$\textbf{CardMergeLaw}: \texttt{\_replay}\;\text{merge-tree 衝突}\wedge\text{衝突檔}\subseteq\{\texttt{.ai-core/sessions/*/SESSION.md},\;\texttt{*.ndjson},\;\texttt{*.jsonl}\}\to\text{機械合併}：\text{SESSION.md}=\text{遠端為底}\oplus\text{本機改過的前言欄位（本機勝：認領＝本窗現況）}\oplus\texttt{claude\_session\_ids}\;\text{聯集}，\text{正文兩邊都改}\to\text{退回}；\;\text{紀錄檔}=\text{遠端全留}\oplus\text{本機新增行}；\;\text{其餘衝突（程式碼等）}\to\text{照舊退回不動}；\;\text{涵蓋進場 pre／收工 FinalSync／交棒 handoff（共用 safe\_pull）}$$

$$\textbf{LinearLaw}: \forall b\in\{prod,dev,main\}：\text{rev-list --merges}\;\text{新增}=\emptyset；\;\text{SafePull 重放}=\text{恆線性（本地舊 merge 只重放非 merge commit，同 rebase 預設）}；\;\text{ensure\_linear}：\text{進 prod（on）與每次 SafePull}\to\text{repo 本地}\;\texttt{pull.rebase=true}\wedge\texttt{merge.ff=only}\;（\text{兩台機器自動生效}）；\;\text{開發機全域同設}；\;\texttt{squash-release --single}\to\texttt{git -c merge.ff=true merge --squash}\;（\text{單次放行，壓縮不產生 merge commit}）$$

$$\textbf{RelatedReposLaw 補二}: \text{AutoFill}=\text{每次進場偵測}\to\text{只追加新名稱（append，不覆寫不刪）}，related\_repos\_removed\;\text{列過者不加回}；\;\textbf{UnlinkGate}：\text{開發機}\;\texttt{off}\;\text{任一步（含預覽）}\to\text{掃同層＋}\texttt{AI\_CORE\_REPOS\_DIR}\;\text{未封存卡}，related\_repos\ni\text{本 repo}\to\text{lines 置頂 ⚖️ 提醒＋}\texttt{referrers}；\text{使用者回「移除」}\to\texttt{off --unlink-related --apply}\to\text{各卡移除並記入}\;related\_repos\_removed$$

$$\textbf{CommitBeforeSwitchLaw}: \text{切分支前}=\text{異動先 /git-commit}；\;\text{建議文案}\neg\text{stash}（\text{做到一半的卡}\to\text{等收工 commit 再切}）；\;\texttt{switch --stash}\;\text{只在使用者明說要暫存}；\;\textbf{StashLeft}：\text{每次進場 related 以}\;\texttt{stash\_left}＋\texttt{stash\_note}\;\text{提醒仍在清單中的}\;\texttt{prod-switch}\;\text{暫存}$$

`switch --stash` 用含唯一識別碼的訊息建立暫存，精確比對該訊息取得完整雜湊。切換後回傳先回原分支、再依完整雜湊執行 `git stash apply` 的指令。進場也按完整雜湊提示，包括舊版標名暫存。套用後該筆仍留在清單，確認還原結果後可另行清理。

$$\textbf{GateCheckLaw}: \text{時機}=\{\texttt{prod-mode on}（\text{已在 prod}\to noop\;\text{不檢查}），\;\texttt{off}\;\text{每一步},\;\texttt{squash-release}\;\text{Preflight},\;\texttt{squash-release-all}\;\text{scan／apply}\}；\;\texttt{prod\_gate.py linear\_check}=\text{補 git 兩項設定}\oplus base..src\;\text{merge commit 列出}\oplus\text{本 repo＋關聯 repo 全部未還原 stash 列出}；\;\text{結果置頂 lines，只提醒不擋}；\;\text{SafePull 內 ensure\_linear 屬靜默補設定，不算檢查}$$

進出檢查顯示各筆暫存的完整雜湊。還原時在對應 repo 與分支執行 `git stash apply <完整雜湊>`。

