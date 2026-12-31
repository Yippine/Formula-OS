# note-import spec（SSOT）

> 本檔為 note-import 的完整行為規格；SKILL.md 只留公式骨架＋StrongRef 指向本檔。

## 1. 介面（唯一真相）

```
/note-import {src ...}
    [-t {task} | -p {project} | -n {domain}]...   # 容器，可重複；省略→ContainerInfer，結果在 Gate 顯示
    [--dir-name {name}]                              # 一個目錄來源視為一塊東西，兩側同名子目錄 {name}
    [--flat]                                          # 反向：把有子目錄的來源強制攤平（互斥於 --dir-name）
    [--rename {old}={new}]...                         # 檔或目錄改名，兩側同步，只改名不改層級；old 可寫相對路徑
    [--keep-source]                                   # 來源原地保留（全部 cp）；預設第一容器 mv、其餘 cp
    [--fm {key}={value}]...                           # 選配：注入孿生 frontmatter（source_url／video_id／notion_id…），key 須 ^[a-z_]+$，value 一律 YAML 雙引號跳脫；見 §6
    [--no-polish]                                     # 跳過 §6.5 L8 Polish（大量批次歸檔省 token、Gate 不必等 LLM）；預設做
    ["{NL 描述}"]                                     # 自然語言糖，翻成上列旗標後一律進 Gate，不繞過
```

### 1.1 SourceLocate（只給檔名時去哪找；不設 `--inbox` 旗標）

- 腳本：`scripts/ni_locate.py <名稱或路徑>`（唯讀、零 LLM；exit 0 命中／4 歧義／3 找不到）。所有 note-{from,to}-* 的 Step 0 ImportGate 共用。

| 順序 | 位置 | 理由 |
|---|---|---|
| 1 | 明確路徑（含 `/` 或 `~`） | 使用者已講清楚，不猜 |
| 2 | 目前目錄當層 | 人在哪就先找哪 |
| 3 | 已歸檔容器：`.ai-core/{tasks,projects,notes}/*/{references,resources}/` | 已經收過就直接用，**避免重複歸檔**；封存區 `archived/` 不找 |
| 4 | 收集箱 `.ai-core/notes/_inbox/**`（各來源子目錄 `_inbox/{來源}/`，往下 3 層） | 網址抓取的新原始檔都在這裡 |
| 5 | 都沒有 → 報錯，列出上面實際搜過的位置 | 不猜、不自動建立 |

$$\text{比對}: \text{完整檔名} \succ \text{stem（參數沒寫副檔名時）}；\;\text{同一層多筆} \to \text{列候選停下}；\;\text{較前層命中但較後層也有同名} \to \text{Gate 一行提示「另有同名：\{層\}: \{路徑\}」（例：inbox 放了新版）}$$

$$\text{已歸檔（第 3 層命中或路徑本身在容器內）} \Rightarrow \text{note-import 跳過，呼叫端直接用該路徑}$$

## 2. 鐵律

$$\text{ExtLaw}: \text{src.ext}=\texttt{md}\Rightarrow\text{直接落}\texttt{references/\{name\}.md}\text{（補 frontmatter，正文逐字）}；\;\text{src.ext}\neq\texttt{md}\Rightarrow\texttt{resources/\{name\}.\{ext\}}+\texttt{references/\{name\}.md}\text{（逐字轉錄）}$$

$$\text{不變量}: \forall f\in\texttt{resources/}\;\exists g\in\texttt{references/}:\text{stem}(g)=\text{stem}(f)；\;\text{反向不要求}（\text{md 來源}\Rightarrow g\;\text{可無 resource}）；\;\text{機械檢查}\to§7$$

$$\text{SameNameLaw}: \text{檔名、子目錄名兩側恆同名；改名只在 Gate 確認後的 Move 當下做一次}$$

$$\text{DirectionLaw}: \text{note-from-pdf} \Rightarrow \text{md 忠於 resource}；\;\text{note-to-pdf} \Rightarrow \text{resource 忠於 md}；\;\text{note-import} \Rightarrow \text{md 為 resource 的潤稿孿生（字同原始檔，僅錯字表＋標點＋L7 排版；不摘要，§6.5）}；\;\text{SameNameLaw 三者共用}$$

$$\text{FrontmatterInvariant}: \text{note-import 產出之 references md 恆帶 frontmatter}；\;\text{可直接餵 note-to-pdf}（\text{note-to-pdf 內建剝除 frontmatter，不需 note-import 額外處理}）$$

$$\text{StructureDefectLaw}: \text{來源結構缺陷（如 Google AI 匯出首問首答黏成同一行、缺 }\texttt{---}\text{）}\Rightarrow\text{references md 仍逐字保留缺陷}；\;\text{Gate 僅顯示一行警告}（\text{例：「偵測到首段問答黏連，原文保留；轉 PDF 時由 note-to-pdf 於 PDF 工作副本補結構，QAGluePreflight 僅 WARN」}）；\;\textbf{禁止}\text{編輯來源文字本身}$$

