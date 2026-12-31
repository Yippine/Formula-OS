---
name: git-commit
description: "讀全部異動自動分組，逐組暫存＋英文 title 後直接 commit（非 main）；--amend／歸屬不明／--confirm 才問；--single 單一。"
argument-hint: "[--patch] [--single] [--amend] [-m \"title\"] [--confirm] [--chained]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [references/commit-grouping.formula.md]
related: [git-stage, gitignore-sync, squash-release]
type: tool
context-cost: medium
disable-model-invocation: false
scope: tool
---

# git-commit

## 定義
$$δ(git-commit) = BranchLaw(¬main)→SymlinkPreflight→CollectSessionFiles→DedupFilter→DiffReview→StagedForeignGuard(他人暫存先移出，收完放回)→Group(commit-grouping.formula.md|`--single`)→∀ g_i:(Stage(default|`--patch`)→DraftMessage(commit-format.formula.md))→TitleLint(¬CJK)→ItemRoute→Gate(例外才問；組別表對話全文)→∀ g_i: Commit(¬--no-verify)→AutogenSweep(index.json 補收)⊕BackupLaw(`*.bak-*`→ignore)→CleanCheck(未提交 n)→AicoreCompanion(`aicore_commit.py --apply`)→BranchReap(`branch_reap.py --no-integrate`)→CloseoutPush(`closeout_push.py --apply`)→aicore_symlink_guard.py→Report$$

`git-stage`（維持純暫存原語，不變動）的超集：**預設即自動分批**——讀全部異動內容（不只檔名），依 `references/commit-grouping.formula.md` 逐組「暫存→生成訊息→commit」，N 個檔案 → M 個語意 commit（`M ≪ N`）。單一主題自動只成一組；`--single` 降級為傳統單一 commit。預設直接 commit，只有 `--amend`／歸屬不明檔／`--confirm` 停下確認。

## 規則
### BranchLaw（前置檢查，優先於一切）
$$branch = `git branch --show-current`$$

$$branch = `main`→ABORT: 「禁止直接 commit 到 main，請切換至 dev（main 合併走 squash-release，由使用者親自執行）」$$

$$ProdShareHook: branch = `prod`→分組前先跑 `python3 "$(xpkg prod-mode scripts/prod_share.py)" sync --apply`（例外清單內新檔自動 -f，併入本次分組）$$

