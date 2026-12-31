---
name: account-route-setup
persona: fos
description: "一台機器多人登入、帳號只看目錄：裝路由表 ~/.account-routes＋共用查表 acct-route＋bashrc route 區塊，再依序跑 cc／agy／gh／gws／codex 五個 setup（單人機預設不裝，多人共用才加 --multi；預設 dry-run）"
argument-hint: "[--apply] [--multi] [--accounts \"名1 名2\"] [--only-route]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: [account-cc-setup, account-agy-setup, account-gh-setup, account-gws-setup]
references: [skills-contract, skill-def-template]
related: [account-route-audit, device-setup, agy-delegate]
scope: tool
---

# Account Route Setup（多人憑證入口）

## 定義

$$\text{AccountRouteSetup}:\;(\texttt{\textasciitilde/.account-routes},\;cwd,\;\texttt{ACCT})\to\text{account}\;\vee\;\varnothing；\;\text{Setup}=\text{route}(\text{表範本}+\texttt{acct-route}+\text{route 區塊})\to\text{cc}\to\text{agy}\to\text{gh}\to\text{gws}\to\text{codex}$$

## 規則

$$R_1\;(\text{AccountDirLaw}):\;\text{account}=\begin{cases}\texttt{ACCT}=n & \text{明指人（cron／腳本）}\\ \text{route}(\text{realpath}(cwd)) & \text{最長（最深）整段前綴符合者}\\ \varnothing\Rightarrow\text{拒跑} & \text{無預設帳號}\end{cases}；\;∵\;\text{誰當預設誰的額度被耗光、憑證被混用}；\;\text{執行者＝acct-route＋各工具 wrapper／函式}$$

$$R_2\;(\text{表格式}):\;\text{line}=\langle prefix,\;account\rangle,\;account=\text{最後一欄}（prefix\text{ 可含空白／引號／中文，任何目錄皆可：}\texttt{\textasciitilde/Alice}、\texttt{\textasciitilde/愛麗絲}、\texttt{\textasciitilde/文件/Bob}、\texttt{\textasciitilde/Documents/Bob}）,\;\#\text{ 整行與行尾「 \#」註解},\;\sim\text{ 展開}；\;\text{match}\iff cwd/\;\text{以}\;prefix/\;\text{開頭}（prefix\text{ 取原字串與 realpath 各比一次}）；\;\text{多筆命中}\to\text{最長前綴勝，同長取先}；\;prefix\in\{/,\,\texttt{\textasciitilde}\}\Rightarrow\text{過寬略過＋警告}；\;account\in[\texttt{A-Za-z0-9\_-}]^+；\;∵\;\texttt{\textasciitilde/Docs/a}\not\Rightarrow\texttt{\textasciitilde/Docs/ab}\text{、最近祖先勝（同 direnv／mise／git includeIf）不受表順序影響、家目錄本身當前綴＝全機預設帳號違反 }R_1；\;\text{帳號名限 ASCII 因對應 }\texttt{\textasciitilde/.claude-accounts/<名>}\text{ 與 }\texttt{cc-<名>}\text{ 指令名}；\;\text{執行者＝acct-route（Python 端 agy\_core.route\_account 同語意）}$$

$$R_3\;(\text{查表介面}):\;\texttt{acct-route [dir]}=\begin{cases}\text{stdout 帳號},\;0 & \text{命中}\\ \text{stderr 拒跑訊息},\;3 & \text{未命中}\\ 2 & \text{名稱不合法}\end{cases}；\;∵\;\text{bash 函式、gh／gws wrapper 共用同一實作}；\;\text{執行者＝acct-route}$$

$$R_4\;(\text{安全寫入}):\;\text{setup}=\text{dry-run}_{\text{default}}\;\|\;\texttt{--apply}；\;\text{冪等（同版跳過，異版先備份 }\texttt{*.bak.account-route.\{ts\}}\text{ 再換）}；\;\text{全路徑以 }\texttt{\$HOME}\text{ 起算}；\;∵\;\text{新機一次裝好、舊機重跑無害、可沙盒測}；\;\text{執行者＝scripts/lib.sh}$$

