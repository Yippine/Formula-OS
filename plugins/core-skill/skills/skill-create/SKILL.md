---
name: skill-create
description: skill-create
desc-omitted: grammar
argument-hint: "[skill-name] [type: crud|role|conversion|contract|tool|bare] [-t T]"
user-invocable: true
layer: 4
blocked-by: [skills-contract]
blocks: []
references: [ai-core-contract, skills-contract]
related: [skill-read, skill-update, skills-sync]
type: crud
context-cost: heavy
disable-model-invocation: false
scope: core
---

# Skill Create
## 定義
$$\text{SkillCreate} = \text{AICorePrime} \to \text{EntityCheck} \to \text{NameResolve} \to \text{TargetDetect} \to \begin{cases}
\text{formal} & \to \text{TypeSelect} \to \text{ConflictCheck} \to \text{Scaffold} \to \text{TemplateGen} \to \text{DNAValidate} \to \text{AutoAudit} \to \text{Confirm} \\
\text{bare} & \to \text{ContextRead} \to \text{SkillDSLGen} \to \text{BareScaffold} \to \text{UpgradeHint} \to \text{Confirm}
\end{cases}$$
## 規則
$$R_1:\;\text{formal 路徑 DNAValidate 過、bare 路徑只落三檔；開發機走 FosRoute}；\;∵\;\text{防不合 DNA 的 skill 入庫}；\;\text{執行者：自律＋skill-audit}$$
## 架構
references：`skill-templates.formula.md`；連線：ai-core-contract、skills-contract。

## Step 0: AICorePrime（前置載入）

完整載入 `ai-core-contract`（AI Core 結構層，唯一真相來源）與 `skills-contract`（M3 執行元標準，Law 6–8＝DNA／極簡／純淨律）後，才進入後續步驟：

$$\text{AICorePrime}=\text{Load}\to\text{Internalize}(\text{DNA 原則})$$

$$\text{Formula}=\text{DNA（最小生成規則）}\neq\text{Expert System（有限規則枚舉）}；\;\text{一切是 md}\to\text{有 formula}\to\text{AI 可執行}\to\text{由原子化 Skills 完成}$$

深度排查、思考、評估：生成的 Formula 像數學公式——極簡、按需載入、解釋一切且功效最大。

---

## Step 1: EntityCheck（僅 crud 型，Layer 1–4 實體操作）

$$\text{Missing} = \{create, read, update, archive, link, sort\} \setminus \{op \mid \texttt{.claude/skills/\{entity\}-\{op\}/} \exists\}$$
$$(\text{Missing} \neq \emptyset) \to \text{提示：建議完整設計 6 個原子 skills}$$

> conversion / tool / role / contract 型不適用（無實體 CRUD 語義）。

## Step 2: NameResolve

$$\text{Name} = \text{args}[0] \mid \text{Ask}$$

## Step 3: TargetDetect（路徑分流）

$$\text{TargetDetect} = \begin{cases}
\text{formal} & \text{目標：} \texttt{.claude/skills/\{name\}/SKILL.md}（全域正式 skill） \\
\text{bare} & \text{目標：} \texttt{.ai-core/tasks/\{T\}/skills/\{name\}.def.md + .log}（任務作用域 bare skill）
\end{cases}$$

$$\text{bare 觸發條件}: \begin{cases}
\text{使用者在 task 上下文中，明確說「暫時 / 先記下來 / 不確定要不要全域化」} \\
\text{使用者說「bare skill」或使用 \texttt{-t T} 旗標} \\
\text{使用者選擇 bare 選項（列出候選時）}
\end{cases}$$

$$\sim(\text{bare 觸發}) \to \text{formal path（預設）}$$

### Step 3.1: FosRoute（formal 路徑落點；開發機判斷 → 三分流）

```bash
python3 ${CLAUDE_SKILL_DIR}/../skill-update/scripts/fos_route.py {name} --json   # route=new 時看 dev
```

$$\text{FormalRoot} = \begin{cases} \text{dev} \wedge \text{歸某 FOS 包（使用者意圖或 ScopeClassify}\in\{core,tool,domain\}\text{ 且同族包存在）} & \to \texttt{\$FOS\_SSOT\_ROOT/.claude/skills/\{name\}} + \text{PLUGIN.md includes 追加} \to (a)\;\text{Release+Deploy} \\ \neg\text{dev} \wedge \text{欲入 FOS 包} & \to \text{建於本 repo}\;\texttt{.claude/skills/\{name\}}\;+\text{回報 FOS 作者收錄（禁寫 plugin cache）} \\ \text{repo 自有} & \to \texttt{.claude/skills/\{name\}}\;\text{照舊} \end{cases}$$

