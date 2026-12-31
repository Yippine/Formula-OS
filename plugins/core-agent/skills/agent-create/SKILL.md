---
name: agent-create
description: agent-create
desc-omitted: grammar
argument-hint: "[task-name] [role]"
disable-model-invocation: false
layer: 3
user-invocable: true
blocked-by: [agents-contract]
blocks: []
references: []
related: [agent-update, agent-read]
type: crud
context-cost: medium
scope: core
---

# Agent Create
## 定義
$$\text{AgentCreate}(\text{task}, \text{role}) = \text{Resolve} \to \text{RoleMatch} \to \begin{cases}
\text{role 存在} \to \text{FileScaffold}(\text{.md + .log}) \to \text{RoleLoad} \to \text{RoleExecution} \\
\text{bare mode} \to \text{ContextRead} \to \text{AgentDSLGen} \to \text{FileScaffold}(\text{三檔}) \to \text{BareExecution} \to \text{UpgradeHint}
\end{cases}$$

## 架構
references：def-templates.formula.md｜hooks：h3（關係見流程）。先讀 `ai-core-contract/references/entity-write.formula.md`；主檔的新增、更新、移動與 `.log` 追加都走該流程的共用寫入器（自動署名，原稿過期即停）。

## 規則
$$R_1:\;\text{agent 執行結束}\Rightarrow\text{MUST agent-update}(status:\,completed\mid failed)；\;∵\;\text{StatusWriteObligation（agents-contract）使狀態可追溯}；\;\text{執行者＝自律（Step 6）}$$

## Step 1: Resolve
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{task\}/}$$

$$\sim(\text{TaskDir 存在}) \to \text{錯誤：先用 task-create 建立任務}$$

$$\text{Available Roles} = \text{Glob}(\texttt{.claude/skills/agent-role-*/SKILL.md}) \to \text{動態枚舉}$$

$$\text{ItemIdAssign}: \text{Glob}(\texttt{.ai-core/tasks/\{task\}/agents/\{item-id\}-*}) \to \text{已用 id 集合} \to \text{分配下一個可用 item-id（L 取分組字母，NN 自增；初始 A01）}$$

## Step 2: RoleMatch（路徑分流）
$$\text{RoleMatch} = \begin{cases}
\text{role 已指定} \wedge \exists\; \texttt{agent-role-\{role\}} & \to \text{role 路徑} \\
\text{role 未指定} & \to \text{列出 Available Roles + bare 選項} \to \text{使用者選擇} \\
\text{role 已指定} \wedge \nexists\; \texttt{agent-role-\{role\}} & \to \text{bare mode（以 role 名稱 + 上下文建立）} \\
\text{使用者選 bare} & \to \text{bare mode}
\end{cases}$$

$$\exists\;\texttt{.ai-core/tasks/\{task\}/agents/\{item-id\}-\{theme\}.md} \to \text{詢問：覆蓋 or 取消？}$$

---

## [role 路徑] Step 3–5
### Step 3: FileScaffold（role path）
主檔與 `.def.md` 用 `create`（同名即停），`.log` 首行用 `log` 指令寫（時間由腳本補，下方範例只示意內容）。
建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.md`：

```markdown
---
persona: {hub-{名} | fos | ray}  # PersonaTagLaw：AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current，$H 見檔末〈跨包 hook 定位〉）；舊檔缺欄讀成 fos
created: {today ISO 8601 +08:00}
task: {task-name}
role: {role}
theme: {theme}
status: in_progress
execution_mode: main_session  # main_session | subagent（優先序：workflow-role > agent-role > 此預設，見 agents-contract）
cc_session_id: {$CLAUDE_CODE_SESSION_ID}  # 建立者視窗 id，取不到則省略此欄；供 h3 判定歸屬，跨視窗不互擋
---

# {Role} Agent Output

{Agent 執行後填入}
```

建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.log`：

```
[{timestamp}] Agent {item-id}-{theme} created for task: {task-name}
```

