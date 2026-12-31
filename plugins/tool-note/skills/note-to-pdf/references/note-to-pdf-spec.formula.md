# note-to-pdf 規格

> 規則 SSOT＝SKILL.md 的 R₁–R₇；本檔放版型規格、資料格式、判準與腳本介面。事故、日期與沿革＝`resources/ledgers/cases.ndjson`。標「程式」者執行者不必動作，閘敗或改程式時才查。

## 1. Edition（SSOT＝`n2p_common.EDITIONS／EDITION_ALIAS／EDITION_A4／EDITION_LABEL／EDITION_PAGE／edition_label／resolve_edition／pick_edition`）

**OutputNameLaw（note-io-laws L1）**：檔名＝stem＋版型標籤＋迭代層。

| 版型 | 中文 stem | 非中文 stem |
|---|---|---|
| pocket | `{stem}（手機筆記版）.pdf` | `{stem} (pocket).pdf` |
| handout | `{stem}（講義版）.pdf` | `{stem} (handout).pdf` |
| brief | `{stem}（簡報手冊版）.pdf` | `{stem} (brief).pdf` |

`--rev` 接標籤後 ⇒ `{stem}（講義版）_v{N}.pdf`；`--out` 可覆蓋。內容衍生（擴充版）寫進 md stem（`…手冊（擴充版）（講義版）.pdf`），v2 只表示迭代。舊成品（專業版）／（電腦版）／無標籤 `{stem}.pdf` 只認不產，PairCheck 仍認。

$$\text{ReadFloorLaw}（pocket）: \text{字級兩層} = \begin{cases} \text{正文層}=\texttt{--fs-body}（11.3pt） & \text{封面說明・tags、圖例、目錄、表格、卡片表頭摘要、流程卡、命盤} \\ \text{標籤層} \geq \texttt{--fs-label}=10.5pt & \text{膠囊・徽章、區塊標頭、欄名、圖說、網址・路徑、程式碼、頁尾頁碼} \end{cases}；\;\text{唯一豁免}=\text{引用上標}\;\texttt{sup.cite}=8.5pt；\;\text{圖內文字（內嵌 SVG／Mermaid／ASCII 圖）隨圖縮放，不計}；\;\text{驗收}=\text{G4 掃 PDF 各 span：}<8.4pt\;\text{即敗，}8.4\text{–}10.4pt\;\text{列提示}；\;\text{字級一律走}\;\texttt{:root}\;\text{變數，改值只改一處}；\;∵\;11.3pt\approx\text{每行 25 全形字，是手機可讀下限}$$

$$\text{LineWidthLaw}: \text{巢狀區塊}（\text{引用框／貼文框／條列 d1–d2／命盤／樹／表格值／警語}）\textbf{一律沿用正文字級}；\;\textbf{禁}\;\text{以縮小字級塞進內層}（∵\;\text{縮字＝每行字數變多}）；\;\text{驗收}=\text{PDF 每行寬}/\text{字級}\;(\text{em})：\text{AI 回覆框} \leq 23（<24）、\text{提問框} \leq 22（<23）\;\text{全形字}（1\;\text{全形}=2\;\text{半形}）$$

| 項目 | pocket（手機筆記版；樣式 `scripts/style-pocket.css`） |
|---|---|
| 用途 | 手機閱讀 |
| 頁面 | 108×192 mm（9:16 手機直式） |
| 正文 | 11.3pt／行高 1.72／靠左不撐滿（justify 會把重點句前的整行字距撐開） |
| 封面 h1（G4 基準） | 25pt |
| 圖庫 | 2 欄；橫式圖跨整列 |
| 表格、程式碼框、分頁 | §16 |
| 命盤類資料區 | 宮位卡單欄堆疊 |
| 目錄 | 單欄；目錄跨到第 2 頁是既有版面，封面不壓縮、不改兩欄 |
| 頁碼 | 頁尾 `n / N` |

## 1b. handout 講義版（用途＝列印／照抄指令；樣式＝`scripts/style-handout.css`，與 `scripts/style-pocket.css` 互不引用、不互相加條件分支）

| 項目 | handout |
|---|---|
| 頁面 | A4 直式；邊界上／左／右 22 mm、下 26 mm（容納兩行頁尾） |
| 配色 | 主色深藍灰 `#1F3A5F`／`#2E4A6B`；暗紅 `#9B1C1C` **只**用於注意／警告（`**…**` 內含 不得／嚴禁／禁止／切勿／務必／注意／警告／警示；`> 注意…`、`> [!warning]` 引用框；免責聲明框）；淡黃 `#FFF3B0` **只**給關鍵字；無漸層、無色塊卡片、無 emoji |
| 關鍵字 | 「」重點句 `.hl`、`meta.keywords`／preset 術語槽、`**粗體**` 都呈現為淡黃底，**每個段落／儲存格至多 2 處**（`HL_LEFT`），超過者退回素字；標題內不上黃；年份／金額不上色；不發明新語法 |
| 字型 | 中文、英數、程式碼全用標楷體（`DFKai-SB`／`標楷體`，fallback Noto Serif／Sans CJK TC）；西文呈等寬是字型特性，不改用他字型 |
| 字級 | 內文 12pt／行高 1.75；表格 11pt；**全文件最小 11pt**（頁尾、圖說、程式碼、網址、引用編號皆 ≥11pt）；標題 title 22／h2 20／h3 16／h4 14／輪次小標 13 |
| 表格 | 細框 0.5pt 灰藍 `#8798B0`、表頭淡灰藍底 `#E8EDF3`、首欄 5.5em 起、跨頁重複表頭、列不跨頁 |
| 頁尾 | 兩行：文件名（frontmatter title）；日期（建置日）＋`第 X 頁／共 Y 頁`；11pt、上方 0.5pt 細線 |
| 版頭 | 無封面頁、無圖例、無目錄卡：首頁直接＝小標＋title＋tags 底線＋正文 |
| emoji | `n2p_common.strip_emoji`：✅✔✓→○、❌✗✘→×、⚠→△，其餘移除（顯示層白名單，verify 預期值同步剝除，G1 不受影響）；CSS `::before` 裝飾 emoji 亦移除 |

$$\text{字距律（handout）}: \text{全文}\;\texttt{text-align:left; text-justify:none; letter-spacing:0; word-spacing:0}，\;\textbf{禁}\;\text{justify（含}\;\texttt{text-justify: inter-character／inter-ideograph}\text{）}；\;∵\;\text{Chromium 對 CJK 逐字分配剩餘寬度，短行會出現「我 們 （ 中 台 ）」}；\;\text{表格另設}\;\texttt{overflow-wrap:break-word}（∵\;\texttt{anywhere}\;\text{會把首欄壓成單字寬}）；\;\text{標楷體}\wedge 11pt\;\text{下限只套 handout}$$

> 前置：標楷體字型 `kaiu.ttf`（`fc-list | grep -i DFKai` 須有；WSL 為 `~/.fonts/kaiu.ttf`，自 Windows Fonts 複製）；缺 ⇒ 退回 Noto Serif CJK TC。驗收：`pdffonts` 見 `DFKaiShu-SB-Estd-BF`、PyMuPDF 取各 span 字級最小值 ≥11.0。

## 1c. brief 簡報手冊版（BriefLaw；樣式＝`scripts/style-brief.css`，產生器＝`scripts/n2p_brief.py`）

