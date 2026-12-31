---
name: hook-create
description: hook-create
desc-omitted: grammar
argument-hint: "[hN] [event: PostToolUse|Stop|SubagentStop|PreCompact] [--if {glob}] [--purpose {name}]"
user-invocable: true
layer: 4
type: crud
context-cost: medium
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-read, hook-update, hook-archive, hook-link, hook-sort, hook-audit]
scope: core
---

# Hook Create
## 定義
$$\text{HookCreate} = \text{RestoreCheck} \to [\text{RestoreMode} \mid \text{NewMode}(\text{Step 1–8})]$$
## 規則
$$R_1:\;\text{新 hook 前先 EGCheck 與 ConflictCheck，命名依 NamingGen，settings 寫入後更新索引}；\;∵\;\text{無檢查就建立會重複或與既有 hook 衝突}；\;\text{執行者：自律}$$
## 架構
無腳本；呼叫 GlobalHooksLaw 檢查，寫入 settings 與 hooks 索引。

## Step 0: RestoreCheck（前置：偵測封存腳本）
$$\text{RestoreCheck} = \begin{cases}
\text{args}[hN] \wedge \exists\;\texttt{.claude/hooks/archived/h\{N\}\_*.py} & \to \text{RestoreMode（還原封存流程）} \\
\sim & \to \text{NewMode（Step 1–8）}
\end{cases}$$

### RestoreMode
$$\text{RestoreMode} = \text{ScriptRestore} \to \text{ConflictCheck} \to \text{SettingsWrite} \to \text{IndexRestore} \to \text{Confirm}$$

$$\text{ScriptRestore} = \text{Move}(\texttt{.claude/hooks/archived/\{script\}},\; \texttt{.claude/hooks/\{script\}})$$

$$\text{ConflictCheck} = \text{同 Step 4（路徑重疊仍需驗證）}$$

$$\text{IndexRestore} = \exists\;\texttt{hook-index.json} \to \text{Update}(hN,\; \{archived: false,\; \text{clear}(archived\_reason, archived\_at)\})$$

> RestoreMode 跳過 Steps 1–3、5（EGCheck / NamingGen / ScriptScaffold 不需重跑）；SettingsWrite 同 Step 6 流程。

---

$$\text{NewMode} = \text{InputResolve} \to \text{EGCheck} \to \text{NamingGen} \to \text{ConflictCheck} \to \text{ScriptScaffold} \to \text{SettingsWrite} \to \text{IndexUpdate} \to \text{Confirm}$$

## Step 1: InputResolve
$$\text{Input} = \{event,\; if\_glob?,\; purpose,\; skill\_target?\}$$

$$event \in \{PostToolUse,\; Stop,\; SubagentStop,\; PreCompact\}$$

$$\sim\!\text{Input} \to \text{Ask}\{event,\; if\_glob,\; purpose\}$$

## Step 2: EGCheck（SESE 判準前置驗證）
$$\text{EGCheck}: \text{EG-High}? = \begin{cases}
\text{Pass} & \to \text{繼續建立} \\
\text{EG-Med/Low} & \to \text{⚠️ 警告 + 確認（Cost > Benefit 風險）} \\
\text{Fail（明確 Cost > Benefit）} & \to \text{Abort + "建議先檢查 SESE 判準"}
\end{cases}$$

$$\text{EG-High}(ob) \Leftrightarrow ob.\text{type} \in \{T1, T2, T3\} \wedge \text{後段義務} \wedge \text{不可逆後果}$$

> 判準細節 → `hooks-contract` R_3（SkillFirst／SESE）

## Step 3: NamingGen
$$hN = \text{args}[hN] \mid \text{AutoN}(\max(\{n \mid h_n \in \texttt{settings.json}\}) + 1)$$

$$\text{script\_name} = \texttt{h\{N\}\_\{event\_abbr\}\_\{purpose\}.py}$$

$$event\_abbr = \begin{cases}
PostToolUse & \to \texttt{post} \\
Stop & \to \texttt{stop} \\
SubagentStop & \to \texttt{subagent} \\
PreCompact & \to \texttt{compact}
\end{cases}$$

## Step 4: ConflictCheck
$$\text{ConflictCheck} = \text{Read}(\texttt{settings.json}[\text{hooks}]) \to \{H_i \mid H_i.event = event \wedge \text{PathOverlap}(H_i.\text{if},\; if\_glob)\}$$

$$\text{Conflict} \neq \emptyset \to \text{列出衝突 hooks} + \text{詢問是否繼續}$$

## Step 5: ScriptScaffold
$$\text{Template}(event) = \begin{cases}
PostToolUse & \to \text{stdin JSON 解析} + \text{if\_glob 驗證} + \text{fail-silent} + \text{stdout JSON} \\
Stop & \to \text{stop\_hook\_active guard} + \text{exit 2 / exit 0} + \text{StateFile 讀取} \\
SubagentStop & \to \text{agent\_id 解析} + \text{status 確認} + \text{exit 0} \\
PreCompact & \to \text{保護性寫入 / 警告}
\end{cases}$$