## 3. 容器旗標

- 容器旗標沿用 `skills-contract/references/flag-registry.md`：`-t/--task` `-p/--project` `-n/--domain`，可重複、可多容器同時給。

$$\text{容器裁定}（\text{優先序 SSOT}=\text{SKILL Step 2}）: \begin{cases} \text{task 訊號}\neq\varnothing\wedge\text{project 訊號}\neq\varnothing & \Rightarrow \text{同一 Gate 內兩者並列供選}（\neg\text{另開一問}）\\ \text{三者}=\varnothing & \Rightarrow notes,\;domain=\text{DomainResolve}（\neg\text{硬編 domain 名稱清單}）\\ \texttt{-n}=X & \Rightarrow \text{DomainCheck}(X) \end{cases}；\;\text{DomainCheck}(X): X\in\{\text{whitelist}\vee\texttt{`naming.pattern`}\;\text{不符},\;\text{來源型名稱 import／inbox／notion…（SourceDomainCheck：來源}\neq\text{domain）},\;\texttt{`_`}\text{ 前綴系統目錄（}\texttt{`_inbox`}\text{ 等，SystemDirLaw）},\;\text{free 模式}\wedge X\notin\texttt{`.ai-core/notes/*/`}\}\Rightarrow\text{Gate 警告}\wedge\neg\text{擋 dry-run}；\;\text{輸出恆附 }\texttt{`domain=X ← 依據：…`}；\;\text{執行者}=\texttt{`ni_plan.domain_check`}（\text{機械層}）$$
- 落點：`-t {slug}` → `.ai-core/tasks/{slug}/{resources,references}/`；`-p {slug}` → `.ai-core/projects/{slug}/{resources,references}/`；notes → `.ai-core/notes/{domain}/{resources,references}/`。DomainResolve 規格：`notes-contract/references/domain-resolve.formula.md`。

## 4. 五情境 × 容器旗標 範例（`{task}`＝任一 task slug）

| 情境 | 指令 | 落點（resources ↔ references） |
|---|---|---|
| A 單檔 | `/note-import ~/Desktop/須知.pdf -p demo-project` | `resources/須知.pdf` ↔ `references/須知.md` |
| A' 單檔 md | `/note-import ~/tmp/會議記錄.md -t {task}` | （無 resource）↔ `references/會議記錄.md` |
| B 一目錄純檔案 | `/note-import ~/Desktop/主管資料/ -p demo-project` | 攤平：`resources/a.pdf, b.xlsx` ↔ `references/a.md, b.md` |
| B+旗標 | `/note-import ~/Desktop/主管資料/ -p demo-project --dir-name 主管資料-0915` | `resources/主管資料-0915/{a.pdf,b.xlsx}` ↔ `references/主管資料-0915/{a.md,b.md}` |
| C 目錄含子目錄 | `/note-import ~/Desktop/規格書/ -t {task}` | 自動保留：`resources/規格書/ch1/…` ↔ `references/規格書/ch1/…`（等同 `--dir-name 規格書`） |
| C+改名 | `… --dir-name spec --rename ch1=chapter-1 --rename ch2/img=figures` | 頂層叫 spec；子目錄逐一用 `--rename`，old 寫相對路徑 |
| C+強制攤平 | `/note-import ~/Desktop/規格書/ -t {task} --flat` | `resources/ch1-intro.pdf, ch2-img-fig1.png …`（前綴律）|
| D 多檔 | `/note-import a.pdf b.docx c.md -n work` | 攤平；c.md 直進 references |
| E 多來源含目錄 | `/note-import 簡報.pptx 附件/ -p demo-project -t {task}` | `簡報` 攤平；`附件/` 視為一塊東西→`resources/附件/…` ↔ `references/附件/…`；第一容器 mv、第二 cp |
| 多容器＋保留來源 | `/note-import 須知.pdf -p demo-project -n work --keep-source` | 兩容器皆 cp，來源不動 |
| NL 糖 | `/note-import ~/Desktop/規格書/ "放進 demo 專案，頂層叫 spec，圖片那夾攤平"` | AI 翻成 `-p demo-project --dir-name spec --rename …`＋`--flat`(局部) → Gate 顯示翻譯結果與樹 |

$$\text{旗標搭配}: \underbrace{\texttt{`-t/-p/-n`}}_{\text{放哪}}\perp\underbrace{\texttt{`--dir-name/--flat`}}_{\text{形狀}}\perp\underbrace{\texttt{`--rename`}}_{\text{叫什麼}}\Rightarrow\text{任意組合}；\;\texttt{`--dir-name`}\wedge\texttt{`--flat`}\Rightarrow\bot（\text{互斥}）$$