| 項 | 規格 |
|---|---|
| 適用 | 給主管／客戶的現況報告、操作驗證手冊、交付說明（要封面與重點數字者）；一般筆記、要照抄指令者仍用講義版 |
| 紙張 | A4（A4 族第二個；`--pc` 單用仍指講義版，細選 `--pc --template brief` 或直接 `--template brief`） |
| 自動選 | frontmatter `n2p_edition: brief` 或有 `kpi1`（為封面重點數字而寫的 md）；否則照 EditionPickLaw |
| 封面 | 青綠漸層帶＋`brand`（選填）＋H1／`title`＋`subtitle`＋`kpi1..3`（「值\|說明」，最多 3 格）＋資訊列（`version`／`audience`／`system`／`nature`，欄名可用 `system_label`／`nature_label` 改；空值不列） |
| 目錄 | `toc: auto`（預設；h2 > 5 才出）｜`always`｜`never`；頁碼兩遍列印回填，漂移即敗 |
| 章節分頁 | `page_break: "二、,四、"`＝這些開頭的 h2 另起新頁 |
| 內文語法 | md 內嵌圖 `![圖說](路徑)` 原地放；h3「步驟 N｜標題」→ 步驟卡片；「**應看到：**…」→ 綠框；引用 → 琥珀注意框；`- [ ]` → 核對表；≥5 欄表格自動縮字（8.6pt）；圖片 alt＝圖說 |
| 圖（BriefFigLaw） | max-height 92mm；非步驟 h3＋截圖整段 `.shot` 不拆頁、圖 84mm（步驟卡片同），一頁放兩段 |
| 管線 | md 定稿（Step 1.5 照走）→ `n2p_build --template brief` 直接轉交 `n2p_brief.py <md>`（pandoc gfm）；**不吃** text／meta 資料檔 |
| `--illustrate`（BriefIllustrateLaw） | 照 Step 1.7 產圖並寫 `placement.json`，渲染時由 `overlay_figures` 疊入（sidecar 圖層，md 一字不動）；落點在表格／條列／引用／程式框中途 ⇒ 順延到該區塊結束；`seg` 落點 ⇒ 文末；落在步驟卡片內的圖自動進卡片；手刻用 FigureKit `preset='report'` |
| 閘門（內建） | GT 目錄頁碼齊且不漂移｜G3 placement 圖全數上版｜G1 每段／條列／表格格／圖說前 10 字在 PDF｜G4 正文字級 ≥ 8pt（頁尾帶除外）；任一敗 ⇒ 不覆寫成品；`n2p_verify --template brief` 只讀 `last_build.brief.json` |

## 2. ColorSemantics（固定色槽；文件只換「詞」不換「色」）

| 類別 | class | 色 | 來源 |
|---|---|---|---|
| 使用者提問 | `.user .bubble`／`.ub` | 橘 #f76707 對話框 | mode=qa 偶數段 |
| AI 回覆 | `.ai .card`／`.ab` | 藍 #0b6e99 左邊線 | mode=qa 奇數段 |
| 「」重點句 | `.hl` | 淺黃底粗體 | 自動 |
| 術語槽 1–4 | `.k1`–`.k4` | 藍／紫／綠／桃紅 | `meta.keywords` ∪ `meta.preset`（取前 4 類；查詞不分大小寫） |
| 曆法／天文時間詞（SenseLaw） | `.astro` | 青綠 | 自動；`真太陽時`、`平太陽時`、`太陽時`、`太陽曆`、`太陰曆`、`陰陽合曆`、`太陽黃經`、`太陽年`、`均時差` 優先於關鍵字詞表，不拆出紫微星名「太陽」「太陰」 |
| 年份／年齡 | `.time` | 橘 | 自動；列舉／區間整組；年份前後緊貼數字或英文（120100、2000RPM）不算（YearBoundLaw）；8 位日期 `20250407` 只標前 4 碼（已知限制） |
| 金額／分數 | `.money` | 金＋淡黃底 | 自動；範圍整段上色（前後段皆認千分位，分隔符含 `、～〜~至到-–`，如 18,000～20,000 元、15-16k）；口述「15 16k」須先在 md 補連接號；「上百萬／數千萬」無數字也算金額，後接量詞（個、次、筆…）是數量不上色（BareWanLaw） |
| 網址 | `.url` | 淡灰、標籤層 10.5pt，任意處斷行 | 自動（其內不再標色） |
| `[image_*]` 代號 | `.imgref` | 灰色小籤 | 自動（原文保留，不對位） |
| 圖片連結 `[圖名](<路徑>)` | `a.imgref` | 橘色可點小籤（▸），跳到該圖 | 自動（圖錨點＝placement 圖＋md 內嵌圖） |
| 流程圖（文字／箭頭交替） | `.flow .fs`／`.fa` | 淡橘步驟卡＋置中橘箭頭，末步紅卡 | 自動；**使用者指定保留之樣式，改動須 skill-update 並經使用者同意** |
| 連結 | `a.lnk`／`.refs` | 藍＋淡藍底線；參考資料卡＝網域 ↗＋灰路徑 | 自動（§8） |

- 術語上色的合併規則（`n2p_color`／`merge_terms`，程式）：TermMergeLaw 相鄰（只隔空白）標色詞併為一段、取首詞顏色；ModelNameLaw 模型全名整段同色＝品牌前綴（Gemini 4／Claude…）＋已登記詞＋版本號（Opus 5.5），版本後接單位（%、萬、次、tok）不算；某類含模型系列名 ⇒ 文中其他同族名（Fable、Hydrogen…）自動補進該類；路徑／指令片段（.gemini/、gemini-4-neon）不上色；「渲染器」等「詞＋器」整詞同色。
- 改 CSS 後 MUST 轉圖親看（PDF 字色程式讀不準）。

## 3. DataSchema（LLM 只寫這幾檔於 `{work}/`）

$$\text{時序}: \texttt{text.json}＋\texttt{typos.json}\;\text{屬 Step 1.5，writeback 後即歸檔至}\;\texttt{polish.r\{n\}/}（∵\;\text{回寫使行號位移，舊 key 會套錯行}）；\;\text{Build 只吃 placement／meta，placement 於定稿後才寫}；\;\text{資料檔一律以 Write／python 寫出}（∵\;\text{shell heredoc 未加引號會執行反引號}）；\;\textbf{不備份}\text{原始 md 進}\;\texttt{resources/}（∵\;\text{同名雙 md 會被當最新檔剪回而覆蓋潤稿；用字更動記 frontmatter}\;\texttt{typos\_fixed}）$$

```json
// text.json：key 與 targets.json 完全相同；值＝原文只插入標點與換行（targets 另帶 role、need∈{punct,breaks,paras,reflow}）
{"1": "請分析……如何？請使用……分析，感謝！", "5": "……。\n一、 標題：……？\n……"}
// placement.json：每張圖恰一筆；seg＝段序（0 起）放段尾附圖區；after_line＝原文行號，放該行之後
{"命盤/八字命盤 1.png": {"seg": 0}, "能量藍圖.png": {"after_line": 190, "caption": "能量藍圖"}}
// meta.json
{"title": "…", "subtitle": "Google AI 問答集", "tags": "子平八字 · 紫微斗數", "ai_label": "Google AI 回覆",
 "user_label": "我的提問", "rounds": {"1": "八字命盤：各年齡階段分析"}, "attach_titles": {"0": "隨提問上傳的八字命盤圖"},
 "keywords": {"類別名": ["詞1", "詞2"]}}
```

