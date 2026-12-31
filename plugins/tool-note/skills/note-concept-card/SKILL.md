---
name: note-concept-card
description: "概念卡：一個知識點→固定欄位小卡（誕生／鼎盛／下線時間、前身、定義者、功能、用途、場景、上下限、邊界、優缺點、下一演化）；缺欄自動串補，每部教學片寫稿前必接。"
argument-hint: "<概念 | note.md> [--out DIR] [--slug S] [--check CARD] [--lineage CARD] [--match CARD SCRIPT]"
user-invocable: true
layer: 1
blocked-by: [notes-contract]
blocks: []
references: [notes-contract, references/concept-card.formula.md, videos-contract/references/source-law.formula.md]
related: [note-complete, note-prereq, note-link, note-create, video-create, video-update, teach-style, video-audit]
type: tool
context-cost: low
iteration: converge
scope: core
---

# Note Concept Card

## 定義
$$\text{NoteConceptCard}=\text{Resolve}\to\texttt{cc\_card.py new}\to\text{Fill}(\text{來源 note}\cup\text{知識池})\to\texttt{check}\to\underbrace{\text{AutoChain}(\text{缺欄})}_{\text{note-complete}\mid\text{research}\mid\text{compare}\mid\text{thought}}^{*}\to\text{Link}\to\text{Report}$$

## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

> 律文 SSOT＝`references/concept-card.formula.md`（**MUST** 先讀 §2 上下限定義）。一句話：**一個概念一張小卡，每欄一兩句；長內容放 note，用 note-link 連出。**

$$\textbf{FORBIDDEN}: \text{卡片寫成長文（每欄}>120\text{ 字）}\vee\text{上限寫成「能做到哪些」}\vee\text{下限寫成「最差表現」}\vee\text{上下限寫成「做得到／做不到」對照}\vee\text{缺欄留空送出}\vee\text{憑空估年份／出處}\vee\text{優缺點不回指上下限}\vee\text{卡片引用百科／個人部落格當出處（照 SourceLaw）}$$

$$\delta(\text{note-concept-card})=\text{概念}\to\text{Resolve}(\text{既有卡}\succ\texttt{new})\to\text{Fill}(\text{誕生·鼎盛·下線·前身·定義者·功能·用途·場景·上下限·邊界·優缺點·待解·下一演化},\leq120\text{ 字})\to\texttt{check}\to\text{AutoChain}^{*}\to\text{PASS}\to\texttt{note-link}\to\texttt{lineage}\to\text{講稿 D8}\to\texttt{match}$$

## 架構
### 機械層（`scripts/cc_card.py`，零 LLM）
```bash
CC="python3 ${CLAUDE_SKILL_DIR}/scripts/cc_card.py"
$CC new "{概念}" [--slug s] [--history] --out .ai-core/notes/learning/references   # 骨架，欄位全［缺］；--history＝歷史型（加出現朝代／取代沿襲鏈兩必填欄）
$CC check {card.md}                                                     # 缺欄列 AutoChain 補法；exit 1＝未過
$CC lineage {card.md}                                                   # 匯出講稿 `## 概念演化鏈` 三欄草稿
$CC match {card.md} {design/script.md}                                  # CardMatch：卡片↔講稿對得上（M1–M4）；exit 1＝未過
```

### 串接
- `video-create`／`video-update`：**每一部教學片（非故事片、非展示片；全頻道、不限序號）**寫稿前 AutoChain 本 skill（心靈科學加 `--history`）→ `$CC lineage` 餵講稿 `## 概念演化鏈`（teach-style D8）；影片只唸最重要的，片長仍約 3 分鐘。
- `note-prereq`：卡片「前備」欄＝前備樹根節點來源；「下一演化／突破點」＝帳本後繼主題。
- `video-audit/scripts/audit_all.py` CardGate 檢查卡片存在、`check` PASS，且 `match` 卡片↔講稿 PASS。

## 流程
## Step 1: Resolve
概念文字或 note → 先 `note-read` 找既有卡（`tags: concept-card`、檔名 `card-{slug}.md`）；有就更新，沒有才 `new`。

## Step 2: Fill
欄位、必填與舊欄名別名見律文 §3，各欄定義（含下線≠下限、優缺點回指）見 §2。讀來源 note 與 `note-read` 命中的知識池，逐欄填一兩句＋出處（SourceLaw 分級，L1–L2 為主；本人沉澱註「本人沉澱」）。

## Step 3: Check → AutoChain
`$CC check` 未過 → 依輸出的補法串 `note-complete`／`/task-run -w research`／`-w research -> compare`／`--sphere thought` 補欄，再 check，直到 PASS。查不到寫［待查］並在 Report 列出，不准估。

## Step 4: Link → Report
完整內容寫進長 note（`note-create`／`note-update`），`note-link` 卡片↔長 note；Report：`✅ 概念卡 {概念}｜PASS／缺 n 欄（[待查] 清單）｜Out: {路徑}`。