## 5. Move 律（mv/cp）

$$\text{MoveRule}: \text{第一個容器} \Rightarrow mv（\text{來源消失}）；\;\text{其餘容器} \Rightarrow cp；\;\texttt{--keep-source} \Rightarrow \text{全部容器皆} cp（\text{來源原地保留}）；\;\text{單位}\in\{\text{檔},\text{目錄（整體）}\}\Rightarrow\text{每個單位判一次}，\neg\text{逐檔拆分}$$

$$\text{MoveDisplay}: \begin{cases} mv（\text{預設}） & \Rightarrow \text{Gate 標頭 }\texttt{`來源位置：{dir}（mv 後將不在此）`}+\text{每個來源一行 }\texttt{`mv  <來源絕對路徑> → <目的>`} \\ \texttt{`--keep-source`} & \Rightarrow \text{標「來源保留原處」} \end{cases}；\;\because mv\;\text{把來源搬離原目錄（多為 }\texttt{`.ai-core/notes/_inbox/{來源}/`}）；\;\text{執行者}=\texttt{`ni_plan.py`}$$

## 5.5 MediaRoute 與四區 Gate

$$\text{MediaRoute} = \begin{cases} \text{綁 task／project／schedule（照 ContainerInfer）} & \to \text{全部檔案（含照片／錄音／影片）進容器 resources＋references、不分實體}；\text{媒體孿生}=\texttt{ni\_dispatch.py --media-twin}（\text{文字為主照片仍 OCR}）；\text{封存挖寶時才升格四實體} \\ \text{只落 notes}（\texttt{-n}） & \to \text{逐檔分流 notes／images／audio／videos} \end{cases}；\;\text{附圖}（\text{被批次 md 引用}\vee\text{文件同主幹目錄}）\Rightarrow\text{跟文件走}，\neg\text{分流}（§6.1、L6）$$

$$\text{TextDominant}=\texttt{images-contract/scripts/image\_entity.py classify-text}：T_0\,\text{檔名} \to T_1\,\text{本機 rapidocr 文字偵測（門檻 }\texttt{references/text-dominant.json}\text{，}\texttt{text\_dominant\_calib.py}\text{ 校準）} \to \text{灰區}：\text{[sub, haiku] Read 看圖固定題「主要價值是文字還是畫面」}\to\texttt{--route 檔=notes|images}\text{ 重出計畫}；\;\text{TieBreak（gif 幀數、webm 有無影像串流）}=\texttt{media\_plan.py kind}$$

| 檔案 | 未綁容器（`-n`） | 綁 task／project |
|---|---|---|
| 文件（pdf／docx／md…） | notes（§6） | 容器（§6） |
| 圖片：文字為主（T0 檔名／T1 文字偵測） | notes（AI OCR 孿生） | 容器（AI OCR 孿生） |
| 圖片：畫面為主 | images 實體（`media_plan` 計畫項） | 容器（`ni_dispatch --media-twin` 登記孿生） |
| 圖片：灰區（敏感路徑除外：NoAiPaths 命中者不進灰區、不 OCR，只登記孿生） | haiku 看圖 → `--route` 重出計畫；仍不定 → images＋「推斷」 | 同左判定 OCR 或登記孿生 |
| 錄音（含純音 webm） | audio 實體；voice／podcast 逐字稿交 audio-create Step 7 | 容器（登記孿生，transcript: pending） |
| 影片（含動態 gif） | videos 實體 `resources/{slug}/src/`；只登記，逐字稿待 note-from-video 本機轉換（video-fetch 卡建置中） | 容器（登記孿生） |

- 實體項的計畫／套用／還原＝`ai-core-contract/scripts/media_plan.py`（三支 create 的 `plan`／`apply` 共用同一引擎，單一碼路）。

**四區 Gate 樣板**（`ni_plan.py … -n {d} --plan-out {P}` 機械輸出）：

```
📝 notes
--- container: {d} (domain) mode=mv ---
  resources/  {檔} <- {轉錄器}〔{TextDominant 依據}〕
  references/ {檔}.md
🖼 images（N）
  #i 🖼 {原檔} ──mv|cp──▶ .ai-core/images/{d}/resources/{stem}.{ext}
       新建 ▶ .ai-core/images/{d}/references/{stem}.md  type={t}（推斷|指定：依據）
🎧 audio（N）    …（逐字稿：交 audio-create Step 7）
🎬 videos（N）   …（逐字稿：只登記；note-from-video 本機轉換由 video-fetch 卡建置中）
❓ 灰區（N）     …（AI 看圖後 --route 定）
⚠ 核可後若你在執行前改動、搬走或新增這些檔案，系統會停下並重新出計畫，不會照舊計畫硬做。
```