> (a) 細則（測試 → SSOT commit → `--dry-run` RoundScope → `--publish` → `update-installed`）見 `../skill-update/references/fos-route.formula.md`；Step 7 Scaffold 以 FormalRoot 為根。

---

## [formal 路徑] Step 4–11

## Step 4: TypeSelect

$$\text{Type} \in \{crud,\; role,\; conversion,\; contract,\; tool\}$$

## Step 5: ConflictCheck

$$(\texttt{.claude/skills/\{name\}/} \exists) \to \text{警告 + 詢問}$$

## Step 6: ScopeClassify（plugins-contract.SkillClassificationLaw）

$$scope \in \{core,\; tool,\; domain,\; personal\} \quad \text{（封閉枚舉，必填，無值不得建檔）}$$
$$\begin{cases}
scope = domain & \Rightarrow domain\_tag\;\text{必填（單數單值）} \\
\text{PrivatePatterns 輔助偵測} & \text{命中} \to \text{提示 personal 候選} \\
personal\;\text{判定} & \Rightarrow \textbf{AskUser Gate}（\text{AI 不得自行定 personal；core/tool/domain 三類 AI 自信分類}）
\end{cases}$$

> PrivatePatterns 定義見 `.ai-core/plugins/private-patterns.md`。

## Step 7: Scaffold

只建立根目錄，子目錄按需延遲建立：

```bash
mkdir -p "{FormalRoot}"   # 預設 .claude/skills/{name}；開發機入包 → SSOT（Step 3.1）
```

$$\text{references/} = \text{有 formula 規範文件時才建立（crud/contract/conversion 型通常需要）}$$
$$\text{scripts/} = \text{有可執行腳本時才建立（通常為 crud 型的 archive/move 操作）}$$

## Step 8: TemplateGen