> 跨包定位 `xpkg`＝XpkgSh v1（i68 R1，ai-core-contract/references/plugin-layout-law.formula.md §一；同一 Bash 呼叫先定義）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }`

### SymlinkPreflight
$$link = `readlink .ai-core`→記錄；`.gitignore`∋`.ai-core`→本 skill 不 checkout/merge，略過 ls-tree 檢查$$

### ItemRoute（跨工具認領與提交）

開發前按 `task-run` 認領。已綁 task item 的每一組提交（含補收）必走下列入口，只有未綁任務的一般提交沿用原指令。Codex／agy 改 FOS 先綁定任務、建立獨立 worktree，認領成功後開工。沿用 BranchLaw、SizeGate 和 h45，Claude 沿用原合併流程。

- `direct`　一般調研與開發可直接提交。回填提交雜湊與驗收結果後釋放。
- `claude-pr`　Codex／agy 修改 FOS 只可提交施工分支。依 skill-update 的 FosRoute 選 dev 或 pr-base，登記保留工作樹，於交接記錄 ACS、Task-Item、PR 與最新 SHA。Claude 外派沙盒只交補丁，由派工端代辦。退回由原工具續修同一分支，換窗先釋放再認領。Claude 對最新 SHA 通過且測試、風險審核均過關，才可依 LinearLaw 合併。審查、合併與發布由 Claude 負責。新提交須再審。
- `h45`　Claude 修改 FOS 維持現有測試與高風險審核。
- 以 FOS 正本發布技能為識別，暫存檔案含 h45 所管技能、hook、高風險檔或宿主設定即整組走 FOS。改名檢查新舊路徑。分支中任一組為 `claude-pr`，全分支均需送審。此入口管提交，遠端審核與合併另由審核者執行。

## 架構
`scripts/item_commit.py` 讀 Git 暫存區、宿主與主工作樹的 item 認領，核對工具、對話與 ACS，附 AI-Tool、ACS、Task-Item、AI-Time、Review-Route。追溯用 `git log --all --fixed-strings --grep="Task-Item: {task}#{item}"`，再查對應 ACS 和任務帳。
references：`commit-grouping.formula.md`｜契約：references/commit-grouping.formula.md｜連線：git-stage、gitignore-sync、squash-release

## Steps

$$CollectSessionFiles→DedupFilter→DiffReview$$：復用 `git-stage` 的 CollectSessionFiles / DedupFilter / DiffReview 三步（見 `git-stage` SKILL.md），推導 $F_{stage}$。

$$StagedForeignGuard: F_{pre} = `git diff --cached --name-status`；F_{foreign} = F_{pre} ∖ F_{stage}≠∅→記錄原樣（含 R 搬檔之新舊路徑）→`git restore --staged` F_{foreign}（只動索引，不碰工作目錄）→各組 Commit 完（含 HookFail STOP／abort）→逐條放回暫存（`git add` 新路徑＋`git rm --cached` 舊路徑）→核對 `git diff --cached --name-status` = F_{foreign}；Report 註明「已暫時移出並放回 |F_{foreign}| 個他人暫存檔」$$

$$AutogenSweep: F_{stage}∩`.claude/skills/**`≠∅∧`.claude/skills/index.json` 有差異→併入 skill 改動同組（或最後一組）；Commit 後再驗一次（hook 可能事後重產）→仍有差異→補一組 `update: regenerate skills index`$$

> ∵ index.json 是 skill 改完後自動重產的索引（hooks／外掛發布會讀，不能 ignore）。

$$BackupLaw: f∈Δ∧f ~ `*.bak-*`→¬提交∧¬留著當「刻意不收」→`.gitignore` += `*.bak-*`（已入 gitignore-sync 模板；檔留硬碟）→該 .gitignore 變更併入本次分組$$

$$Group = {
`--single`｜→groups = {F_{stage}}（單一組）；
default｜→讀 ∀ f∈F_{stage} 的 diff 內容→依 `references/commit-grouping.formula.md`（Signal/Cut/Ratio）分組→{g_1,…,g_M}
}$$

$$∀ g_i: Stage(mode) = {
default｜→`git add` f∈g_i（精準路徑，嚴禁 `git add .`）；
`--patch`｜→復用 git-stage --patch：逐 hunk 確認→`git apply --cached`（hunk 級拆分承接跨主題單檔案）
}$$

$$∀ g_i: DraftMessage(g_i) = Classify(diff(g_i)→add|fix|update|refactor|remove)→Title(英文，SameType 逗號/DiffType 分號)→Body(Σ"- {type}: {concrete desc}")$$

> Title/Body 規則完整定義見 `squash-release/references/commit-format.formula.md`（本 skill 復用，不重複條文）。`-m "title"` 提供時覆蓋自動生成的 title，body 仍自動生成。

$$ClaudeTrailer = `Co-Authored-By: {RunningModelDisplayName} <noreply@anthropic.com>` + { ∃ `Claude-Session:` url∈session context｜→`Claude-Session: {url}` ； 否則｜→∅ }$$

> `{RunningModelDisplayName}` 恆解析自當前實際執行模型（環境自報），禁止寫死特定模型名。

## TitleLint → SizeGate → Gate

$$TitleLint: ∀ g_i: title_i∋[CJK∪全形]（`U+2E80–9FFF, F900–FAFF, FE30–FE4F, FF00–FFEF`）→改寫為英文後再進 Commit；機械後盾=`~/.githooks/commit-msg`（device-setup canonical，擋 title 不擋 body）$$

$$SizeGate: ∀ g_i: Stage 後∧本 repo 為 FOS 開發機（有 skill-audit 的 size_scan）→`size_scan.py --staged`；exit 1（新上帝檔∨baseline 變大）→STOP 回報明細，依 SizeLaw §四拆檔後重來；機械後盾=`h36_size_gate.py`（PreToolUse 擋 git commit）$$

$$AutoCommitLaw: 使用者唯一判準=title 無中文∧已由 TitleLint＋commit-msg hook 機械保證⇒預設不問 y/N，組別表照印後直接逐組 Commit$$

$$Gate = { `--amend`∨F_{stage} 含歸屬不明檔（DedupFilter 無法判定本 session 異動）∨`--confirm`｜→一次預覽組別表→y: 逐組 Commit | N/其他: abort（保留暫存區）； default｜→印組別表（GateFullTextLaw 格式）→直接逐組 Commit }；`-y` 保留為相容旗標（等同 default）$$

```
📋 git-commit Preview（{M} 組）
──────────────────────────────────────────
Branch:  {branch}

組 1/{M}: {files/hunks 範圍}
┌──────────────────────────────────────────
│ {title_1}
│
│ {body_1}
└──────────────────────────────────────────
組 2/{M}: ...
```

$$GateFullTextLaw: 組別表（每組檔案範圍＋title＋body）恆以一般訊息全文印在對話中；需詢問時 **禁**只放在 AskUserQuestion 選項 preview 或摘要；AskUserQuestion 僅可用於 y/N 選擇本身$$

## Commit

已綁任務的每組先跑 `python3 "${CLAUDE_SKILL_DIR}/scripts/item_commit.py" {task} {item} {acs}` 查路線，失敗即停。通過後用同指令加 `--message < "$draft" > "$msg"`，讀取標題、正文及適用的共同作者行，僅產出訊息。兩個檔皆為私有暫存檔。Claude 專屬署名僅用於 Claude。

$$ItemCommit: 檢查成功 ∧ 暫存區未變 → 獨立 Bash 呼叫 `git commit -F "$msg"` → HookLaw；已核准修訂 → 查路線、產生訊息與提交三步都加 `--amend`；任一步失敗或暫存區改變 → 停下重查。提交指令直接交給宿主，禁止包在腳本或子行程。$$

以下只適用未綁任務的一般提交。

$$∀ g_i∈groups（依序）: `git add` f∈g_i→`git commit -m "$(cat <<'EOF'` … `EOF)"`$$

```bash
git commit {--amend if requested, 僅單組時適用} -m "$(cat <<'EOF'
{title_i}

{body_i}

Co-Authored-By: {model} <noreply@anthropic.com>
{Claude-Session line if present}
EOF
)"
```

$$HookLaw: 每組皆走一般 `git commit`（pre-commit gitleaks 每組都跑）；禁止 `--no-verify`；禁止解除/繞過 `core.hooksPath`$$

$$HookFail(g_i)→原樣回報 pre-commit hook 輸出→STOP（已成功的前 i{-}1 組保留，不回滾；不重試繞過、不自行遮罩後強推）$$

## CleanCheck

$$n = |`git status --porcelain`|→Report 必印「未提交 n」；n>0→逐檔標歸屬{他窗／歸屬不明（留給該窗）, 自動重產檔→AutogenSweep, 備份檔→BackupLaw}；使用者要「全乾淨」⇒n=0 才算完成；**禁**只看「多了幾筆 commit」宣稱完成$$

## AicoreCompanionLaw

$$CleanCheck 後恆跑：`python3 "$H/aicore_commit.py" --apply`（`~/.ai-core` 資料 repo；本 repo 即 .ai-core 時同樣適用）→依區域分組{.gitignore,memory,notes,personas,self,config+schedule+plugins,projects,videos 非 resources,videos/*/resources/{slug} 逐片} 逐組 commit（英文 title、gitleaks 照跑）；10 分鐘內仍在寫的檔延後（影片整個 slug 延後）留給該窗；main／已有他人暫存→拒；result=`hook-fail`→原樣回報 STOP；Report 加一行「.ai-core：M' 組、未提交 n'（延後原因）」$$

