---
persona: fos
title: "薄殼公式（Claude 座位＋agy／Codex 委派）"
evidence: [references/i13_review.md]
---

# AgyShell 公式

$$\text{AgyShell}(acs,role)=\underbrace{\text{Claude 座位}}_{\text{窗、hooks、turn-write、門鈴}}\oplus\underbrace{\text{agy／Codex}}_{\text{續聊、結構化輸出}}；\;role\in\{discuss,develop\}$$

中心職責由 Claude 執行。

`agy_shell.py bind ACS --role R [--provider agy|codex] [--account N] [--model M] [--effort E]` 記錄家別與模型。省略 `--provider` 時沿用現有綁定，未綁或舊檔缺家別時採 agy。Codex 的型號與強度取 `model-choice.json` 的角色座位。外殼預設 Sonnet、`low`，可用 `bind --shell-effort` 覆寫，顯式 `spawn --effort` 優先。開窗認領及續開規則見 `model-fit.formula.md` 的 ShellSeatLaw。

每輪先用 `show ACS --role R [--ccs CCS]` 查本窗，未指定 CCS 時讀 `CLAUDE_CODE_SESSION_ID`。`switch=true` 時可用 `resume` 回已認領的接手窗。`bound=true` 時才依回傳的 `provider` 跑 `turn`，收件以 `>` 標交辦行。兩家都帶 JSON schema 及續聊 ID，`plan` 可唯讀掛入本卡指定路徑，`edit` 只開放工作樹。換家清除前一家續聊 ID。

`switch ACS --role R --provider agy|codex [--model M] [--effort E]` 換外部模型，`switch ACS --role R --claude [--model M] [--effort E]` 回 Claude。預設乾跑，加 `--run` 才交由 `session_views.py spawn` 開窗。開窗後以啟動結果的工作編號和 agents 清單核對實際 session ID。接手窗以換窗識別碼進場，身分尚未核對時依 `next` 重試進場。已認領的接手窗可重跑同一進場指令。接手窗認領後才切換綁定並交由原流程收舊窗。開窗、核對或登記失敗，或五分鐘未認領時，原座位可繼續工作，接手窗停止進場。已開窗時回報工作編號。一般新窗可照常進場。

$$\text{Schema}=\begin{cases}develop: & \{items[\{k,name,q[\{topic,conclusion,path\}]\}],\,pending[],\,confirm[],\,changed\_files[]\}\to\text{T1 草稿（檔頭 }\langle develop|\text{sonnet+\{model\}}|ccs8\rangle\text{）}\\ discuss: & \{body\_md,\,pending[],\,send[],\,confirm[]\}\to\text{plain／直答本文}+\text{註解尾段（send、⊢ 行）}\end{cases}；\;pending[]=\{question,background,rec,rec\_why,alt?,tag?\}$$

$$\text{Map}: pending\to\texttt{⊢ 待裁 D\{turn\}.k}；\;denied\_actions\to\texttt{⊢ 待批}；\;confirm\to\texttt{⊢ 你}；\;send\to\text{外殼逐條 session-send（原話不擴大）}；\;\text{續聊 id 寫回 state，下輪 }\texttt{--conversation}$$

$$\text{TrustLaw}: \text{不信自報}：develop\;changed\_files\to\text{外殼 }\texttt{git status/diff}\text{ 逐檔驗}\to\text{外殼 commit}；\;\text{草稿經 }\texttt{develop-close}／\texttt{turn-write}\text{ 既有 lint 才落檔}；\;\texttt{--edit}\Rightarrow develop\wedge\text{cwd}\in\text{worktree}$$

$$\text{ScopeLaw}: \{fos\text{-}law,security,arch\}\text{ 類 item}\to\text{外部模型列 pending}\to\text{Claude 接手}；\;\texttt{agy\_shell.py turn}\text{ 適用 h31 ExtModelFit}$$

$$\text{Exit}: 0\;\text{草稿}｜1\;\text{委派失敗／無結構化輸出}｜2\;\text{需換窗、未綁定、額度或登入等需處理事項}$$

$$\text{PilotOrder}: discuss\;plain（\text{plain lint 擋品質}）\prec develop；\;\text{實測證據}\in\texttt{resources/ledgers/cases.ndjson}（case=agy-shell-*）$$
