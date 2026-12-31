---
name: account-cc-setup
persona: fos
description: "Claude Code 多人帳號：~/.bashrc 裝 cc／claude／cco… 函式，依目錄設 CLAUDE_CONFIG_DIR=~/.claude-accounts/<名>，目錄外拒跑；不放 wrapper"
argument-hint: "[--apply] [--accounts \"名1 名2\"]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: [account-route-setup]
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-route-audit]
scope: tool
---

# Account CC Setup（Claude Code 多人帳號）

## 定義

$$\text{cc}(n)=\texttt{CLAUDE\_CONFIG\_DIR=\textasciitilde/.claude-accounts/}n\;\texttt{command claude}；\;n=\texttt{\_acct\_need}(cwd)\;\vee\;\text{明指}$$

## 規則

$$R_1\;(\text{路由}):\;\text{無後綴}\{\texttt{claude},\texttt{cc},\texttt{cca},\texttt{cco},\texttt{ccs},\texttt{cch},\texttt{ccf}\}\to n=\text{account-route-setup}\;R_1；\;n=\varnothing\Rightarrow\text{印 ✋}+\text{return 1}，\;\text{落到 }\texttt{\textasciitilde/.claude}=\varnothing；\;\text{執行者＝bashrc-cc.sh}$$

$$R_2\;(\text{明指}):\;\{\texttt{claude-}n,\texttt{cc-}n,\texttt{cca-}n,\texttt{cco-}n,\dots\}\cup\{\texttt{ACCT=}n\}\;\text{不看目錄}；\;\text{名單}=\text{路由表帳號}\cup\text{子目錄}\cup\texttt{\$CLAUDE\_ACCOUNTS}；\;∵\;\text{登入新帳號、跨目錄代跑}；\;\text{執行者＝bashrc-cc.sh}$$

$$R_3\;(\text{只用函式}):\;\texttt{\textasciitilde/.local/bin/claude}\neq\text{wrapper}；\;∵\;\text{自動更新會覆蓋，且 Claude 子行程本就繼承 }\texttt{CLAUDE\_CONFIG\_DIR}；\;\text{執行者＝setup 提示、audit 檢查}$$

$$R_4\;(\text{同版}):\;\text{sha}(\text{已裝區塊})=\text{sha}(\texttt{scripts/bashrc-cc.sh})\;\wedge\;\text{perm}(\texttt{\textasciitilde/.claude-accounts/*})=700；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| 區塊 | `scripts/bashrc-cc.sh` → `~/.bashrc` `# >>> account-route:cc >>>` | 依賴 route 區塊的 `_acct_need`、`_acct_names` |
| setup | `scripts/setup.sh [--apply] [--accounts "a b"]` | 共用 `account-route-setup/scripts/lib.sh`；預設 dry-run |
| audit | `scripts/audit.sh` | 唯讀；目錄外以 stub PATH 實跑七個無後綴指令 |
| 測試 | `scripts/tests/test_cc.sh` | 沙盒 HOME＋stub claude |

| 指令 | 帳號 | 附加參數 |
|---|---|---|
| `claude` | 依目錄 | — |
| `cc`／`cca` | 依目錄 | 預設無（照安裝者的權限設定確認）；使用者層 `session.json` 的 `spawn.permission_flag` 寫 `--dangerously-skip-permissions` 才帶（`cca` 再加 `agents`） |
| `cco`／`ccs`／`cch`／`ccf` | 依目錄 | 再加 `--model opus／sonnet／haiku／fable` |
| `claude-<名>`、`cc-<名>`、`cco-<名>`… | 明指 | 同上 |
| `command claude` | 原生 | 不路由 |
| `claude-accounts-doctor` | — | 只看 `.credentials.json` 是否存在 |

## 流程

1. 通常由 `account-route-setup` 依序呼叫；單獨跑：`bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh`（dry-run）→ 加 `--apply`（R₁、R₂）。
2. 新帳號：cd 進該帳號目錄跑 `claude`（或 `claude-<名>`）登入，憑證落在 `~/.claude-accounts/<名>/`（R₄ 權限由 setup 修）。
3. 驗收：`bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（R₃、R₄）。