$$\text{StaleLaw}: \text{計畫記每個來源的}\{size, mtime\_ns, sha256\_1mb\}\text{＋來源目錄清單}；\;\text{Commit 前}\;\texttt{media\_plan check}\;\text{與}\;\texttt{apply}\;\text{皆重驗}；\;\text{改動}\vee\text{搬走}\vee\text{新增}\vee\text{目的地已存在} \Rightarrow \text{整批不動、指名檔案、重出計畫}；\;\text{apply 寫 journal，}\texttt{revert}\;\text{倒序還原}$$

- Gate 改值：實體欄位 `--set {i}.{type|domain|stem|move|provenance|share_scope|status|title}=v`（apply 時回寫）；改去向以 `--route {檔}={區}` 重跑 `ni_plan.py`（皆 AI 內部參數，不是使用者旗標）。

## 6. VerbatimTranscribe（非 md 來源）

$$\text{Dispatch}_{ext} = \begin{cases} pdf & \to \text{note-from-pdf extract.py + convert.py（預設＝逐字；不加 }\texttt{--digest}\text{）：OCR venv 存在 ⇒ hybrid（文字層逐字＋圖片區 OCR＋image 頁 VLM＋xcheck；錨點帶 type、表格 GFM／HTML、圖→}\texttt{resources/\{sub\}/\{stem\}/}\text{、frontmatter 加 }\texttt{ocr\_engines／ocr\_pages／ocr\_review}\text{）；否則 pdfplumber }\texttt{<!-- Page N -->}\text{+原頁文（表格文字留在頁文內，結構化表格為 digest 材料）} \\ docx/docm/doc & \to \text{note-from-docx extract.py }\texttt{--image-dir}\text{ + convert.py（圖→}\texttt{resources/\{sub\}/\{stem\}/}\text{）；.doc 走 fallback 無圖} \\ pptx & \to \text{note-from-pptx extract.py }\texttt{--image-dir}\text{ + convert.py（同上；含講者備忘錄 blockquote）} \\ xlsx/xlsm/csv & \to \text{note-from-xlsx extract.py（預設全列，無需覆寫列數上限）+ convert.py；隱藏工作表照樣匯入並標「（隱藏工作表）」} \\ html/htm & \to \text{note-from-html extract.py + convert.py（lossless；}\texttt{<title>}\text{ 取自 JSON metadata，進 frontmatter }\texttt{title}\text{）} \\ vtt/srt & \to \text{note-from-youtube }\texttt{vtt2md.py <src> <out>}\text{（零 LLM；resource＝字幕檔本身，孿生＝逐字字幕稿；}\texttt{transcribed\_by: note-from-youtube/vtt2md}\text{）} \\ png/jpg/jpeg/webp/gif & \to \text{AI 模式：dispatcher exit 2 並印出應呼叫指令；逐張 }\texttt{/note-from-image <img> --twin <out.md>}\text{（只取逐字 OCR 正文），再 }\texttt{ni\_dispatch.py --add-frontmatter <img> <out.md>}\text{（}\texttt{transcribed\_by: ai-ocr}\text{）；caption／描述屬 digest，不入孿生} \\ md/txt & \to \text{直接複製正文，補 frontmatter} \\ \text{影音（無擁有者）} & \to \text{未綁容器：MediaRoute 分流 audio／videos 實體（§5.5）；綁容器：}\texttt{--media-twin}\text{ 登記孿生（逐字稿 pending，入口自做本機檔，P3）} \\ \text{其他} & \to \text{僅落 resources，references 暫缺，訊息：建議孵化 }\texttt{/skill-create note-from-\{來源\}}\text{（frontmatter 宣告 entry＋accepts）} \end{cases}$$

$$\text{ScriptLayerOnly}: \text{只復用 note-from-\{ext\} 之確定性 extract/convert 腳本層；}\textbf{絕不}\text{復用其 LLM 摘要／分類／型別化層}；\;\text{判準（EntryLaw）}=\text{副檔名擁有者由 }\texttt{notes-contract/scripts/note\_entry.py}\text{ 掃各 skill frontmatter（}\texttt{accepts／extract／priority}\text{）生成，}\neg\text{手寫別名表}；\;\texttt{extract}\text{ 檔名}=\texttt{extract.py}\to\text{extract＋convert 成對；其他檔名}\to\text{單腳本 }\texttt{<script> <src> <out>}\text{（如 vtt2md.py）；缺}\to\text{AI 模式；擁有者目錄走 XpkgLocateLaw，與 cwd 無關；金樣＝}\texttt{ni\_selftest.py}\text{ 19 副檔名等價}$$

