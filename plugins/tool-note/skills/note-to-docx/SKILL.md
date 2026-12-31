---
name: note-to-docx
description: "md→docx v1：預設標楷體、最小11pt、表格自適應；handout 講義版；checkpoint 查核文件版；[文字]{.attn} 紫底注意標記"
argument-hint: "<md-path> [--template default|handout|checkpoint] [--out <docx>] [--force] [--font NAME] [--no-update-fields] [--mirror DIR|off]"
user-invocable: true
layer: 5
type: conversion
context-cost: light
blocked-by: []
blocks: []
references: [note-import, notes-contract]
related: [docx-revise, docx-finalize, note-from-docx, note-to-pdf]
scope: tool
entry: note-to-note
---

# Note To Docx
## 定義
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

$$\text{NoteToDocx} = \text{ImportGate} \to \text{Parse} \to \text{VersionGate} \xrightarrow{\text{pass}} \text{Convert}(\text{mermaid} \to \text{pandoc}) \to \text{PostProcess} \to \text{Stamp} \to \text{QA}_{PDF} \to \text{Deliver}$$
$$\text{OutPath} = \begin{cases} \texttt{\{task\}/references/x.md} & \to \texttt{\{task\}/resources/x[（講義版）]\_v1.docx} \\ \text{其他} & \to \text{md 同目錄}\;\texttt{x[（講義版）]\_v1.docx} \end{cases}；\;\texttt{--out}\;\text{覆蓋}；\;\texttt{[（講義版）]}=\text{handout 變體標籤（OutputNameLaw：stem 無 CJK 時為 }\texttt{␣(handout)}\text{）}$$

**命名（三個 docx skill 共用，SSOT＝`scripts/docx_style.py` 的 `parse_version_name()`／`version_name()`／`final_name()`）**

| 變體 | 版本檔 | 定稿 |
|---|---|---|
| default | `{stem}_v{n}.docx` | `{stem}_final.docx` |
| handout（講義版） | `{stem}（講義版）_v{n}.docx`（stem 無 CJK：`{stem} (handout)_v{n}.docx`） | `{stem}（講義版）_final.docx`／`{stem} (handout)_final.docx` |
| checkpoint（查核文件） | `{stem}_v{n}.docx`（**無標籤**，與 default 同檔名空間） | `{stem}_final.docx` |
## 規則
$$R_1: \text{VersionGate}: \exists\,\texttt{\{stem\}\_v\{n\}.docx}\;\vee\;\exists\,\texttt{\{stem\}（講義版）\_v\{n\}.docx}\Rightarrow \text{拒絕}（\text{exit 2，改用}\;\texttt{docx-revise}）\;\vee\;\texttt{--force}\;\text{覆寫}\;v1（\text{僅限目前唯一版本}=\text{要輸出的同名}\;v1）；\;\text{本 skill 只產}\;v1，\textbf{不}\;\text{產}\;v_{n\geq 2}$$

計號 stem＝輸出檔名解析出的**完整 stem（含衍生標籤）**（`ds.gate_stem`）：`--out x（交件版）_v5.docx` 只與 `x（交件版）_v{n}` 同鏈，不被同資料夾 `x_v{n}` 擋；解析不到才用來源 md stem。

$$R_2: \text{ChainGate}=\text{同鏈}\Leftarrow\texttt{chain\_key}=\text{NFKC}(stem)（\text{全形／半形括號同鏈}）；\;\text{同}\,n\,\text{同變體兩檔名（}\texttt{\_v1}/\texttt{\_v01}\text{）}\to\text{exit 2}；\;\text{版號跨變體共用、單調遞增：同 stem 之 }\texttt{\_v\{n\}}\cup\texttt{（講義版）\_v\{n\}}\text{ 取最大，下一版}=\max n+1（\text{不填空號}）；\;\exists\,\texttt{\_final}\to\text{提示定稿後新版}；\;\text{NoClobber}=\text{暫存檔}\xrightarrow{\texttt{os.link}\,/\,\texttt{O\_EXCL}}\text{正式檔名}（\text{並行搶號}\to\text{exit 2，不覆寫}）$$
$$R_3: \text{變體}=\texttt{file\_variant}(\text{docx})=\text{custom property}\;\texttt{template}\succ\text{檔名推斷}；\;\text{default}\,\&\,\text{checkpoint}\;\text{同}\,n\,\text{不可並存（同檔名）}，\text{故不列衝突；label-less}\,\text{vs}\,\text{handout 同}\,n\text{（兩變體並存）}\to\text{exit 2}$$