$$MachineBranch: `~/.ai-core` 只寫本機 `machine/{機器}`；輸出帶 `warn` (不在 machine 分支)→Report 原樣列一行，不擋；push 只推本機那條、聚攏與併 main 規則 SSOT＝`ai-core-contract/references/machine-branch-law.formula.md`$$

> 任何 repo 跑 git-commit（含 session-next 鏈呼叫）都會帶上 .ai-core；機械後盾＝h3 H3-AICORE（開發端收工時 .ai-core 逾 100 個 30 分鐘未動的未提交檔即擋一次）。

## BranchReapLaw

$$AicoreCompanion 後恆跑：`python3 "$H/branch_reap.py" --repo . --apply --idle-hours 0.5 --no-integrate --quiet`→已併且閒置逾 30 分鐘的施工分支／工作目錄當場回收；符合 worktree-ledger 的退件／放棄分支先封存再回收；其餘未併提交交 h13 SessionStart 背景回收；本步有行程在內或有未提交改動的 worktree 保留；prod 模式 repo 整個略過；Report 加一行「分支回收：r 支」（r=0 省略）$$

- **恆不動**：暫停中 ACS 的施工分支——明示 `branch_reap.py --hold {b} --acs {acs}`（`git config branch.{b}.reaphold`；`--release` 解除），或未封存 task 交接包提到分支／工作目錄名即自動保留；之後會再啟動的 worktree，開發端交棒前**必登記**其一。
- **hold 來源**（`worktree-ledger`）：第一來源＝每 repo 一本的 worktree 帳本 `personas/fos/ledgers/worktree.{repo}.yaml`（keep＝恆不動＋`git worktree lock --reason acs:{acs}`；有主且 released／reap＝照常判）；帳本外照舊讀 reaphold／交接包；lock 一律視為 held。`--hold／--release` 已改寫帳本。
- **本步之前**先收本 ACS 的 worktree：要續用 → `worktree_ledger.py keep {b} --acs {acs} --purpose …`；其餘 → `worktree_ledger.py close --acs {acs}`（released 交回回收器）；非 ACS 窗略過。回收器 `--apply` 每輪收尾 `sync`：已回收者移出帳本、未登記 worktree 補登（owner 未知）、reaphold 遷入。
- **已併判準**：dev／main 被 squash 改寫後改用「等價基點」判內容是否已在；cherry-pick 時手修過衝突（patch-id 變了）但每筆提交在 dev 都有同作者＋同作者時間＋同標題的分身＝已併（h19 與回收器共用 `branch_reap.analyze`）。工作目錄已收、只剩分支者不等閒置時數，內容已在 dev 即收。
- **同窗回收**：已併的施工分支交由 `branch_reap.py --repo . --apply --no-integrate` 收尾。帳本登記為本 ACS 自建且已明確退件／放棄者，同一指令先打 `archive/{分支}`，再回收分支及乾淨的 worktree，無須請使用者批准或代操作。退件／放棄標記依 `worktree-ledger`，有未提交或忽略檔案的目錄原地保留。
- **背景回收**：一般分支 dirty 閒置 ≥ 24h 且無 hold → SessionStart 回收時提交 wip 快照、打 archive 標籤保留；h13 每 6 小時 `--all` 掃 ~/Projects＋Repo 存放地（沒人開窗的 repo 也收）；無 dev 的 repo 以 main／master 判定是否已併，已明確退件／放棄者依 worktree-ledger；回收器自身 git 一律 `--no-optional-locks`（∵ `git status` 會刷新 index 時間）。
- **三層接手**：本步（剛施工完的窗）→ h13 SessionStart 背景回收（換窗／舊窗被退出／隔天皆涵蓋）→ h19 放行內容已在 HEAD 的 `git branch -D`。