- 工具：`scripts/ni_dispatch.py <src> <out-md> [--assets-dir D] [--final-out MD] [--frontmatter] [--fm k=v]... [--vlm M|none] [--vlm-cache D] [--sidecar F] [--no-hybrid]`（後四者 PDF 專用；PDF 判型摘要行印 stderr，取代 image-heavy WARN）（預設只寫正文；`--frontmatter` 或任一 `--fm` 才寫 frontmatter：`title`〔html 取 `<title>`，其餘取 stem〕、`source`〔資源檔名〕、`transcribed_by`、`created`，再併 `--fm` 鍵，呼叫端鍵優先；exit 0 ok／1 錯誤／2 AI 模式／3 不支援）、`--add-frontmatter <src> <out-md> [--fm k=v]...`（對既有正文〔如 OCR 孿生〕前置 frontmatter；已有區塊則只補缺鍵）、`--list` 印分派表、`--check <src...>` 印 script／AI／unsupported。`ni_plan.py` Gate 樹於 resources 檔旁標註轉錄器。

$$\text{AssetDirKind}（\text{L6；SSOT}=\texttt{`ni_dispatch.asset_dir_kind`}，\text{Gate 樹與 PairCheck 共用}）: d\subseteq\text{來源目錄}\Rightarrow\begin{cases} \text{略過（附屬）} & d=\texttt{`*.assets/`}\vee(\text{同層同主幹}\wedge d\subseteq\texttt{`ASSET_EXTS`}\cup\text{系統垃圾檔}\cup\texttt{`note-to-notebooklm/`}\text{ 打包子目錄整棵}) \\ \text{納入計畫}+\text{Gate ⚠ 警告} & \text{同主幹}\wedge d\ni\text{其他檔（如 }\texttt{`規格書.pdf`}\text{ 旁 }\texttt{`規格書/`}\text{ 內有 docx）} \end{cases}$$

$$\text{圖片連結律（docx/pptx）}: \text{link}=\texttt{`os.path.relpath({C}/resources/{sub}/{stem}, dirname({C}/references/{sub}/{stem}.md))`}（\texttt{`{sub}`}\text{ 巢狀自動算}，\neg\text{寫死 }\texttt{`../resources`}）；\;\begin{cases}\texttt{`--assets-dir`}\to\text{實寫處（Stage}=\texttt{`{W}/stage/{stem}`}） \\ \texttt{`--final-out`}\to\text{link 目標（最終路徑）}\end{cases}\xrightarrow{\text{Commit}}\texttt{`mv {W}/stage/{stem} {C}/resources/{sub}/`}；\;\text{無圖}\Rightarrow\neg\text{建目錄}；\;\text{stem（空格／CJK／全形標點）}=\text{原樣}\;\because\text{argv 陣列}\wedge\neg\text{shell 轉義}\wedge\neg\text{percent-encoding}\wedge\text{note-to-pdf}\;\neg\text{unquote}$$

$$\text{禁止}: \text{摘要／改寫／刪減／重排——與 note-from-pdf QuarantinedExtract 的「嚴禁摘要」同一憲章}$$

- 已知限制：docx/pptx 之 convert 會加 Markdown 裝飾（粗斜體、表格、blockquote）；xls/ppt 舊二進位格式無腳本支援（走「其他」分支）；docx 頁首頁尾／文字方塊內的圖、pptx 版面外背景圖不匯出；docx 表格內換行仍轉空格、`---` 段落轉 hr；PDF 表格不重建結構（見上）；含空格的圖片連結於嚴格 CommonMark 渲染器可能不解析（工具鏈本身可解析）。

## 6.1 MdAssetCarryLaw

$$\text{MdAssetCarryLaw}: \text{src}=\texttt{md} \Rightarrow \text{Assets}=\{\text{本機連結目標}（\texttt{![…](p)}／\texttt{[…](p)}，\text{非網址／錨點／data:}）\}\cup\{\texttt{\{stem\}/}\;\text{內全部檔（略 JUNK\_FILES）}\} \to \texttt{\{C\}/resources/\{sub\}/\{stem\}/}；\;\texttt{\{stem\}/}\;\text{內保留相對子路徑，其餘取檔名}；\;\text{搬移方式}=\text{MoveRule}；\;\text{連結}\to\texttt{<相對最終 references md 的路徑>}；\;\text{收件匣零殘留}；\;\because\text{附圖／附件常在 md 旁的子目錄，只搬 md}\Rightarrow\text{圖留收件匣、連結斷}$$

