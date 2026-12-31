# Batch Release SOP（分批壓縮律）

$$\text{BatchRelease}(dev \to main) = \text{Anchor} \to \text{Segment} \to \text{Ratio} \to \text{Build} \to \text{Verify}$$

## 原則

$$\text{一組} = \text{一個功能} \vee \text{一個段落}；\quad \overline{\text{全 dev 壓成 1 commit}}（\text{壓縮過頭}）\wedge \overline{\text{逐 commit 原樣搬}}（\text{沒壓縮}）$$

## Anchor（釋出基準點）

$$\text{Anchor} = \max\{c \in \text{dev} \mid \text{tree}(c) = \text{tree}(main)\}\quad\text{（上次 release 點，以樹相等判定，不靠 merge-base）}$$

$$\text{Pending} = \text{Anchor}..\text{dev}\;\text{（依時間序，不重排）}$$

## Segment（切段律）

$$\text{Cut}(c_i, c_{i+1}) \Leftarrow \text{FileSet}(c_i) \cap \text{FileSet}(c_{i+1}) = \emptyset \;\wedge\; \text{Topic}(c_i) \neq \text{Topic}(c_{i+1})$$

> 完整分組訊號（Signal/Cut/Ratio 三段）SSOT 見 `../../git-commit/references/commit-grouping.formula.md`；本節只補 squash 場景特有的連續區間限制。

- **Topic 定義依 repo 型態**（不寫死 skills/hooks）：code repo 以同一 skill／hook／模組的交付為單位；資料 repo（notes/memory/projects/{slug}）以「專案／主題交付」為單位。WIP save point（v1/v2、fix typo、續寫）**併入前一段**。
- **只切連續區間，不跨段挑選**：每組的樹必須是 dev 上真實存在過的樹（曾被 hook／驗收跑過），禁止重排造出從未存在的中間狀態。
- 同一功能被中間無關 commit 隔開（如 A→B→A'）：A' 若 <20 行小修，仍獨立一組並在 title 標明 follow-up，不回頭合併 A。

## Ratio（比例律）

$$N_{pending} \le 5 \to \text{groups} = N_{pending}\;\text{（已是語意 commit，1:1）}$$

$$5 < N_{pending} \le 30 \to \text{groups} \approx \lceil N_{pending}/3 \rceil$$

$$N_{pending} > 30 \to \text{groups} \in [10, 15]\;\text{（100 個 WIP 約 10–15 組；先依 Segment 切，過多則併同 Topic 相鄰段，過少則拆大段）}$$

$$\text{單組上限}: \text{files} \le 40 \;\wedge\; \text{topic} = 1\;\text{；超過則再切}$$

## Build（施作，零 checkout）

```bash
# PS＝prod_share.py 路徑，定位見 SKILL.md BatchMode
old=$(git rev-parse main)
parent=$old
for seg in ${segments}; do                     # seg = 該段最後一個 dev commit
  tree=$(python3 "$PS" --repo "$repo" filter-tree $seg --base main) || exit 1   # 濾掉例外檔；無例外檔＝原樹
  parent=$(git commit-tree $tree -p $parent -m "${msg}") || exit 1
done
echo "new=$parent old=$old"
# 另開一條指令、寫字面 sha（h45 執行前檢查，看不到變數）：git update-ref refs/heads/main {new} {old}   帶舊值檢查的原子快轉
```

- 全程停在 dev、工作區零接觸；**禁** checkout／merge --squash／reset／stash／push／`--no-verify`。
- msg 依 `commit-format.formula.md`（type 開頭、SameType 逗號／DiffType 分號、body 逐條 `- type: desc`）；WIP 訊息不單獨作歸納依據（可作 Scope 輔助訊號，見 commit-grouping.formula.md），主看 diff 內容。非 ASCII 字元 0。Co-Authored-By 恆用 `{RunningModelDisplayName}`，禁止寫死模型名。
- Build 前必跑 `gitleaks git --log-opts="main..dev" -c ~/.config/gitleaks/gitleaks.toml`（見 SKILL.md SecretScan）：commit-tree 繞過本機 pre-commit，此為唯一事前把關。

## NonLinear（降級）

$$\text{merge-base}(main, dev) \neq \text{rev-parse}(main) \to \text{ABORT}（\text{改用 --single}）\quad\text{（commit-tree 要求線性歷史；有 merge commit 或 main 非 dev 祖先即不適用本 SOP）}$$

## Verify（驗證閘）

$$\text{tree}(dev) = \text{tree}(main) \;\wedge\; |\texttt{git diff dev main}| = 0$$

$$\text{不符} \to \texttt{git update-ref refs/heads/main \{old\}} \to \text{ABORT 並回報}（\text{原子回退，不需 reset --hard}）$$

$$\text{Clean}（收尾必驗）: \forall r:\; |\texttt{git status --porcelain}|=0 \wedge |main..dev|=0 \wedge main=dev\;\text{；不符逐 repo 列出（不靜默）}$$

## FoldLaw（多餘組併前）

$$main\;\text{已有本輪未推送組}\;(main \notin \text{ancestors}(origin/main)) \wedge \text{補提交後再壓多出 1 組} \to c' = \texttt{commit-tree}(\text{tree}(dev),\,\texttt{-p}\;main\texttt{\^{}},\,\text{msg}(main)\oplus\text{新 body}) \to \texttt{update-ref main } c'\;\{old\} \to \texttt{update-ref dev } c'\;\{old\}$$

> 等同 `--amend` 但不 checkout；帶舊值＝CAS。$main \in \text{ancestors}(origin/main)$（已推送）→ **禁**改寫，照常另成一組。

## 交付

$$\text{Report} = \{\text{Anchor},\; \text{groups}(hash + title),\; \text{main}\;old \to new,\; \text{ahead origin/main}\} \to \text{使用者親自}\;\texttt{git push origin main}$$

$$\delta(\text{BatchRelease}) = \text{Anchor}(\text{tree-equal}) \to \text{NonLinear}(\text{ABORT}\to\texttt{--single}) \to \text{Segment}(\text{連續}\cdot\text{同 Topic（依 commit-grouping.formula.md）}\cdot\text{WIP 併前}) \to \text{Ratio}(\le5{:}1{:}1 \mid \le30{:}N/3 \mid >30{:}10\text{–}15) \to \text{SecretScan}(\text{gitleaks main..dev}) \to \text{Build}(\texttt{commit-tree}+\texttt{update-ref}) \to \text{Verify}(\text{tree}=\wedge\text{diff}=0) \to \text{Clean}(\text{未提交}{=}0\wedge main{=}dev) \to \text{FoldLaw}(\text{未推送多餘組併前})$$
