---
name: skill-audit
description: "審查 skill 是否符合 AI Core DNA律（Formula極簡/純淨/δ必填/架構完整）。"
argument-hint:
  [
    skill-name | --all | --layer <0-5> | --type <crud|role|conversion|contract|tool> | --score <n>,
  ]
user-invocable: true
layer: 4
blocked-by: [ai-core-contract, skills-contract]
blocks: [skill-update]
references: [report-templates, audit-tables]
type: tool
context-cost: heavy
disable-model-invocation: false
related:
  - skills-consistency
  - workflow-role-audit
scope: core
---
# Skill Audit
## 定義
$$\text{SkillAudit}:\;skill\mid\texttt{--all}\mid\texttt{--layer}\mid\texttt{--type}\mid\texttt{--score}\to\text{Report}$$
## 規則
$$R_1:\;\text{Audit}\;\text{前須先 Load}(\texttt{ai-core-contract}+\texttt{skills-contract})；\;∵\;\text{審查基準須內化而非憑印象判定}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{references/audit-tables.md}+\texttt{report-templates.md}；\;\texttt{scripts/size\_scan.py}+\texttt{portability\_scan.py}；\;\texttt{distill-audit}\;(\texttt{law\_lint.py},\texttt{refine\_lint.py})；\;\text{上游}\;\texttt{skills-contract}\to\text{下游}\;\texttt{skill-update}$$
## 流程
$$\text{SkillAudit} = \text{AICorePrime} \to \text{Load}(skill) \to \text{AuditChecks}(A_{1..13}) \to \text{Score} \to \text{Report}$$
## Step 0: AICorePrime（前置載入 AI Core 核心思想）
$$\text{AICorePrime} = \text{Load}(\text{ai-core-contract} + \text{skills-contract}) \to \text{Internalize}(\text{DNA 原則})；\;\text{完整載入後才進入審查}$$

`ai-core-contract`＝AI Core 結構層 contract skill（唯一真相來源）；`skills-contract`＝M3 執行元標準（含 Law 6–8 DNA律／極簡律／純淨律）。

$$\text{審查基準}: \text{Formula} = \text{DNA（最小生成規則）} \neq \text{Expert System（有限規則枚舉）}$$

> 汲取各家大成（agency-agents/OpenClaw/MetaGPT/...）是為了**內化轉換**，不是複製貼上。
> 調研結論留在 `.ai-core/notes/{domain}/references/`，不得直接成為憲法條文（見 Law 8 純淨律）。

