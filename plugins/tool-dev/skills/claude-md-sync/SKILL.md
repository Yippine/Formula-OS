---
name: claude-md-sync
description: "AI Core CLAUDE.md 受管區塊同步：SSOT 在本 skill references；裝 global／project、三方比對推送或回補、重複副本警告移除。"
argument-hint: "[plan|apply|install --scope global|project|backfill {target}] [--only R..] [--keep R..]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: true
blocked-by: []
blocks: []
references: [CLAUDE.ssot.md]
related: [ai-core-sync, statusline-sync, formula-os-release]
scope: tool
---

# claude-md-sync
## 定義
$$\text{ClaudeMdSync} = \text{Plan}(\text{唯讀 dry-run}) \to \text{Gate}(\text{使用者確認}) \to \text{Apply}(\text{backup} \to \text{write} \to \text{ledger}) \to \text{Report}$$

**退場中**：常駐規範已搬到 core-foundation h26（`ai-core-contract/references/ai-core-resident.formula.md`，SessionStart＋SubagentStart 注入主線與子代理）與 h27（使用者層 config `user-prefs.md`）；SSOT 只剩指路 stub，**禁再往 SSOT 加內容**。第二批＝stub 全刪＋本 skill 封存（出處見 `resources/ledgers/cases.ndjson`）。

腳本：`S=${CLAUDE_SKILL_DIR}/scripts/cmsync.py`。

## 規則
### SSOT 律
$$\text{SSOT} = \texttt{\$AI\_CORE\_SSOT\_DIR/.claude/skills/claude-md-sync/references/CLAUDE.ssot.md}\;（\text{KC 端第一手來源，git 追蹤}）$$

$$\text{讀}：\text{KC SSOT} \succ \text{隨 skill 分發之 references（plugin 快取，唯讀）}；\;\text{寫（回補）}：\text{只寫 KC SSOT（}\neg\text{KC 以外任何位置）}，\nexists\text{KC} \to \text{exit 3，永不寫 plugin 快取}$$

$$\text{KC 根目錄 CLAUDE.md 不保留}（\text{內容整份即 SSOT}）$$

### 受管區塊律

$$\text{Block} = \texttt{<!-- ai-core:begin v\{sha8\} -->}\;\text{SSOT}\;\texttt{<!-- ai-core:end -->}；\;\text{比對／更新／移除只動區塊，區塊外專案內容恆保留（}\neg\text{刪改）}$$

$$\text{Legacy（無標記舊版）} = \text{H1「AI Core — CLAUDE.md」} \cup \text{H2} \ni \{\text{子代理人傳播協議, Entity-First, Trigger Map, Top-5 Schema, SecretHygiene}\}$$

### 三方比對（基準＝\texttt{\textasciitilde/.claude/.claude-md-sync.json}）

$$\text{State}(cur, ssot, base) = \begin{cases} cur = ssot & \to \text{in-sync} \\ cur = base \ne ssot & \to \text{ssot-newer} \to \text{push} \\ cur \ne base = ssot & \to \text{drift} \to \text{問使用者是否 backfill 回 SSOT} \\ cur \ne base \ne ssot & \to \text{conflict} \to \text{列 diff 讓使用者挑} \\ base = \emptyset & \to \text{no-baseline} \to \text{列 diff 詢問} \end{cases}$$

### Gate

$$\text{Plan} \to \text{表列}\{repo, state, action, rest\_chars, warn\} \to \text{使用者確認（可 --keep 排除）} \to \text{Apply}；\;\text{ask／wrap-ask／drift／conflict}\;\text{不自動處理}$$

$$\neg\text{apply}\;\Leftarrow\;\text{未跑 plan}\vee\text{未經使用者確認}；\;\neg\text{無 backup 覆寫}；\;\neg\text{替其他 repo 自動 commit（只改工作目錄，commit 由各 repo 自行處理）}$$

## 架構：安裝點與重複副本

備份目錄：`~/.claude/_claude-md-sync-backup-{ts}/`。

$$\text{Scope} \in \{global = \texttt{\textasciitilde/.claude/CLAUDE.md},\; project = \texttt{\{repo\}/CLAUDE.md}\}；\;\text{Repos} = \texttt{AI\_CORE\_REPOS\_DIR}/\!*\!/.git \cup \text{KC}（\texttt{\textasciitilde/.ai-core/config/.env}）$$

$$global\;\text{已就位} \wedge project \ni \text{Block}\vee\text{Legacy} \to \begin{cases}\text{區塊外無內容} & \to \text{delete（整檔）} \\ \text{有專案內容} & \to \text{strip（只去 AI Core 段）}\end{cases} + \text{警告「未裝 global 的機器／他人 clone 收不到規範，確認即自負」}$$

> 子代理讀得到 global 與 project 兩份 CLAUDE.md、讀不到 output-style→ global 在即子代理照收 δ；output-style 由各 repo `.claude/settings.json` 的 `outputStyle` 決定，與本 skill 無關。

## 流程：指令

```
python3 "$S" plan [--only R..]                    # 唯讀：global 狀態＋各 repo 動作 JSON
python3 "$S" apply --yes [--only R..] [--keep R..] [--force-global]
python3 "$S" install --scope global|project [--repo P]
python3 "$S" backfill {target} [--yes]            # 無 --yes 只預覽 diff
```

$$\delta(\text{claude-md-sync}) = \text{SSOT}(\text{KC references}) \to \text{Plan}(\text{三方比對 global} + \text{Legacy/Block 偵測 repos}) \to \text{Gate} \to \text{Apply}(\text{backup} \to \{install \mid push \mid strip \mid delete\} \to \text{ledger}) \sqcup \text{Backfill}(\text{drift} \to \text{KC SSOT only})$$