- **工具**：`scripts/ni_assets.py <src-md>`（列 JSON，Gate 用）；Commit 後 `--final <ref-md> --res-dir <dir> [--mode mv|cp] [--apply]`（搬檔＋改寫連結＋mv 時清空來源 `{stem}/`；落點撞名或改寫後仍斷連結 ⇒ exit 1）。`ni_plan.py` 對 md 單檔來源於 resources 樹列出並標「md 附屬資源」；`ni_pair_check.py` 對到 `references/{stem}.md` 的 `resources/{stem}/` 視為附屬資源目錄（同時正規化版型標籤，`{stem}（手機筆記版）.pdf` 旁的 `{stem}/` 亦豁免）。
- **note-to-pdf 接線**：`n2p_attach --merge` 併圖檔進已歸檔 md 時同律（圖先入 `resources/{sub}/{stem}/`，inbox 來源 mv）。
- **AssetSSOTLaw**：資產已在 `.ai-core/**/resources/` 內（且非本 md 的 `{stem}/`）⇒ SSOT，`ni_assets` 標 `ref`、不搬不複製，只把連結改寫為相對最終 md 的 realpath；`n2p_attach --merge` 同律原地引用。附件原檔在使用者桌面等容器外 ⇒ 照舊歸入 `resources/{stem}/`。

## 6.5 Polish（notes-contract L8 PolishLaw owner）

$$\text{Polish} = \underbrace{\text{Stage}}_{\{W\}/\text{stage/\{stem\}.md}} \to \underbrace{\text{Converge}_{\leq 3}}_{\text{補標點至 targets}\to 0；\text{錯字延後累積}} \to \underbrace{\text{TypoGate}}_{\text{併入 Step 4 Gate，使用者一次確認}} \to \underbrace{\text{Apply}}_{\text{機械套錯字＋frontmatter 留痕}} \to \underbrace{\text{Commit}}_{\text{暫存副本落 references}}$$

```bash
W=$CLAUDE_JOB_DIR/tmp/note-import/{stem}; N=${CLAUDE_SKILL_DIR}/../note-to-pdf/scripts
# Stage：$W/stage/{stem}.md＝「將落 references 的 md」（組法見 SKILL Step 3.5）
# Converge（每輪；targets=∅ 即停）
python3 $N/n2p_scan.py $W/stage/{stem}.md --work $W      # → targets.json
#   DataFill：note-to-pdf spec §5 模板，只產 $W/text.json＋$W/typos.json（>3000 字 → [sub, sonnet]；否則 main）
python3 $N/n2p_verify.py $W --data                       # 資料閘（G1 單元級＋G2，免 build）；敗 ⇒ 修 text.json
python3 $N/n2p_writeback.py $W --defer-typos             # 只套標點＋L7 到暫存副本；錯字候選併入 typos.pending.json
python3 $N/n2p_typoscan.py $W && python3 $N/n2p_writeback.py $W --defer-typos  # 末輪：零 LLM 機械候選（tier=machine）併入 pending
python3 $N/n2p_typoauto.py $W                            # TypoAutoLaw：自動裁定 → typos.approved.json＋typos.unsure.json（不表列給使用者）
# ── 以下 Gate 核可後（Step 6.5）；以上皆在 Gate 前（Step 3.5）──
python3 $N/n2p_writeback.py $W                           # Apply：套核可錯字＋frontmatter polished／typos_fixed
python3 $N/n2p_scan.py $W/stage/{stem}.md --work $W      # 須 targets=0
# Commit：cp $W/stage/{stem}.md → {C}/references/{sub}/{stem}.md（與 Step 5 Move 同一段執行）
```

- **ReuseLaw**：機械層全數重用 note-to-pdf 腳本（同 tool-note 包），**不另寫**；DataFill 不產 placement／meta。
- **StageLaw**：Gate 前只寫 `{W}`；來源檔與容器零改動。∵ 收斂常需多輪且後幾輪還會冒出新錯字，逐輪問就違反 GateOnce。
- **TypoAutoLaw**：下方 TypoGate 表列**停用**，Gate 樹只印一行 `錯字：自動改 N 筆／保留原字 M 筆`；裁定規則＝note-to-pdf SKILL Step 1.5 TypoAutoLaw（machine 含領域詞典自動改；ai 在提問段自動改、只在 AI 段保留；unsure 保留；DomainGuard），保留者記 frontmatter `typos_unsure`。TierAssign 仍照下表標 tier（供自動裁定用）。
- **TypoTierLaw**：每筆候選帶 `tier`，表格依 tier 分三區塊，編號跨區連續：

  | tier | 來源 | 例 | 使用者怎麼看 |
  |---|---|---|---|
  | `machine` A 機器規則 | `n2p_typoscan.py` 零 LLM 規則命中 | 簡體殘字（国→國）、Big5 歧義簡體詞表（不遺余力→不遺餘力）、干支誤轉（辛醜→辛丑）、漢字間多餘空格 | 可整類一次核可；裁決記為類別裁決 |
  | `ai` B AI 校正 | DataFill 站點／main 依語意，證據明確 | 同音誤字（涉略→涉獵）、成語（悚染→悚然） | 逐筆掃過即可 |
  | `unsure` C AI 不確定 | 推測性高、只有當事人知道原字 | 語音誤字（耍門→甩門／把門）、語意推測（最重→最終） | 必看；理由欄列備選 |

  $$\text{TierAssign}: \text{key}=\texttt{ai-scan} \vee \texttt{wrong}\;\text{與}\;\texttt{right}\;\text{僅差空白} \Rightarrow machine；\;\text{站點候選預設}\;ai；\;\text{理由含「疑／推測／備選」或改字非唯一解} \Rightarrow unsure（\text{main 預篩時改標}）$$
