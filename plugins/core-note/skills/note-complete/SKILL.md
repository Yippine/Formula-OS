---
name: note-complete
description: "筆記完備（completeness），非「完成」：原文經 note-import 歸檔→分化成單一概念 note→補槽到 whole／sharp／plain→雙向連結；ledger 續跑，五道閘防補不完。"
argument-hint: "[{file|dir} | --ask \"{question}\"] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}] [--level whole|sharp|plain] [--from-audit {report}] [--dry-run]"
user-invocable: true
layer: 5
blocked-by: [notes-contract]
blocks: []
references: [notes-contract, ai-core-contract, note-import, note-link, notes-audit]
related: [note-distill, note-from-monologue, note-to-topics]
type: conversion
context-cost: medium
iteration: converge
scope: core
---

# Note Complete

## 定義
$$\text{NoteComplete} = \text{Plan} \to \text{Step 0 ImportGate} \to \underbrace{R_1^{*}\;\text{分化} \to R_2^{*}\;\text{補完} \to \text{Upgrade}}_{\text{每份原文一個 [sub]}} \to \text{Link} \to \text{Verify} \to \text{Report}$$

## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

> 「完備」＝到達規則集的不動點（再套一次不變），恆相對於（規則、層級、當前輸入），不是「做完」。理論 SSOT＝`ai-core-contract/references/chaos-completion-theory.formula.md`；note 域判準、閘參數、ledger、NG＝`notes-contract/references/note-completion.formula.md`（**MUST** 先讀後者 §2–§4；本檔不複製判準）。

### 模型分級
main：Plan、ImportGate、Link、Verify 登帳、Report（bash＋判斷收斂）；Step 3–4 每份原文一個 `[sub, sonnet]`（prompt 帶 note-completion §2–§4 路徑、`source_hash`、`out`、目標層、`plan` 的 pending／done 清單）；抽驗另派沒參與施工的 `[sub, sonnet]`；plain 白話 `[sub, haiku]`。高階模型不寫正文。

### 恆禁（全流程，main 與各 [sub]）
$$\text{Forbid}=\{\text{自寫原文副本（含 cp）},\;\text{改寫原文本體},\;\text{刪任何既有 note},\;\text{跳過 record 直接寫檔},\;\text{已達層級降級重做},\;\text{改非本份產物的 note（}\texttt{--from-audit}\text{ 原檔除外）},\;\text{拿沒打開過的網址當依據},\;\text{寫入 secret}\}；\;\because\text{原文只由 note-import 產；ledger 斷鏈即無法續跑}$$

第三方論述標 `source_trust: external`，不寫成使用者裁決。

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀})；\;\text{Kind}=\text{transform}（\text{分化／補完為任務本體，原文另由 note-import 保全}）$$

$$\delta(\text{note-complete}) = \text{Plan}(\texttt{nc\_ledger plan}：new|resume|skip|reopen|blocked) \to \text{ImportGate}(L5，\neg cp) \to [sub]\{R_1\;\text{分化（每篇即寫 level:split＋record，G1 深}\le3）\to R_2\;\text{補完（scope lock，新概念}\to\texttt{candidate-questions.md}，G3\;\text{不動點，輪}\le2）\to \text{Upgrade}(sharp|plain\;\text{只補缺節})\} \to \text{Link}(\text{雙向}+\texttt{\{stem\}.digest.md}+\text{TASK refs}+\text{graph}) \to \text{Verify}(\texttt{nc\_check}\to\text{非施工者抽驗}\to\text{改}\to\text{複驗}) \to \text{Report}(\text{逐行路徑}+\text{needs-human}) + G4(\le30\;\text{檔/原文}，\text{超限 needs-human}) + G5(\text{ledger hash 冪等})；\;--level=whole\;\text{預設}$$

## 架構
### 參數
| 參數 | 說明 |
|---|---|
| `{file\|dir}` | 原文檔或目錄；**省略＝批次掃收集箱 `notes/_inbox/**`**（不設 `--inbox`，note-io-laws L5） |
| `--ask "{question}"` | 以問題為原文：`nc_ledger.py ask` 落 `notes/_inbox/ask/{yyMMdd-HHMMSS}-{slug}.md`，之後同一般原文 |
| `-t/-p/-n` | 容器旗標（flag-registry R1，note-io-laws L4）；省略＝ContainerInfer 鏈（ACS 綁定 ≻ CWD ≻ NL ≻ notes／DomainResolve），報告標明 |
| `--level` | 目標層 `whole`（預設，閉包門檻）｜`sharp`｜`plain`；已達層不重做，升級只補缺節 |
| `--from-audit {report}` | 讀 `notes-audit --check complete` 報告中 NG>0 的 note 為原文（已歸檔，ImportGate 跳過） |
| `--dry-run` | 只出計畫：`plan` JSON＋每份原文的概念切分表；不 import、不派 sub、不寫檔 |

