---
name: session-prod-discuss
description: "prod 模式討論端進場：共用 seat-enter；限 prod 分支、進場先 pull、登記 discuss_host、對端在他機改請使用者到對端進場。"
compatibility: "Codex and agy follow sessions-contract/references/host-notes.formula.md; opening replacement windows, background wake-ups and ringing Claude windows need Claude Code"
argument-hint: "{[repo:]acs} [topic] [--host dev|prod]"
user-invocable: true
layer: 5
extends: session-discuss
blocked-by: [sessions-contract, session-discuss, prod-mode]
blocks: []
references: [sessions-contract, session-discuss, prod-mode, session-send, session-notify]
related: [session-prod-develop, prod-mode, session-hub-discuss]
type: tool
context-cost: low
scope: core
---
# Session Prod Discuss
## 定義
$$\text{SessionProdDiscuss}=\text{SessionDiscuss}\oplus\Delta_{prod}；\;\text{未列於 }\Delta\text{ 者一律照底層}$$
$$Rules：依 `sessions-contract/references/seat-entry.md` 檢查路徑，再按 `sessions-contract/scripts/sv_seat_entry.py` 的 `SEAT_ENTRIES[("discuss", "prod")]` 取規則。按當前步驟讀 `session-discuss/SKILL.md` 的共用規則；底層 Step 1–3 的進場命令由本檔流程取代。prod 差異見本檔及 `prod-mode/references/prod-mode.formula.md` §六。$$
## 規則
### Δprod（只寫差異）
$$\text{Enter}：\text{進場 JSON}\to\begin{cases}ProdBranchGuard & \to\text{不進場，照 note 回報} \\ prod.ask\_host & \to\text{問一次「這台是開發機還是正式機？」}\to\text{依明示答案執行}\;\texttt{prod\_share.py host --set …  --apply}\end{cases}；\;\text{效果}=\text{EnterCommitLaw}（\text{只安全 pull，不 commit、不 push；別卡未提交檔不收}）\to mode{:}prod\to discuss\_host{\leftarrow}\text{本機}\to\text{本 ACS 加入清單}$$

$$\text{Send}：\texttt{session-send}\;\text{之 notify-run}\to result{=}跨機：不響鈴\to\text{對使用者回一行 notify.message（「你：到\{開發機|正式機\}執行 /session-prod-develop \{acs\}」）}；\;\neg\text{本機 spawn／resume 開發端}$$

$$\text{TakeoverLaw}: \text{使用者明示由本機接手（訊息含 \{本機標籤\}接手）}\Rightarrow\text{未消費交辦原文自動偵測}\vee\texttt{notify-run --takeover}\to\neg cross\_host，\text{照本機流程（送鈴／resume／spawn）}\;\wedge\;develop\_host\leftarrow\text{本機}（\text{之後通知不再判跨機}）；\;\text{只說到對端機器接手或已消費舊交辦}\to\text{照舊跨機}$$

$$\text{Clean}：\text{plain／send 與其後的回報登記／響鈴紀錄／卷軸檔，收工與程序結束都不 commit，只在 /session-next、/task-next、開發機交接、使用者指定時由 \texttt{prod-sync} 一次 commit＋push（CommitTimingLaw）}；\;\text{本窗若改了程式碼或其他檔}\to\text{本窗自行 /git-commit＋}\texttt{git push origin prod}，\text{git status 乾淨才算交出（HandoffCleanLaw）}；\;\text{機械閘不推給使用者（GateSelfLaw）}$$

$$\text{Prompt}：h7\;\text{每輪}\;⟪prod\;開發機|正式機⟫；\;\text{自動重開}\;\texttt{role\_entry}\to\texttt{/session-prod-discuss}$$

$$\text{Hub}: \text{中心（hub）職責}\;\neg\text{在 prod 分支執行}$$

$$\delta(\text{session-prod-discuss})=\text{SessionDiscuss}\oplus\{\texttt{--prod}\to\text{BranchGuard},\;\text{pull},\;mode{:}prod{+}discuss\_host,\;\text{CrossNotify}\to\text{一行請使用者到對端},\;⟪prod⟫_{h7}\}$$
## 架構
hook h7｜呼叫 sessions-contract、session-discuss、prod-mode、session-send、session-notify
## 流程

$$Locate：將 `S` 設為已安裝的 `sessions-contract` 技能中 `scripts/session_views.py` 的絕對路徑。按底層守門與參數規則處理，保留 `--here`、`--ccs`、開窗附帶的 `--shell-switch` 及明示的 `--force`、`--live-ccs`。$$

$$SyncStatus：h7 的「turn 寫後自動只推本 ACS」與跨機提示的「已推上 prod」為現行固定措辭；實際寫 turn 只回傳 `prod_sync.deferred=handoff`，同步結果依交接時的回傳判讀。$$

$$HostOption：口令宣告 `--host dev|prod`；現行進場解析器遇此旗標回傳參數錯誤。使用者提供此旗標時回報落差，停止進場。$$

$$Entry：呼叫 `python3 "$S" seat-enter --role discuss --scope prod {[repo:]acs} [topic] --apply`，依進場 JSON 套用上方 Enter 與底層後續規則。底層 ProdHint 從一般入口判定 `prod.applies=true` 時只套用 Δprod，已完成的進場不重跑。$$
