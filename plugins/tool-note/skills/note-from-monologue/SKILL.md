---
name: note-from-monologue
description: "長文自述（tmp/ 心情/背景/記憶/與 AI 對話）→ 原文經 note-import 歸檔（resources＋孿生）→ 拆檔為日記 note＋原子 note＋memory＋狀態檔更新＋雙向 link，對話逐行列出全部路徑。"
argument-hint: "[src={slug}（先 ~/.ai-core/tmp/，再 repo tmp/）] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}] [--domain-hint {d}] [--no-memory] [--dry-run]"
user-invocable: true
disable-model-invocation: false
layer: 5
blocked-by: [skills-contract]
blocks: []
references: [note-create, memory-create, task-update, graph-rebuild, skills-contract]
related: [docs-archive, note-distill, note-from-youtube, session-check]
type: conversion
context-cost: heavy
scope: personal
entry: note-from-note
---

# note-from-monologue

## 定義
$$\text{NoteFromMonologue}(src,\;task?) = \text{SourcePersist} \to \text{Segment} \to \text{Classify}_{\text{域}\times\text{型}} \to \text{Fanout}[sub]\{\text{DiaryNotes},\;\text{AtomicNotes},\;\text{Memories},\;\text{StatusUpdate}\} \to \text{Link} \to \text{TaskRef} \to \text{IndexRebuild} \to \text{PathReport}(\text{對話逐行})$$

## 規則
> **PersonaTag**：`persona` 固定 `ray`（使用者本人內容；PersonaTagLaw）。

### 模型分級
main：Step 2–3 判斷；Step 4 `[sub, sonnet]`；Step 5–6 bash／haiku。Fable 不寫正文。

### FORBIDDEN
- ❌ 改原文；❌ 第三方論述寫成使用者裁決或 memory；❌ 寫入 secret（原文副本、tmp 原檔、狀態 SSOT、對話輸出的禁項寫在 Step 0／1／4／6）。

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{transform}（\text{拆檔歸類為任務本體}；\text{本 skill 為 transform，原文另由 note-import 保全}）$$

$$\delta(\text{note-from-monologue}) = \text{ImportGate}(\texttt{note-import \{src\}}\to\text{resources+孿生}) \to \text{Segment} \to \text{Classify}(\text{域}\times\{日記,原子,事實,狀態\};\;\text{external}\to\text{待驗證}) \to \text{Fanout}[sub,sonnet] \to \text{Link}+\text{TaskRef}+\text{IndexRebuild} \to \text{PathReport}(\text{對話逐行}+\text{索引底稿}) + \text{ContainerFlag}(-t/-p/-n)$$

## 架構
### 參數
| 參數 | 說明 |
|---|---|
| `src` | 原文路徑；slug → 先 `~/.ai-core/tmp/{slug}.md`，再退 repo `tmp/{slug}.md`（本人輸入相容來源，AI 只讀不寫） |
| `-t/--task {slug}` | 掛載 task（另有 `-p/-s/-n` 容器旗標）；預設＝session-mode 綁定 ACS 的 `task` 欄位；無則詢問 |
| `--domain-hint` | 主域提示（`d` ∈ notes.json domains，DomainResolve 見 notes-contract/references/domain-resolve.formula.md）；預設由內容推斷，可多域 |
| `--no-memory` | 純日記模式 |
| `--dry-run` | 只輸出分段／分類對照表 |

$$\text{Step 0 ImportGate（L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>}\to\text{已歸檔→直接用｜未歸檔→}\texttt{note-import \{src\} [-t/-p/-n]}\;（\text{stem}=\text{來源 basename}）\text{｜歧義→停下}；\;\textbf{禁}\;\text{自寫原文副本（原文只由 note-import 產），本 skill 只產拆檔產物}$$

$$\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \texttt{-t/-p/-n}\;\text{同 registry；}\texttt{-t}\;\text{預設}=\text{ACS 綁定 task（同上）}；\;\{C\}\in\{\text{task／project／notes/\{domain\}}\}，\text{原文保全與拆檔落}\;\texttt{\{C\}/references/}；\;\text{無旗標}\to\text{ContainerInfer 預設鏈}（\text{ACS 綁定}\succ\text{CWD}\succ\text{NL}\succ\text{notes/DomainResolve}）$$

## 流程
## Step 1: SourcePersist（委派 note-import）
$$\texttt{note-import \{src\}}\;[-t\;\{task\}] \Rightarrow \texttt{\{C\}/resources/\{slug\}.md}\;（\text{原始檔}）+ \texttt{\{C\}/references/\{slug\}.md}\;（\text{潤稿孿生，L8}）；\;\text{stem}=\text{來源 basename}，\textbf{禁}\;\text{另寫}\;\texttt{\{yyMMdd\}-source-\{slug\}.md}$$

原檔（`~/.ai-core/tmp/` 或 repo `tmp/`）禁刪。後續 Step 2 起以歸檔後之孿生為分段來源；逐字對照以 resources 側為準。

## Step 2: Segment
依主題轉折切段；每段標 $\{域, 型, 一句話標題\}$，型 $\in \{\text{日記}, \text{原子概念}, \text{事實}, \text{狀態更新}\}$。

## Step 3: Classify
- 使用者本人自述 → 不走 quarantine。
- 第三方段落（Google AI／文章引用）→ `source_trust: external`，只進日記 note 的「待驗證主張」節，**不進 memory、不寫成使用者裁決**。
- memory 收錄門檻：只收裁決／數字／人物關係／判準四類；情緒敘事留日記。

## Step 4: Fanout（派 `[sub, sonnet]`，每批 ≤ 8 檔）
| 產物 | 路徑 | 模板 |
|---|---|---|
| 日記 note | `notes/{域}/references/{yyMMdd}-{English Title Case}.md` | fm(tags, note_type: fleeting, related) + 正文 + `## 提到的概念` + `## 過渡` |
| 原子概念 note | `notes/{域}/references/{English Title Case}.md` | permanent；既有同名 → append 一節 |
| memory | `memory/{yyMMdd}/{HHMMSS}-{slug}.md` | 核心公式 + 關鍵事實 + 相關連結 |
| 狀態 SSOT | 02-Family／03-Work／04-Plans 等 | **直接更新頂層欄位**，禁止尾端疊時間戳分節 |

## Step 5: Link → TaskRef → IndexRebuild
雙向 wikilink；全部路徑寫入 `TASK.md references:`；TASKLIST 加「{yyMMdd} {slug} 落檔」completed；`graph-rebuild --dirty-only`。

## Step 6: PathReport
$$\text{PathReport} = \underbrace{\text{對話逐行列出全部產物路徑（含 note-import 產出之 resources／孿生）}}_{\text{必要}} \;+\; \underbrace{\texttt{references/\{yyMMdd\}-\{slug\}-path-index.md}}_{\text{底稿，選配}}$$

**禁止**對話複述落檔內容（只列路徑），也禁只回「請看索引檔」一行（索引檔過長使用者不看）。session-mode 下逐行清單寫入 ai turn 檔，對話回一行路徑。
