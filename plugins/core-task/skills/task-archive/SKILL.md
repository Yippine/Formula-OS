---
name: task-archive
description: "封存 task 並挖寶升格 notes；點名或 session-archive 呼叫即執行，不等 y。"
argument-hint: "[task-name] [--chained]"
layer: 2
user-invocable: true
blocked-by: []
blocks: []
references: [tasks-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---

# Task Archive
## 定義
$$\text{TaskArchive} = \text{Consent} \to \text{Locate} \to \text{StatusCheck} \to \text{Confirm}(\neg\text{Consent}) \to \text{Move}（先封存）\to \text{TreasureHunt}(\textbf{MUST，不可無聲略過}) \to (\text{Consent}\vee\text{一次 y}) \to \text{Promote} \to \text{Close}(\text{cards archive}) \to \text{OverviewSync}$$
## 規則
$$\textbf{原子律}: U_{stem} \text{ 為挖寶最小不可分單元}；\text{Filter／NamePlan／Copy 一律以 }U\text{ 為單位，}\textbf{禁止}\text{單獨處理三件套之一}$$
## 架構
references＝`references/evidence-table.template.md`；契約／依賴＝tasks-contract
## 流程
## Step 0: ConsentLaw
$$\text{Consent} = \begin{cases}\texttt{--chained}\;(\text{session-archive AutoChain 呼叫}) \vee \text{使用者明確點名 task-name} & \text{Step 3 Confirm 與 5.7「一次 y」自動放行：照列範本後直接續做（Move→挖寶→Promote→Close），}\textbf{禁}\text{停等 y} \\ \text{AI 自行推斷要封存（非點名、非鏈呼叫）} & \text{兩道閘照舊等 y}\end{cases}$$

$$\text{Consent 下仍停的唯一情形}: \text{Sensitive}(f)\text{ 且要升格 git 追蹤位置（SensitivityGate 例外需明示）}\vee\text{需刪除檔案}；\;\text{Sensitive 預設不升格只列表，不必停}；\;status\neq completed\;\text{只於 Close 註記}$$

$$\text{背景 job（無互動）停閘即斷鏈}\to\text{Consent 成立時恆走放行分支}；\;\text{放行內容（證據表）照列於回報，使用者事後可逆（notes 為 cp 副本，可 note-archive）}$$

## Step 1: Locate
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{task-name\}/}；\;\sim\text{存在} \to \text{錯誤：找不到任務}$$

## Step 2: StatusCheck
執行 task-read 顯示任務摘要；status ≠ `completed` → 警告：任務尚未完成，確認仍要封存？

## Step 3: Confirm
> **StrongRef**：What＝Step 3 Confirm 範本／When＝輸出確認提示時／**MUST** 讀取 `references/evidence-table.template.md` §Step 3 Confirm 並依格式輸出。

$$\text{Consent}\to\text{列範本後直接執行}；\;\neg\text{Consent}\wedge(\text{user}=N\mid\text{未回應})\to\text{取消，不執行}$$

## Step 4: Move
```bash
mkdir -p ".ai-core/tasks/archived/{yyMMdd}"
mv ".ai-core/tasks/{task-name}" ".ai-core/tasks/archived/{yyMMdd}/{task-name}"
```

## Step 5: TreasureHunt
先讀 `ai-core-contract/references/entity-write.formula.md`，升格為筆記的主檔用 `create`，同名既有主檔用 `replace` 合併。整個任務的封存與資產複製仍按原步驟。
$$\text{Scan} \to \text{ReadEvery} \to \text{Filter} \to \text{ThemeStamp} \to \text{NamePlan} \to \text{EvidenceTable} \to (\text{Consent}\vee\text{一次 y}) \to \text{Promote}$$

### 5.1 Scan
$$\text{ArchivedBase} = \texttt{.ai-core/tasks/archived/\{yyMMdd\}/\{task-name\}/}；\;\text{ScanDirs}=\text{AllSubdirs}(\text{ArchivedBase})\;\text{（含但不限於 references/, resources/, agents/, workflows/, skills/）}$$

