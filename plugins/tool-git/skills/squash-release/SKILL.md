---
name: squash-release
description: "分批壓縮 release：main..{src} 依語意分組，逐組 commit-tree 落 main，預設分批；--single 降級單一 squash commit。User-only。"
argument-hint: "[override-source-branch] [--single] [--repo path]"
disable-model-invocation: true
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [batch-release-sop.formula.md, ../git-commit/references/commit-grouping.formula.md]
related: [git-commit, git-stage, prod-mode]
type: tool
context-cost: medium
destructive: true
scope: tool
---

# Squash Release
## 定義
$$\text{SquashRelease} = \text{WIPBranch} \xrightarrow{\text{diff}} \text{SemanticCommit(s)} \to \text{main}$$
$$\text{Release}(src, repo) = \text{Preflight}(src, repo) \to \text{Diff}(src) \to \text{Draft} \to \text{Gate} \to \text{Build}(src) \to \text{Verify} \to \text{Report}$$
## 規則
## BatchLaw（預設律）
> 手動把 dev commit 分批壓進 main ＝ 本律預設行為：請使用者跑 `/squash-release`，AI 不以 git 指令手做。

$$\overline{\texttt{--single}} \to \text{依}\;\texttt{references/batch-release-sop.formula.md}（\text{分組啟發式沿用}\;\texttt{commit-grouping.formula.md}\;\text{的 Signal/Cut/Ratio}）\text{分批 release；一功能／一段落一組；零 checkout 之 commit-tree 施作。禁止全量壓成單一 commit}$$
$$\texttt{--single} \to \text{降級為舊行為：單一}\;\texttt{git merge --squash}\;\text{commit（見 SingleMode）}$$
$$\text{Ratio}(N_{pending}) \le 1 \to \text{groups} = N_{pending}\;\text{（自動不分批，無需 --single）}$$
$$\text{資料 repo 啟發式}: \text{notes/memory/projects/\{slug\}}\;\text{以「專案／主題交付」為切點，禁止套用 code repo 的 skills/hooks 類別}$$
## 架構
references：`batch-release-sop.formula.md`、`commit-format.formula.md`；連線：batch-release-sop.formula.md、../git-commit/references/commit-grouping.formula.md。
## 流程
## RepoResolve
$$\text{repo} = \texttt{--repo}\;\text{path} \mid \texttt{cwd}\;\text{（通用：code repo 與資料 repo 皆適用）}$$

## src 偵測

```
src = $ARGUMENTS | git branch --show-current
(src = main) → ❌ "Already on main. Switch to your working branch first."
```

## SymlinkPreflight
$$\text{link} = \texttt{readlink .ai-core} \to \text{記錄}$$
$$\texttt{.gitignore} \ni \texttt{.ai-core} \wedge \big(\text{git ls-tree -r --name-only main} \mid \texttt{grep -c '\^\\.ai-core/'}\big) > 0 \to \text{ABORT}：\text{main 樹仍追蹤 .ai-core/，Build 會覆蓋 symlink}$$
$$\text{切換分支（如需）一律} \texttt{--no-overwrite-ignore}$$

## ProdGuard（prod 模式，SSOT＝`../prod-mode/references/prod-mode.formula.md` §五）

$$\texttt{python3 "\$(xpkg prod-mode scripts/prod\_share.py)" --repo \{repo\} guard --src \{src\}} \to exit{=}3 \to \textbf{ABORT}「\text{prod 模式中：例外檔仍被追蹤，請先 /prod-mode off}」$$

> 跨包定位 `xpkg`＝XpkgSh v1（i68 R1，ai-core-contract/references/plugin-layout-law.formula.md §一；同一 Bash 呼叫先定義）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }`
> hooks 在 core-foundation 包（PathLint X3，XpkgLocateLaw §一），與本 skill 不同包時以 `xpkg.py --kind hooks` 定位：同一 Bash 呼叫再接 `H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)")`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。

$$src{=}prod\;\vee\;\text{任一段樹含 ignore 例外檔} \to \text{BatchMode 每段 tree 改用}\;\texttt{prod\_share.py filter-tree \{seg\} --base main}（\text{例外檔不進 main 歷史，I1 E2}）$$

## Preflight(src)

$$\text{GateCheckLaw}: \texttt{python3 "\$(xpkg prod-mode scripts/prod\_gate.py)" --repo \{repo\} linear-check --src \{src\}} \to \text{lines 原樣列入 Report 前置}（\text{補 git 設定}\;\texttt{pull.rebase}／\texttt{merge.ff}；\;main..src\;\text{merge commit}；\;\text{未還原 stash}）；\;\text{只提醒不擋}$$
$$\text{ArchiveExpiry}: \texttt{python3 "\$(xpkg worktree-ledger scripts/archive\_tags.py)" expire --repo \{repo\}}\to due\neq\emptyset\to\text{Report 前置列「archive 標籤到期 n 個（≥ 30 天沒動或內容已在 dev）」}\wedge\text{使用者同意}\to\texttt{--apply}；\;\text{與上行 stash 提醒一起出，不擋壓縮}$$

