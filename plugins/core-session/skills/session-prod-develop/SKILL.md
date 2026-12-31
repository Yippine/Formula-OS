---
name: session-prod-develop
description: "prod 模式開發端進場：共用 seat-enter；限 prod 分支、進場先 pull、交接才推本 ACS、對端在他機不響鈴。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs} [指派備註…] [--host dev|prod]"
user-invocable: true
layer: 5
extends: session-develop
blocked-by: [sessions-contract, session-develop, prod-mode]
blocks: []
references: [sessions-contract, session-develop, prod-mode, session-notify]
related: [session-prod-discuss, prod-mode, session-hub-develop]
type: tool
context-cost: medium
scope: core
---
# Session Prod Develop
## 定義
$$\text{SessionProdDevelop}=\text{SessionDevelop}\oplus\Delta_{prod}；\;\text{未列於 }\Delta\text{ 者一律照底層}（\text{命名槽 session-}\{\varnothing|hub|prod\}\text{-}\{role\}，hub\times prod\;\text{不組合}）$$
$$Rules：依 `sessions-contract/references/seat-entry.md` 檢查路徑，再按 `sessions-contract/scripts/sv_seat_entry.py` 的 `SEAT_ENTRIES[("develop", "prod")]` 取規則。按當前步驟讀 `session-develop/SKILL.md` 的共用規則；底層 Step 1–5 的進場命令由本檔流程取代。prod 差異見本檔及 `prod-mode/references/prod-mode.formula.md` §六。$$
## 規則
### Δprod（只寫差異）
$$\text{Enter}：\text{進場 JSON}\to\begin{cases}result{=}ProdBranchGuard & \to\text{不進場，照 note 回報（在 dev 先 /prod-mode on；已有 prod 則 git switch prod）} \\ prod.ask\_host & \to\text{問使用者一次「這台是開發機還是正式機？」}\to\text{依明示答案執行}\;\texttt{prod\_share.py host --set dev|prod --apply} \\ prod.pull{\neq}ok & \to\text{T1 回報 pull 失敗原因（不硬推）} \\ enter\_sync.foreign\_count{>}0 & \to\text{T1 一行：別卡／歸屬不明的未提交檔 N 個未收，留給各卡自行 commit}\end{cases}$$

$$\text{進場效果}：\text{PullFirstLaw}（\text{只安全 pull，不 commit 不推，先於列 unread，看得到對端機新 turn；見 prod-mode CommitTimingLaw}）\to\texttt{SESSION.md}\{mode{:}\,prod,\;develop\_host{\leftarrow}\text{本機}\}\to\text{本 ACS 加入 prod-share.yaml}$$

$$\text{HostOverride（規約；進場解析現況見 HostOption）}：args\ni\texttt{--host dev|prod}\to\text{只本次覆寫本機角色（不寫回）}；\;\text{交辦帶 }target\_host\neq\text{本機角色}\to\text{先問「這台是正式機嗎？」，不靠語感猜}$$

$$\text{Turn}：\texttt{turn-write}\;\text{自動：取號前 pull、T1 首行補}\;|prod·\{開發機|正式機\}、\text{寫後不 commit；收工（h3 Stop）也不 commit，只在 /session-next、/task-next、開發機交接、使用者指定時跑 \texttt{session\_views.py prod-sync \{acs\} --reason …} 一次 commit＋push（CommitTimingLaw）；\text{跨機送件／回報／寫 turn 都不是交接，不得自行 prod-sync}}；\;\neg\text{代收程式碼異動}（\text{自動只推本 ACS、其他 prod 卡 ACS 與 prod-share.yaml 清單內檔}）$$

$$\text{RelatedRepos}：\text{進場回傳 }\texttt{enter\_sync.related[]}\;\text{有}\;result{=}not\_on\_prod\to\text{本輪 T1 列}\;\vdash\text{待裁（背景／現況／建議照 }\texttt{decide}\text{ 原文：現況＝分支＋未提交異動逐卡歸屬（做到一半／做完忘了 commit／機制狀態檔／不明），建議＝分組步驟，DirtyAnalysisLaw）}；\;\text{使用者回「切 prod」}\to\texttt{prod\_related.py switch --repo \{路徑\} --from-repo \{本 repo\}}\;（refused\to\text{照回傳 now／rec 的逐卡歸屬分析寫回，不強切}）；\;\text{回「先暫存再切 prod」}\to\text{加}\;\texttt{--stash}\to\text{T1 附還原指令}；\;\texttt{related\_filled}\;\text{非空}\to\text{T1 一行告知已自動補上哪些 repo}$$

