# Commit Grouping（分組啟發式，git-stage / git-commit / squash-release 共用）

$$\text{Group}(\Delta) = \text{Signal} \to \text{Cut} \to \text{Ratio}$$

## Signal（分組訊號，優先序由上至下）

$$\text{Signal}(\Delta) = \text{DiffSemantic}(\text{hunk 內容}) \;\gg\; \text{TopDir}(\text{頂層目錄}) \;\gg\; \text{Type}(add|fix|update|refactor|remove) \;\gg\; \text{TimeWindow} \;\gg\; \text{Scope}(\text{commit 訊息 scope，若已有 commit 序列})$$

- **DiffSemantic**：讀實際 diff/hunk 內容判斷主題，非只看檔名；單檔含多主題可 hunk 級拆分。
- **TopDir**：`git diff --name-status` 依頂層目錄分桶（`skills/`、`hooks/`、`notes/{domain}/`、`memory/{yyMMdd}/`、`projects/{slug}/`…）。
- **Type**：五分類同 `commit-format.formula.md`。
- **TimeWindow**（squash 場景）：`main..{src}` 的連續時序區間，不重排。
- **Scope**：既有 commit 訊息前綴（如 `feat(demo-proposal)`）可佐證但不獨立成組依據。

$$\boxed{\text{禁止令}}: \text{分組類別不得寫死}\;\{skills, hooks\}\;\text{；資料 repo（notes/memory/projects/\{slug\}）以「專案／主題交付」為切點，非固定目錄枚舉}（\text{例：demo-proposal 各版本各自成組}），\text{禁止套用 code repo 的 skills/hooks 分類}$$

## Cut（切點規則）

$$\text{Cut}(u_i, u_{i+1}) \Leftarrow \text{FileSet}(u_i) \cap \text{FileSet}(u_{i+1}) = \emptyset \;\wedge\; \text{Topic}(u_i) \neq \text{Topic}(u_{i+1})$$

- $u$ = 待分組單位：git-commit/git-stage 情境 = hunk 集合；squash-release 情境 = commit。
- **只切連續區間，不重排**：squash 場景每組的樹須是 dev 上真實存在過的狀態（見 batch-release-sop.formula.md Segment）；git-commit 場景分組後仍依檔案自然分布，不強行打散同檔 hunks 到不相鄰的組。
- 自動重產檔（如 `.claude/skills/index.json`）跟隨產生它的 skill 改動同組，不單獨成組。
- WIP save point（v1/v2、fix typo、續寫）併入前一組；訊息本身仍可作分組訊號之一，但不得單獨否決 DiffSemantic 判斷。

## Ratio（單次 commit/組數上限）

$$N_{unit} \le 5 \to \text{groups} = N_{unit}\;\text{（1:1，已是最小語意單位）}$$

$$5 < N_{unit} \le 30 \to \text{groups} \approx \lceil N_{unit}/3 \rceil$$

$$N_{unit} > 30 \to \text{groups} \in [10, 15]$$

$$\text{單組上限}: \text{topic} = 1 \;\wedge\; (\text{files} \le 40 \vee \text{commits} \le 10) \;\text{；超過則再切}$$

$$\text{單一主題偵測}: \text{Topic}(\Delta) = 1 \Rightarrow \text{groups} = 1\;\text{（自動退化為單一 commit，非強制拆分）}$$

---

$$\delta(\text{commit-grouping}) = \text{Signal}(\text{DiffSemantic}\gg\text{TopDir}\gg\text{Type}\gg\text{TimeWindow}\gg\text{Scope}) \to \text{Cut}(\text{連續區間}\cdot\text{Topic 不同}\cdot\text{WIP 併前}) \to \text{Ratio}(\le5{:}1{:}1\mid\le30{:}N/3\mid>30{:}10\text{–}15)$$