$$\text{anti-loop guard}: \text{handler} \not\hookrightarrow \text{Write}(p),\; p \subseteq if\_glob \quad \text{（hooks-contract }R_5\text{）}$$

$$\text{Script} \to \texttt{.claude/hooks/\{script\_name\}}$$

## Step 5.5: GlobalHooksLawCheck（∃ 全域部署 ⇒ 強制 Gate，源 i05 r01 §三）
$$\text{GlobalHooksLaw} = \begin{cases}
1. & \text{command 恆絕對路徑 } \texttt{~/.claude/hooks/…}\text{（tilde 可用但統一絕對，消歧義）} \\
2. & \text{禁 } \texttt{\$\{CLAUDE\_PROJECT\_DIR\}}\text{（實測 = launch cwd 非專案根）；專案根由腳本內 } \texttt{git rev-parse --show-toplevel} \text{ 自求} \\
3. & \text{禁相對路徑（基準 = cwd 且失敗靜默）} \\
4. & \text{statusLine：user-level 設定 CLI 實證生效；IDE/desktop 目視驗收留使用者（非阻塞）} \\
5. & \text{agents 可全域部署（Project 優先不遮蔽）；skills 全域部署前恆過撞名掃描 Gate（Phase A/B 恆空）}
\end{cases}$$

$$\text{GlobalHooksLawGate}(\text{command}) = \begin{cases}
\text{command} \not\subseteq \texttt{~/.claude/hooks/…}\;(\text{絕對路徑}) & \to \text{ABORT} + \text{"違反 GlobalHooksLaw \#1：command 非絕對路徑"} \\
\texttt{\$\{CLAUDE\_PROJECT\_DIR\}} \in \text{command} & \to \text{ABORT} + \text{"違反 GlobalHooksLaw \#2：全域展開為 launch cwd 非專案根"} \\
\text{command 含相對路徑片段} & \to \text{ABORT} + \text{"違反 GlobalHooksLaw \#3：cwd 基準且靜默失敗"} \\
\text{Pass} & \to \text{繼續 Step 6}
\end{cases}$$

> 僅適用**全域** hooks（`~/.claude/settings.json`）；專案內 hooks（`.claude/settings.json`）不受限。腳本內需專案根時自行 `git rev-parse --show-toplevel` fallback cwd（Law \#2 對應施作）。

## Step 6: SettingsWrite
$$\text{SettingsWrite} = \text{GlobalHooksLawGate}(\text{command}) \to \text{Read}(\texttt{settings.json}) \to \text{Append}(\text{hooks}[],\; \{event,\; matcher?,\; if?,\; script\}) \to \text{Write}$$

$$\text{CommandFormat(scope)} = \begin{cases}
\text{專案層}\;(\texttt{.claude/settings.json}) & \to \texttt{python3 "\$CLAUDE\_PROJECT\_DIR/.claude/hooks/\{script\}"}\;\text{（變數展開，隨 repo 移植）} \\
\text{全域層}\;(\texttt{\textasciitilde/.claude/settings.json}) & \to \texttt{python3 "\textasciitilde/.claude/hooks/\{script\}"}\;\text{（絕對路徑，GlobalHooksLaw \#1/\#2 強制）} \\
\text{plugin 層} & \to \texttt{python3 "\$\{CLAUDE\_PLUGIN\_ROOT\}/hooks/\{script\}"}
\end{cases}$$

> Step 5.5 之 GlobalHooksLawGate 僅檢核**全域層**寫入；**專案層**（本 skill 預設場景）恆用 `$CLAUDE_PROJECT_DIR` 變數寫法，非絕對路徑（實例見 `.claude/settings.json`）。

$$\text{matcher}: \begin{cases}
\texttt{"Write"} & PostToolUse \text{ 寫入監控} \\
\sim & \text{其他 event 無需 matcher}
\end{cases}$$

## Step 7: IndexUpdate
$$\exists\;\texttt{hook-index.json} \to \text{Append}(\{hN,\; event,\; if\_glob,\; script,\; skill\_links: [skill\_target?]\})$$

$$\sim\!\exists \to \text{hook-link --init} \to \text{Append}(\{hN,\; event,\; if\_glob,\; script,\; skill\_links: [skill\_target?]\})$$

## Step 8: Confirm
```
✅ Hook Created: {hN}

Event:   {event}
If:      {if_glob | "—"}
Script:  .claude/hooks/{script_name}  ← purpose 已編碼於命名（h{N}_{event}_{purpose}.py）
EG:      {High | Med | Low}
```

---

$$\delta(\text{hook-create}) = \text{RestoreCheck}(\exists\;\text{archived}? \to \text{RestoreMode} \mid \text{NewMode}) \oplus \text{NewMode}[\text{InputResolve} \to \text{EGCheck}(\text{SESE}) \to \text{NamingGen} \to \text{ConflictCheck} \to \text{ScriptScaffold} \to \text{GlobalHooksLawGate}(\text{全域限定}) \to \text{SettingsWrite} \to \text{IndexUpdate}(\sim\!\exists \Rightarrow \text{--init first})] \to \text{Confirm}$$
