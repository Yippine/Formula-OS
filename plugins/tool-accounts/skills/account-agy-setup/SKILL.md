---
name: account-agy-setup
persona: fos
description: "Antigravity CLI 多人帳號：~/.bashrc 裝 agy／agyh／agyn／agyc／agyu 函式，依目錄換 HOME=~/.agy-accounts/<名>＋斷 D-Bus，目錄外拒跑"
argument-hint: "[--apply] [--accounts \"名1 名2\"]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: [account-route-setup]
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-route-audit, agy-delegate]
scope: tool
---

# Account Agy Setup（Antigravity CLI 多人帳號）

## 定義

$$\text{agy}(n)=\texttt{env -u DBUS\_SESSION\_BUS\_ADDRESS XDG\_RUNTIME\_DIR=\$H/rt HOME=\$H agy}，\;H=\texttt{\textasciitilde/.agy-accounts/}n$$

## 規則

$$R_1\;(\text{路由}):\;\text{無後綴}\{\texttt{agy},\texttt{agyu},\texttt{agyh},\texttt{agyn},\texttt{agyc}\}\to n=\text{account-route-setup}\;R_1；\;n=\varnothing\Rightarrow\text{印 ✋}+\text{return 1}，\;\text{落到全機 keyring 帳號}=\varnothing；\;\text{執行者＝bashrc-agy.sh}$$

$$R_2\;(\text{隔離}):\;\text{HOME 換目錄}+\text{斷 D-Bus Secret Service}\Rightarrow\text{檔案式 token（各帳號一份）}；\;\texttt{.gitconfig},\texttt{.ssh}\;\text{以 symlink 借用}；\;\text{執行者＝}\texttt{\_agy\_run}$$

$$R_3\;(\text{明指}):\;\{\texttt{agy-}n,\texttt{agyu-}n,\texttt{agyh-}n,\dots\}\cup\{\texttt{ACCT=}n\}\;\text{不看目錄}；\;\text{名單}=\text{路由表帳號}\cup\text{子目錄}\cup\texttt{\$AGY\_ACCOUNTS}；\;\text{執行者＝bashrc-agy.sh}$$

$$R_4\;(\text{雙實作同語意}):\;\texttt{agy-delegate}\;\text{走 Python }\texttt{agy\_core.route\_account}（\text{同一份路由表、realpath、整段前綴、最長者勝；單人機＝本人登入}）；\;\Delta\text{路由規則}\Rightarrow\text{acct-route 與 route\_account 同步改}；\;∵\;\text{委派不經互動 shell}；\;\text{執行者＝自律＋兩邊測試}$$

$$R_5\;(\text{同版}):\;\text{sha}(\text{已裝區塊})=\text{sha}(\texttt{scripts/bashrc-agy.sh})\;\wedge\;\text{perm}(\texttt{\textasciitilde/.agy-accounts/*})=700；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| 區塊 | `scripts/bashrc-agy.sh` → `~/.bashrc` `# >>> account-route:agy >>>` | 依賴 route 區塊 |
| setup | `scripts/setup.sh [--apply] [--accounts "a b"]` | 共用 lib；預設 dry-run |
| audit | `scripts/audit.sh` | 唯讀；目錄外 stub 實跑五個無後綴指令 |
| 測試 | `scripts/tests/test_agy.sh` | 沙盒 HOME＋stub agy |
| 委派 | `agy-delegate/scripts/agy_core.py` | `route_account`（R₄）；家目錄 deny 清單含 `~/.gh-accounts`、`~/.gws-accounts`、`~/.gwscli-accounts` |

| 指令 | 帳號 | 附加參數 |
|---|---|---|
| `agy` | 依目錄 | — |
| `agyu` | 依目錄 | `usage` |
| `agyh`／`agyn`／`agyc` | 依目錄 | `--model gemini-4-{hydrogen,neon,carbon}-high`（以 `agy models` 為準） |
| `agy-<名>`、`agyu-<名>`… | 明指 | 同上 |
| `command agy` | 原生 | 不路由 |
| `agy-accounts-doctor` | — | 逐帳號跑 `usage` 看登入狀態 |

## 流程

1. 由 `account-route-setup` 依序呼叫，或單獨 `bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh` → `--apply`（R₁～R₃）。
2. 新帳號：`agy-<名>` 進 TUI 登入，同意畫面取消勾選資料收集（R₂）。
3. 驗收：`bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（R₅）；改路由規則時一併跑 `agy-delegate` 測試（R₄）。
