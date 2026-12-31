---
name: account-route-audit
persona: fos
description: "唯讀稽核多人憑證：路由表權限、帳號目錄 0700、各工具區塊／wrapper 與 skill 同版、rc 無 export、目錄外實跑拒跑、agy deny 清單，逐項 PASS／WARN／FAIL＋修法"
argument-hint: "[--only route,cc,agy,gh,gws,codex,cross]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: []
references: [account-route-setup, skill-def-template]
related: [account-cc-setup, account-agy-setup, account-gh-setup, account-gws-setup, account-codex-setup, agy-delegate, device-setup]
scope: tool
---

# Account Route Audit（多人憑證稽核）

## 定義

$$\text{Audit}=\text{route}\oplus\text{cc}\oplus\text{agy}\oplus\text{gh}\oplus\text{gws}\oplus\text{codex}\;(\text{各 skill 的 }\texttt{scripts/audit.sh})\oplus\text{cross}\to\{\text{PASS},\text{WARN},\text{FAIL}\}^{*}；\;\text{exit}=[\#\text{FAIL}>0]$$

## 規則

$$R_1\;(\text{唯讀}):\;\Delta\text{檔案系統}=\varnothing；\;\text{實跑}\subset\texttt{mktemp}\text{ 目錄}+\text{stub PATH}；\;∵\;\text{真工具沒被路由擋下時只會跑到 stub}；\;\text{執行者＝lib.sh ar\_try\_refuse＋測試 snapshot 比對}$$

$$R_2\;(\text{憑證不可視}):\;\text{只看存在與權限}；\;\text{gh git-credential 實跑}\iff\text{wrapper 為本版}，\;\text{輸出只報長度}；\;∵\;\text{舊版可能退回預設帳號吐出 token}；\;\text{執行者＝account-gh-setup audit.sh}$$

$$R_3\;(\text{逐項可修}):\;\forall\,\text{FAIL}\;\exists\,\text{修法行（}\to\text{）}；\;\text{修法}\in\{\text{該 skill setup.sh --apply},\texttt{chmod},\text{刪 export},\text{改 HOME\_SECRETS}\}；\;\text{執行者＝lib.sh ar\_fail}$$

$$R_4\;(\text{同版判定}):\;\text{bashrc 區塊}=\text{marker 抽出後 sha 比對}；\;\text{wrapper}=\text{檔案 sha 比對}\wedge\neg\text{ELF}\wedge\neg\text{symlink}；\;\text{舊版手寫區塊}\Rightarrow\text{FAIL（無法比對）但仍實跑}；\;\text{執行者＝lib.sh}$$

$$R_6\;(\text{真互動 shell 實查}):\;\text{沙盒 stub 驗不到使用者 }\texttt{\textasciitilde/.bashrc}\text{ 其他行的 PATH 前置}\Rightarrow\text{gws／codex 段另開 }\texttt{bash -i}\text{ 查 }\texttt{type -P}\text{ 第一命中}=\texttt{\textasciitilde/.local/acct-bin/}\text{ 工具，否則 FAIL；找不到或逾時＝WARN}；\;∵\;\text{12/10 npm 全域 bin 前置繞過 wrapper，非互動驗證全過卻扣錯帳號}；\;\text{執行者＝lib.sh ar\_check\_first\_in\_path}$$

$$R_5\;(\text{跨工具}):\;\text{shell rc}\not\ni\texttt{export \{CLAUDE\_CONFIG\_DIR,GH\_CONFIG\_DIR,GOOGLE\_WORKSPACE\_CLI\_CONFIG\_DIR,CODEX\_HOME\}=}\;\wedge\;\texttt{home\_secret\_paths}\supseteq\{\texttt{.gh-accounts},\texttt{.gws-accounts},\texttt{.gwscli-accounts},\texttt{.config/gwscli},\texttt{.codex-accounts}\}；\;\text{執行者＝scripts/audit.sh cross 段}$$

$$R_7\;(\text{單人機}):\;\text{無規則}\wedge\text{無已裝區塊／acct-route}\Rightarrow\text{印「單人機，不適用」並只跑 cross}；\;\text{已裝但路由表不見}\Rightarrow\text{照常 FAIL}；\;\text{執行者＝scripts/audit.sh}$$

## 架構

| 段 | 腳本 | 檢查項 |
|---|---|---|
| route | `account-route-setup/scripts/audit.sh` | 路由表存在、屬本人、群組／他人可寫＝FAIL、無規則＝WARN；acct-route 與 route 區塊同版；目錄外 exit 3 |
| cc | `account-cc-setup/scripts/audit.sh` | 區塊同版；`~/.claude-accounts/*` 0700；無文字 wrapper；七個無後綴指令目錄外拒跑 |
| agy | `account-agy-setup/scripts/audit.sh` | 區塊同版；`~/.agy-accounts/*` 0700；五個無後綴指令目錄外拒跑 |
| gh | `account-gh-setup/scripts/audit.sh` | wrapper 同版非 ELF；區塊同版；0700；git helper 走 wrapper；目錄外 `gh` 拒跑、git-credential 安靜 exit 1 |
| gws | `account-gws-setup/scripts/audit.sh` | 兩個 wrapper 同版非 ELF；區塊後無再前置 `~/.local/bin`；0700；舊 `~/.config/gws*`＝WARN；目錄外拒跑；真互動 shell（`bash -i` 載完整 `~/.bashrc`）裡 `gws` 第一個命中＝wrapper，否則 FAIL |
| codex | `account-codex-setup/scripts/audit.sh` | wrapper 同版非 ELF；區塊後無再前置 `~/.local/bin`／npm 全域 bin；0700（跟隨連結）；各 Claude 帳號 `env.CODEX_HOME`（缺＝FAIL）；`~/.codex` 未認領＝WARN；目錄外拒跑；真互動 shell 裡 `codex` 第一個命中＝wrapper，否則 FAIL |
| cross | 本 skill `scripts/audit.sh` | R₅（`~/.bashrc`、`~/.profile`、`~/.bash_profile`、`~/.zshrc` 等；`AGY_CORE_PY` 可指定 agy_core 位置） |
| 測試 | `scripts/tests/test_audit.sh` | 沙盒：全裝無 FAIL、唯讀、假憑證不外洩、各偏離逐項抓到、新機全 FAIL、舊版區塊 |

## 流程

1. `bash ${CLAUDE_SKILL_DIR}/scripts/audit.sh`（全部）或 `--only gh,cross`（R₁、R₂）。
2. 讀彙總：每段一行 PASS／WARN／FAIL 計數，最後「結果」行。
3. 依每個 FAIL 下方 `→` 修法處理（R₃）；多數＝`account-route-setup/scripts/setup.sh` 先 dry-run 再 `--apply`。
4. 修完重跑直到無 FAIL；WARN（如舊 `~/.config/gws*`）由人決定。