- **PostGateTypoLaw**：Gate 唯一一次確認不變——Polish 在 Gate 前，錯字表本就在同一個 Gate 內，**不設第二道 Gate**。Gate 後才浮現的新候選（規則升級後補掃、OCR）：$\text{屬使用者已核可之}\;machine\;\text{類別} \Rightarrow \text{直接套用並在 Confirm 標明「依類別裁決套用」}；\;\text{否則（}ai／unsure\text{）} \Rightarrow \text{Confirm 前補一次只列新增項的 TypoGate}$（同圖片 OCR 例外）。

$$\text{收斂判準}:\;\text{Gate 前可留殘留}=\{\text{已列入錯字候選的漢字間多餘空格}\}（\texttt{--data}\;\text{認得，Apply 後即消}）；\;\text{其餘殘留}\Rightarrow\text{只對殘留 key 再一輪}；\;\text{滿 3 輪仍殘留}\Rightarrow\text{Gate 內列出殘留 key，由使用者決定照落或中止}$$

$$\text{常見殘留}\to\text{處置}:\begin{cases}\text{同時需 punct＋paras 的段只做一半} & \to \text{補做另一半} \\ \text{漢字間多餘空格（「甲詞或 乙詞」）} & \to \neg\text{站點改字}，\text{列入 typos.json}（\texttt{wrong}\;\text{含空格}） \\ \text{引用前引導語尾空格（「他回 」）} & \to \text{補「：」}\end{cases}$$

- **不備份（L8 MdOnlyInReferences）**：原始 md **不**另存（不進 `resources/`、不設 `.raw.md`）；md 來源預設 mv ⇒ 來源檔消失、references 只留潤稿版。用字更動記在 frontmatter `typos_fixed`；要留原檔請加 `--keep-source`。
- **驗證**：writeback 內建 `norm(原始＋錯字表) == norm(潤稿)`，不等即中止不寫；候選存在而缺 `typos.approved.json` 亦中止（TypoGate 機械閘）。中止 ⇒ 以逐字版落 references，Confirm 回報原因。
- **範圍**：md／txt／pdf／docx／html 走 Stage；xlsx／csv／pptx（表格、條列結構）**略過**並於 Confirm 註明；hybrid PDF（`transcribed_by: note-from-pdf/hybrid`）之 image 頁過半或簡報版式 ⇒ 比照 pptx 略過（OCR 抽取層先過 OcrReviewGate，notes-contract L8）；`--no-polish` 全略過；未潤稿者（含表格型來源）之後由 note-to-* 於生成產物前補跑本節（如 note-to-pdf Step 1.5）。**圖片（AI 模式 OCR）例外**：轉錄在 Gate 後，轉錄完以同程序潤稿，錯字 >0 筆時於 Confirm 前補一次 TypoGate；Gate 樹須預先標明圖片 OCR 後可能追加錯字確認。
- **既有 references md 補潤稿（note-to-* 呼叫）**：Stage＝`cp {ref-md} $W/stage/{stem}.md` 並另存 `$W/stage/{stem}.orig`；Commit 前 `cmp {ref-md} $W/stage/{stem}.orig`，不同（期間被人改過）⇒ 中止不覆寫。
- Gate 多列一行 `Polish: {N 檔做｜M 檔略過（原因）}`；Confirm 列錯字更正清單（wrong→right）＋改動行數。

## 7. PairCheck（不變量機械檢查）

$$\forall\,f \in \text{resources/}: \exists\,g \in \text{references/}: \text{stem}(f) = \text{stem}(g)；\;\text{豁免（L6）}: d\;\text{豁免}\iff d=\texttt{`*.assets/`}（\text{舊制}）\vee(\text{同主幹}\wedge d\subseteq\text{圖片}\cup\text{系統垃圾檔}\cup\text{notebooklm 打包子目錄})；\;\text{同主幹}\wedge d\ni\text{其他檔}\Rightarrow\neg\text{豁免}（d\;\text{內檔須有孿生}）+\text{Warn}$$