檔名律 SSOT＝`notes-contract` note-io-laws OutputNameLaw（版型標籤括號＝人讀層、`_v{n}`／`_final` 底線＝機器迭代層）。舊檔 `_pro_v{n}`／`_pro_final` 仍可讀取（解析為 handout，不再產生）；已知歧義僅限舊式：md 檔名本身以 `_pro` 結尾者其 default 版會被誤解析為 handout。

**FORBIDDEN**：手刻低品質轉換（逐段 python-docx 拼文字、HTML 轉檔；一律 pandoc＋reference.docx）｜逐案手改 docx 樣式（樣式 SSOT＝`assets/reference.docx` ∪ `scripts/md_to_docx.py`；改風格＝重跑 `scripts/build_reference.py` 並更新本 skill）｜已有 `x_v{n}.docx` 或 `x（講義版）_v{n}.docx` 仍覆寫（使用者明示 `--force` 除外；v2 以後走 `docx-revise`）｜同一 n 同時存在 `_v{n}` 與 `（講義版）_v{n}`｜預設以外字型（除非使用者指定／`--font`）｜跳過 Step 2 QA 就宣稱完成｜以 Word 之外的工具存回已含修訂標記的 docx（∵ Word 存檔會把樣式 ID 由名稱重推，故 docx-revise 樣式名＝ID）
## 架構
scripts：`md_to_docx.py`／`docx_style.py`／`checkpoint_template.py`／`word_render.py`／`build_reference.py`／`smoke_test.py`；assets：`reference[-handout].docx`；上游 note-import、下游 docx-revise／docx-finalize、鏡像 resources-mirror。
## 流程
## Step 0: ImportGate
$$\text{Step 0 ImportGate（note-io-laws L5；比照 note-to-pdf）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src.md>} \to \text{已歸檔→直接用｜未歸檔（如收集箱 md）→先調用 note-import（只傳使用者原話的 -t/-p/-n，Gate 恆顯示）→以歸檔後 references md 續行，docx 落同容器}\;\texttt{resources/}\text{｜歧義/找不到→停下}；\;\texttt{--out}\;\text{仍可覆蓋}$$
## Step 1: Convert
```
python3 ${CLAUDE_SKILL_DIR}/scripts/md_to_docx.py <src.md> [--template default|handout|checkpoint] [--out PATH] [--force] [--font NAME] [--mirror DIR|off]
```

$$\text{Pipeline}: \text{md}_{\setminus fm} \xrightarrow{\text{handout}:\text{去 emoji}\,\cdot\,\text{警示標記}} \xrightarrow{\text{mermaid}\to PNG} \texttt{pandoc}(\texttt{assets/reference[-handout].docx}) \xrightarrow{\text{python-docx}} \text{docx}；\;\text{md 本身唯讀，不改}$$

