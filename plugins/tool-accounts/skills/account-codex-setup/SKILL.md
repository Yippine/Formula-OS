---
name: account-codex-setup
persona: fos
description: "Codex CLI 多人帳號：~/.local/acct-bin wrapper 依目錄選 CODEX_HOME=~/.codex-accounts/<名>，目錄外與未登入都拒跑；Claude 窗以 settings env 綁同名帳號"
argument-hint: "[--apply] [--accounts \"名1 名2\"]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: [account-route-setup]
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-route-audit, account-cc-setup]
scope: tool
---

# Account Codex Setup（Codex CLI 多人帳號）

## 定義

$$\text{codex}(n)=\texttt{CODEX\_HOME=\textasciitilde/.codex-accounts/}n\;\texttt{codex}；\;n=\varnothing\vee\neg\text{登入}(n)\Rightarrow\text{拒跑}$$

## 規則

$$R_1\;(\text{優先序}):\;\texttt{CODEX\_ACCOUNT}\succ\texttt{CODEX\_HOME}_{\text{明設}\neq\textasciitilde/.codex}\succ\texttt{ACCT}\succ\text{路由表}\succ\text{拒跑（exit 3）}；\;\texttt{CODEX\_HOME=\textasciitilde/.codex}\text{ 視同未設}；\;∵\;\texttt{\textasciitilde/.codex}\text{ 是全機預設＝某一個人的登入，誰當預設誰的額度被耗光}；\;\text{執行者＝wrapper}$$

$$R_2\;(\text{未登入不退回}):\;\neg\exists\,\texttt{\textasciitilde/.codex-accounts/}n\texttt{/auth.json}\wedge\texttt{CODEX\_API\_KEY}=\varnothing\wedge\text{arg}_1\notin\{\texttt{login},\texttt{logout},\texttt{help},\texttt{--version}\}\Rightarrow\text{✋ exit 4}；\;∵\;\text{空目錄會讓 codex 互動要登入，或腳本誤以為壞掉改用別人的}；\;\text{執行者＝wrapper}$$

$$R_3\;(\text{Claude 窗}):\;\forall n\in\texttt{\textasciitilde/.claude-accounts/*}:\;\texttt{settings.json}.env.\texttt{CODEX\_HOME}=\texttt{\$HOME/.codex-accounts/}n；\;∵\;\text{Claude 的 Bash 工具不載 bashrc 互動段，PATH 沒有 acct-bin，codex 會直落 }\texttt{\textasciitilde/.codex}\text{；Claude 帳號本身已依目錄選定，綁同名 codex 帳號即與目錄一致}；\;\text{執行者＝claude\_env.py（setup 寫、audit 查）}$$

$$R_4\;(\text{獨立目錄}):\;\text{wrapper}\in\texttt{\textasciitilde/.local/acct-bin}；\;\text{real}=\text{PATH 上跳過自己目錄的第一個}；\;\text{區塊把 acct-bin 恆移到 PATH 最前（不只「不在才加」）}；;\text{audit 開真的 }\texttt{bash -i}\text{ 查 }\texttt{type -P codex}=\text{wrapper，否則 FAIL}；\;∵\;\text{npm 更新覆蓋同名檔、npm 全域 bin 在 PATH 前段}；\;\text{執行者＝wrapper＋bashrc 區塊}$$

$$R_5\;(\text{既有 }\texttt{\textasciitilde/.codex}):\;\text{自動搬}=\varnothing\wedge\text{自動認領}=\varnothing；\;\text{認領}=\texttt{ln -s \textasciitilde/.codex \textasciitilde/.codex-accounts/<名>}\text{（原地不動）}；\;\text{未認領}\Rightarrow\text{audit WARN}；\;∵\;\text{歸屬由人決定；t3／systemd 等不經 wrapper 的行程仍讀原處}；\;\text{執行者＝setup.sh 提示、audit.sh 檢查}$$

$$R_6\;(\text{同版}):\;\text{sha}(\text{wrapper})=\text{canonical}\wedge\neg\text{ELF}\wedge\text{perm}(\text{帳號目錄，跟隨連結})=700；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| wrapper | `scripts/codex-wrapper` → `~/.local/acct-bin/codex` | R₁、R₂、R₄；帳號目錄不存在時以 0700 建立 |
| 區塊 | `scripts/bashrc-codex.sh` → `~/.bashrc` `# >>> account-route:codex >>>` | 把 `~/.local/acct-bin` 移到 PATH 最前（只留一份）；`codex-<名>`；`codex-accounts-doctor` |
| Claude 窗 | `scripts/claude_env.py check｜apply` | R₃；只動 `settings.json`（先備份、0600），不碰憑證 |
| setup | `scripts/setup.sh [--apply] [--accounts "a b"]` | 共用 lib；預設 dry-run；R₅ 提示 |
| audit | `scripts/audit.sh` | 唯讀；目錄外 stub 實跑 |
| 測試 | `scripts/tests/test_codex.sh` | 沙盒 HOME＋stub（含假的他人 `~/.codex`） |

| 指令 | 帳號 |
|---|---|
| `codex` | 依目錄；目錄外 exit 3、未登入 exit 4 |
| `cdx`、`cdxl`、`cdxs`、`cdxa`、`cdxah`、`cdxt` | 沿用 Codex 帳號路由，預設不加 bypass。與 `cc` 共用使用者層 `spawn.permission_flag`，值為 `--dangerously-skip-permissions` 時轉為 Codex 的 `--dangerously-bypass-approvals-and-sandbox`。模型捷徑各自指定模型與推理強度 |
| `codex-<名>`、`CODEX_ACCOUNT=<名> codex`、`ACCT=<名> codex` | 明指 |
| `CODEX_HOME=/某隔離目錄 codex` | 明設，照用（實測隔離用） |
| `codex-accounts-doctor` | 逐帳號看有無 `auth.json`（不讀內容） |

## 流程

1. 由 `account-route-setup` 依序呼叫，或單獨 `bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh` → `--apply`（R₁～R₄）。
2. 依提示認領既有 `~/.codex`（R₅）；新帳號在自己目錄 `codex login`（或 `codex-<名> login`）。已開的 Claude 窗要重開才吃到 R₃ 的 env。
3. 驗收：`bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（R₆）。
