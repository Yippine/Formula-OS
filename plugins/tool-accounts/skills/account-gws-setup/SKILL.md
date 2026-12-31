---
name: account-gws-setup
persona: fos
description: "gws／gwscli 多人帳號：~/.local/acct-bin wrapper 依目錄選 ~/.gws-accounts／~/.gwscli-accounts/<名>，目錄外拒跑；舊 ~/.config/gws* 只提示遷移"
argument-hint: "[--apply] [--accounts \"名1 名2\"]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: [account-route-setup]
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-route-audit, gws-chat-fetch]
scope: tool
---

# Account GWS Setup（gws／gwscli 多人帳號）

## 定義

$$\text{gws}(n)=\texttt{GOOGLE\_WORKSPACE\_CLI\_CONFIG\_DIR=\textasciitilde/.gws-accounts/}n+\texttt{GOOGLE\_WORKSPACE\_CLI\_KEYRING\_BACKEND=file}；\;\text{gwscli}(n)=\texttt{env XDG\_CONFIG\_HOME=\textasciitilde/.gwscli-accounts/}n$$

## 規則

$$R_1\;(\text{優先序}):\;\text{gws}:\texttt{CONFIG\_DIR}_{\text{明設}}\succ\texttt{GWS\_ACCOUNT}\succ\texttt{ACCT}\succ\text{路由表}\succ\text{拒跑}；\;\text{gwscli}:\texttt{XDG\_CONFIG\_HOME}_{\text{明設}\neq\textasciitilde/.config}\succ\texttt{GWSCLI\_ACCOUNT}\succ\texttt{ACCT}\succ\text{路由表}\succ\text{拒跑}；\;\text{執行者＝wrapper}$$

$$R_2\;(\text{單行程}):\;\texttt{XDG\_CONFIG\_HOME}\;\text{只設給 gwscli 那一個行程（}\texttt{exec env}\text{）}；\;∵\;\text{XDG 影響全部程式}；\;\text{執行者＝gwscli-wrapper}$$

$$R_3\;(\text{獨立目錄}):\;\text{wrapper}\in\texttt{\textasciitilde/.local/acct-bin}\neq\texttt{\textasciitilde/.local/bin}；\;\text{real}=\text{PATH 上跳過自己目錄的第一個}；\;∵\;\text{npm／curl 更新會覆蓋 }\texttt{\textasciitilde/.local/bin}\text{ 同名檔}；\;\text{執行者＝wrapper＋bashrc 區塊前置 PATH}$$

$$R_4\;(\text{遷移}):\;\exists\,\texttt{\textasciitilde/.config/\{gws,gws-company,gwscli,gwscli-company\}}\wedge\neg\text{連結}\Rightarrow\text{印 mv 提示}，\;\text{自動搬}=\varnothing；\;\text{搬後原處可留 }\texttt{ln -s}\text{ 相容連結（指向帳號目錄＝audit PASS；不經 wrapper 的腳本／排程照用該帳號）}；\;∵\;\text{歸屬由人決定，且 Claude 窗與 systemd 不載 bashrc，直呼真 gws}；\;\text{執行者＝setup.sh／audit.sh}$$

$$R_5\;(\text{同版}):\;\text{sha}(\text{wrapper}_{gws,gwscli})=\text{canonical}\;\wedge\;\neg\text{ELF}\;\wedge\;\text{區塊後無再前置 }\texttt{\textasciitilde/.local/bin}\;\wedge\;\text{perm}(\text{帳號目錄})=700；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| gws wrapper | `scripts/gws-wrapper` → `~/.local/acct-bin/gws` | R₁、R₃；帳號目錄不存在時以 0700 建立 |
| gwscli wrapper | `scripts/gwscli-wrapper` → `~/.local/acct-bin/gwscli` | R₁～R₃ |
| 區塊 | `scripts/bashrc-gws.sh` → `~/.bashrc` `# >>> account-route:gws >>>` | 把 `~/.local/acct-bin` 移到 PATH 最前（只留一份）；`gws-<名>`、`gwscli-<名>` 直呼 acct-bin wrapper（不靠 PATH，明指名字蓋過外層 `GOOGLE_WORKSPACE_CLI_CONFIG_DIR`／`XDG_CONFIG_HOME`） |
| setup | `scripts/setup.sh [--apply] [--accounts "a b"]` | 共用 lib；預設 dry-run；R₄ |
| audit | `scripts/audit.sh` | 唯讀；舊 `~/.config/gws*` 仍在→WARN；目錄外 stub 實跑；真互動 shell（`bash -i`）裡 `gws` 第一個命中須是 wrapper |
| 測試 | `scripts/tests/test_gws.sh` | 沙盒 HOME＋stub（含模擬 npm 裝在 `~/.local/bin` 的真檔） |

只在互動 shell 生效（PATH 由區塊前置）；cron／腳本可明設 `GOOGLE_WORKSPACE_CLI_CONFIG_DIR`，或直接呼叫 `~/.local/acct-bin/gws` 並帶 `ACCT=<名>`。

## 流程

1. 由 `account-route-setup` 依序呼叫，或單獨 `bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh` → `--apply`（R₁～R₃）。
2. 依提示自行遷移（R₄）：`mv ~/.config/gws ~/.gws-accounts/<名>`；`mv ~/.config/gwscli ~/.gwscli-accounts/<名>/gwscli`（gwscli 讀 `$XDG_CONFIG_HOME/gwscli`）。登入資料（含 `.encryption_key`）隨目錄搬，免重登。Claude 窗、systemd、cron 不載 bashrc＝直呼真 gws 讀 `~/.config/gws` → 搬後原處 `ln -s` 回帳號目錄，這些腳本才不斷。未搬之前，帳號目錄內的 gws 會指向空的新目錄（要重新登入）。
3. 驗收：`bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（R₅）。
