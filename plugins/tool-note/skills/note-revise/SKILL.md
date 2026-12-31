---
name: note-revise
description: "md 差異標記：版本鏈產 {stem}_v{n+1}.md 字色標記版（迭代／累積）；待審模式 note_pending.py 同檔原地藍底／黃底刪除線、審前累加、審後歸零"
argument-hint: "<md|{stem}_v{n}.md> [--mode iterative|cumulative] [--baseline vN] [--base PATH] [--out-dir DIR] [--no-images] [--dry-run] [--no-verify]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: [skills-contract]
related: [docx-revise, note-to-pdf, note-to-docx, docx-finalize]
scope: tool
entry: note-to-note
---

# Note Revise（md 版 *-revise，與 docx-revise 共用模式契約）

## 定義
$$\text{NoteRevise} = \text{Resolve}(\text{來源 md},\;\max n) \to \text{ModeResolve} \to \text{Base} \to \text{Blocks}\xrightarrow{\text{對齊}}\text{Tokens}\xrightarrow{\text{difflib}}\text{Mark}(\text{字色 span／del}) \oplus \text{Images}(\text{衍生色框}) \to \text{Verify}(\text{Accept}\wedge\text{Reject}) \to \texttt{\{stem\}\_v\{n+1\}.md}$$

## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

> **StrongRef**：What＝模式定義、旗標判定順序、色彩語意表（Deleted／New／Prev／Attention）、紫優先、圖片規則、生命週期／When＝每次執行前與解讀標記時／**MUST** 讀取 `${CLAUDE_SKILL_DIR}/references/revise-mode-contract.formula.md`（*-revise 共用 SSOT；docx-revise 亦引用此檔）。

### SingleFileLaw（預設單檔）
$$\text{SingleFile}: \text{影片審稿（逐字稿）與未指定模式的預設}=\text{Step 6 Pending}（\text{同一份}\;\texttt{script.md}\;\text{原檔累積標記，只多隱藏基底}\;\texttt{.script.md.reviewed.md}）；\;\neg\texttt{old.md}\wedge\neg\texttt{script\_v\{n\}.md}；\;\text{使用者看過的稿}\Rightarrow\text{改版恆走 Pending（開發端進退場自動，}\texttt{sv\_reviewed.py}\text{）}；\;\text{版本鏈（Step 1–5）只在使用者明講「要版本鏈／累積式」或對照 docx 版本時用}$$
**禁**：改來源 md（標記只寫在 `_v{n+1}.md`）、覆寫既有版號、版本鏈用底色（`<mark>`、`background`）或純黃 `#FFFF00` 字色（底色只屬 Step 6 腳本產物）、用 `<span style="text-decoration:line-through">` 代替 `<del>`、以色碼辨識標記（一律 class）、跳過 verify 就宣稱完成。

$$\delta(\text{note-revise}) = \text{Pending}(\text{同檔原地：mark 對 .reviewed 基底重標}\to\text{reviewed 歸零})\;\vee\;\text{Resolve}(\text{來源 md},\max n,\text{OutDir}) \to \text{ModeResolve}(\text{旗標}\succ\text{記錄}\succ\text{iterative}) \to \text{Mark}(\text{rev-del 紅字刪除線}\mid\text{rev-new 藍}\mid\text{rev-prev 綠}^{cum}\oplus\text{attn 紫優先};\text{圖片衍生色框}) \to \text{Verify}(\text{Accept}{=}\text{來源}\wedge\text{Reject}{=}\text{Base}) \to v_{n+1}；\;\text{SourceReadOnly}\wedge\text{NoOverwrite}\wedge\text{ClassIdentified}$$

## 架構
腳本＝`scripts/md_blocks.py`、`scripts/md_build.py`、`scripts/md_images.py`、`scripts/md_marks.py`、`scripts/note_revise.py`（版本鏈）、`scripts/note_pending.py`（待審模式）；references＝`references/revise-mode-contract.formula.md`；契約／依賴＝skills-contract

## 流程
## Step 1: Resolve
```
python3 ${CLAUDE_SKILL_DIR}/scripts/note_revise.py <md|{stem}_v{n}.md> [--mode iterative|cumulative] [--baseline vN] [--base PATH] [--out-dir DIR] [--no-images] [--dry-run] [--no-verify]
```