- `rounds`：每輪 ≤16 字，概括該輪提問主題；未給則取提問首個非空行前 18 字。
- `doc_rounds`（選填，DocRoundLaw）：`[輪號]`，該輪是「資料頁」不是提問——提問段不畫橘色泡泡與 Q 徽章、回覆段不畫 A 徽章，兩段都以 doc 卡片呈現（文字照常進 G1）；輪標膠囊顯示 `doc_round_label`（預設「資料」），後續各輪顯示序號扣掉資料頁數；全部輪皆資料頁 ⇒ 圖例不列「我的提問／AI 回覆」膠囊。未設時行為不變。
- `keywords`：≤4 類 × ≤40 詞，取本文件反覆出現的領域術語（任何主題通用）；與自動併入的 preset 合計取前 4 類，preset 優先 ⇒ 命理 preset 占滿時自訂詞不上色，需要自訂詞上色就填 `preset: "none"`。
- `preset`（PresetAuto）：**勿主動填**；build 機械判定原文命中 `presets/*.json` 詞數 ≥ `auto_min_distinct`（命理＝20 種）即併入，LLM 不裁定。只在誤判時填 `"none"`（強制關）或 preset 名（強制開）。判定結果寫入 `last_build.{profile}.json.presets`。
- 並列縮寫（ContractLaw）：同一類別內尾字相同的二字詞（`手相`／`面相`、`上庭`／`中庭`／`下庭`、`正財`／`偏財`）由 build 自動衍生 2–3 字頭的縮寫（`手面相`、`上中下庭`、`正偏財`），僅收原文實際出現者，整組上同色；不必寫進 `meta.keywords`。
- `compact_tables`（選填，CompactTableLaw，§16）：預設關，目前僅 fate-analysis 開。
- 圖例只顯示文中實際命中的術語類別；`[原文圖片代號]` 僅在原文含 `[image_*]` 時顯示。
- `ai_label`：依提問語句判定來源（「Google AI 問答集」→ `Google AI 回覆`）；不明 → `AI 回覆`。
- **md 內嵌圖**：獨立一行 `![圖說](<相對 md 的路徑>)` ⇒ 原地插圖（含 `.svg` 向量示意圖，原樣內嵌）；落在配圖目錄內者 G3 視同已落位，不必再寫 placement。
- **配圖目錄（note-io-laws L6）**：`resources/{stem}/`（與 PDF 同主幹、無 `.assets` 後綴），呼叫時以 `[images-dir]` 傳入；PairCheck 排在 Build 之後（∵ L6 豁免要求同主幹兄弟檔已存在）。

$$\text{AssetNameLaw}: \text{配圖檔名為裝置流水號（`^\d{6,}`、`IMG_\d+`、`DSC\d+`、`PXL_…`、`Screenshot_…`）⇒ 於 Gate 列「圖：改名 N 張」一併改，複製進配圖目錄時改語意名：命盤圖＝`八字命盤`（多張加「 1」「 2」）、照片＝`NN - 描述`（同既有命相分析資料夾）；來源原檔不動。他人命相問答之 stem＝`{yyMMdd}-{人名}命相分析`（note-from-google-ai PersonChartName）。}$$

## 4. PlacementLaw（圖片落點，依序判定，先中先用）

1. 檔名主幹（去序號）在某段被明確指涉的單一物件（如「能量宣告」樹 ↔ `能量藍圖`）→ `after_line`＝該物件末行。
2. 提問自述附圖（「這是我的照片」「我再補一張」「命盤如下」）→ 該提問段 `seg`。
3. 提問未說、但下一則 AI 回覆首次分析該類圖（「看到您上傳的手相照片」「這張面相圖」）→ 該 AI 回覆**前一則提問**段。
4. 八字／命盤圖且第一則回覆即解盤 → 第 1 則提問。
5. 仍無 → 首個語意最相關段，並在交付時列出「推定落點」。

`placement_guess` 僅為字面命中候選，**MUST 逐張複核**（反例：引用段出現「正臉」二字而誤配）。同類照片（面相 6 張／手相 6 張）MUST 放同一段，順序依檔名。

## 5. DispatchTemplate（`targets.chars > 3000` ⇒ `[sub, sonnet]`；否則 main 自做）

> 你是文字加工站。讀 `{work}/targets.json`，寫 `{work}/text.json`（key 完全相同）。鐵律：①不增刪改換任何字（錯字、口語、英文、數字、符號原樣）②只准插入 locale 標點集與換行，或把「漢字與漢字間的斷句空格」換成標點；漢字與英數之間的空格保留 ③反引號 `…` 內一字不動 ④need 含 breaks：在大標題（一、／第X部分）、無句號短小標題、• 與「1.」項目前換行，讓標題獨佔一行 ⑤need 只有 breaks 者不補標點 ⑥need 含 paras（提問段，含閒聊／分享長文）：依脈絡分段，話題／問題轉換處插換行，一個脈絡一段，勿逐句斷行；**換行只准落在句末標點（。？！……」）之後**——若該處語氣未完（原因並列「…所以比較保守，加上…」），就不切；若確是話題轉換，句末用「。」而非「，」 ⑦疑問句（含嗎／呢／哪／什麼／怎麼／為何／是否／多少／幾…之問句，或原文語氣為問）句末用「？」不用「。」 ⑧反引號引用前的引導語（其中／有關／關於／例如／像是…語氣未完、接續引用者）不加句末標點；引用後接續的句子照常補，但**收尾反引號後不得緊接標點**（引用在版面上是獨立框，標點會變成下一段開頭的孤字） ⑨標點一律用全形（半形由 build 之 CJKTypographyLaw 再保底轉換）⑩疑似錯字（如「供之於眾」→「公之於眾」）**不得**在 text.json 改字，另寫 `{work}/typos.json`：`[{"key","wrong","right","reason","tier"}]`（漢字間多餘空格亦列入，`wrong` 含空格；tier 依 note-import spec §6.5 TypoTierLaw），由 `n2p_typoauto` 裁定。⑪**逐句依語意判斷**，禁止以規則程式（regex／腳本）批次補標點（會補出「其中。」「這是哪三點。」）。⑫need 含 reflow（硬折行）：段首 key＝整段併好（中英數空格依 L7、補標點、依脈絡分段且每段 <300 字、只切句末），其後被併入的硬折行 key＝`null`；是否真為硬折逐段判斷。完成前自驗：`norm(原)==norm(新)`（`scripts/n2p_common.py:norm`）。只回報檔案路徑與逐 key OK 數，勿貼全文。

main 收件後 MUST 以 `n2p_verify.py` 重驗（產物制，勿信轉述）。

## 6. Gates（`n2p_verify.py`，exit 1 ⇒ 修資料檔重建，≤3 輪）

| 閘 | 判定 | 典型失敗修法 |
|---|---|---|
| G1 原文一致 | 各段 `norm(locale(原文))`＝`norm(成品段文字)`；單元級同；Mermaid／公式改驗渲染（§13） | 修 text.json 該 key；breaks 把行中 `----`／`[n] [url]` 切成獨行 ⇒ 減號接回前行、參考尾段還原原文單行 |
| G2 標點覆蓋 | targets 全數加工；need=punct 者無「漢字␣漢字」殘留且含標點；分段不切在逗號後；無「嗎。」；引導語後不接句號再接引用（`--data` 於 Build 前先驗） | 補 key／補標點／改「？」／刪引導語句號 |
| G3 圖片覆蓋 | 圖檔全有落點、HTML 全有 `data-img`、PDF 內嵌數 ≥ 圖數；同一圖在成品出現次數 > md 原文內嵌次數（至少 1）＝重複放置，敗 | 補 placement／刪重複落點 |
| G4 無縮版 | layout 無溢出元素 ∧ 封面 h1＝基準字級 ∧ 字級下限（ReadFloorLaw；handout ＜11pt 即敗）∧ 無圖高超框（`fig_over`）∧ 無近空白頁（ShortPageLaw，§16） | 溢出元素多為長網址／寬表格／示意圖 → 查 layout.{profile}.json；「示意圖內小字」只提示，要放大＝改圖 |
| G5 字形一致 | 成品文字經 locale 轉換後零變動 | 檢查 opencc 與 locale.json |