$$R_5\;(\text{權限}):\;\text{perm}(\text{路由表})\wedge 022=0\;\wedge\;\text{perm}(\text{帳號目錄})=700；\;∵\;\text{他人可改路由＝可偷用帳號}；\;\text{執行者＝setup 修正、account-route-audit 檢查}$$

$$R_6\;(\text{憑證不可視}):\;\text{setup／audit}\;\text{只看檔案存在與權限}，\;\text{讀內容}=\varnothing；\;\text{既有憑證目錄遷移}=\text{只提示}；\;∵\;\text{歸屬由人決定、內容不進對話}；\;\text{執行者＝自律＋測試假憑證檢查}$$

$$R_7\;(\text{MultiOptIn}):\;\text{單人機}\iff\text{路由表不存在}\vee\text{零非註解行}；\;\text{setup}(\text{單人機})=\begin{cases}\text{照裝} & \texttt{--multi}\\ \text{不裝（}\texttt{--apply}\text{ exit 2）} & \text{預設}\end{cases}；\;\text{已有規則}\Rightarrow\text{照舊，免 }\texttt{--multi}；\;\text{讀不到／寫壞}\Rightarrow\text{當多人機}；\;∵\;\text{只有一個人用的機器裝了只會被拒跑}；\;\text{執行者＝setup.sh、lib.sh ar\_has\_rules}$$

## 架構

| 件 | 位置 | 說明 |
|---|---|---|
| 路由表 | `~/.account-routes` | 不存在時建只有註解的範本（0600）；已存在不改內容，只 `chmod go-w` |
| 查表腳本 | `scripts/acct-route` → `~/.local/libexec/account-route/acct-route` | R₂、R₃ |
| route 區塊 | `scripts/bashrc-route.sh` → `~/.bashrc` `# >>> account-route:route >>>` | `_acct_here`、`_acct_need`（目錄外印 ✋ 並失敗）、`_acct_names`（路由表帳號 ∪ 帳號子目錄 ∪ 環境變數名單）、`accounts-here` |
| 共用函式庫 | `scripts/lib.sh` | 五個工具 skill 的 setup／audit 都 source；marker 區塊安裝、舊版手寫區塊移除、wrapper 指紋比對、目錄外實跑閘 |
| 工具 skill | `account-{cc,agy,gh,gws,codex}-setup` | 各自的區塊／wrapper／`setup.sh`／`audit.sh`／`tests/` |
| 稽核 | `account-route-audit` | 彙總五個工具的 `audit.sh`＋跨工具項 |
| 測試 | `scripts/tests/test_route.sh`、`th.sh`（共用沙盒＋stub） | 暫存 HOME，不呼叫真工具 |

明指帳號三種寫法：`<指令>-<名>`（如 `cc-alice`）、`ACCT=<名> <指令>`、工具專屬變數（`GH_ACCOUNT`、`GWS_ACCOUNT`、`GWSCLI_ACCOUNT`）。

## 流程

```bash
S=${CLAUDE_SKILL_DIR}/scripts/setup.sh
bash $S                                   # Step 1：dry-run，列出會做的事（R₄）
bash $S --multi --apply --accounts "alice bob"   # Step 2：寫入；新機第一次要 --multi（R₇），--accounts 建各工具帳號目錄（R₅）
bash $S --apply --only-route              # 已有規則的多人機：只更新本 skill 的三件
```

1. dry-run 看計畫（R₄）；舊版手寫區塊（`# === Account dir routing（…`、舊 device-setup 區塊內那幾段）會列為待移除，改裝 marker 區塊。
2. `--apply`：路由表範本 → acct-route → route 區塊 → cc → agy → gh → gws（工具區塊依賴 route 區塊，沒有時工具 setup 的 `--apply` exit 2）。
3. 編輯 `~/.account-routes` 加「<目錄前綴> <帳號>」行（R₂）：家目錄下人名目錄（`~/Alice alice`）、中文目錄（`~/愛麗絲 alice`、`~/文件/Bob bob`）、含空白（`"~/我的 專案/Carol" carol`）皆可；開新終端或 `source ~/.bashrc`，`accounts-here` 確認。
4. `/account-route-audit` 驗收（R₅、R₆）。
