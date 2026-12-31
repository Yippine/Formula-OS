---
name: persona-update
description: persona-update
desc-omitted: grammar
argument-hint: [persona-slug | 關鍵字]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [persona-create, persona-read]
type: crud
context-cost: medium
scope: tool
---

# Persona Update
## 定義
$$\text{PersonaUpdate} = \text{TargetResolve} \to \text{Read} \to \text{ModeDetect} \to \text{MergeWrite} \to \text{Confirm}$$
## 規則
## LedgerMode：中心人格帳本

$$\text{Target}=\texttt{personas/\{slug\}/ledgers/\{塊\}.yaml} \Rightarrow \text{只准}\;\texttt{scripts/persona\_ledger.py}；\;\neg\text{Edit}\wedge\neg\text{Write}（\text{h37 機械擋}）$$
$$\text{Blocks}=\{\text{character},\text{mainline},\text{discipline}\}\cup\{\text{型別存在}\wedge\texttt{ledgers/\{id\}.yaml}\}，\text{塊數無上限}；\;\text{落筆}=\texttt{ledger\_store.mutate\_state}（\text{鎖、fields 驗證、機密拒寫、rev、CHANGELOG ULID}）$$
$$\text{lessons}=\text{做事教訓（使用者警告／不滿換來，ref＋quote，h34 每窗注入）}；\;\text{不變式}=\text{FOS 定義}\;\texttt{self-management-contract/references/hub-invariants.formula.md}（\text{rules 帳封存；案例存 lessons.cases，同情境第 3 次升格定義＝lessons-ledger}）$$
$$\text{PersonaFormulaLaw}: \text{人格本體}（\texttt{*.formula.md}、\texttt{personas/hub-*/PERSONA.md}）\text{只留 }\delta\text{ 骨架}；\;\text{規則／原話}\to\text{rules／lessons 塊}；\;\text{h37-F0／F1／F2 擋}；\;\text{稽核}=\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/persona\_formula\_lint.py}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/persona_ledger.py show   --hub {hub} [--block B] [--json]
python3 ${CLAUDE_SKILL_DIR}/scripts/persona_ledger.py set    --hub {hub} --block B --section S --item ID --text T [--until today|week|yymmdd] [--ref {acs}:{NNN} --quote 「逐字原話」]
python3 ${CLAUDE_SKILL_DIR}/scripts/persona_ledger.py append --hub {hub} --block B --section S --text T [--item ID] [--over M{k}] [--until …] [--ref … --quote …]
python3 ${CLAUDE_SKILL_DIR}/scripts/persona_ledger.py replace --hub {hub} --block B --body-file F --expect-sha SHA8 --ref … --quote …
python3 ${CLAUDE_SKILL_DIR}/scripts/persona_ledger.py expire|verify --hub {hub}；undo --hub {hub} --op {CHANGELOG id}；log --hub {hub} [--block B] [--item ID]
```

等級：discipline `params`／`tone`＝free（人格自調，params 須在 bounds 內）；其餘（character、mainline、strict、discipline-rules 的 guards／everywhere）＝ref，必帶使用者逐字原話，腳本在該 turn 使用者原文逐字比對，不符即拒。

使用者人格（與兩中心平行的第三個人格 `personas/{user}/`，例 ray）的 `user` 帳本（personality／mood／mind／tasks／goals／topics／projects）＝free＋require_ref：每次回覆、覆盤即時 `append --hub ray --block user --section {段} --text … --ref {acs}:{NNN}`（免 quote）。寫入者＝以他為 user 的任一中心窗＋使用者終端；超限自動把最舊條標 valid_to；兩中心 show／PACK 唯讀引用（`user@ray`）。

新塊用 `init --hub {人格} --block B --from F`；`replace` 的檔首可帶 frontmatter（id 不可變，undo 連 frontmatter 還原）。

$$\text{資格（AutonomousLedgerLaw）}: \text{任何 AI 窗與子代理都能寫，}`--by`\text{ 只署名、不當門禁}；\;\text{防亂寫靠原話出處驗證＋CHANGELOG（3 個月可 undo）＋ledger-audit}$$

每次改動寫 `CHANGELOG.ndjson`（引擎月檔、ULID id；by＋ref＋quote＋old_full；被拒也留 rejected 列）；撤銷用 `undo --op {id}`（近 3 個月），只反轉那一筆。本體 `PERSONA.md` 的職責段只有使用者能改（不經本腳本、人格不可自改）。
## 架構
scripts：`persona_ledger.py`、`persona_ledger_core.py`、`persona_ledger_yaml.py`、`tests`。

## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{persona-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: Read
先讀 `ai-core-contract/references/entity-write.formula.md`，以下只適用允許修改的人格主檔欄位，以 `replace` 合併。職責段仍由使用者維護，帳本走 `persona_ledger.py`。
$$\text{Read}(\texttt{.ai-core/personas/\{slug\}.formula.md} \mid \texttt{.ai-core/personas/\{slug\}/PERSONA.md})$$

## Step 3: ModeDetect
$$\text{Mode} = \begin{cases}
\text{frontmatter} & \text{"改 pad/lambda/ttl/status/tags"} \\
\text{神韻} & \text{"補充語錄/口頭禪/語域"} \\
\text{both} & \text{無明確指定} \to \text{詢問使用者}
\end{cases}$$

## Step 4: MergeWrite
`modified` = 今天（必須更新）；精準修改獨立草稿，保留未修改部分。

## Step 5: Confirm
```
✅ Persona updated

File:   {實際讀到的路徑}
Mode:   {frontmatter | 神韻 | both}
```

$$\delta(\text{persona-update}) = \text{TargetResolve} \to \text{ModeDetect}(\text{frontmatter} \mid \text{神韻}) \to \text{MergeWrite}(modified = \text{今日})$$