### 機械層（`scripts/nc_ledger.py`，零 LLM，Law 22）
```bash
NC="python3 ${CLAUDE_SKILL_DIR}/scripts/nc_ledger.py"
$NC plan [{file|dir} ...] [--from-audit {report}] [--out {C}/references ...] --level {L} --json  # 續跑清單（零寫入）
$NC record --out {out} --source {src} --source-hash {H} --note {path} --state split|whole|sharp|plain|needs-human [--round N] [--depth N] --json
$NC split-done --out {out} --source {src} --source-hash {H} --count {n} --json
$NC verify --out {out} --source-hash {H} --by {抽驗代理 id} --scope full|fix --claims N --wrong N --unknown N --missing N --json
$NC check --out {out} [--source-hash {H}] --json      # G4 上限（exit 4＝有 needs-human）
$NC hash {note} --json                                 # 輸出欄名就是 complete_hash（計算時排除 level／complete_hash／dirty 三欄）
$NC ask --question "{q}" [--dry-run] --json
python3 "${CLAUDE_SKILL_DIR}/scripts/nc_check.py" --out {out} [--source-hash {H}] --expect {原文份數}   # 產物驗收（唯讀）；exit 0＝全過、4＝有不過
```

$$\text{plan.status} = \begin{cases} new & \text{未見過} \to \text{全流程} \\ resume & \text{phase}=split\;(\text{分化中斷，已寫子檔不重寫})\;\vee\;fill\;(\text{pending}：below\text{-}target／missing／dirty／edited\text{-}after\text{-}complete)\;\vee\;verify\;(\text{拆補完成，抽驗尚未通過}) \\ skip & \text{G5：hash 相同、全部} \ge L\text{、獨立抽驗有效} \\ reopen & \text{同路徑、內容已變} \to \text{舊產物標}\;\texttt{dirty: true}\;\text{後重跑} \\ blocked & \text{剩餘皆 needs-human} \to \text{只報告} \end{cases}$$

`source_hash` 一律沿用 plan 給的值（import 後孿生另以 `import_hash` 認得，原檔與孿生沿用同一份續跑狀態）。`record` 內建 G4 閘：新檔使單一原文產出 > 30、`--depth` > 3、`--round` > 2 → 自動改記 `needs-human` 並 exit 4，該篇停手。`--depth`＝第幾層拆出來的：從原文直接拆出＝1，子檔再拆＝2；不拆的單篇不用給。

## 流程
## Step 1: Plan
`plan --json`（`--from-audit` 時帶報告）→ 只處理 `new／resume／reopen`；`phase=verify` 依 `why` 從 Step 7 續跑；`skip／blocked` 直接進報告。`--dry-run` 到此加切分表即結束。

## Step 2: ImportGate（note-io-laws L5）
跨包定位（note-import 在 tool-note 包，XpkgSh v1）：

```bash
xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; NL=$(xpkg note-import scripts/ni_locate.py) || exit 3
python3 "$NL" "{src}" --json
```

$$\forall\,src \in new\cup reopen: \text{ni\_locate} \to \begin{cases}\text{已歸檔} & \to \text{直接用} \\ \text{未歸檔} & \to \texttt{note-import}\;\text{（同 }\texttt{-t/-p/-n}\text{；批次一次交整批，Gate 恆顯示）} \to \text{改用歸檔後路徑} \\ \text{歧義／找不到} & \to \text{列候選，該份停下} \end{cases}；\;\texttt{XPKG\_MISSING}\to\text{FosGapLaw 推薦安裝 tool-note，停下}$$

本 skill 只產分化／補完產物。`out`＝該原文歸檔容器的 `references/`。