verify 另印提示（不擋）：「半標色數值組」⇒ 補 `n2p_build` 的 time／money 前綴（屬 SkillLoop）；「👁 SpotView 必看」⇒ §13。

## 7. Pitfalls（執行者要動手者；其餘踩坑已內建於程式，症狀→對策在案例帳，改程式前先查，免得改回舊症狀）

| 坑 | 對策 |
|---|---|
| 缺 emoji 字型（💡📸❌ 變方框） | `fc-list \| grep -i "Noto Color Emoji"` 無 → 下載 `github.com/google/fonts/raw/main/ofl/notocoloremoji/NotoColorEmoji-Regular.ttf` 至 `~/.local/share/fonts/` 並 `fc-cache -f` |
| build 報缺 `mermaid.min.js`／`mathjax-tex-svg.js` | §13 的兩條「前置」 |
| 貼上時被壓平成一行的 ASCII 圖／條列（StructureDefectLaw） | references md 保持逐字；只在 PDF 工作副本依同源原檔結構補換行，斷言 `去空白後逐字相等`。使用者授權改寫時 ⇒ 改為 `resources/{stem}/*.svg` 向量示意圖，md 以 `![…](<…svg>)` 內嵌 |
| 貼上時表頭漏 tab（欄名擠成一格）或首欄名與內文黏在一起 | 欄數由 `norm_table` 以資料列眾數定（RaggedTableLaw，程式）；資料本身的漏 tab 屬結構缺陷，使用者授權改寫時直接補進 md |
| 原文圖片代號 `[image_xxx.png]`／`（Image 7）` 對不到實際圖 | 使用者授權時 md 改為 `[01 - 正臉](<../resources/{stem}/01 - 正臉.jpeg>)`（跳圖小籤）；`Image N` 依各輪上傳順序對位（例：12 張＝甲組 1–6、乙組 7–12） |
| 星號指令（如 `` `*#06#` ``）被吞成斜體／粗體 | md 端以反引號包住 |
| 重出後封面標題變整句長提問、目錄只剩「第 N 輪」 | meta 遺失：從 .ai-core git 歷史取回舊 `n2p.meta` 放進 work/meta.json 再 `--rev`；封面與目錄版面不動 |
| 內嵌 SVG 示意圖內文字過小 | 改圖本身 |

## 8. DisplayView 律（build 與 G1 共用 `n2p_common.view`，零 LLM）

$$\text{view}(\text{行}) = \begin{cases} \varnothing & \text{RULE} \vee \text{EMPTY\_BULLET} \vee \text{IMGEMBED（獨立行 md 內嵌圖，build 渲染為圖）} \\ \text{圖名} & \texttt{[圖名](<resources/…>)}\;\text{IMGLINK} \to \texttt{a.imgref}\;\text{小籤（跳到該圖）} \\ n\;\text{label} & \texttt{[n] [標題](url)} \to \texttt{.refs}\;\text{參考資料卡（網域＋路徑，整列可點）} \\ \text{label} & \texttt{[標題](url)} \to \texttt{a.lnk}（藍＋底線） \\ \text{刪} & \texttt{[1, 2]} \to \text{同段有 ref} ? \;\texttt{sup.cite}\text{ 可點上標} : \text{不顯示} \end{cases}$$