$$\text{OutDir}=\texttt{--out-dir}\mid(\text{來源在}\;\texttt{references/}\to\text{同層}\;\texttt{resources/})\mid\text{來源同目錄}；\;\text{Locate}=\max_n\{\texttt{\{stem\}\_v\{n\}.md}\in\text{OutDir}\}；\;\text{輸入為}\;\texttt{\_v\{n\}.md}\to\text{由 frontmatter}\;\texttt{revise.source}\;\text{回找來源}$$

| 情境 | 行為 | exit |
|---|---|---|
| 無任何版本 | 產 `{stem}_v1.md`（來源乾淨複本＋`revise:` 記錄，無標記） | 0 |
| 無版本＋`--base PATH` | 先以 PATH 產 `v1`（乾淨），再對來源產 `v2` 標記版（首輪就要看差異：舊檔、`git show REV:path > /tmp/note-revise-old-{後綴}.md`） | 0 |
| 有版本＋`--base` | 互斥（版本鏈已存在） | 2 |
| 有版本 | 產 `v{n+1}`（模式見 Step 2） | 0 |
| 來源與 `Accept(v_n)` 無文字差異 | 不寫檔，印「無差異，未產新版」 | 0 |
| 輸出檔已存在 | 禁覆寫 | 2 |
| `v_n` 標記版標籤不成對／無法 Accept | 中止並列行號 | 4 |
| 產出後 verify 失敗 | 檔已產出，列失敗項 | 5 |

$$v_n\;\text{內文雜湊}\neq\texttt{revise.view\_sha256}\to\text{警告「標記版被手改」並照常以其 Accept 為 Base}（\text{改內容請改來源 md}）$$

## Step 2: Mode（契約 §1–§2）
$$\text{旗標}\succ v_n\;\texttt{revise.diff\_mode}\succ\text{iterative}；\;\text{cumulative 首次必選}\;\texttt{--baseline}（\text{否則 exit 3 列可選版號}）；\;\text{單給}\;\texttt{--baseline}\Rightarrow\text{cumulative}；\;\texttt{--mode iterative}+\texttt{--baseline}\to\text{exit 2}$$

| 模式 | Base | 產出標記 |
|---|---|---|
| iterative（預設） | `Accept(v_n)` | 紅字刪除線 `rev-del`＋藍 `rev-new` |
| cumulative | `Accept(v_b)` | 紅字刪除線＋藍（本輪，對 `Accept(v_n)` 有變）＋綠 `rev-prev`（過去，對 `v_b` 有變但本輪未變） |

## Step 3: Mark（md 只標字色；class 定身分、style 只管外觀）
$$\text{Blocks}=\text{逐行單位}\{\text{標題},\text{段落行},\text{清單項},\text{引用行},\text{表格列},\text{圖片行},\text{程式碼／mermaid 區塊},\text{HTML 區塊}\}；\;\text{空行與表格分隔列不比對}（\text{結構照新版}）$$

$$\text{區塊對齊}=\text{difflib（kind＋正規化內文）}\to\text{替換區間以相似度}\ge0.5\;\text{單調配對}；\;\text{配對}\to\text{詞元 diff}（\text{CJK 逐字、ASCII 逐詞、}{\le}2\text{ 字夾縫併入；相似度}<0.5\to\text{整段刪＋增}）；\;\text{未配對}\to\text{整塊刪／增}$$

- 標記只包在**該行行內內容**：`## <span class="rev-new" …>新標題</span>`、`- <del class="rev-del" …>舊項</del>`、`| <span …>格</span> |`；不用 `<div>` 包整段。整塊增刪的標籤另帶 `data-rev="block"`（Accept／Reject 據此整行移除）。
- 粗體等強調符號（`**`、`~~`、`__`）屬格式、不比對，依新版原位輸出；行內碼、連結、行內圖、`$…$` 與單行 `$$…$$`、其他 HTML 標籤為不可拆單位（有改＝整個刪＋增）。
- 程式碼／mermaid／HTML 區塊無法上色：前一行加標籤行 `<span class="rev-new" data-rev="label">〔新〕以下程式碼區塊</span>`；刪除時舊區塊保留，前一行 `<del class="rev-del" data-rev="label" data-rev-block="fence">〔刪〕以下程式碼區塊</del>`；內容有改＝刪＋增兩塊。
- 紫字（Attention）由作者寫在來源 md：`<span class="attn" style="color:#A855F7">…</span>`；舊寫法 `[文字]{.attn}` 在標記版統一改成 span（來源不動）。與修訂重疊時紫優先：`<span class="attn rev-new" style="color:#A855F7">`、`<del class="rev-del attn" style="color:#A855F7">`。
- 標記版內的相對連結與圖片路徑改寫為相對 OutDir（來源在 `references/`、標記版在 `resources/` 時仍可點）；路徑含空格、中文或括號時用 `![](<路徑>)` 角括號寫法，加框與驗證皆支援。