## Step 3: R1 分化（每份原文一個 `[sub, sonnet]`，寫完即釋放）
- 讀原文 → 列主概念（可獨立成標題者）；主概念＝1 → 不拆，原文即單位，直接進 Step 4。
- 每拆出一篇**立即寫檔**（`{out}/{English Title Case}.md`，frontmatter `level: split`、`derived_from: {src}`＝原文相對 ai-core 根的路徑，如 `notes/work/references/X.md`），隨即 `record --state split --depth {d}`；不得累積到最後一次寫。
- 子檔仍含 ≥2 主概念 → 再拆（depth+1，G1 單調遞減；>3 由 record 擋）。
- $\text{ExistingNote}(c)$：$\exists$ 同名或同概念的舊 note（$\notin$ 本份產物；查 `{out}` 與各 domain `references/`）$\to$ 只連過去，不新建、不改舊檔、不記 ledger；原文多出的內容 $\to$ candidate-questions 一行。∵ 舊檔可能是使用者手寫或已定稿。
- `--from-audit` 的多概念 note：原檔保留原地，追加 `## 已分化` 節連到子檔，frontmatter `level: split`（archive≠delete，不刪）。
- 已補完的母篇再分化，先確認現有 `complete_hash` 相符且無 `dirty`。追加分化節後重算雜湊，再記 `split`，讓續跑辨識母篇的歷史層級。
- 全部拆完 → `split-done --count {n}`（n＝本份新寫的篇數，不含連過去的舊 note）；之後又多拆 → 用新的總數再記一次。

## Step 4: R2 補完（只補槽，scope lock；未拆先補＝禁）
$$\forall\,n \in \text{pending}: \forall\,c \in \text{主張}(n): \{定義,機制,例,反例\}\;\text{缺者補或標}\;\texttt{n/a}；\;\text{research}\le 3\;\text{次/篇/輪，來源 URL 入}\;\texttt{sources:}\;\text{與行內}$$

$$\text{Cite}(句) = \begin{cases}\text{行內 URL}\oplus\texttt{sources:} & \text{網址已打開且讀到支持該句的段落} \\ \texttt{（僅見搜尋摘要）} & \text{只在搜尋結果看到，或打不開} \\ \texttt{（推論）}\mid\texttt{未能查證} & \text{自己推得}\mid\text{查無} \\ \texttt{原文說……} & \text{原文自己的說法；查證不同則兩邊並列} \end{cases}$$

- **G2**：只填既有主張的槽；冒出的新概念**不寫成新 note**，用 shell `>>` 一次追加一行到 `{out}/candidate-questions.md`（`- [ ] {問題}（來自 {note}）`）交還使用者（多個 [sub] 共寫，故只追加）。
- **G3**：一輪後無新主張、無新連結 → 停；否則下一輪（`--round` ≤ 2）。
- 達 whole（note-completion §2：主概念＝1、MECE、四槽齊或 n/a、outbound ≥ 1）→ 寫 `level: whole`，`hash` 取值寫 `complete_hash`，`record --state whole --round {r}`。未達且輪數用盡 → `record --state needs-human --reason "…"`。

## Step 5: Upgrade（`--level sharp|plain` 才做，只補缺節）
- sharp：加 `## 精要`（≤20% 主張承載 ≥80% 解釋力，其餘列「已剪」，不新增內容）。
- plain：再加 `## 白話`（術語首現即一句解釋；由 `[sub, haiku]` 產生）。
- 每升一層：重算 `complete_hash`、移除 `dirty`、`record --state {L}`。

## Step 6: Link
- 子檔之間、子檔↔原文雙向 wikilink（`note-link` 規則）；每份原文寫一份整理版總檔 `{out}/{stem}.digest.md`（entity-layout-law C1 後綴白名單）：一句總述＋子檔清單（標題｜level）＋candidate-questions 連結。
- 容器為 task → 產物登記 `TASK.md references:`（L4 CRUD 分工）；最後 `graph-rebuild --dirty-only`。

## Step 7: Verify（每份原文）
$$\texttt{nc\_check --no-verify}=0 \to \underbrace{\text{full 抽驗}}_{[sub,\,sonnet]\,\notin\,\text{施工者，照 }\texttt{references/verify-brief.md}} \to \texttt{\$NC verify --scope full} \to \begin{cases}\text{錯}=\text{漏}=0 & \to \texttt{nc\_check}=0 \to \text{Report} \\ \text{否則} & \to \text{改}\oplus\text{重算 hash}\oplus\texttt{record} \to \text{fix 複驗}(\notin\text{改正者},\,\le 2\text{ 次}) \to \texttt{verify --scope fix}；\;\text{仍錯}\to\texttt{needs-human}\end{cases}$$

抽驗數字照初驗結果登帳，改正後另記一筆 `fix`；前次有錯或漏時，`claims=0` 的 `fix` 無法清除該結果。改正時列出改了哪幾句，複驗者只驗這幾句。∵ 漏主概念、混主題、網址打得開但不支持該句，腳本都看不出來。

## Step 8: Report
結論先行：`new／resume／skip／reopen／blocked` 計數 → 每份原文一行（產出檔數｜達到層級｜needs-human｜抽驗 真／錯／無法判定）→ **逐行列出全部產物路徑**（repo 根起算，含 digest、candidate-questions）。needs-human 逐條附原因；candidate-questions 只報路徑與條數。