- `label`＝標題本身；標題是網址 → 精簡網域（去 `https://www.`）。
- **LinkAnchorLaw**（`anchor_urls`，在 `split_display` 內）：裸網址不外露 ⇒ ① 緊鄰《》「」【】括號標題 → 括號內文字＝連結；② 否則其前一子句（上一個 。！？；， 起）＝連結；網址與其前引導符（》：→ 空白）隱藏；③ 網址前無文字（獨立成行）→ 原樣 `.url`；行內碼與既有 `[標題](url)` 不動。
- **QuotedUrlLaw**：網址前緊貼開引號（`"`／`＂`／「／『／（）＝網址本身是提問主體 ⇒ 不掛到前文、原樣顯示 `.url`；`BARE_URL` 不吃 `"`／`＂`。
- **NumLinkLaw**（`NUMLINK`）：`[n] (url)`（編號與括號間有空白）⇒ `[n]` 本身＝可點連結、網址隱藏。
- **GroundCiteLaw／InputCiteLaw**（`n2p_common.GCITE`）：`[cite: N]`／`[0.1.32, 0.1.33, cite: N]`（附件定位碼）與 `[Bazi Chart]`／`[Image Input]`／`[User Query]`／`[Current Time]`（引用使用者輸入）無可連對象 ⇒ 顯示層隱藏（連同前導空白）、md 原樣保留以利溯源；與 `[1, 2]`（同段有 ref 才轉上標）分屬兩條，不共用 CUR_REFS 判定（`cite: 1` 指附件而非參考第 1 筆）。
- **SourceBlockLaw**：網頁來源摘錄 ≠ 正文 ⇒ `.src` 虛線框＋「參考來源（網頁摘錄，非 AI 正文）」標頭（`.src-t`，G1 移除）。新格式＝callout `> [!source] 參考來源`＋`> - 站名｜[標題](url)`＋`>   摘要`（標頭行 view＝∅）；舊格式（AI 段連續「- 站名」＋縮排續行，且至少一卡站名重現於續行或摘要以 …… 結尾）由 `source_group` 辨識，同一渲染。卡片連結：標題連結 ≻ 摘要內網址（改掛標題，無標題則掛站名膠囊）。
- **AttachMissLaw**：提問段的附件移除提示（三種格式，SSOT＝`n2p_attachmiss.py`）⇒ `.att-miss` 灰虛線框，標籤「📎 附件未擷取」由 CSS `::before` 加（原文一字不動，G1 不受影響）；灰框只留給「使用者不提供」的輪（`attach_declined`，AttachAskLaw）。
- **CheckboxLaw**：條列項（`- `／`* `／`•`／`1. `）首的 `[x]`／`[ ]` 與表格儲存格首的 `[ ]` ⇒ CSS 勾選框 `span.cb`（`.on`＝已勾，無字元），`view` 同步剝除符號（`CB_ITEM`／`CB_CELL`）；一般段落開頭的 `[ ]` 不屬白名單，原樣顯示。手機卡片表格首欄全為勾選框（待辦表）⇒ 卡片標題＝勾選框＋第二欄。勾選項不判 h3。handout 同語法、深藍灰框。
- `split_display`（build／view／refs_of 同源）先拆行：行中 `----` → 移除不渲染（獨立一行仍為分隔線）；行中 `[n] [標題](url)` 逐筆 → 參考清單行（併入 `.refs` 卡，`[3, 4, 6]` 轉可點上標）；`<br>` → 換行；`> ` 引用符號與 `- ` 條列符號不屬原文字（QUOTE／DASH_BULLET，渲染為引用框／•）；md 表格分隔列（`TBL_SEP`，如 `|----------|------|`）原樣放行（TableSepLaw）。
- 圍欄分型 `fence_kind`：語言標記或英數為主 → `pre.code` 原樣；含 `【`／tab 樹 → chart；中文散文（含長句或 md 標記）→ 引用框內照樣式渲染（role=user 者同本文補標點／分段）；```` ```mermaid ````／```` ```math ```` → SVG（§13）；`event-card` → §17。md 教學請標 ```` ```md ```` 以保留純文本。
- G1 以同一 `view` 取原文、移除 `.refs-t`／`.rp`／`sup.cite` 後比對 ⇒ 隱藏範圍被機械鎖定在本節所列各類。

## 9. DirectionLaw

$$\texttt{note-to-pdf} \Rightarrow \text{resource}\;\text{忠於}\;\text{md}（TextLaw \wedge DisplayView\;G1）；\;\texttt{note-from-pdf} \Rightarrow \text{md}\;\text{忠於}\;\text{resource}；\;\textbf{SameNameLaw}(\text{references/\{stem\}.md} \leftrightarrow \text{resources/\{stem\}.*})\;\text{兩者共用}；\;\text{故 note-to-pdf 不做「resource 映射後維持原文架構內容律」，也不以 PDF 回頭校對原文}$$

## 10. DisplayViewIterationLaw（白名單迭代律）

$$\text{DisplayView} = \text{白名單}（\S8，\text{以}\;\texttt{n2p\_common.view\_one}\;\text{為準}）；\;\text{未覆蓋之新格式} \to \text{原樣顯示}（\text{醜但不漏字}，\textbf{NOT}\;\text{吞字}）；\;\text{新增規則} = \text{改}\;\texttt{n2p\_common.view()}\;\text{一處}（\text{build 與 G1 同步生效}） \to \text{對}\;\texttt{\~/.ai-core/personas/fos/ledgers/note-to-pdf-samples.yaml}\;\text{全量回歸}（\texttt{n2p\_verify.py --regress}\;\text{或手動逐檔重跑}\;\text{Step 3-4}）$$

- 樣本清單（values.paths）存於 skill 目錄之外，僅路徑不含內容——避免私人文件混入公開 skill；新增樣本＝直接在該檔案加一行。
- `--regress` 只重跑零 LLM 的 build+verify（沿用各檔 work 內的 manifest／placement／meta；md 已潤稿則不需 text.json）；work 隨 job 清除者自動重掃；**回歸輸出落在 `{work}/regress.pdf`，不覆蓋容器內正式 PDF**。
- 程式改動另跑：`python3 -m pytest .claude/skills/note-to-pdf/scripts/tests -q`＋`n2p_common.py --selftest`＋`n2p_turnclean.py --selftest`。

## 11. QAGluePreflight（零 LLM）

$$（\text{mode}=\text{doc} \wedge \exists\;\text{早期問句行緊接答案行}）\vee（\exists\;\text{獨立行}\;\texttt{---} \wedge \text{首段（提問）出現 AI 回覆特徵：md 標題／參考清單}） \Rightarrow \text{Scan 印一行 WARN}（\texttt{n2p\_common.qa\_glue\_check}）；\;\text{只提示，}\textbf{MUST NOT}\;\text{改動來源 references md}；\;\text{如需修，僅在 PDF 工作副本}（\texttt{\{work\}}\;\text{下的 md 快照或分段輸入）補}\;\texttt{---}$$

## 12. 腳本旗標（SSOT＝各腳本 argparse；本表僅索引）

| 腳本 | 位置參數 | 旗標 |
|---|---|---|
| `n2p_scan.py` | `<md>` | `--images <dir>`、`--work <dir>`；stdout／manifest 含 `visual`（§13） |
| `n2p_verify.py` | `[work]` | `--template pocket\|handout\|brief`｜`--pc`（同 build）、`--data`（只驗 text.json，WriteBack 前必過）、`--regress`（§10）、`--mark`（五閘全過 ⇒ 寫 md frontmatter `n2p` 標記，§14） |
| `n2p_writeback.py` | `<work>` | `--defer-typos`（收斂輪）、`--dry-run`；另吃 `{work}/rewrites.approved.json`（`[{key,wrong,right,reason}]`，正式 Apply 才套，記 frontmatter `rewritten`，§13） |
| `n2p_typoscan.py` | `<work>` | `--dry-run`（只印候選不寫 typos.json） |
| `n2p_build.py` | `<work>` | `--template pocket\|handout\|brief`｜`--pc`、`--out <pdf>`、`--html-only`（只出 HTML 供除錯，不轉 PDF）、`--rev`（§14）；輸出 `out.{edition}.html`／`layout.{edition}.json` |
| `n2p_attach.py` | `<md>` | 無旗標＝列出附件移除輪、狀態與 `ask`（JSON；`warn`＝切輪錯位）；`--name K <檔名>…`（一輪多附件依出現序重複給）；`--name-auto K\|all`（新格式提示：檔名＋「無法使用檔案」兩行 ⇒ 換「📎 附件：檔名」，記 `attach_names: {K: [檔名…]}`）；`--merge K <file>...`（新格式只替換同檔名那一對）；`--mark-merged K`（原文已手動併入過 ⇒ 只補刪提示）；`--decline K\|all`；`--no-notice`（分享頁沒留移除提示的輪也可併入，插在提問最前、留痕）；`--dry-run` |
| `n2p_linkonly.py` | `<md>` | `--dry-run`（只印命中輪號不寫檔；判定見 note-from-google-ai spec §2） |
| `n2p_backfill.py` | `[root ...]`（預設 `~/.ai-core/notes`） | `--write`（補標記；預設 dry-run）、`--list-marked`（列批次重生清單） |

- `--merge` 的內建處理（程式）：併入 md 的 `---`→`***`（SepGuardLaw，免被當分段）、相對圖片路徑改寫到目標 md 目錄（AssetRebaseLaw；`n2p_attach.merge_text`）；md 在 `references/` 時圖檔先歸 `resources/{sub}/{stem}/` 再連結（inbox 來源 mv，其餘 cp；note-import MdAssetCarryLaw）；原提示文字留在 frontmatter `attach_merged[].notice` 供溯源。
- 空提問輪＝佔位「〔提問僅含附件，未擷取〕」，視同移除提示；切輪不略過空段（EmptySegLaw）。

## 13. 圖表與公式（VisualRewriteLaw／DiagramLaw／MathLaw／InlineMathLaw／SpotViewLaw）

$$\text{VisualRewriteLaw}: \text{比例字型的 PDF 裡，凡靠等寬字或空白對齊的版面必亂} \Rightarrow \texttt{n2p\_common.visual\_candidates}\;\text{列候選（}\texttt{manifest.visual}\text{）}；\;\text{候選}\neq\text{必改（例：兩行箭頭鏈可保留），但}\textbf{每筆都要表態}；\;\text{改寫屬 md 異動}（\text{note-io-laws L8 RewriteLaw，不另存後綴檔}），\text{標籤與字不得改}；\;\text{留痕＝frontmatter}\;\texttt{rewritten: "\{date\} \{reason\} ×N"}，\text{不混入}\;\texttt{typos\_fixed}$$

| kind | 判定（圍欄／`$$` 塊／表格列／標題／4 空白縮排碼塊除外） | 建議改寫 |
|---|---|---|
| `ascii` | 連續非空行中 ≥2 行含框線字或長箭頭（`───>`、`│└┘`），含縮排較深的樹狀分支；單行箭頭鏈可讀不列 | ```` ```mermaid ````（DiagramLaw） |
| `aligned` | ≤6 行短塊、非條列且 ≥4 漢字的行有 ≥2 處 ≥3 空白欄距 | md 表格，一列一實體，字不變（四柱＝「柱｜宮位角色」兩欄四列＋空表頭） |
| `formula` | ≤60 字獨立行，含「=」＋希臘字母／°−×÷√＋下標／`\|x\|/`／次方 | ```` ```math ```` 或獨立行 `$$…$$`（如 `\|λ_birth−λ_node\|/3°` → 分式） |
| `formula-inline` | 句中不含漢字的片段 ∧ 去 mod／sin 等函數名後無 ≥2 連續英文字母 ∧ 有單字母變數 ∧（≡±√∑∫∞∂∇ ∨ 關係符號＋運算子／上下標）；行內碼、網址、ASCII 箭頭、已有 `$` 之行不列（`n2p_common.inline_formulas`，寧漏不誤） | 行內 `$…$`，如 `X±5≡Y（mod10）` → `$X \pm 5 \equiv Y \pmod{10}$` |

- 欄＝四柱、列＝屬性的寬表在 pocket 會讓柱名擠在表頭 ⇒ 轉置成一柱一列＋空表頭 `|  |  |`（字不變；空表頭不畫摘要列／欄標）。

$$\text{DiagramLaw}: \text{ASCII 流程圖} \to \texttt{```mermaid}（\text{節點文字逐字＝原 ASCII 方框內文，括號說明以 <br/> 併入同節點}） \to \text{build 於 Chromium 以 mermaid.js 渲染 SVG} \to \text{G1 驗每個標籤皆出現在渲染圖}\wedge\texttt{pre.mermaid}\;\text{內有}\;\texttt{svg}；\;\text{手機版一律}\;\texttt{flowchart TD}；\;\text{並列多組流程用}\;\texttt{subgraph}\;\text{並以}\;\texttt{A \~{}\~{}\~{} B}\;\text{隱形連線上下堆疊}（∵\;\text{並排會縮到 7pt}）；\;\texttt{pre.mermaid}\;\text{不跨頁、}\texttt{svg}\;\text{最大高 160 mm；間距／字型／色在}\;\texttt{MERMAID\_TAG}（\text{StyleLock}）；\;∵\;\text{Mermaid 是 md 生態事實標準、可 diff、向量隨版寬縮放}$$