- references/ 允許存在沒有 resources/ 孿生的檔案（md 來源）。腳本：`scripts/ni_pair_check.py`；自測：`scripts/ni_selftest.py`。

$$\text{PairCheck′（MediaBinaryLaw）}: \text{references md 無 resources 孿生}\Rightarrow\begin{cases} \text{Info「可回復缺檔」（合法）} & \texttt{`resource_status ∈ {refetch, backup-only}`}\vee\texttt{`source_url`}\vee\texttt{`backup`}\;（\because\text{影音二進位不進 git 的他機常態}） \\ \text{Warn「唯一副本不在本機」} & \texttt{`resource_status: local`}\wedge\neg(\texttt{`source_url`}\vee\texttt{`backup`}) \\ \text{Info（原 md 來源）} & \text{皆無欄位} \end{cases}；\;\text{exit code}=f(\text{resources→references 缺孿生})\;\text{不變}；\;\text{SSOT}=\texttt{`ai-core-contract/references/entity-layout-law.formula.md`}\;§4$$

$$\text{StemNorm}: \text{比對 stem 前剝除}\{\texttt{`（手機筆記版）`},\texttt{`（講義版）`},\texttt{`␣(pocket)`},\texttt{`␣(handout)`},\texttt{`_v{n}`},\texttt{`_final`}\}（\text{OutputNameLaw，note-io-laws L1}）；\;\{\texttt{`（電腦版）`},\texttt{`（專業版）`},\text{無標籤 pdf}\}\Rightarrow\text{唯讀相容}\wedge\neg\text{再產出}$$

## 7.5 SecretBranch（SSOT＝CLAUDE.md SecretHygiene 單一存放律）

$$\text{IsSecret}(f)\;\text{逐檔判定} \Leftarrow \text{檔名或正文屬}\;\{\text{api key},\text{token},\text{secret},\text{password},\text{備用／復原代碼},\text{序號／啟用碼},\text{帳密}\}；\;\text{判讀只看檔名＋}\texttt{grep -c}\text{ 鍵名樣式，禁印正文}；\;\text{目錄混合時只有命中者走 SecretPath，其餘照常}$$

$$\text{Route}(f) = \begin{cases} \text{程式／腳本／skills 執行時會讀} & \to \text{不落 md：值併入 AI Core config（}\texttt{.env}/\texttt{*.local*}/\texttt{site\_config.json}\text{）} \\ \text{只是留存} & \to \text{去向由 ContainerInfer 決定（任何合適的 AI Core md 位置＝本機密庫），檔名改寫為命中 }\texttt{.gitignore}\text{ SecretHygiene 規則者} \end{cases}$$

$$\text{SecretPath}: \sim(\text{Stage}\cdot\text{Polish}\cdot\text{TypoGate}\cdot\texttt{ni\_dispatch}\cdot\text{Step 6.5}\cdot\text{PairCheck 孿生要求})；\;\text{Gate}=\text{檔名＋去向＋}\texttt{git check-ignore}\text{ 結果（不印正文），仍須使用者核可}$$

$$\text{Commit}=\text{shell}(\text{frontmatter}+\texttt{cat src}) \to \text{sha256 比對} \to \texttt{git check-ignore} \begin{cases} \text{命中} & \to \text{刪原檔（Gate 核可即授權）} \\ \text{未命中} & \to \text{改檔名重驗，禁逐檔加 .gitignore} \end{cases}$$

$$\text{NoteCarry}: \text{Route}=config \to \text{md 內非機敏備註}\;\{\text{用途},\text{額度},\text{到期日},\text{帳號歸屬},\text{金鑰名稱},\ldots\} \to \text{寫成該值上一行之 config 註解}（\texttt{.env}/\texttt{*.local}\to\texttt{\# …}；\;\text{JSON 類（如 site\_config.json）無註解語法} \to \text{同層}\;\texttt{\_comment}\;\text{欄位}）\;\text{；搬運前先過 SecretHygiene 遮罩檢查，備註含疑似機敏值} \to \text{回 Gate}\to \text{驗：值在}\wedge\text{備註在}\wedge\text{讀取端略過 \# 行} \to \text{方可刪 md}；\;\text{值已在 config（去重）亦同；只搬備註文字，禁印值}$$

$$\text{MoveInteraction}: \text{SecretPath 恆單一存放（不適用多容器 cp）}；\;\texttt{--keep-source} \Rightarrow \text{略過刪原檔，Gate 警示「原檔仍含明文」}$$

**分工**：機械閘（h14／gitleaks／`.gitignore`）是寫入與 commit 時的最後防線，只認得已知金鑰格式、看不到被忽略的檔；本段負責「放哪裡、叫什麼名字、不印出來」。兩者不重疊。