$$\text{Skeleton}=\texttt{skill-def-template}\;\langle D,R,A,P\rangle\;（\text{四段必備，}|R|\le7；\text{缺格}\to\text{A13 ❌}）；\;\text{下列各型只決定 P 段的步驟形狀}$$
$$\text{Body}(s)=\texttt{\# 標題}\to\texttt{\#\# 定義}(\text{一行式})\to\texttt{\#\# 規則}(R_1..R_k\;\text{皆 }\$\$R_i:\ldots\$\$)\to\texttt{\#\# 架構}(\text{表})\to\texttt{\#\# 流程}(\text{Step}_n\;\text{引用 }R_i)；\;\text{型別骨架（Pipeline／Mission／Laws…）只填進對應格，}\neg\text{另立段}；\;\text{守門}=\texttt{h43}\;\text{DRAP（Write／Edit 當下＋git commit）}$$
$$\text{crud}: \text{Pipeline Formula} + \text{Steps}(\text{原子扁平}) + \delta(\text{傳播摘要}) + \text{Confirm}$$
$$\text{role}: \text{user-invocable: true} + \text{Mission}(\text{一句話}) + \text{Trigger} + \text{Boundary}$$
$$\text{contract}: \text{Laws}(\text{存在律+硬約束+邊界}) + \delta(\text{傳播摘要})$$
$$\text{conversion}: \text{SourceResolve} \to \text{Gen} \to \text{Write} \to \text{Confirm}$$
$$\text{tool}: \text{Goal}(\text{一行}) + \text{Steps} + \text{Confirm}$$
$$\text{sort 特化（crud 子類，name = \{entity\}-sort）}: \text{QuadrantMatrix}(axis_1^{\text{default}} \times axis_2^{\text{default}}) + \text{自適應觸發條件（AI 推薦 or 使用者指定）}$$

> sort skill 必須定義：(a) 預設軸對 $(axis_1, axis_2)$；(b) 自適應觸發條件。
> 不得硬編碼單一軸對，須保留換軸能力。

TemplateGen 執行時 MUST 參照 `references/skill-templates.formula.md`（各 type 完整 frontmatter schema + body 結構）

$$\text{argument-hint 容器參數律}: \text{task/project/domain 容器參數} \to \text{短旗標套用 skills-contract Law 20（FlagRegistryLaw）} \to \{-t,-p,-n\}\quad\text{SSOT：}\texttt{skills-contract/references/flag-registry.md}$$

## Step 9: DNAValidate

$$\text{DNAValidate}(s) = A_1 \wedge A_2 \wedge A_3 \wedge A_4 \to \begin{cases} \text{Pass} & \to \text{Confirm} \\ \text{Fail} & \to \text{指出違反項} + \text{重寫對應 Step} \end{cases}$$
$$A_1: \text{pipeline 可一行 Formula 表達？}$$
$$A_2: \text{枚舉值數量} \leq \overline{M_{1..3}} \quad \text{（M4 v2 = 25+ 是反例警戒線）}$$
$$A_3: \text{參考資料內容} \not\in \text{SKILL.md 憲法條文}$$
$$A_4: \exists\; \delta(s) \text{（可寫出一行 subagent 傳播公式）}$$
$$A_5: \text{desc\_chars}(s) \leq \text{DescCharLimit}(\text{Type}(s)) \quad \text{（T1≤60c, T2≤150c, T3≤120c, T4≤100c）}$$
$$A_6: \texttt{refine\_lint.py drap --skill }s\Rightarrow\text{缺格}=\varnothing\wedge|R|\le7\;\wedge\;\texttt{refine\_lint.py file }s\;\text{的 }rs=0\quad\text{（formal 路徑；bare def.md 免）}$$

---

## [bare 路徑] Step 4–7

### Step 4: ContextRead（bare path）

$$\text{ContextRead} = \text{Read}(\text{TASK.md} + \text{對話上下文}) \to \text{理解 skill 目標、操作場景、輸入輸出邊界}$$
$$\text{提取}: \begin{cases}
\text{skill 職責} & \text{使用者描述 + 對話 hints：這個 skill 要做什麼？} \\
\text{輸入邊界} & \text{觸發條件、輸入參數、前置資源} \\
\text{輸出邊界} & \text{交付物格式、寫入路徑} \\
\text{執行邏輯} & \text{步驟序列或 DSL Pipeline}
\end{cases}$$

$$\text{Task} = \text{args}[T] \mid \text{Glob}(\texttt{.ai-core/tasks/*/TASK.md}) \to \text{使用者選擇}$$

### Step 5: SkillDSLGen（bare path）

$$\text{SkillDSLGen} = \text{AI 分析 ContextRead 結果} \to \text{生成 def.md 初稿（強制 DSL 格式）}$$

> ⚠️ **DSL-first 強制律**：def.md **必須用 typed params + pseudocode code block 格式**，嚴禁 NL prose。
> 思路、設計決策、中間產物 → 寫入同名 .md（測試筆記），不得寫入 def.md。

$$\text{DSL 格式規則}: \begin{cases}
\text{Input} & \to \texttt{code block}：\texttt{param\_name: type  \# 說明}（每行一個參數） \\
\text{Output} & \to \texttt{code block}：\texttt{result: type  \# write\_path 或 "不寫磁碟"} \\
\text{Steps} & \to \texttt{code block}：pseudocode 函數語法（\texttt{FuncName(params): result = op}） \\
\text{Constraints} & \to \texttt{code block}：\texttt{condition → action}（每行一條規則）
\end{cases}$$

$$\text{def.md 結構}: \begin{cases}
\text{Mission} & \text{**職責**：一句話（WHAT，不含 HOW）} \\
\text{Input} & \text{typed params code block} \\
\text{Output} & \text{result code block} \\
\text{Steps} & \text{pseudocode functions code block} \\
\text{Constraints} & \text{condition→action code block（可選）}
\end{cases}$$

$$\text{使用者略過}: \text{「先建立就好」} \to \text{保留空白 def.md 模板（明確 opt-out）}$$

> SkillDSLGen 輸出直接填入 BareScaffold def.md，非獨立步驟輸出。

### Step 6: BareScaffold（bare path，三檔結構）

> **三檔對稱律（BareSymmetry）**：BareSkill = BareAgent = BareWorkflow = 3 檔（def + md + log）
> def.md 只寫「WHAT」（DSL interface spec）；.md 寫「HOW」（測試/思路）；.log 寫「WHY」（迭代歷程）。
> AI 的思路、設計決策、中間產物 → 寫入 .md，嚴禁污染 def.md。

建立 `.ai-core/tasks/{T}/skills/{name}.def.md`（SkillDSLGen 填入，**純 DSL interface spec**）：

```markdown
---
name: {name}
task: {T}
type: bare
status: draft
created: {today ISO 8601 +08:00}
modified: {today ISO 8601 +08:00}
upgrade_candidate: true | false
---

# {name}

**職責**：{SkillDSLGen 生成 | opt-out: 空白}

---

## Input

    ```
    {typed params: param_name: type  # 說明}
    ```

## Output

    ```
    {result: type  # write_path 或 "不寫磁碟"}
    ```

---

## Steps

    ```
    StepName(params):
      result = operation(params)
      return result
    ```

## Constraints

    ```
    condition → action
    ∄ required_input → warn(...) + return null
    ```
```

建立 `.ai-core/tasks/{T}/skills/{name}.md`（初始空白，供測試筆記使用）：

```markdown
# {name} — 執行/測試筆記

> 此檔記錄執行過程、測試結果、設計決策。**不升格至 SKILL.md**。
> def.md 保持純 DSL interface spec；思路和過程寫這裡。
```

建立 `.ai-core/tasks/{T}/skills/{name}.log`：

```
[{timestamp}] Skill {name} created (bare mode) for task: {T}
[{timestamp}] def.md: {SkillDSLGen filled | opt-out: blank template}
[{timestamp}] 建立原因: {使用者說明 | AI 推論}
```

> 若 `.ai-core/tasks/{T}/skills/` 目錄不存在，自動建立。

### Step 7: UpgradeHint（bare path）

$$\text{bare skill 建立完成} \to \text{提示升級路徑}$$

```
→ 若此 skill 設計值得全域化，執行：
  /skill-to-role {name}
  來源：.ai-core/tasks/{T}/skills/{name}.def.md + {name}.log
```

---

## Step 10: AutoAudit（自動鏈，非提示）

$$\text{AutoAudit}: \text{DNAValidate Pass 後} \to \textbf{自動執行}\;\text{skill-audit}(\text{name}) \to \text{AuditReport}$$
$$\text{DomainAudit}: \begin{cases}
\text{type} = workflow\text{-}role\text{-}* & \to \text{skill-audit} + \textbf{自動執行}\;\text{workflow-audit}\{\text{role}\} \\
\text{type} = agent\text{-}role\text{-}* & \to \text{skill-audit} + \textbf{自動執行}\;\text{agent-audit}\{\text{role}\} \\
\text{其他 type} & \to \text{skill-audit 僅}
\end{cases}$$

$$\text{Post-create Chain} = \text{DNAValidate} \xrightarrow{\text{pass}} \text{skill-audit} \to \text{DomainAudit?} \xrightarrow{\text{pass}} \text{TriggerMapUpdate} \to \text{Confirm} \mid \xrightarrow{\text{fail}} \text{AuditIssues} \to \text{OfferFix}$$
$$\text{TriggerMapUpdate}: \text{Type}(s) \in \{T3, T4\} \wedge \text{觸發詞非顯然} \wedge \text{description 未帶 Trigger:} \to \text{Append}(\texttt{.claude/trigger-map.md},\; \text{trigger詞} \to \text{name})$$

> 不是提示使用者手動跑 skill-audit，而是 DNAValidate Pass 後立即執行，audit 結果內嵌於 Confirm 輸出。

## Step 11: Confirm

```
✅ Skill created + Audit
Path: .claude/skills/{name}/  Type: {type}
Audit: {Score}/10  {✅/⚠️/❌}
{若有問題：列出違反項 + inline 修正建議}
```

**crud 型額外顯示**：

```
Entity CRUD: {entity} has [{existing}], missing [{missing}]
```

**sort 型額外顯示**：

```
→ skill-link {name} blocked-by {dependency}（若有執行前置依賴）
→ skill-link {name} references {entity}-contract（設計引用）
→ skill-link {name} related {entity}-create（操作相關）
  relation 建立黃金標準：MUST 參照 skill-link/SKILL.md § RelationSelect
```

---

$$\delta(\text{skill-create}) = \text{AICorePrime} \to \text{NameResolve} \to \text{TargetDetect}(\text{formal} \mid \text{bare}) \to \begin{cases} \text{formal}: \text{FosRoute}(\text{dev}\wedge\text{入包} \to \text{SSOT}+\text{includes} \to \text{publish}\to\text{deploy} \mid \neg\text{cache}) \to \text{ScopeClassify} \to \text{Scaffold} \to \text{TemplateGen}(\text{DNA}) \to \text{DNAValidate} \to \text{skill-audit}(\text{auto}) \to \text{DomainAudit}(wf\text{-}role\text{-}* \mid ag\text{-}role\text{-}*) \to \text{Confirm} \\ \text{bare}: \text{ContextRead} \to \text{SkillDSLGen} \to \text{BareScaffold}(\text{def.md} + \text{.md} + \text{.log}) \to \text{UpgradeHint} \to \text{Confirm} \end{cases}$$