| 項 | 規格 |
|---|---|
| 頁面 | A4，邊界 2.54 cm；頁尾（default）置中「第 X 頁／共 Y 頁」（PAGE／NUMPAGES field，11pt） |
| 字型 | **預設標楷體**（rFonts ascii／hAnsi／eastAsia／cs 皆「標楷體」，英數與程式碼區塊也是）；`--font NAME` 覆寫；除非使用者指定，docx-revise／docx-finalize 沿用 |
| 字級 | **最小 11pt（`enforce_min_size` 強制）**：內文 12、表格 11、程式碼 11、圖說 11、頁尾 11；文件標題 22、H1 20／H2 16／H3 14／H4 13／H5-6 12。常數 SSOT＝`scripts/docx_style.py` |
| 文件標題 | frontmatter `title` → Title 樣式；正文首個同名 H1 去重；異名 H1 保留 |
| frontmatter | 不進正文；`title`→core properties，其餘→custom properties（`fm_*`） |
| 表格框線 | 全框線、表頭淡灰底（`w:shd` clear／D9D9D9）、表頭跨頁重複、列不跨頁拆 |
| **表格分頁**（`docx_style.paginate_tables`，欄寬／section 定案後執行） | 估高＝Σ各列（各格依欄寬折行後最大行數×330twip＋120）；實測校準比 0.97（Word 實機）。**估高 ≤ 該節可用高×0.85（一頁放得下）**→每列 `cantSplit`、除末列外每格段落 `keepNext`，Word 整張搬下頁（上頁底留白為預期取捨）；**放不下**→可跨頁、`tblHeader` 重複、表頭＋第 1 資料列 `keepNext`（表頭不孤立，與前 2 資料列同頁）；表前導言段（及其前標題）`keepNext`，但**圖片段落不串**（圖＋表鏈超過一頁 Word 整鏈放棄，表頭反孤立在頁底）；單列估高 >可用高×0.9 者不設 `cantSplit`（否則 Word 裁掉超出內容）。橫向／窄邊界 section 內的表同規則 |
| 表格欄寬 | **依內容自適應**（`docx_style.plan_widths`）：每欄取「最長不可斷詞」（表頭整段不斷、內文 ASCII 詞／URL 上限 28 單位，中日韓字寬 2／ASCII 1）定最小寬，剩餘寬依「平均長度×0.6＋最長行(上限200)×0.4」分配；長文字欄寬、短欄窄，且短欄不會被擠成一字一行；**短欄整格不拆**：欄內最長行 ≤16 單位（`SHORT_COL_UNITS`，約 8 個中文字）時，最小寬＝整格寬（如「P2 最好確認」「由 PMO 轉 MIS」不折行） |
| 版面升級 | 估計平均列高：2.54cm 邊界 ≤18 行→照用；否則左右邊界縮 1.8cm（narrow）；仍超過且橫向可再省 25% 以上→該表（含緊鄰標題）切**橫向 section**；相鄰範圍（間隔 ≤10 個元素）合併以免頻繁換頁；narrow 與橫向相鄰時併入橫向 |
| 儲存格分段 | `<br>`→真換行；句末後的粗體短標籤（`**用途**：`、`**講實話**：`…）與已知標籤（背景／用途／建議格式／事實／不確定／我方推薦／白話…）前自動換行；`①②③` 若每項平均 ≥20 字才逐項換行（短項保持行內）。表格以外不動 |
| 表格 QA | 腳本內自檢：任一欄寬 < 該欄最長不可斷詞所需寬 → stderr `[table-qa]` 警告；結尾輸出 `[tables]` 摘要（橫向／窄邊界表號、分段數、警告數） |
| 程式碼 | 淡灰底（F2F2F2）標楷體 11pt，無語法上色（標楷體非等寬，ASCII 方框圖會歪，圖示請改 mermaid） |
| 橫向圖 | mermaid 判為橫向者圖寬 26.1cm 並切**橫向 section**。分節段落**禁用 `lineRule=exact`**（∵ Word 實機：緊接圖片段落之後的 exact 1pt 分節段會把圖推出頁面、整頁只剩外框頂線；改單行距＋段落標記 1pt 字） |
| 圖片 | 嵌入原圖（不降解析度、不轉灰階），寬度＝版面可用寬 15.92cm（直向）／26.1cm（橫向）；**高度上限＝該頁型可用高×0.9**（直向 22.16／橫向 14.33cm，`PIC_CAP`，留外框／間距／圖說），保持比例；**圖片段落單行距**（`w:line=240 auto`，前後 3pt，直接寫在段落上；圖說在下則 `keepNext`；橫向圖的分節範圍**含緊接圖說**，否則分節段把圖說推到下一頁）；表格內圖不動 |
| mermaid | Playwright 渲染為 PNG：**彩色 default 主題（非 neutral 灰階）**、4× 解析度（≥3×）；圖內字型 DFKai-SB／標楷體（與內文一致；環境無則退 Noto Sans CJK TC）；sequenceDiagram 自行以 `<br/>` 折行（mermaid 內建 wrap 對 CJK 會強斷加「-」）；程式搜尋多組版面，挑「縮進頁面後有效字級」最大者並可判為**橫向頁**；有效字級 <11pt 警告（建議在 md 拆圖）；失敗則保留為程式碼區塊 |
| **`--template handout`**（省略＝default，外觀不變） | 對應 note-to-pdf handout 樣板：Title／H1-H6 文字色 `#1F3A5F`、內文黑；表格細框線 0.5pt `#8EA3BF`、表頭底 `#DCE4EE`＋字深藍灰粗體；頁尾無框三欄「左 文件標題｜中 產生日 YYYY-MM-DD｜右 第 X 頁／共 Y 頁」（11pt；`tcW type=pct` 單位為 1/50%：55／15／30%＝2750／750／1500，gridCol 預填，隨 section 寬）；**去 emoji**（正文／表格／標題；code fence 內不動）；「注意／警告／重要」開頭（或行首 ⚠）的段落或 blockquote 文字暗紅 `#9B1C1C`，不用彩色底塊；字型字級規則與 default 完全相同；引言左線改 `#8EA3BF`。樣板檔 `assets/reference-handout.docx`（`build_reference.py handout` 產生），常數集中 `docx_style.HANDOUT` |
| **`--template checkpoint`**（查核文件；常數集中 `scripts/checkpoint_template.py` 的 `CP`） | A4 直向、邊界 2.54cm；內文標楷體（eastAsia）＋Times New Roman（ascii）12pt、**行距 1.25 倍、段後 8pt、段前 0**；表格儲存格單行距、上下各 5pt；H1 16pt 粗體黑字。**每個 H1 `page_break_before`（樣式層）**；前置標題（版本修訂紀錄／目錄）用 `TOC Heading` 樣式（另起頁、不進目錄）；標題皆帶 `outlineLvl`。**節**：封面＋修訂紀錄＋目錄／圖目錄／表目錄＝前置節（無頁碼、封面另空白頁首頁尾），正文節 `pgNumType start=1`，頁尾置中純數字（`PAGE \* MERGEFORMAT`）；頁首 `{code} {name}報告`。**目錄**：自動於第一個正文 H1 前插入 `TOC \o "1-3" \h \z \u`；有題註時加圖目錄 `TOC \h \z \c "圖"`（各目錄欄位結尾段設 1pt 無段距，免目錄頁滿時溢到新頁頂成空行）／表目錄 `\c "表"`（md 內禁手寫換頁／TOC raw openxml：會多空白頁或被移除）。**題註**：`Image Caption`／`Table Caption` 段落「圖 2-1 說明」→「圖 2-」＋`SEQ 圖 \r 1` 欄位（結果恆等於 md 編號）。**封面**：md 的 `::: {custom-style="Cover"}`；缺則依 front matter（`checkpoint_code`／`title_org`…）產生。**圖**：```` ```mermaid caption=圖 2-1 說明 ```` 轉 PNG 存 `{task}/resources/{鏡像}/img/fig-{章}-{序}.png`（穩定檔名，`.fig-cache.json` 免重繪），固定 16px 字級；落版寬＝min(15.5cm, 自然寬×(12pt/圖內字級))，不放大；高＞可用高×0.9 → 單獨成頁縮至頁高並警告「圖過複雜，建議改直向 (flowchart TB) 或拆圖」；落版字級 <11pt 亦警告；給定 PNG 僅縮不放（寬≤15.5cm、高≤頁可用高×0.9）。**輸出**：md 在 `{task}/references/**/x.md` → `{task}/resources/**/x_v1.docx`（鏡像子目錄）。**欄位更新**：轉完以 Word COM 更新 TOC／SEQ／PAGE 並存回（`word_render.py --update-fields`）；Word 不可用 → `w:updateFields` 旗標（開檔按「是」）並警告。「找不到目錄項目」根因＝舊轉檔的題註只留在圖片 alt／`tblCaption`，文件內無 `Image Caption`／`Table Caption` 段落，`\t "Image Caption,1"` 無可收錄 → 改以 SEQ＋`\c` |
| **注意標記**（所有版型共用；紫底＝需使用者或他人注意／需替換填寫） | md：`[文字]{.attn}` → 字元樣式 `DocxAttention`（run 級）；`::: attn … :::` → 段落樣式 `DocxAttentionPara`（整塊，如生圖 prompt）。一律 `w:shd val=clear`，**不用 `w:highlight`**；soft `E1C4FF`（預設）／vivid `CC99FF`（隨 docx-revise `--theme`）。文字不含 `[`／`]`（括號改用全形【】）；code fence 內不轉。樣式 SSOT＝`docx_style.ensure_attention_styles`／`prepare_attention_md`／`attention_items`。**不是修訂標記**：docx-revise 以衍生樣式保留、紫底優先；docx-finalize 對殘留者警示 |
| emoji 判定範圍 | U+1F000–1FAFF、U+E0020–E007F、U+FE0F／U+20E3／ZWJ（序列內）、U+2600–26FF（★☆☐☑☒ 例外）、U+2700–27BF 中 emoji 子集（2702 2705 2708–270D 270F 2712 2716 2728 2733–2734 2744 2747 274C 274E 2753–2755 2757 2763–2764 2795–2797 27A1 27B0 27BF）、203C 2049 2139 231A–231B 23E9–23F3 23F8–23FA 2B1B–2B1C 2B50 2B55 3030 303D 3297 3299。**保留**：①–⑳ → ← ✓ ✔ ✗ ✘ ★ ☆ ☐ ☑ ☒ ▶ ● ■ © ®（`docx_style.strip_emoji`）。注意去 emoji 會一併去掉 ✅❌ 這類狀態符號，表格若靠它表意請在 md 改用文字 |
| 其他 | 超連結可點、粗體保留、清單層級、圖片相對路徑（resource-path＝md 目錄、`../resources`） |
| 標記 | **無**黃／綠／藍標記或批註（v1 為乾淨版；標記屬 docx-revise 職責） |
| HTML 註解 | `<!-- -->`（code fence 外）轉換前移除——reader 關 `raw_html`，不移除會以純文字露出（作者備忘外流） |
| 表格殘留 lint | 轉換後掃內文段落殘留 md 表格語法（分隔列、直線分欄列）→ `[table-lint]` 警告：根因＝md 表格缺表頭／分隔列（編輯切斷表格）、缺空行或在清單／引用內；修 md 重轉，不在 docx 手補 |

$$\text{Stamp}（custom properties）= \{\texttt{source\_md},\;\texttt{source\_md\_rel\_docx},\;\texttt{source\_md\_sha256},\;\texttt{version}{=}1,\;\texttt{generated\_at},\;\texttt{generator},\;\texttt{template}{=}\text{default}|\text{handout}|\text{checkpoint}\} \cup \{\texttt{fm\_*}\}；\;\text{docx-finalize 比對}\;\texttt{sha256}\;\text{偵測 md 是否被改過}$$
## Step 2: QA（MUST，交付前）
$$\text{驗收渲染標準}=\textbf{Word 實機}\;(\text{COM ExportAsFixedFormat})；\text{LibreOffice 僅為後備（不得據以宣稱通過）}$$

```
python3 ${CLAUDE_SKILL_DIR}/scripts/word_render.py {docx}... --outdir {qa} --check --dpi 60   # Word（WSL：powershell.exe＋word_render.ps1）；無 Word 退 soffice 並警告
```

`--check` 自動檢查（有問題 exit 1）：圖片 bbox 超出頁面（＝Word 不可見）／頁底孤頭表頭（頁底表只剩表頭、下頁重複）／近空白頁／頁尾缺「第 X 頁／共 Y 頁」或頁碼逐字換行。∵ LO 不套 exact 分節段、pct 欄寬解讀不同，故 LO 預覽正常的圖、頁尾在 Word 可能壞掉。後備指令：`soffice --headless --convert-to pdf --outdir {qa} {docx} && pdftoppm -png -r 60 {pdf} {qa}/p`。

$$\text{SpotView}（Read\;PNG）: \{\text{首頁},\;\text{含表格頁}（\text{框線}\wedge\text{表頭底色}\wedge\text{欄寬／換行}），\;\text{mermaid 頁}（\text{彩色}\wedge\text{字級}），\;\text{含清單／程式碼頁},\;\text{末頁頁碼}\}；\;\text{發現問題}\to\text{修腳本}\;(\textbf{非}\;\text{手改 docx})\to\text{重轉}$$

checkpoint 的 `--check`：頁尾改驗「置中純數字」——封面（p1）不得有頁碼、正文頁碼自 1 連續遞增（依 docx `template` 屬性自動切換）。`word_render.py <docx> --update-fields` 以 Word 更新全部欄位並存回（`word_update_fields.ps1`），更新後掃描「找不到目錄項目」殘留。冒煙測試：`python3 scripts/smoke_test.py`（命名／注意標記／三版型轉換／checkpoint 結構／rebase 保留紫底／finalize 警示）。

預覽字型：LibreOffice 需本機有標楷體（WSL 安裝 `~/.fonts/kaiu.ttf`＝DFKai-SB，`fc-list | grep -i dfkai` 確認）。腳本啟動時以 fc-list 檢查，**找不到所選字型即 stderr 警告**：PDF 預覽會 fallback 其他字型，外觀（字寬、換行、欄寬）不代表 Word 實際結果，不得據此宣稱通過；`pdffonts` 應見 DFKaiShu-SB。少數符號（如 ①、emoji）會 fallback 到 Noto／DejaVu，屬正常。

共用：`scripts/docx_style.py`（字型字級常數、`apply_style_fonts`、`split_table_cells`、`plan_widths`／`classify_table`／`qa_table`、`apply_sections`）供 docx-revise／docx-finalize `sys.path.insert` 後 import，或整檔複製；改風格只改這一處。
## Step 3: Deliver
**§最新版鏡像（SSOT＝`resources-mirror` skill，屬 tool-dev）**：v1 產出成功後呼叫 `resources_mirror.mirror()` 複製到鏡像目錄、只留同文件最新版（手改保護、路由對外資料夾、`--sync` 全量同步皆同）。設定：`--mirror DIR|off`＞ env `RESOURCES_MIRROR_DIR`＞ TASK.md front matter `resources_mirror:`（路由 `resources_mirror_routes:`）；**預設不鏡像**；未裝 tool-dev 只警告不鏡像。

**§受眾版標記（AudienceLaw）**：同一 md 產對外受眾版（`docx-finalize --derive 標籤 --audience AUD`）：行尾 `<!--hide:AUD-->` 刪該行；獨立行 `<!--hide:AUD{-->`…`<!--}hide-->` 刪區塊；`<!--only:AUD`…`-->` 僅受眾版顯示。標記皆為註解，一般轉換整行移除（獨佔整行的註解不留空行，不切斷表格／引用）。

一行：docx 路徑＋頁數＋表格數＋mermaid 渲染／保留數＋來源 sha256 前 8 碼；來源 md 本身的語法問題（如游離表格列）只回報、不改 md。

$$\delta(\text{note-to-docx}) = \text{VersionGate}(\texttt{\_v\{n\}}\vee\texttt{（講義版）\_v\{n\}}\;\text{存在}\to\text{docx-revise}) \to \text{Convert}(\texttt{pandoc}+\texttt{reference[-handout].docx}+\text{python-docx}+\texttt{attn}\,\text{紫底}\,\&\,\texttt{checkpoint}\,\text{版型}) \to \text{Stamp}(\texttt{sha256}+\texttt{version}{=}1+\texttt{template}) \to \text{QA}_{PDF}(\text{SpotView}) \to \text{Deliver}；\;\text{CleanV1} \wedge \text{MdReadOnly} \wedge \text{StyleSSOT}(\texttt{reference[-handout].docx}\cup\texttt{docx\_style.py})\wedge\text{VersionSpace}(\text{跨變體單調、同}\,n\,\text{不並存})$$