$$\text{ConvergeCheck（MachineBranchLaw R}_6\text{）}: src\in\texttt{machine/*}\to\texttt{git fetch}\to\forall o\in\texttt{origin/machine/*}\setminus\{src\}:\;n_o=|\texttt{git cherry \{src\} \{o\}}\text{ 之 + 行}|>0\to\text{Gate 前置列「未聚攏 }o\text{：}n_o\text{ 筆」並建議先聚攏}（\text{規則 SSOT＝}\texttt{ai-core-contract/references/machine-branch-law.formula.md}）$$

並行：`git status --porcelain` & `git log main..{src} --oneline` & `git merge-base main {src}`

```
(clean & has_wip)                    → proceed
~clean                                → ❌ "Working tree not clean. Stash or commit first."
~has_wip                              → ℹ️ "{src} is already up to date with main."
merge-base(main,{src}) ≠ rev-parse(main)  → NonLinearDegrade（main 非 {src} 祖先，或歷史含 merge commit）
```

## NonLinearDegrade
$$\text{merge-base}(main, src) \neq \text{main} \to \begin{cases}
\texttt{--single} & \to \text{允許：走傳統}\;\texttt{git merge --squash}（\text{天然吃衝突/非線性}） \\
\text{default（分批 commit-tree）} & \to \text{ABORT}：\text{「main 非 \{src\} 祖先或含 merge commit，commit-tree 分批要求線性歷史；請改用 --single 或先 rebase」}
\end{cases}$$

## Diff(src)

並行：`git diff main...{src} --stat` & `git log main..{src} --reverse --first-parent --format='%h %ad %s'`（BatchMode）或 `git diff main...{src}`（SingleMode）& `git log main --oneline -5`

```
diff/commit-log → classify(add | fix | update | refactor | remove)；BatchMode 依 commit-grouping.formula.md 分組
```

> WIP commit 訊息（v1/v2/...）本身**不單獨作為歸納依據**，但可作 `commit-grouping.formula.md` 之 Scope 訊號輔助；分組主依 diff 內容判斷。

## Draft

載入 `references/commit-format.formula.md` → 依格式規則生成 title + body；BatchMode 每組各自生成一則。

> TitleLaw：title 描述該組**主要功能**（如 `add: video-create pipeline with depth parallax`），禁「依日期切段＋高頻詞」堆疊（如 `add: note, session_views, notify-run, session-develop (4 commits, 2026-10-15)`）；日期／筆數可放 body。

## SecretScan（Build 前，BatchMode 專屬）

$$\texttt{gitleaks git --log-opts="main..\{src\}" -c \textasciitilde/.config/gitleaks/gitleaks.toml} \to \text{leaks} > 0 \to \text{ABORT}$$

> commit-tree 繞過本機 pre-commit，故 Build 前補跑一次；Gate 預覽需標註「本次 Build 經 commit-tree，繞過 pre-commit，已另跑 gitleaks 掃描 main..{src}」。

## Gate

$$\text{gate} = \text{Preview}(\text{組別表}) \to \text{approval} \to \text{Build} \mid \sim\text{approval} \to \text{abort}$$

```
📋 Squash Release Preview（BatchMode: {M} 組 / SingleMode: 1 組）
──────────────────────────────────────────
Source:  {src}  ({N} commits pending)
Target:  main
⚠️ commit-tree 繞過 pre-commit；已跑 gitleaks main..{src}：{0 leaks | 詳情}

組 1/{M}: {涵蓋 dev commit 範圍}
┌──────────────────────────────────────────
│ {title_1}
│
│ {body_1}
└──────────────────────────────────────────
組 2/{M}: ...
```

**詢問確認後才執行**，若使用者拒絕則完全停止。

## Build(src)

### BatchMode（預設）

```bash
xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }   # XpkgSh v1（plugin-layout-law §一）
PS=$(xpkg prod-mode scripts/prod_share.py) || exit 3
old=$(git rev-parse main)
parent=$old
for seg in ${segments}; do    # seg = 該組最後一個 dev commit
  tree=$(python3 "$PS" --repo "$repo" filter-tree $seg --base main) || exit 1   # 無例外檔＝原樹（prod-mode 屬 core-session 包，迴圈前已定位）
  parent=$(git commit-tree $tree -p $parent -m "$(cat <<'EOF'
{title_i}

{body_i}

Co-Authored-By: {model} <noreply@anthropic.com>
EOF
)") || exit 1
done
echo "new=$parent old=$old"
```

上一段只造物件、不動分支；**另開一條指令**寫字面 sha（h45 在執行前檢查，看不到變數的值）：

```bash
git update-ref refs/heads/main {new} {old}   # 原子快轉，帶舊值檢查；整段樹與 dev 相同 → h45 放行
```

- 全程停在 {src}、工作區零接觸；**禁** checkout／merge --squash／reset／stash／`--no-overwrite-ignore` 以外的分支切換／`--no-verify`。
- 詳細 Segment/Ratio 規則見 `references/batch-release-sop.formula.md`。

### SingleMode（`--single`）

```bash
git checkout --no-overwrite-ignore main
git -c merge.ff=true merge --squash {src}   # LinearLaw：全域 merge.ff=only 會連 squash 一起擋，單次放行（壓縮本身不產生 merge commit）
git commit -m "$(cat <<'EOF'
{title}

{body}

Co-Authored-By: {model} <noreply@anthropic.com>
EOF
)"
```

```
~clean_merge → git merge --abort → git checkout --no-overwrite-ignore {src}
             → ❌ "Merge conflict in: {files}. Aborted."
```

## Verify（BatchMode 專屬）

$$\text{tree}(src) = \text{tree}(main) \;\wedge\; |\texttt{git diff src main}| = 0 \quad \text{不符} \to \texttt{git update-ref refs/heads/main \{old\}} \to \text{ABORT 並回報}$$

## PostBuildScan（BatchMode 專屬，Verify 後、push 前）

$$\texttt{gitleaks git --log-opts="origin/main..main" -c \textasciitilde/.config/gitleaks/gitleaks.toml} \to \text{leaks} > 0 \to \text{逐筆確認為誤報} \to \texttt{.gitleaksignore}\;\text{補新 commit 指紋} \to \text{FoldLaw 重建最後一組（指紋檔併入）} \to \text{重掃至 0}；\;\text{真機敏值} \to \texttt{update-ref}\;\text{回 \{old\}}，\text{ABORT}$$

> 壓縮後 commit hash 全換，`.gitleaksignore` 裡綁舊 commit 的指紋（`{commit}:{檔}:{規則}:{行}`）失效，Build 前只掃 `main..{src}` 抓不到；pre-commit 掃暫存區用的則是不帶 commit 的指紋（`{檔}:{規則}:{行}`），兩種要分開補。

## MachineAlign（Verify 後；src ∈ `machine/*` 專屬，MachineBranchLaw R₇）

$$tree(main)=tree(src)\to\texttt{git update-ref refs/heads/\{src\} main \{old\_src\}}\;(\text{CAS，樹相等＝工作區零接觸；SingleMode 先 }\texttt{checkout --no-overwrite-ignore \{src\}}\text{ 再 update-ref})；\;\neq\to\text{不動 src，Report 列差異交使用者}$$

> 理由：BatchMode 後 main 不再是 src 祖先，下次 Preflight 會落入 NonLinearDegrade；重設到新 main 才能續用同一條分支。其他機器下次開工依 R₇ 自行 `rebase --onto origin/main {錨點}`。

## Report（前置）

$$\text{執行}\;\texttt{python3 "\$H/aicore\_symlink\_guard.py"}（\text{檔案不存在則略過}）\to \text{輸出非空} \to \text{併入 Report}$$

```
✅ Squash release complete（BatchMode: {N}→{M} commits | SingleMode: squashed）

Source:  {src}
Target:  main
{BatchMode: 各組 hash + title 列表 | SingleMode: {short-hash} {title}}
{SymlinkGuard 輸出（若非空）}

未提交 {n}｜main..{src} {k}｜main={src} {是/否}   ← Clean（batch-release-sop），不符先處理；多餘組見 FoldLaw
Suggested next steps:
  git -C {repo} push origin main   ← 本 skill 不推，使用者自己 push
  git branch -d {src}         ← delete source branch (optional；src ∈ machine/* 時不刪，改下一行)
  git -C {repo} push --force-with-lease origin {src}   ← machine/* 已 MachineAlign 重設到新 main
```

---

$$\delta(\text{squash-release}) = \text{RepoResolve} \to \text{WIPBranch}(src) \to \text{ProdGuard}(\texttt{guard}) \to \text{SymlinkPreflight} \to \text{Preflight}(\text{ConvergeCheck}{\wedge}\text{clean}{\wedge}\text{has\_wip}{\wedge}\text{linear}) \to \text{NonLinearDegrade}(\texttt{--single}\mid\text{ABORT}) \to \text{Diff}(\text{stat+log}) \to \text{Draft}(\text{commit-format.formula.md}) \to \text{SecretScan}(\text{gitleaks main..src}) \to \text{Gate}(\text{組別表}{\to}\text{approve}) \to \text{Build}(\text{BatchMode: commit-tree}\mid\text{SingleMode: --squash}) \to \text{Verify}(\text{tree-equal}) \to \text{PostBuildScan}(\text{gitleaks origin/main..main}) \to \text{MachineAlign}(src\in\texttt{machine/*}) \to \text{aicore\_symlink\_guard.py} \to \text{Report}$$
