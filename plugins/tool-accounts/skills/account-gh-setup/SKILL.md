---
name: account-gh-setup
persona: fos
description: "gh 多人帳號：~/.local/bin/gh wrapper 依目錄設 GH_CONFIG_DIR=~/.gh-accounts/<名>，目錄外拒跑（git 憑證 helper 安靜失敗）；不再退回 ~/.config/gh"
argument-hint: "[--apply] [--accounts \"名1 名2\"]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: [account-route-setup]
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-route-audit, device-setup, gh-repo-create]
scope: tool
---

# Account GH Setup（GitHub CLI 多人帳號）

## 定義

$$\texttt{GH\_CONFIG\_DIR}=\begin{cases}\text{原值} & \text{明設}\\ \texttt{\textasciitilde/.gh-accounts/}n & n=\texttt{GH\_ACCOUNT}\succ\texttt{ACCT}\succ\texttt{acct-route}(cwd)\\ \text{拒跑 exit 3} & \text{都沒有}\end{cases}$$

## 規則

$$R_1\;(\text{優先序}):\;\texttt{GH\_CONFIG\_DIR}\succ\texttt{GH\_ACCOUNT}\succ\texttt{ACCT}\succ\text{路由表}\succ\text{拒跑}；\;\texttt{\textasciitilde/.config/gh}\notin\text{退路}；\;∵\;\text{工具專屬變數比通用變數具體、無預設帳號}；\;\text{執行者＝gh-wrapper}$$

$$R_2\;(\text{git 憑證}):\;\texttt{gh auth git-credential}\wedge n=\varnothing\Rightarrow\text{exit 1}\wedge\text{無輸出}；\;∵\;\text{git 改問下一個 helper，不弄壞 git}；\;\text{執行者＝gh-wrapper}$$

$$R_3\;(\text{找真檔}):\;\text{real}=\text{PATH 上第一個}\;\text{realpath}\neq\text{wrapper 的 gh}；\;\text{找不到}\Rightarrow127；\;∵\;\text{不寫死 }\texttt{/usr/bin/gh}\text{，重複 PATH 與 symlink 不自呼叫}；\;\text{執行者＝gh-wrapper}$$

$$R_4\;(\text{helper 指向}):\;\text{既有 gh helper 行}\to\texttt{!\$HOME/.local/bin/gh auth git-credential}；\;\text{無 helper}\Rightarrow\text{不新增（屬 device-setup）}；\;∵\;\text{寫死路徑繞過路由}；\;\text{執行者＝setup.sh}$$

$$R_5\;(\text{同版}):\;\text{sha}(\texttt{\textasciitilde/.local/bin/gh})=\text{sha}(\texttt{scripts/gh-wrapper})\;\wedge\;\neg\text{ELF}\;\wedge\;\neg\text{symlink}\;\wedge\;\text{perm}(\texttt{\textasciitilde/.gh-accounts/*})=700；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| wrapper | `scripts/gh-wrapper` → `~/.local/bin/gh` | R₁～R₃；git 憑證也走它 |
| 區塊 | `scripts/bashrc-gh.sh` → `~/.bashrc` `# >>> account-route:gh >>>` | `gh-<名>`、`gh-<名>-login`（`--insecure-storage`，token 存帳號目錄）、`gh-accounts-doctor` |
| setup | `scripts/setup.sh [--apply] [--accounts "a b"]` | 共用 lib；預設 dry-run；`~/.config/gh` 只提示遷移 |
| audit | `scripts/audit.sh` | 唯讀；目錄外實跑 `gh --version` 與 `gh auth git-credential get`（後者只在 wrapper 為本版時跑，輸出只報長度） |
| 測試 | `scripts/tests/test_gh.sh` | 沙盒 HOME＋stub gh＋舊版 wrapper fixture |

## 流程

1. 由 `account-route-setup` 依序呼叫，或單獨 `bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh` → `--apply`（R₁～R₄）。
2. 既有 `~/.config/gh` 要保留成某人帳號：自行 `mv ~/.config/gh ~/.gh-accounts/<名>`。
3. 新帳號：`gh-<名>-login -w`。
4. 驗收：`bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（R₅）。
