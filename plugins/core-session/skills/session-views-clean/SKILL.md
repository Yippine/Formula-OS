---
name: session-views-clean
description: "每天 07:52 把閒置 CCS 移出 agent views（含暫留討論端）；只留中心窗、執行中、等你回應者；對話檔與 ACS 不動。"
argument-hint: "[--apply] [--idle-min N] [--restore ID] [--install-timer]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [session-notify, session-next, hub-cards-ledger]
type: tool
context-cost: low
destructive: true
scope: core
---

# Session Views Clean
## 定義
> 標 O 的討論端自動退出（DiscussRetireLaw）；其餘舊討論端執行本 skill 時掃描退出；開發端照舊由 tail-sync 依 N／A／C 自行退出。⚠️ 本 skill 會把交棒後暫留的舊討論端一併退出（保護條件見 DiscussRetireLaw）——需要時 session-notify 會自動 resume／spawn 補回，待裁與缺口改從中心卷軸裁，session-reply 後再加回。

$$\text{ViewsClean}(apply?,\,\theta{=}30\text{m}) = \text{Scan}(\texttt{claude agents --json --all}) \to \text{Classify} \to \text{WorktreeGuard} \to \text{Exit}(\texttt{stop}{+}\texttt{rm}) \to \text{Log}$$
## 規則
$$\text{Keep} \Leftarrow \text{本窗} \vee \underbrace{\text{discuss}\in\texttt{order.pin\_roles}\wedge sid\in\bigcup discuss\_ccs}_{\text{PinRoleLaw：含已退場、無進程}} \vee \neg\text{Retired}\wedge\big(\text{中心窗}(\text{SESSION.md 有 }hub{:}\text{ 之 develop／solo＋最新 discuss}) \vee \text{pinned}(\texttt{\textasciitilde/.ai-core/config/hubs/*.json})\big) \vee \text{程序忙碌或狀態未知} \vee \underbrace{pid\text{ 存活}\wedge(state{=}blocked \vee status{=}waiting)}_{\text{等你回應}} \vee pid\text{ 存活}\wedge\text{閒置}<\theta$$
$$\text{RetiredFirstLaw}: \text{Retired} \equiv \text{名稱狀態含 N／O／A}（\texttt{session\_views.\_retired}）\Rightarrow \neg\text{中心窗／pinned 整卡保留}；\;\text{仍保留程序忙碌或狀態未知者}\vee\text{等你回應}\vee\text{閒置}<\theta\text{ 保留}；\;\because\text{否則 h3 自動接手後釘選卡每天累積 O 舊討論端}$$
$$\text{DiscussRetireLaw}: \text{討論端標 }O\text{ 或 blocked 的交接舊窗}\to\text{走 sessions-contract }\texttt{discuss-retire}\text{ 同一套保護、備份與退登記（RetireLaw 討論端分支）；}O\text{ 窗免等本人審閱}；\;\text{OfflineDiscussLaw}: \text{退場檢查未評估到的討論端}\wedge\text{無行程且不在線}\wedge\neg\text{等回應}\wedge\text{無監看}\wedge\text{卡未暫停}\to\text{只移出清單、不退登記（新討論端進場仍帶到它的待辦）}；\;\text{工作目錄已刪視同無未提交內容（叫回前須重建目錄）}；\;\text{開發端舊窗仍依 RetiredFirstLaw}$$
$$\text{WatchedKeepLaw}: \text{本人正開著看}\vee\text{打開}<15\text{ 分}\vee\text{名稱狀態含 User}\Rightarrow\text{keep}（\text{先於其他條件；判斷＝sessions-contract }\texttt{sv\_watch.py}）$$
$$\text{Exit} = \neg\text{Keep}\;（\text{無進程殘留}\cup\text{進程閒置}\geq\theta\text{，含舊討論端／solo}）；\;\text{WorktreeGuard}：\forall path\in\{cwd,\;\text{job worktree}\}：\text{獨立 worktree 有未 commit}\vee\text{非 git 目錄}\vee\text{git 失敗}\to skip；\;\text{主工作目錄放行}$$
$$\text{ChatRecordGate}: \text{h3 Stop 時才把對話直答入檔} \Rightarrow \text{逐窗在 stop 與每次 rm 前重查 job 和完整 session ID}；\;\text{身分不符、狀態未知、清單 working／busy 或存活登記 busy／shell 均不退，換主期限不適用於清窗（強殺回覆中的窗，最後一輪可能未入檔）}$$

## FORBIDDEN
- ❌ 退出仍受保護的中心窗、程序忙碌、狀態未知、等使用者回應的窗
- ❌ 刪對話檔（`~/.claude/projects/*/{sid}.jsonl`）或 ACS；退出≠刪除
- ❌ `claude rm --discard-unpushed`／`--force-remove-worktree`
## 架構
scripts：`views_clean.py`；連線：sessions-contract。
## 流程
```bash
S="${CLAUDE_SKILL_DIR}/scripts/views_clean.py"
python3 "$S"                    # dry-run：列 keep／exit 與理由
python3 "$S" --apply            # 執行；退出紀錄 append ~/.ai-core/sessions/views-clean.ndjson
python3 "$S" --restore {id}     # 核對完整 session ID 仍離線後放回 agent views
python3 "$S" --install-timer    # 安裝 systemd user timer（每天 07:52 --apply --quiet；時段依 schedule 15 分鐘格子）
```

$$\text{Restore}: \texttt{--restore \{id\}} = \text{退出紀錄}\to\text{清失效登記}\to\texttt{claude --bg --resume \{sessionId\} --name "\{name\}"}\;\to\;\text{同 id 回 agent views、對話完整}；\;\neg\texttt{--name}\to\text{名稱取對話檔最後一次改名（可能是舊卡名）}$$
$$\text{NoForkLaw}（\text{能沿用既有 session 就沿用}）: \text{CC 另開副本}\Leftarrow\underbrace{\text{該 session 進程仍在}}_{\text{先 stop 等 pid 消失}}\vee\underbrace{\text{仍在清單的 job 帶額外旗標}}_{\text{SameIdResumeLaw：只帶 prompt}}\vee\underbrace{\texttt{\textasciitilde/.claude/sessions/\{pid\}.json}\text{ 指向此 session 但 pid 已死}}_{\text{StaleRegistryLaw：resume 前移到 }\texttt{\textasciitilde/.ai-core/tmp/cc-stale-sessions/}}$$
$$\text{ContinuityLaw（門鈴）}: \text{開發端被退出}\to\text{開新開發端（清空上下文）}；\;\text{討論端被退出}\wedge\text{未標 O}\wedge\text{未超門檻}\to\text{依退出紀錄叫回原討論端}（\text{ViewsCleanRestoreLaw，session\_views.py offline\_ends}）$$
$$\text{RmRetryLaw}: \texttt{claude rm}\;\text{失敗}\to\text{重試 3 次（間隔 5 秒）}\to\text{仍失敗}\to\text{stderr 逐筆列出（--quiet 亦然）}\wedge\text{log 附 daemon 離線判讀}；\;\because\text{daemon 隨需啟動，無 Claude 視窗時離線}\to\text{已退休但 state 仍 blocked 的 job 無法確認已停（kill\_unconfirmed）}\to\text{待 daemon 在線的下一輪自動清}$$
$$\text{NoCapLaw}: \neg\text{設 agent views 數量上限}（\because\text{上限會擋住需要加開的窗；本機資源充足}）；\;\text{只清閒置}$$
$$\delta(\text{session-views-clean}) = \text{Scan}(\text{all}) \to \text{Keep}(\text{本窗}\vee\text{pin\_roles 討論端}\vee\neg\text{Retired}\wedge(\text{中心}\vee\text{pinned})\vee\text{程序忙碌或狀態未知}\vee\text{等回應}\vee\text{閒置}<\theta) \to \text{Exit}(\text{其餘含舊討論端},\;\text{WorktreeGuard}) \to \text{Log} \to \text{Restore}(\texttt{--bg --resume --name})$$
