---
name: git-stage
description: "分批暫存原語：從本次對話異動推導檔案，讀 diff 內容自動分組，逐組暫存並停下等 commit；--single 整批。嚴禁 git add .。"
argument-hint: "[--patch] [--single]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [../git-commit/references/commit-grouping.formula.md]
related: [gitignore-clean, gitignore-sync, squash-release, git-commit]
type: tool
context-cost: light
disable-model-invocation: false
scope: tool
---

# git-stage
## 定義
$$\text{git-stage} = \text{分批的暫存原語（PrimitiveLaw）}：\text{本對話異動} \to \text{讀 diff 分組} \to \text{逐組暫存}；\quad \text{git-commit} = \text{呼叫本 skill 的迴圈}（\text{逐組 stage}\to\text{commit}）$$
## 規則
$$R_1:\;\text{僅暫存本對話 Edit / Write tool call 觸及且有實際異動的路徑，先 SymlinkPreflight 並讀 diff 分組，}\text{以 `git add` 精準暫存，}\textbf{嚴禁}\;\text{`git add .`}，\text{跨視窗異動不混入}；\;∵\;\text{混入他窗檔會把未審內容帶進 commit}；\;\text{執行者：自律}$$
## 架構
無腳本／hook；純流程 skill，為 git-commit 的分批暫存原語。

> 單獨叫用 `/git-stage` 且異動含多組時，暫存第一組後即停下並提示：「本組已暫存，`git commit` 後重跑 `/git-stage` 處理下一組，或改用 `/git-commit` 一次跑完全部分批」。多窗共用 index 時（含 `--patch`）不停在暫存，改用 `/git-commit`（PartialStageLaw）。

## SymlinkPreflight
$$\text{link} = \texttt{readlink .ai-core} \to \text{記錄}；\quad \texttt{.gitignore} \ni \texttt{.ai-core} \to \text{本 skill 不涉及 checkout/merge，略過 ls-tree 檢查（僅 stage，不換樹）}$$

## Steps
$$\text{CollectSessionFiles}: \text{Scan}(\text{對話 Edit/Write tool calls}) \to F_{session} = \{f \mid \text{Edit}(f) \vee \text{Write}(f) \in \text{session}\}$$

$$\text{DedupFilter}: F_{stage} = \text{unique}(F_{session}) \cap \{f \mid \texttt{git status --porcelain}\;f \neq \emptyset\}$$

$$F_{stage} = \emptyset \to \text{結束（本次對話無可追蹤異動）}$$

$$\text{DiffReview}: \forall f \in F_{stage} \to \texttt{git diff}\;f \to \text{展示 hunk 數 + 行數摘要} \to \text{疑似跨視窗？} \to \text{提示使用者選擇模式}$$

$$\text{Group}: \begin{cases}
\texttt{--single} & \to \text{groups} = \{F_{stage}\}\;\text{（單一組，不分批）} \\
\text{default} & \to \text{依 } \texttt{../git-commit/references/commit-grouping.formula.md}\;\text{（Signal/Cut/Ratio）自動分組}\;\{g_1, g_2, \ldots\}
\end{cases}$$

$$\text{Stage(mode)}: \forall g_i \in \text{groups}: \begin{cases}
\text{default} & \to \texttt{git add}\;f \in g_i \quad \text{（整檔暫存，精準路徑）} \\
\texttt{--patch} & \to \forall f \in g_i: \texttt{git diff}\;f \to \text{逐 hunk 展示} \to \text{使用者在對話中 y/n（非 terminal 互動）} \to \text{篩選選定 hunks} \to \texttt{git apply --cached}
\end{cases}$$

$$\text{StagedSummary}: \texttt{git diff --staged --stat} \to \text{摘要確認}$$

## 跨視窗偵測律（CrossWindowLaw）
$$\text{跨視窗無法自動偵測}: \text{git} \not\ni \text{process\_id},\quad \text{mtime} \not\Rightarrow \text{session\_id}$$

$$\text{Heuristic}: \text{Lines}(\texttt{git diff}\;f) \gg \text{Lines}(\text{Edit}(f) \in \text{session}) \Rightarrow \text{疑似跨視窗汙染} \to \text{AI 提示}$$

> `git add -p` 需 terminal 互動，Claude 無法代為操作；`git apply --cached` 可程式化套用篩選後的 patch。

$$\text{PartialStageLaw}: \text{多視窗共用同一 index} \Rightarrow \begin{cases} \textbf{禁}\;\texttt{git apply --unidiff-zero}／\texttt{-U0} & \text{（無上下文，行號錯位會套到別段）} \\ \text{改用} & \text{HEAD 版＋原始行號精準套段} \to \texttt{git update-index --cacheinfo}，\text{或完整上下文}\;\texttt{git apply --cached} \\ \text{套完} & \texttt{git diff --cached}\;\text{匯出比對驗證} \to \text{同一條指令鏈 commit}，\text{暫存不得跨回合留在 index（他窗 commit 會收走）；此「同鏈 commit」只管本律的套段暫存，整檔分組照「暫存後停下」，多窗共用 index 時整檔分組改用 /git-commit} \\ \text{他窗已暫存} & \text{不動、不還原；commit 用}\;\texttt{git commit -- \{自己的路徑\}}\;\text{只收自己的檔} \end{cases}$$

## Confirm
```
✅ git-stage 完成（組 {i}/{N} 或 --single 全量）
Session Files: N 個（從對話 Edit/Write tool calls 推導）
Staged:
{git diff --staged --stat 輸出}
{若有 CrossWindow 疑慮：⚠️ <file> diff 超出本 session 記憶 → 建議 --patch 模式重跑；多窗共用 index 改用 /git-commit --patch}
{若 groups > 1 且非最後一組：➡️ 下一步：git commit 本組後重跑 /git-stage，或改用 /git-commit 一次跑完（多窗共用 index 時必用後者）}
```

> `~/.ai-core` 伴隨提交不在本原語：由 `git-commit` AicoreCompanionLaw（`aicore_commit.py`）處理。

---

$$\delta(\text{git-stage}) = \text{SymlinkPreflight} \to \text{CollectSessionFiles}(F_{session}) \to \text{DedupFilter}(F_{stage}) \to \text{DiffReview}(\text{heuristic}) \to \text{Group}(\text{commit-grouping.formula.md} \mid \texttt{--single}) \to \text{Stage}(\text{default} \mid \texttt{--patch}) \to \text{StagedSummary}$$