- Mermaid 可讀性：① 規則／關係型圖（距離、強弱、生剋）不畫成流程鏈，改以主體居中、向外分支，並用線型編碼語意（粗雙箭頭 `<==>`＝強／並鄰，虛線 `-.->`＝弱／衰減），數值寫在連線標籤；② 同層分岔 ≥3 支時標籤以 `<br/>` 拆兩行，否則圖內字縮到 6–7pt；③ G4「示意圖內小字」提示 <8pt 視為需改圖。
- 前置：`~/.local/share/note-to-pdf/mermaid.min.js`；缺 ⇒ `npm pack mermaid@11` → 取 `package/dist/mermaid.min.js` 放該路徑（機器前置，不入 repo）。

$$\text{MathLaw／InlineMathLaw}: \text{公式} \in \{\texttt{\$…\$}（\text{行內}）,\;\texttt{\$\$…\$\$}（\text{獨立一行}）,\;\texttt{```math}（\text{多行}）\} \to \text{MathJax 3 SVG（離線、字級隨本文）}；\;\text{行內式}＝\text{pandoc 規則}\wedge\text{內容含 TeX 記號}（\backslash\text{指令}\mid\texttt{\^{}}\mid\texttt{\_}\mid\{\}）\wedge \neg\,\text{shell}（\texttt{\$\{…\}}\mid\texttt{\$(…)}\mid\texttt{"\$x"}）\wedge\neg\,\text{行內碼}\Rightarrow\text{金額／shell 變數不誤判}；\;\text{G1 不比 TeX 原始碼，改驗每段式數＝原文式數}\wedge\text{每式有 svg}；\;\text{下標英文用}\;\texttt{\backslash mathrm\{\}}（∵\;\texttt{\backslash text\{\}}\;\text{會成 7.8pt 文字層而敗 G4}）；\;\texttt{\backslash text\{中文\}}\;\text{用本文字型}$$

- 前置：`~/.local/share/note-to-pdf/mathjax-tex-svg.js`＝`npm pack mathjax@3` 之 `es5/tex-svg.js`。md 寫法維持 KaTeX 相容子集（`\pm`、`\equiv`、`\pmod{}`、`\frac{}{}`、`_{}`、`^{}`），日後換引擎不必改 md；不另裝 KaTeX（HTML 輸出，字型缺失即方框；MathJax 把字形畫成路徑、無文字層，不受字型影響，G4 也掃不到）。
- 同源（程式）：`n2p_common.math_spans／math_shield／math_unshield`——build 與 writeback 先遮蔽行內式再過 cjk_typo／上色／粗體；`span.math-i` 不折行。

$$\text{SpotViewLaw}: \texttt{n2p\_verify}\;\text{印「👁 SpotView 必看」＝每張 Mermaid、每個展示式與行內式所在頁、每筆未改寫 visual 候選的頁碼}；\;\text{SpotView 必看}=\text{全部列出頁}\cup\text{表格改寫頁}\cup\{\text{封面},\text{首張附圖頁},\text{最長 AI 回覆頁}\}$$

## 14. RevLaw

$$\text{Mark}: \texttt{n2p\_verify --mark}（\text{五閘全過才寫}）\to \text{md frontmatter}\;\texttt{n2p: \{by, profiles\{pocket|handout: \{ver, pdf, built\}\}, images\_dir, meta, placement\}}（\text{單行 JSON＝YAML flow}）；\;\text{MetaCarryLaw}: \text{scan 把標記的}\;\{meta,placement,images\_dir\}\;\text{逐鍵補進 work（work 既有非空值優先）}；\;\texttt{--mark}\;\text{寫回亦逐鍵合併（新值空者沿用舊值）}\Rightarrow\text{迭代不需保留}\;\texttt{\{work\}}$$

$$\text{Rev}: \texttt{n2p\_build --rev} \Rightarrow \begin{cases} \exists\,\texttt{x（講義版）.pdf}（\text{未版本}） & \to \text{本次}\;\texttt{x（講義版）\_v\{max+1\}.pdf}；\text{建置成功後原檔} \to \texttt{x（講義版）\_v1.pdf}（\text{失敗不動原檔}） \\ \exists\,\texttt{x（講義版）\_vN.pdf} & \to \texttt{x（講義版）\_v\{N+1\}.pdf}（\text{最大號＝最新，舊版恆保留}） \end{cases}；\;\text{同版型的舊標籤或另一語系標籤未版本檔亦視為原檔併入版次鏈}（\text{英數 stem 的舊}\;\texttt{x（手機筆記版）.pdf}、\text{中文 stem 的}\;\texttt{x (pocket).pdf} \Rightarrow \text{改名}\;\texttt{x (pocket)\_v1.pdf}）；\;\text{PairCheck 認各標籤與}\;\texttt{\_vN}\;\text{之孿生＝}\texttt{x.md}$$

$$\text{RegenAll}（\text{全部回溯}）: \texttt{n2p\_backfill.py}（\text{dry-run；以封面簽名句「原文逐字保留，僅補標點符號與段落換行」辨識既有成品，零 LLM}）\to \text{使用者確認清單} \to \texttt{--write}（\text{補標記，meta 由封面／目錄回收：title／subtitle／tags／rounds，}\texttt{meta\_recovered: true}；\text{小標排除「第 N 輪」／頁碼／徽章}） \to \texttt{--list-marked} \to \forall\,md: \text{Scan} \to \text{meta＝n2p.meta（缺 keywords ⇒ preset 自動或 DataFill 補）} \to \text{Build --rev} \to \text{Gates} \to \texttt{--mark}$$

$$\text{ExtRevNameLaw}: \text{任一既有 PDF（含非 n2p 產物：外部匯入、黃刪綠增修訂版、寄出件）出修訂版} \Rightarrow \text{新檔＝原檔 stem＋}\texttt{\_v\{max+1\}}，\text{原檔（未版本）補}\;\texttt{\_v1}（\text{配套頁面截圖目錄同步加後綴}）；\;\textbf{禁}\text{另取新名或加說明尾綴（「更正版」「新版」）}；\;\text{原檔名含版型標籤（「（手機筆記版）」「（電腦講義版）」）} \Rightarrow \text{標籤保留，}\texttt{\_v\{n\}}\text{ 接在標籤後，兩版各自計號}；\;\text{改名前 grep 引用並同步改連結}；\;\text{已寄出之 v1 不另放桌面副本}$$

- 重生前 md 若被改過（新版 Polish 規則），照常走 Step 1.5；`targets=∅` 才直接 Build。

## 15. Iterate 分類（IterateLaw＝SKILL R₇）

$$\text{Classify}: \text{回饋} \to \begin{cases} \text{落點／圖位} & \to \texttt{placement.json}（\S4） \\ \text{小標／關鍵字／標題} & \to \texttt{meta.json}（\S3） \\ \text{錯字／標點／分段} & \to \text{md 正文}（\texttt{n2p\_writeback}，\text{ApplyHitLaw 照舊}） \\ \text{頁碼 padding／邊界／字級／配色} & \to \text{StyleLock} \Rightarrow \text{SkillLoop}（\S16\;\text{SplitBoxLaw 為既有調校點}） \end{cases}$$

- 五閘敗 ⇒ 修資料檔 ≤3 輪，同 Step 4。
- 同輪多則回饋合併為一次重建，不一則一建；回饋模糊（不知指哪頁）先以頁碼截圖回問一次，不猜。

## 16. 版面律（程式判定；內容框高 pocket 172 mm／handout 249 mm，SSOT＝`EDITION_PAGE`，須與 CSS @page 同改）

| 律 | 版型 | 判準 ⇒ 版面 | 實作 |
|---|---|---|---|
| PageBreakLaw | 兩版 | 程式碼框（`pre.code`／`pre.ascii`）與真表格 `table.tbl`：高 ≤ 內容框 ⇒ `.fit` 整塊不拆、移下頁；超過 ⇒ `.long` 才可拆（表頭重複、表頭＋前 2 列同頁、末 2 列不孤立；程式碼前 2 行、末 2 行不孤立、單行不拆）；前導語（p／引用框／條列）`break-after: avoid`；標題本身不跨頁拆開；卡片表頭摘要列不與卡片分頁；圖 `max-height` ≤ 220mm；統計寫入 `layout.{edition}.json` | build 量高 |
| FigFitLaw | pocket | `figure img` max-height 156mm＋`object-fit: contain`（內容框扣標題與圖說，長圖與標題同頁） | CSS＋G4 `fig_over` |
| FigCenterLaw | 兩版 | `.gallery` flex 置中：單張直式圖、末列不足欄數都置中；pocket 半欄、handout 三欄、`figure.wide` 整寬 | CSS |
| SoloFigLaw | 兩版 | md 獨立一行內嵌單圖且寬 ≥ 0.9 高（近方形圖表／截圖）⇒ 整寬；直式照片（寬 < 0.9 高）半欄 | `figure(solo=True)` |
| ShortPageLaw | 兩版 | 第 2 頁起無圖且去頁碼後 ≤15 字＝近空白頁，G4 敗；其文字恰為一個完整非標題 md 行（收尾短句、整張短卡）⇒ 不擋，只擋標題獨佔與殘句／殘卡落頁 | `n2p_verify.whole_block` |
| WidowFixLaw／FigCapLaw | 兩版 | 出檔後自查：殘句頁 ⇒ 該段 `break-inside: avoid`；頁首＝某圖說 ⇒ 該圖縮高「圖說高＋10px」；重出 ≤2 次（印「↻」）；單圖附件 `.att` 整塊不拆（∵ Chromium 在卡片內不守 `widows`、會切開 `figcaption`） | `n2p_layout.print_fixed` |
| SplitBoxLaw | pocket | `.user .bubble` 跨頁 ⇒ `box-decoration-break: clone` 補切口邊框／圓角／內距；下邊界 13mm＋頁碼 `position:relative; top:0.6mm` ⇒ 頁碼垂直置中於框底與紙底；頁碼不縮字（10.5pt） | CSS＋footer_template |
| PunctTrimLaw | 兩版 | `text-spacing-trim: space-all`（全形標點不擠壓；∵ Chromium 斷行按未擠壓寬度算，行尾會溢出觸發 G4） | CSS |
| TableWrapLaw | handout | `.tbl td code { overflow-wrap: anywhere }`，只放寬 code（整格放寬會硬切英文詞） | CSS |
| ShortColLaw | 真表格 | 整欄皆 ≤8 字無空白（年份／編號）⇒ `td.nw` 不折行、欄寬貼內容 | `render_table` |
| TableSplitLaw | 兩版 | 表內再遇分隔列＝上一列為新表表頭 ⇒ 拆成兩張 | `n2p_table` |
| 表格換形 | pocket | ≤2 欄真表格；≥3 欄 → 每列一張卡片（首欄＝卡片標題，其餘欄名在上、內文在下；∵ PDF 不能橫向捲動）；handout 都用真表格 | `render_table` |
| WideTableStackLaw | pocket | 兩欄表，兩欄平均顯示寬（全形＝1、半形＝0.5，去粗體／行內碼／連結網址）較小者 ≥8 且較大者 ≥20 ⇒ 逐列堆疊卡片；短鍵欄或兩欄都短 ⇒ 維持真表格 | `stack_wide`（`STACK_MIN／STACK_MAX`） |
| MatrixFitLaw | pocket | ≥3 欄且全部儲存格 ≤8 字：`compact_ok` 過 ⇒ 緊湊真表格（免 meta）≻ 轉置後 ≤2 欄或 `compact_ok` 過 ⇒ 轉置表 `.tbl.tr` ≻ 卡片；轉置表於 G1 前以 `untranspose` 轉回原列序，逐格仍須一字不差（TransposeG1Law） | `n2p_build.render_table`、`n2p_layout.matrix_fit` |
| CompactTableLaw | pocket | meta `compact_tables` 開啟 ∧ 3–5 欄 ∧ `compact_ok`（以手機寬約 25 全形字模擬折行：每列 ≤5 行且欄寬 ≥2.5 字）⇒ 真表格 `.tbl.cmp`（10.5pt）；否則回卡片 | `compact_ok` |
| TokenArrayLaw | 兩版 | 整行＝≥3 個 1–2 字漢字詞以空格隔開（「時 日 月 年」）⇒ 資料列：不補標點、不當多餘空格；連續 ≥2 行 ⇒ `table.tbl.grid` 對齊格 | `n2p_common.token_array` |
| MultiLineQuoteLaw | 兩版 | 使用者以反引號圈起的跨行引用，引用內不要求標點 | `n2p_common.quote_mask` |
| AsciiFitLaw | 兩版 | ≥2 行框線／長箭頭 ∧ 二維版面（直線字元，或 ≥2 行縮排）⇒ `pre.ascii.fitw` 整塊等寬不折行，量寬後等比縮字（下限 6pt），比照圖內字不受 ReadFloor；逐行「A ──► B」箭頭句不列 | `n2p_common.ascii_blocks` |
| CodeWrapLaw | 兩版 | 逐行 `.ln`（span 間不夾換行，否則多出空行）；空白處先折（`overflow-wrap: anywhere`，不用 `break-all`）；續行縮排 1.5em；**已知限制**：pocket 無空白長參數（如 `--labels=a,b,c`）仍硬切，要照抄指令請改出 handout | CSS |
| OrderedListLaw | 兩版 | `N. ` 行 → h3 僅當不縮排 ∧ 非緊湊條列（與同層 `N. ` 行緊鄰，中間無空行、只隔空白縮排子條列）∧ 短句無句號；否則 `.li.num.d{depth}`（懸掛縮排）；Google AI「1. 小標」＋說明段／tab•子項仍為 h3 | `num_run` |

## 17. EventCardLaw（只認 `event-card` 語言標記，其他文件不受影響）

$$\texttt{```event-card} \to \texttt{fence\_kind}=\text{card} \to \texttt{render\_cards}：\text{空行分隔多張} \wedge \text{第 1 行}「\text{時間｜年紀｜地點」}\to \text{膠囊}(\text{時間}+\text{年紀}) \oplus \text{地點標} \wedge \text{第 2 行}=\text{標題} \wedge \text{其後}「\text{經過｜當時｜感受｜狀況｜盤上｜備註：}…」\to \text{徽章列}$$

  ````
  ```event-card
  2011-07｜實歲 23｜台南市新市區
  進入科學園區電子廠當品管工程師
  經過：輪三班、常被主管退件。
  當時：很累，但不想讓家裡擔心。
  盤上：八字 癸丑運・辛卯年（七殺）、紫微大限在夫妻宮；第 2 輪細講。
  ```
  ````
- 「年份未填」「地點未填」的膠囊／地點標改灰底橘色虛線（提醒補件，不是錯誤）；年紀欄可空（`2011-07｜｜台南市`）。
- 「盤上：」行內的「第 N 輪」轉成跳到該輪標題的連結（N＝顯示序號；DocRoundLaw 有資料頁時自動換算錨點）。
- G1：首行語言標記 `event-card` 不顯示、不進逐字序列；其餘每行照 `view()` 逐字比對（「｜」「：」本屬 G1 正規化剝除字元）。卡片不跨頁。
- 樣式：pocket＝紫色膠囊＋左色條卡片（`style-pocket.css` `.evc*`）；handout＝素色框線（`style-handout.css` `.evc*`）。

## 18. 匯入清理與錯字（程式判準）

| 律 | 判準 ⇒ 動作 | 實作 |
|---|---|---|
| DupOrdinalLaw | 圍欄外行首同號重複 `N. N. ` ⇒ 收成 `N. `（md 實改） | `n2p_dupord` |
| LinkOnlyTurnLaw | 某輪 AI 只回網址／搜尋結果（如「N 個網站」「熱門網路搜尋結果」＋站名·網址條目，無正文）⇒ 提問與回覆整組刪；frontmatter turns／turn_times 同步，`link_only_removed` 留痕 | `n2p_linkonly` |
| TurnCleanLaw | 只處理 aimode-turns。AI 段＝Google 拒答／〔AI 回覆未載入〕（≤200 字）：提問只是催促（繼續／請回覆 不要不回覆）⇒ 整輪刪；提問有實質內容 ⇒ 保留，後續催促輪答了就接那個回答，否則 AI 段＝〔Google AI 未回答此輪〕；未答又改寫重問（相似度 ≥0.8）只留最新措辭；與前輪逐字相同 ⇒ 刪；留痕 `turn_clean`。`--merge OUT a.md b.md …` 依序合併多網址（`merged_sources` 留痕）後同樣清理 | `n2p_turnclean` |
| MdBlockTurnLaw | 提問正規化後只是請轉 md block／markdown 區塊 ⇒ 整輪刪，留痕 `md_block_removed`；帶其他要求不刪；主修在抓取端（note-from-google-ai run.py），此處兜底：請求段連同其後被回答內 `---` 切出的碎片刪到下一個真正提問 | `n2p_turnclean` |
| FileLabelLaw | AI 段首「「檔案無法使用」的 AI 模式回覆」是 Google 頁面標籤 ⇒ 刪；該輪提問空白 ⇒ 寫「📎 附件：（這一輪只上傳檔案，沒有打字）」，留痕 `file_label_removed` | `n2p_turnclean` |
| InlineJoinLaw | 前行以空白／開括號結尾 ∧ 短行 ∧ 下一行以 CJK／全形標點／`**` 接續 ⇒ 接回同一行（aimode 存檔時由 turnclean 單檔模式串跑，亦可回填） | `n2p_inlinejoin` |
| TripleQuoteLaw | 貼上原文的成對 `"""` 分隔符移除、其後內容另起一行 | `n2p_inlinejoin` |
| HardWrapLaw | 連續中文散文行（每行 8–60 字、漢字 ≥8、非結構行／縮排／符號開頭／tab 對齊）行數 ≥5 ∧ 行尾斷在字中 ≥60% ∧ 行寬中位 ≥15 ∧ 近等寬 ≥70% ∧ 行內有標點 ≥50% ⇒ 各行 need＝`reflow`＋WARN 行號區間；單一空行且前行句中斷＝頁界，不斷段；逐字稿說話者行（hh:mm）略過。屬候選，由 Polish 逐段判斷（寫法＝§5 ⑫） | `n2p_scan` |

$$\text{TypoAutoLaw}（\texttt{n2p\_typoauto}，\text{先中先決}）: \begin{cases}\text{DomainGuard}：\text{命理語境}\wedge\text{非詞典候選改動領域字（沖剋刑害破合祿＋干支）} & \to \text{保留} \\ \text{machine}（\texttt{n2p\_typoscan}\;\text{機械候選}）\vee\text{僅差空白} & \to \text{自動改} \\ \text{unsure} & \to \text{保留} \\ \text{ai}\wedge\text{原字在使用者提問段} & \to \text{自動改} \\ \text{ai}\wedge\text{只在 AI 回覆段} & \to \text{保留}（∵\;\text{Google 原文少有同音誤字}）\end{cases}；\;\text{命理語境}=\text{干支組}\geq 5\vee\text{八字術語}\geq 5$$

- 命理語境判定＝`n2p_typoscan.is_metaphysics`；`n2p_typoscan` 機械候選：簡體殘字（命理語境先查 `char_override`：冲→沖 非「衝」、冲動→衝動，再走 locale 轉換）／Big5 歧義詞表（不逐字轉：整篇 `s2t`／`s2twp` 對繁體原文大量誤報）／干支誤轉／**領域詞典** `scripts/typo-lexicon.json`（命理：三型→三刑、祿身→祿神、申害穿→申亥穿；通用：算名學、過的不好、chtagpt、沈合我、只能堵我）／AI 回覆段「漢字 空格 漢字」多餘空格（字陣不動；提問段空格＝停頓，交標點站）。
- 新增詞典條目必附 `scripts/tests/test_typo_auto.py` 真實字例。