## CloseoutPushLaw

$$BranchReap 後恆跑 `python3 "${CLAUDE_SKILL_DIR}/scripts/closeout_push.py" --apply`〔有 ACS 加 `--acs {acs}`〕→Report `推送：{repo} {branch} {result}`；FOS 正本 repo＝本卡檔提交∧push(AI Core machine/*, KC dev)∧回報 `fos` 領先數；其他專案＝專案 repo 只提交∧push(AI Core∪專案獨立 .ai-core)；`failed`≠∅→原樣回報，¬(--force∨--no-verify)；邊界 SSOT＝腳本檔頭$$

## DriftEachRound

$$本次 commit 含 `.claude/(skills|hooks)/**`∧∃ `.claude/skills/formula-os-release/scripts/fos_drift.py`（KC 專屬）→`python3 .claude/skills/formula-os-release/scripts/fos_drift.py --kc . --brief`→一行併入 Report；只比對、¬發布；外部 repo（無此腳本）→略過$$

## ViewMark（AgentViewsLaw）

$$¬`--chained`（非 session-next 鏈呼叫）∧至少一組已 commit→`python3 "$(xpkg sessions-contract scripts/session_views.py)" mark-code $CLAUDE_CODE_SESSION_ID C --apply`（名稱未登記即略過；開發端收工後由 h3 tail-sync 退出 agent views，討論端不退）$$

## Report（前置）

$$執行 `python3 "$H/aicore_symlink_guard.py"`（檔案不存在則略過）→輸出非空→併入 Report$$

```
✅ {M} 組 commit 完成（N 個檔案 → M 個 commit）
1. {short-hash_1} {title_1}
2. {short-hash_2} {title_2}
...
未提交 {n}（n>0 逐檔：{path} → {歸屬／處置}）
.ai-core：{M'} 組 commit、未提交 {n'}（延後：{slug／原因}）
分支回收：{r} 支（r=0 省略）
↩ 撤回：git reset --soft HEAD~{M}（未 push 前皆可，異動保留在暫存區）
{若有 SymlinkGuard 輸出：⚠️ aicore_symlink_guard 提示}
```

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)")`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