## Step 1: ScopeResolve
$$
\text{Scope} = \begin{cases}
skill\text{-}name & \to \text{Read}(\texttt{.claude/skills/\{name\}/SKILL.md}) \\
\texttt{--bare -t T name} & \to \text{Read}(\texttt{.ai-core/tasks/\{T\}/skills/\{name\}.def.md + .log}) \\
\texttt{--all} & \to \text{Glob}(\texttt{.claude/skills/*/SKILL.md},\; \overline{archived/}) \\
\texttt{--layer \{n\}} & \to \text{Glob all},\; \text{filter frontmatter.layer} = n \\
\texttt{--type \{t\}} & \to \text{Glob all},\; \text{filter frontmatter.type} = t \\
\texttt{--score \{n\}} & \to \text{Glob all},\; \text{先跑 AuditChecks},\; \text{filter Score} \leq n \\
\text{否則} & \to \text{Ask}
\end{cases}
$$

> `--score <n>` 用於找出問題 skills，例如 `--score 2` 列出所有 ❌ 需重寫的 skills。
## Step 2: ModeDetect（模式感知）

$$\text{Mode} = \begin{cases}
\text{formula 模式} & \text{目標} = \texttt{.claude/skills/\{name\}/SKILL.md}（正式 skill） \\
\text{DSL 模式} & \text{目標} = \texttt{.ai-core/tasks/\{T\}/skills/\{name\}.def.md}（bare skill 佔位符）
\end{cases}$$

$$\text{formula 模式} \to \text{Step 3: AuditChecks}(A_{1..13})$$

$$\text{DSL 模式} \to \text{Step 3': DSLChecks}(D_{1..5})$$

## Step 3': DSLChecks（DSL 模式審查）

$$R_5: \text{DSLChecks}(s) = D_1 \wedge D_2 \wedge D_3 \wedge D_4 \wedge D_5$$

$$D_1(\text{Mission 律}): \exists\;\text{Mission section} \wedge \text{非空} \wedge \text{一句話職責可理解}$$

$$D_2(\text{Input 律}): \exists\;\text{Input section} \wedge \text{觸發條件 or 輸入格式已描述}$$

$$D_3(\text{Steps 律}): \exists\;\text{Steps section} \wedge \text{DSL Pipeline or 步驟列表非空且可執行}$$

$$D_4(\text{Output 律}): \exists\;\text{Output section} \wedge \text{交付物格式 + 寫入路徑已描述}$$

$$D_5(\text{Log 律}): \exists\;\texttt{\{name\}.log} \wedge \text{記錄建立原因（迭代歷程可追溯）}$$

$$\text{DSL Score}(s) = \sum_{i=1}^{5} \text{Pass}(D_i) \in [0, 5]$$

> **StrongRef**：What＝DSL Grade 門檻表 + DSL 模式報告範本／When＝本步驟計分與產出報告時／**MUST** 讀取 `references/audit-tables.md` §DSL Grade、`references/report-templates.md` §DSL 模式套用。

## Step 3: AuditChecks

$$R_2: \text{AuditChecks}(s) = A_1(\text{DNA律}) \wedge A_2(\text{極簡律}) \wedge A_3(\text{純淨律}) \wedge A_4(\text{δ律}) \wedge A_5(\text{架構律}) \wedge A_6(\text{體積律}) \wedge A_7(\text{DescCharLimit律}) \wedge A_8(\text{LocaleNeutrality律}) \wedge A_9(\text{R4 FlagRegistry律}) \wedge A_{10}(\text{SizeLaw})；\;+A_{11}(\text{ScriptPortabilityLaw，只警告不計分})+A_{12}(\text{LawLint，只警告不計分})+A_{13}(\text{DRAP律，不計分，Fail 照列})$$

$$A_1(\text{DNA律}): \text{Formula} = \text{最小生成規則} \wedge \sim\text{Expert System} \wedge \sim\text{操作手冊}$$

> `{entity}-sort` 特例：A1 需額外確認 Law 9（sort象限律）—— `QuadrantMatrix(axis1 × axis2)` 是否定義？自適應觸發條件是否存在？

$$A_2(\text{極簡律}): \text{枚舉值複雜度}(s) \leq \overline{M_{1..3}} \quad \text{（M4 v2 = 25+ 枚舉 = 反例警戒線）}$$

$$A_3(\text{純淨律}): \text{參考資料調研內容} \not\in \text{SKILL.md 憲法條文}$$

$$A_4(\text{δ律}): \exists\; \delta(s) \text{（一行 subagent 傳播公式可摘要此 skill）}$$

$$A_5(\text{架構律}): \text{Layer}(s) \in \{0..5\} \wedge \text{type}(s) \in \{crud|role|conversion|contract|tool\} \wedge \text{Frontmatter}(\text{完整})$$

$$A_6(\text{體積律}): \text{Lines}(s) \leq 120 \to Pass \mid \text{Lines}(s) > 120 \to \text{ExtractScan}(s) \wedge \text{StrongRef}(s)$$

$$A_7(\text{DescCharLimit律}): |\text{desc}(s)| \leq \text{CharLimit}(\text{Type}(s)) \quad \text{（T1≤60c，T2≤150c，T3≤120c，T4≤100c）}$$

> **StrongRef**：What＝`Type(s)` 分類表（T1–T4 name pattern）／When＝計算 A7 CharLimit 時／**MUST** 讀取 `references/audit-tables.md` §Type(s) 套用。

$$A_8(\text{LocaleNeutrality律}): s.\text{name} \in \text{LocaleExempt} \to Pass \mid \text{LocalePatternHit}(s) = \varnothing \to Pass \mid \text{otherwise} \to Fail$$

> **StrongRef**：What＝LocaleExempt 例外清單／When＝判定 A8 時／**MUST** 讀取 `references/audit-tables.md` §LocaleExempt 套用。`LocalePatternHit(s)` 復用 `.claude/scripts/i18n/locale_scan.py` 之 `LOCALE_PATTERNS` 字典（`繁體中文`/`台灣`/`zh-TW`/`zh_TW`/`NT$`/`新台幣`/`Asia/Taipei`/`請以繁體中文為主`/`適用台灣地區`），對單一 `s` 之 SKILL.md 全文掃描。新增/修改 skill 若命中且非 LocaleExempt 三例外 → Fail，改善建議需指向「參數化：改寫為依 `.ai-core/personas/ray/ledgers/locale.json` 之使用者 locale 決定語言/地區/時區/幣別」，不得寫死。

$$A_9(\text{R4 FlagRegistry律}): \text{Parse}(s.\text{argument-hint} \cup s.\text{短旗標定義}) \to \begin{cases} \text{保留字母}\{-t,-p,-s,-n\}\;\text{異義} \wedge s \notin \text{ExceptionList} & \to Fail \\ \text{短旗標} \wedge \nexists\;\text{對應長名} & \to Warn \\ \text{otherwise} & \to Pass \end{cases}$$

> SSOT：`skills-contract` Law 20（FlagRegistryLaw）+ `references/flag-registry.md`。ExceptionList＝{`task-run -s`（=`--skill`，登記例外）}。

$$A_{10}(\text{SizeLaw}): \texttt{python3 scripts/size\_scan.py --skill \{name\}} \to \begin{cases} \exists\;❌\,block（\neg baseline \vee \text{棘輪變大}） & \to Fail\;\text{（列檔＋超標指標＋拆檔準則）} \\ \exists\;⚠️\,warn \vee ⏸\,baseline & \to Warn\;\text{（Pass 計分，報告列出）} \\ \text{otherwise} & \to Pass \end{cases}$$

> SSOT：`skills-contract` Law 21（SizeLaw）＋`skills-contract/references/size-law.formula.md`（分類／門檻／棘輪）。scripts 不只看行數：函式長度、圈複雜度、子命令數併計；`--all` 改跑無 `--skill` 全掃；`--changed` 只掃未提交異動（退出碼 1＝有新增 block，可接 pre-commit）。skill-update／skill-create 經 AutoAudit 鏈自動吃到本項。

$$A_{11}(\text{ScriptPortabilityLaw}): \texttt{python3 scripts/portability\_scan.py --skill \{name\}} \to \begin{cases} \exists\;⚠️\,new（\text{未入 baseline 之 P1–P6 違規}） & \to Warn\;\text{（列檔＋規則碼；恆 exit 0，不擋）} \\ \exists\;⏸\,baseline & \to Pass\;\text{（報告列出，逐步還債）} \\ \text{otherwise} & \to Pass \end{cases}$$

> SSOT：`skills-contract` Law 22（ScriptPortabilityLaw）；baseline＝`references/portability-baseline.json`（只縮不長，`--write-baseline` 僅縮小或使用者核可新增時用）。對象＝`scripts/` 下含 `__main__` 的 Python 入口腳本；靜態啟發式，判讀交人。

$$A_{12}(\text{LawLint，只警告不計分}): \texttt{python3 "\$(xpkg distill-audit scripts/law\_lint.py)" --skill \{name\}}\;（\texttt{xpkg}＝XpkgSh v1，\texttt{git-commit}\;\text{同式；跨包 core-foundation}） \to ⚠️\;\text{律數或補丁行高於 baseline}\to\text{報告列出並建議同輪合併／封存一條、事故移}\;\texttt{resources/ledgers/cases.ndjson}\;（\text{SSOT}=\texttt{distill-audit}\;\text{LawLint／CasesLaw}）$$

$$A_{13}(\text{DRAP律}): \texttt{python3 "\$(xpkg distill-audit scripts/refine\_lint.py)" drap --skill \{name\}} \to \begin{cases}(\text{缺格}\wedge\text{新 skill})\vee iteration\notin\text{IterationField} & \to Fail \\ \text{缺格}\wedge\text{舊 skill}\;\vee\;|R|>7 & \to Warn\;（\text{逐步遷移至 }\texttt{skill-def-template}） \\ \text{otherwise} & \to Pass\end{cases}；\;rs=\texttt{refine\_lint.py file}\;\text{一併列出}$$

$$
\text{ExtractScan}(s) = \begin{cases}
\exists\;\text{Extractable}(c) \wedge \sim\text{Extracted}(c) & \to Fail\;\text{（應抽至 references/）} \\
\exists\;\text{Extracted}(c) \wedge \sim\text{StrongRef}(ref) & \to Fail\;\text{（引用語意過弱）} \\
\text{otherwise} & \to Pass
\end{cases}
$$

$$R_3: \text{Extractable}(c) = c \in \{\text{schema/template},\;\text{lookup table},\;\text{example}\} \wedge \sim\text{CrossStep}(c) \wedge \sim\text{DNACore}(c)$$

$$R_4: \text{StrongRef}(ref) = ref \ni \{\text{What（內容描述）},\;\text{When（執行時機）},\;\textbf{MUST}\text{（強制語氣）}\}$$

> Lines > 120 且無可抽取內容：Pass（體積合理，內容連貫）。Lines > 120 且有可抽取但未抽取：Fail。

## Step 4: Score

$$\text{Score}(s) = \sum_{i=1}^{10} \text{Pass}(A_i) \in [0, 10]$$

> **StrongRef**：What＝formula Grade 門檻表／When＝本步驟計分時／**MUST** 讀取 `references/audit-tables.md` §formula Grade 套用。

## Step 5: Report

> **StrongRef**：What＝formula 模式報告範本（A1–A10 逐項＋Score／Grade／改善建議）／When＝本步驟產出報告時／**MUST** 讀取 `references/report-templates.md` §formula 模式套用。

**--all 模式**：依 Score 升序排列，❌ 優先顯示。

$$\delta(\text{skill-audit}) = \text{AICorePrime} \to \text{ScopeResolve} \to \text{ModeDetect}(\text{formula} \mid \text{DSL}) \to \begin{cases} \text{formula}: \text{AuditChecks}(A_{1..10}) \to \text{Score}[0,10] + A_{11..13}\,\text{不計分} \\ \text{DSL}: \text{DSLChecks}(D_{1..5}) \to \text{Score}[0,5] \end{cases} \to \text{Report}$$

> 分工：`skill-audit`（靜態，單一 skill A1–A13 合規性） vs `skills-consistency`（動態，跨 skill 設計決策一致性與對稱性）