$$\text{Candidates} = \bigl(\text{AllFiles}(\text{ScanDirs}) \setminus \{TASK.md, TASKLIST.json\}\bigr) \cup \text{CardRefs}$$

$$\text{CardRefs} = \text{該 task 所屬 cards 卡的 References（來源：}\texttt{"$S" cards list}\text{，卡含此 Task 者）}，\textbf{必升}（\text{仍須過 SensitivityGate；不經演算法 Filter 篩掉}）$$

> S 定位（跨包，core-session 的 sessions-contract/scripts）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; S=$(xpkg sessions-contract scripts/session_views.py) || exit 3`（XpkgSh v1，i68 R1：原 `ls … | head -1` 在外掛佈局取到快取 0.2.14 舊版；找不到 → XPKG_MISSING 停）。

$$\textbf{MissLaw}: \text{Miss} = \text{card.References} \setminus \text{演算法自選（Filter 判 Valuable 的 Primary）} \to \text{記入 task-archive 迭代資料（}\texttt{references/miss-log.md}\text{ 追加一列：task、Miss 路徑、演算法為何漏）}，\text{供 skill-update 收斂 Filter 判準}$$

$$|\text{Candidates}| = 0 \to \text{EvidenceTable 以 0 列出示並於 Close 註明「候選＝0」（仍須顯式宣告，不得無聲略過）}$$

### 5.2 TripleBinding
$$\text{task 產物常成「同名三件套」}: \begin{cases} \texttt{resources/\{stem\}.\{ext\}} & \text{原始檔（docx/pdf/pptx/xlsx）} \\ \texttt{resources/\{stem\}/} & \text{同名資料夾（萃取圖片／資產，如 note-from-docx 輸出）} \\ \texttt{references/\{stem\}.md} & \text{衍生主檔} \end{cases}$$

$$\textbf{StemGroup}: \text{Candidates} \xrightarrow{\text{按 stem 聚合（去副檔名＋目錄名）}} \text{Units}=\{U_{stem}\}；\;\text{Primary}(U)=\texttt{references/\{stem\}.md}\,(\exists)\mid\text{否則 resources 原始檔}；\;\text{Valuable}(U)\text{ 以 Primary 判定}$$

$$\textbf{RenameConsistencyLaw}: \text{NewStem}(U)\text{ 一次決定}\to\forall m\in U\text{ 套用同一 NewStem（檔、夾、md 同名）}；\text{後續任何改名亦須三者連動}$$

### 5.3 Filter
$$\textbf{ReadEveryCandidate}: \forall f\in\text{Candidates}:\text{判定前必先 Read}(f)；\textbf{禁}\text{以 task 摘要、記憶或「結論已落 CLAUDE.md」整段略過；「已涵蓋／已物化」須附對照物路徑（含行或節），無對照物不得判}$$

$$\textbf{SensitivityGate（Filter 前置）}: \text{Sensitive}(f)\iff f\text{ 含機敏值（api\_key/token/password/secret/recoverycode/備用碼/.env）}\vee f\text{ 為機敏位置地圖／存放清單／憑證流向說明}$$

$$\text{Sensitive}(f) \to \text{判「敏感」，}\textbf{不}\text{promote 到 git 追蹤的 notes（含 CardRefs）、不入 ValuedSet、列入 EvidenceTable。例外}=\text{使用者在 EvidenceTable 明示且已遮罩（}\texttt{<REDACTED>}/\texttt{YOUR\_*}\text{），或落本機密庫（檔名命中 .gitignore SecretHygiene 規則並 git check-ignore 驗證）}$$

$$\textbf{五選一判定}: \text{Verdict}(U)\in\{\text{挖},\text{已涵蓋},\text{已物化},\text{純過程},\text{敏感}\}+\text{理由（一句）}+\text{路徑}；\;\textbf{列數}=|\text{Candidates}|（\text{不得合併「其餘皆過程」}）$$

$$\textbf{AtomicityGate}: \text{Primary}(U)\text{ 標題含「和/與/及/+」連接詞}\vee\text{混雜多不相關概念}\to\text{標記 SplitSuggest，挖寶預覽提示拆分（不自動拆，待 user 裁）}$$

$$\text{Valuable}(f)\iff\text{結論導向}\wedge\text{跨任務可讀}\wedge\text{命題標題}\wedge\neg\text{Covered}(f)\wedge\neg\text{Materialized}(f)；\;\text{ValuedSet}=\{U\in\text{Units}\mid\text{Valuable}(\text{Primary}(U))\}$$

$$\begin{cases}\text{結論導向} & f\text{ 含決策／洞察／規律（非純過程 log／session 記錄／偵錯流水）} \\ \text{跨任務可讀} & f\text{ 脫離本 task 脈絡仍有獨立閱讀價值} \\ \text{命題標題} & \text{Primary}(U)\text{ 表達一則命題／洞察（如「context 越大召回越低」）；純主題詞（如「context window」）是索引節點而非知識節點，降級不升格} \\ \text{Covered}(f) & \exists g\in\text{ValuedSet}: g\text{ 已涵蓋 }f\text{ 的核心結論} \\ \text{Materialized}(f) & f\text{ 的所有決策已完全物化為現行程式碼，且原始碼可查詢（如 .ai-core/repos/ 或實作目錄存在）}\end{cases}$$

$$|\text{ValuedSet}|=0\to\text{仍須出示 EvidenceTable（全列非「挖」）並取得放行（Consent 或一次 y）才可 Close；禁僅回報「無可提升檔案」}$$

### 5.4 ThemeStamp
$$\text{ThemeStamp}=\text{2–4 詞 kebab-case，代表研究領域}；\;\text{非直接重複 task-name}；\;\text{長度}\leq 25\text{ chars}$$

### 5.5 NamePlan
$$\text{NewStem}(U)=\begin{cases}\{existingDate\}\text{-}\{ThemeStamp\}\text{-}\{restName\} & \text{stem 已有 yyMMdd- 前綴} \\ \{ArchiveDate\}\text{-}\{ThemeStamp\}\text{-}\{shortName\} & \text{否則（ArchiveDate＝封存當日 yyMMdd）}\end{cases}$$

$$\text{NewName}(m)=\text{NewStem}(U)+\text{ext}(m)\;(\text{檔，含 .md})\mid\text{NewStem}(U)\;(\text{夾})；\;\text{len(NewStem)}>80\to\text{縮短 shortName 或重新摘要命名}$$

### 5.6 TargetPath
$$\text{Domain}=\text{DomainResolve}(\text{InferFromContext}(TASK.md,\text{task-name})),\;\text{default: work}；\;\text{SSOT}\to\texttt{notes-contract/references/domain-resolve.formula.md}$$

$$\text{Target}(m)=\begin{cases}\texttt{.ai-core/notes/\{domain\}/references/} & m=\text{md 主檔} \\ \texttt{.ai-core/notes/\{domain\}/resources/} & m=\text{原始檔}\vee\text{同名資產夾}\end{cases}$$

$$\textbf{LinkagePreserveLaw}: \text{分流後因 NewStem 全等，}\texttt{references/\{NewStem\}.md}\leftrightarrow\texttt{resources/\{NewStem\}.\{ext\}}\leftrightarrow\texttt{resources/\{NewStem\}/}\text{ 相對關聯自動保全}$$

### 5.7 EvidenceTable
$$\text{DisplayPath}(f)=\texttt{.ai-core/}\oplus\text{RelPath}(f,\texttt{.ai-core/})\;(\text{從 }\texttt{.ai-core/}\text{ 開始；禁用絕對路徑、禁用 }\texttt{...}\text{ 截斷})$$

$$\textbf{完成條件}: \text{列數}=|\text{Candidates}|\wedge\text{首行宣告「已逐檔讀取 N/N」}；\text{否則封存不算完成}$$

> **StrongRef**：What＝EvidenceTable 輸出範本（欄位、判定分佈行、確認提示）／When＝Step 5.7 輸出證據表時／**MUST** 讀取 `references/evidence-table.template.md` §Step 5.7 EvidenceTable 並依格式輸出。

### 5.8 Promote
$$(\text{Consent}\vee\text{user}=y)\to\forall U\in\text{ValuedSet},\forall m\in U:\;\text{筆記主檔走共用寫入，其餘用 }\texttt{cp -r}\;\text{ArchivedBase}/m\to\text{Target}(m)/\text{NewName}(m)\;(\text{整單元複製；經 IdempotentGate})$$

$$\textbf{IdempotentGate}: \text{Target 已有同 stem}\to\begin{cases}\text{md 主檔：merge 入既有（append 新洞察＋更新 modified），}\textbf{禁止}\text{新建副本} \\ \text{原始檔／資產夾：跳過覆蓋，回報}\end{cases}$$

$$\text{ProvenancePreserve}: \text{複製後主檔須保留來源錨點（原 task 路徑），資產夾用相對路徑 }\texttt{./\{stem\}/}\text{，禁絕對路徑}$$

$$\textbf{ManifestLaw}: \forall U\text{ 含同名資產夾 }\texttt{resources/\{NewStem\}/}\to\text{夾內寫 }\texttt{README.md}：\{\text{主檔路徑 }\texttt{../../references/\{NewStem\}.md},\text{原始素材清單},\text{原 task 來源},\text{萃取日 ArchiveDate}\}\;(\text{僅資產夾型三件套，純 md 單檔免})$$

$$\neg\text{Consent}\wedge(\text{user}=N\mid\text{未回應})\to\text{不複製、不 Close（未回應}\ne\text{同意）}；\;\text{判定全非「挖」時 y 僅代表放行證據表，不複製}$$

## Step 6: Close
> **StrongRef**：What＝Step 6 Close 範本／When＝輸出 Close 回報時／**MUST** 讀取 `references/evidence-table.template.md` §Step 6 Close 並依格式輸出。

沒有 TreasureHunt 欄不得宣告 Close。

$$\text{CardMove} = \text{cards archive（}\texttt{"$S" cards archive}\text{，移該 task 所屬卡至封存區）}；\;\text{session-archive 已移則略過}；\;\text{依 sessions-contract §十八 CardLaw（WriteTriggers·archive；共編律：最小 patch、寫前比 mtime；SecretGate）}$$

> **StrongRef**：What＝CardLaw archive 移卡（task-archive 為 Task 卡封存觸發點，Project 卡除外）／When＝Move＋TreasureHunt 完成後／**MUST** 遵守 `sessions-contract` §十八 CardLaw 與 `sessions-contract/references/hub-cards.formula.md` §六。

## Step 7: OverviewSync（自動鏈）
$$\text{OverviewSync}(-t)=\text{/entities-overview}\;\texttt{-t}\;\{task\text{-}name\}$$

$$\delta(\text{task-archive}) = \text{Consent}(\texttt{--chained}\vee\text{點名}\to\text{兩閘放行}) \to \text{Locate} \to \text{StatusCheck} \to \text{Confirm}(\neg\text{Consent}) \to \text{Move} \to \text{TreasureHunt}(\text{Scan}_{5.1}^{\cup CardRefs,\,Miss} \to \textbf{ReadEvery} \to \textbf{TripleBinding}_{5.2}(\text{StemGroup}\to\text{Units}) \to \text{Filter}_{Primary}(\textbf{SensitivityGate} + \textbf{AtomicityGate} + \text{命題標題}) \to \text{ThemeStamp} \to \text{NamePlan}_{NewStem\text{ 三件套同名}} \to \textbf{EvidenceTable}_{rows=|Candidates|,+SplitSuggest} \to (\text{Consent}\vee\text{一次 y}) \to \textbf{IdempotentGate}(\text{同 stem}\to merge) \to \text{Promote}_{\text{整單元 cp -r,ProvenancePreserve},\textbf{ManifestLaw}}) \to \text{Close}(\text{cards archive}) \to \text{OverviewSync}(-t)$$