$$\text{HandoffClean}：\text{交接時機（session-next／task-next／開發機交接／使用者指定）}\;\texttt{prod-sync}（\text{本卡＋其他 prod 卡狀態檔 commit}\to\text{pull}\to\text{push}）\to\text{輸出}\;\texttt{prod\_handoff}；\;\text{本窗改了程式碼}\to\text{收尾前先 /git-commit 並}\;\texttt{git push origin prod}，\text{否則 }`prod_handoff.self_fix`\text{ 由開發端自行處理（T1 不加行）}；\;\text{送件／回報／卷軸寫完的中繼檔留在工作樹，下次 prod-sync 一併收（ProdTrailLaw：不當場推）}$$

$$\text{HandoffCleanLaw}：\neg(\text{交棒給對端}\wedge(\text{git status 仍有本窗異動}\vee\text{未 push}))$$

$$\text{GateSelfLaw}：\neg\text{把交棒前同步失敗／未提交檔寫成「⊢ 你」推給使用者}；\;\text{讀 develop-close 的 }`prod_handoff.self_fix`\text{ 自行處理（git 鎖已自動重試）}$$

$$\text{Close}：\texttt{develop-close}\to discuss\_host\neq\text{本機}\to notify.result{=}跨機：不響鈴\;\wedge\;\text{T1 末行自動補「⊢ 你: 到\{開發機|正式機\}執行 /session-prod-discuss \{acs\}」}（\text{P1}）；\;\text{對端在另一台時}\;\neg\text{本機 spawn／resume／SendMessage 對端}$$

$$\text{AutoNext}：\texttt{develop-close}\;\text{回傳 auto\_next 只依額度；模型依 P3 同時確認本機＝develop\_host 才自動 /session-next；換機＝交棒：T1 末行請使用者到對端 /session-prod-develop}$$

$$\text{Prompt}：h7\;\text{每輪}\;⟪prod\;開發機|正式機⟫\;\text{一行}；\;\text{自動重開}\;\texttt{role\_entry}\to\texttt{/session-prod-develop}$$

$$\text{Forbidden（追加於底層）}：\neg\text{在 prod 分支直接 `git checkout main`／跑 `/squash-release`}\;(\because\text{例外檔仍被追蹤；先 `/prod-mode off`})；\;\neg\text{中心（hub）職責在 prod 分支執行}$$

$$\delta(\text{session-prod-develop})=\text{SessionDevelop}\oplus\{\texttt{--prod}\to\text{BranchGuard},\;\text{pull}\to\text{unread},\;mode{:}prod{+}develop\_host,\;\text{turn-sync},\;\text{HandoffClean},\;\text{CrossNotify},\;⟪prod⟫_{h7}\}$$
## 架構
hook h3、h7｜呼叫 sessions-contract、session-develop、prod-mode、session-notify
## 流程

$$Locate：將 `S` 設為已安裝的 `sessions-contract` 技能中 `scripts/session_views.py` 的絕對路徑。按底層守門與參數規則處理，保留 `--here`、`--ccs`、開窗附帶的 `--shell-switch` 及明示的 `--force`、`--budget`、`--codex-local`。指派備註原樣留給底層 `task-run --detach` 流程。$$

$$SyncStatus：h7 的「turn 寫後自動只推本 ACS」與跨機提示的「已推上 prod」為現行固定措辭；實際寫 turn 只回傳 `prod_sync.deferred=handoff`，同步結果依交接時的回傳判讀。$$

$$HostOption：口令宣告 `--host dev|prod`；現行進場解析器遇此旗標回傳參數錯誤。使用者提供此旗標時回報落差，停止進場。$$

$$Entry：呼叫 `python3 "$S" seat-enter --role develop --scope prod {[repo:]acs} --apply`，依進場 JSON 套用上方 Enter 與底層後續規則。底層 ProdHint 從一般入口判定 `prod.applies=true` 時只套用 Δprod，已完成的進場不重跑。$$