## Step 3b: Images（契約 §4）
衍生圖放 `{stem}_v{n+1}.assets/`，原圖不動；判同、各類圖的衍生色框與標籤寫法照契約 §4。衍生↔原圖對照寫入 `revise.images`，每張圖的 sha256 寫入 `revise.image_sha`（同路徑被覆蓋時據此判「換圖」；舊內容已不在 → 只加 `〔刪〕舊版圖已被同名覆蓋` 標籤行並警告；建議換圖用新檔名；同路徑且 sha 未變＝只是移位，不算覆蓋）。圖片判同一律看內容 sha（換路徑但內容相同不標）；刪除區塊不落在表格連續列之間（移到整張表之後），被刪圖與新增圖依圖說配成相鄰一對。SVG／遠端圖無法加框 → 只加標籤行並警告。`--no-images` 關閉衍生圖（只加標籤行）。

## Step 4: Verify（產出後自動跑；`--no-verify` 關）
$$(a)\;\text{canon}(\text{Accept}(v_{n+1}))=\text{canon}(\text{來源})；\;(b)\;\text{text}(\text{Reject}(v_{n+1}))=\text{text}(\text{Base})；\;(c)\;\text{標籤成對、不巢狀、不跨行、class↔色碼一致}；\;(d)\;\text{iterative}\Rightarrow\nexists\;\texttt{rev-prev}；\;\text{失敗}\to\text{exit 5}$$

canon＝去 frontmatter、圖片／連結路徑解析成絕對路徑、衍生圖還原原圖、舊式 attn 正規化、連續空行併一、表格列 cell 兩側 strip（pandoc 對齊補白視為相同）。行內含空 `<span>` 錨點（如 pandoc 書籤）的整行增刪照常外包一層標記。text＝逐區塊文字（去強調符號、略空行）。

## Step 5: Deliver
印出：`{stem}_v{n+1}.md` 路徑、模式（含切換提示）、本版異動清單（markdown 表：# ／種類（新增｜刪除｜修改｜圖新｜圖刪｜換圖｜區塊新｜區塊刪）／位置（行號＋最近標題）／原文／新文）、verify 結果。

$$\text{下游}: \texttt{note-to-pdf}\;\text{與}\;\texttt{note-to-docx}\;\text{認得}\;\texttt{rev-*}／\texttt{attn}\;\text{標記}（\text{pdf 字色}；\text{docx 轉成}\;\texttt{DocxRev*}\;\text{底色樣式}）；\;\text{要 PDF：先對來源 md 跑 note-to-pdf 收斂標點錯字，再 revise，再對標記版 build}$$

## Step 6: Pending（待審模式：同一檔原地標記，無版本鏈；契約 §6）
```
python3 ${CLAUDE_SKILL_DIR}/scripts/note_pending.py {mark|clean|reviewed|status|accept} FILE [--base PATH|--base-rev REV] [--dry-run]
```

$$\text{Pending}: \text{Base}=\texttt{.\{檔名\}.reviewed.md}（\text{上次審過的乾淨稿，單份}）；\;\text{mark}: \text{FILE}\leftarrow\text{Mark}_{bg}(\text{Base}\to\text{Accept(FILE)})+\text{Verify}\;（\text{每次對同一 Base}\Rightarrow\text{審前累加}）；\;\text{clean}: \text{FILE}\leftarrow\text{Accept}\;（\text{大改前；Base 不動}）；\;\text{reviewed}: \text{Base},\text{FILE}\leftarrow\text{Accept(FILE)}\;（\text{歸零}）；\;\text{status}\mid\text{accept}=\text{唯讀}$$

$$\text{Base}_0=\texttt{--base}\succ\texttt{--base-rev}\succ\text{git HEAD（已追蹤且不同）}\succ\text{目前乾淨稿}；\;\text{Mark}_{bg}=\text{同 class、底色主題}（\text{MD\_BG＋字色 \#1F1F1F，attn 紫}）\wedge\neg\text{衍生圖}\wedge\neg\text{frontmatter 比對}；\;\text{讀取端}\to\text{accept}\;\vee\;\text{video-audit strip\_rev}$$

標記版是**給人看差異的檢視檔**：內容要改就改來源 md 再重跑；標記版轉出的 docx 屬展示用途，不進 `docx-revise` 版本鏈。

---
