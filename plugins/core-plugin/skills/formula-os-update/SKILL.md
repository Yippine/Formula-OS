---
name: formula-os-update
description: "他機 FOS 更新入口：marketplace 刷新→已裝包更新→未裝包補裝；auto on 開啟動自動更新。開發機改用 formula-os-deploy。"
argument-hint: "[status] | run [--dry-run] [--no-install-missing] | auto on|off [--dry-run] [--force]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: []
references: [plugins-contract]
related: [formula-os-deploy, formula-os-release]
scope: tool
persona: fos
---

# Formula-OS Update

## 定義
$$\text{FosUpdate}(args) = \text{DevGuard} \to \begin{cases}\texttt{status}（\text{預設，唯讀}） & \to \{\text{來源},\,autoUpdate,\,\text{落後},\,\text{未裝},\,\text{已下架}\} \\ \texttt{run} & \to \texttt{marketplace update formula-os} \to \forall p\in\text{已裝}\setminus\text{已下架}:\texttt{update }p\;\texttt{--scope}\;s_p \to \forall p\in\text{未裝}:\texttt{install }p\;\texttt{--scope user} \to \text{提醒重開} \\ \texttt{auto on|off} & \to \texttt{\{設定目錄\}/settings.json}.\texttt{extraKnownMarketplaces.formula-os.autoUpdate}\leftarrow bool\;（\text{先備份}）\end{cases}$$
## 規則
$$\text{分工}: \text{開發機（marketplace＝本機 FOS git 工作樹）}\to\texttt{/formula-os-deploy}（\text{KC 專屬、未打包，含 KcSelfExclude／安靜窗自動更新}）；\;\text{他機（GitHub 來源）}\to\text{本 skill}（\text{隨 core-plugin 分發，只用官方 }\texttt{claude plugin}\text{ CLI}）$$
$$\text{DevGuard}: \text{marketplace 來源}=\texttt{directory}\wedge\text{該目錄有 }\texttt{.git}\Rightarrow\text{`run`／`auto on` 拒跑（exit 3），指向 formula-os-deploy；`--force` 越過}$$

$$\text{AutoUpdate}: \texttt{auto on}\Rightarrow\text{Claude Code 每次啟動自動刷新 formula-os 並更新已裝包（官方 marketplace 欄位）}；\;\text{只更新已裝、不補裝新包}\Rightarrow\text{新包上架後仍跑一次}\;\texttt{run}$$

$$\text{Scope}: \text{已裝包沿用原 scope；未裝包補裝}=\texttt{user}（\text{GlobalLaw 預設}）；\;\text{要 project／local 範圍或只挑部分包}\Rightarrow\texttt{--no-install-missing}\;\text{後手動 }\texttt{claude plugin install \{p\}@formula-os --scope project|local}$$
$$\text{Delisted}: \text{已裝}\wedge\text{刷新後的外掛庫清單無此包}\Rightarrow\text{標「下架」、不更新、不移除、不計失敗（移除指令印給使用者自行決定）；清單讀不到}\Rightarrow\text{不判下架}$$
$$\text{寫入邊界}: \text{本 skill 只刷新／更新／補裝；禁 `claude plugin marketplace add/remove`、`uninstall`；未加 marketplace 只印指令給使用者；settings.json 只改 `extraKnownMarketplaces.formula-os.autoUpdate`（該條目缺 `source` 時一併補寫），其他鍵禁改}；\;\text{設定目錄}=\texttt{CLAUDE\_CONFIG\_DIR}\succ\texttt{\textasciitilde/.account-routes}\text{ 依 cwd 查帳號}\to\texttt{\textasciitilde/.claude-accounts/\{帳號\}}（\text{查無即拒跑}）\succ\texttt{\textasciitilde/.claude}（\text{無路由表}）$$
$$\text{HostLink}: \texttt{fos\_hosts.py}\to\text{偵測 claude｜codex｜agy（執行檔、版本、設定目錄、是否已裝 FOS）}\to\begin{cases}\text{正本 repo（有 }\texttt{.claude/skills}\text{）} & \to\text{接 }\texttt{.agents/}\text{、}\texttt{.codex/}\text{（連結＋產生檔，正本只有 }\texttt{.claude}\text{ 一份）} \\ \text{其他 repo} & \to\text{只列各家該跑的外掛安裝指令，不接線（防守門跑兩次）}\end{cases}；\;\text{預設只列計畫，}\texttt{--apply}\text{ 才寫；規則 SSOT＝腳本檔頭}$$
$$\text{HostTrust}: \text{Codex 的專案信任與 }\texttt{/hooks}\text{ 信任只能由使用者按，未按＝守門不生效}；\;\text{驗守門用「一定會擋」的指令，只會提醒的規則不能當探針}$$
## 架構
scripts：`fos_update.py`、`fos_hosts.py`、`tests`｜契約：plugins-contract｜連線：formula-os-deploy、formula-os-release
## 流程
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/fos_update.py status
python3 ${CLAUDE_SKILL_DIR}/scripts/fos_update.py run [--dry-run] [--no-install-missing]
python3 ${CLAUDE_SKILL_DIR}/scripts/fos_update.py auto on|off [--dry-run]
python3 ${CLAUDE_SKILL_DIR}/scripts/fos_hosts.py [repo] [--apply|--check]   # 其他 AI 工具接線；status／run 之後都跑一次，照 todo 逐項告訴使用者
```