建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.def.md`（role-import 定義存根）：

$$\text{模板結構 MUST 參照} \to \texttt{references/def-templates.formula.md}\text{（role-import 模式，When: Step 3 role path，MUST 逐字使用）}$$

### Step 4: RoleLoad
$$\text{讀取} \texttt{.claude/skills/agent-role-\{role\}/SKILL.md} \text{（及 references/*.formula.md）}$$

$$\text{將角色的思維模式、輸出規範載入當前上下文}$$

### Step 5: RoleExecution
$$(\text{role} = \text{planning}) \to \text{依 agent-role-planning 規範：分析 TASK.md} \to \text{生成 WorkflowFormula + ImplementationFormula}$$

$$(\text{role} = \text{execution}) \to \text{依 agent-role-execution 規範：讀取 .ai-core/tasks/\{task\}/agents/\{item\text{-}id\}\text{-}planning.md（Glob 取最新）} \to \text{實作程式碼}$$

$$(\text{其他 role}) \to \text{依對應 agent-role-\{role\} 規範執行}$$

執行過程：
- 公式輸出即時寫入 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.md`（每次先取 base 再 `replace`）
- 進度日誌用 `log` 指令即時追加到 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.log`
- `.ai-core/tasks/{task}/agents/{item-id}-{theme}.def.md` MUST NOT 覆寫（由 Step 3 FileScaffold 已生成，執行時不可修改）

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

---

## [bare 路徑] Step 3–7

### Step 3: ContextRead

$$\text{ContextRead} = \text{Read}(\text{TASK.md} + \text{對話上下文}) \to \text{理解 agent 目標、輸入輸出邊界、角色定位}$$

$$\text{提取}: \begin{cases}
\text{agent 目標} & \text{TASK.md 描述} + \text{對話 hints} \\
\text{輸入邊界} & \text{前序 agent 輸出 / TASK.md / 外部資源} \\
\text{輸出邊界} & \text{預期交付物格式 + 寫入路徑} \\
\text{角色定位} & \text{在任務執行鏈中的位置（planning? execution? review?）}
\end{cases}$$

### Step 4: AgentDSLGen

$$\text{AgentDSLGen} = \text{AI 分析 ContextRead 結果} \to \text{生成 def.md 初稿（DSL 格式）}$$

$$\text{def.md 結構}: \begin{cases}
\text{Mission} & \text{一句話角色定位（Role + Scope）} \\
\text{Input} & \text{輸入來源、格式、邊界條件} \\
\text{Logic} & \text{執行邏輯（task-run DSL 語法或自然語言）} \\
\text{Output} & \text{輸出規範（格式 + 寫入路徑）} \\
\text{Constraints} & \text{邊界：不應做什麼（可選）}
\end{cases}$$

$$\text{使用者略過}: \text{使用者說「先建立就好」} \to \text{保留空白 def.md 模板（明確 opt-out）}$$

> AgentDSLGen 輸出直接填入 FileScaffold def.md，非獨立步驟輸出。

### Step 5: FileScaffold（bare path，三檔結構）

主檔與 `.def.md` 用 `create`（同名即停），`.log` 首行用 `log` 指令寫（時間由腳本補，下方範例只示意內容）。

建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.def.md`（AgentDSLGen 填入）：

```markdown
---
persona: {hub-{名} | fos | ray}  # PersonaTagLaw：AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current，$H 見檔末〈跨包 hook 定位〉）；舊檔缺欄讀成 fos
role: {theme}
type: bare
task: {task-name}
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: false
status: draft
---

# {theme} Agent Definition

## Mission
{AgentDSLGen 生成 | opt-out: 空白}

## Input
{AgentDSLGen 生成 | opt-out: 空白}

## Logic
{AgentDSLGen 生成 | opt-out: 空白}

## Output
{AgentDSLGen 生成 | opt-out: 空白}
```

建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.md`：

```markdown
---
persona: {hub-{名} | fos | ray}  # PersonaTagLaw：AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current，$H 見檔末〈跨包 hook 定位〉）；舊檔缺欄讀成 fos
created: {today ISO 8601 +08:00}
task: {task-name}
role: {theme}
type: bare
status: in_progress
execution_mode: main_session
cc_session_id: {$CLAUDE_CODE_SESSION_ID}  # 取不到則省略；供 h3 判定歸屬，跨視窗不互擋
---

# {theme} Agent Output

{執行後填入}
```

建立 `.ai-core/tasks/{task}/agents/{item-id}-{theme}.log`：

```
[{timestamp}] Agent {item-id}-{theme} created (bare mode) for task: {task-name}
[{timestamp}] def.md: {AgentDSLGen filled | opt-out: blank template}
```

### Step 6: BareExecution

$$\text{BareExecution} = \text{載入 def.md} \to \text{AI 依 Mission + Logic + Output 規範執行}$$

$$\text{執行結果寫入 .ai-core/tasks/\{task\}/agents/\{item\text{-}id\}\text{-}\{theme\}.md，過程記錄到 .log}$$

執行完成後（StatusWriteObligation，見 agents-contract）：

$$\text{成功完成} \xrightarrow{\text{MUST}} \text{agent-update}(status: completed)$$

$$\text{異常中止} \xrightarrow{\text{MUST}} \text{agent-update}(status: failed)$$

### Step 7: UpgradeHint

$$\text{bare mode 執行完成} \to \text{提示升級路徑}$$

```
→ 若此 agent 設計值得複用，執行：
  /agent-to-role {name}
  來源：.ai-core/tasks/{task}/agents/{item-id}-{theme}.def.md + {item-id}-{theme}.md + {item-id}-{theme}.log（三檔全讀）
```

---

## Confirm

```
✅ Agent created: {item-id}-{theme}
Task:   {task-name}
Mode:   {role | bare}
Files:  .ai-core/tasks/{task}/agents/{item-id}-{theme}.def.md + .md + .log
        {role: def.md type=role-import | bare: def.md type=bare}
```

---

$$\delta(\text{agent-create}) = \text{Resolve}(\text{ItemIdAssign}) \to \text{RoleMatch}(\text{role} \mid \text{bare}) \to \begin{cases} \text{role}: \text{FileScaffold}(\texttt{\{item-id\}\text{-}\{theme\}}) \to \text{RoleLoad} \to \text{RoleExecution} \\ \text{bare}: \text{ContextRead} \to \text{AgentDSLGen} \to \text{FileScaffold}(\texttt{\{item-id\}\text{-}\{theme\}},\;\text{三檔}) \to \text{BareExecution} \to \text{UpgradeHint} \end{cases}$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
