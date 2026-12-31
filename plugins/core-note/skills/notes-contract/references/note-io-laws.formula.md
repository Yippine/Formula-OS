# Note I/O Laws（note-from-*／note-to-*／note-import 共用 SSOT）

> 來源：排查統一＋ i58_r01 稽核。各 skill 只留一行 StrongRef＋自身 L2 宣告，不複製本文。

## L1 SameNameLaw（含子目錄）

> **通則 SSOT＝`ai-core-contract/references/entity-layout-law.formula.md` §8 C1 SameName**（stem 同名、`{sub}` 逐層同名、後綴白名單、改名兩側同步）。以下為 note 專屬補充。

$$\text{SuffixWhitelist}_{note}: \text{C1 白名單之外，舊成品}\;\texttt{（電腦版）}／\texttt{（專業版）}／\text{無標籤 pdf}\;\text{仍認（唯讀相容，不再產生）}$$

$$\text{OutputNameLaw}: \text{檔名} = \underbrace{\texttt{\{stem\}}}_{\text{含 ContentLabel}} \cdot \underbrace{\text{EditionLabel}?}_{\text{人讀標籤層}} \cdot \underbrace{(\texttt{\_v\{n\}} \mid \texttt{\_final})?}_{\text{機器迭代層}} \cdot \texttt{.ext}$$

$$\text{LabelForm}: \text{標籤層恆用括號}；\;\text{括號寬度隨 stem 語系}：\exists\,\text{CJK} \in stem \Rightarrow \texttt{（中文名）}\;\text{全形無空格}；\;\text{否則}\Rightarrow \texttt{␣(english)}\;\text{半形前置空格}；\;\textbf{禁}\;\text{標籤層用底線}（\texttt{\_}\;\text{專屬機器迭代層，見 RevLaw}）$$

$$\text{EditionLabel}: pocket \to \texttt{（手機筆記版）}\mid\texttt{␣(pocket)}；\;handout \to \texttt{（講義版）}\mid\texttt{␣(handout)}；\;\text{兩版恆帶標籤}（pdf\;\text{與 docx handout 變體共用}；\text{docx default 無標籤}）；\;\text{SSOT}=\texttt{n2p\_common.edition\_label}$$

$$\text{ContentLabel}: \text{md 內容層衍生}（\text{擴充版／摘要版…}）\to \text{寫進 md stem 本身}（\texttt{…手冊（擴充版）.md}）\Rightarrow \text{孿生 PDF／docx 自動同名}；\;\textbf{禁}\;\text{以}\;\texttt{v2}\;\text{表達衍生}（\text{與}\;\texttt{\_v\{n\}}\;\text{迭代混淆}）；\;\text{組合}=\text{逐層各帶一對括號，不合併}：\texttt{\{stem\}（擴充版）（講義版）\_v2.pdf}$$

$$\text{改名}: \text{同 C1；note 側入口}＝\text{note-import }\texttt{--rename}$$

## L2 LayoutFidelityLaw（忠於原文排版架構樣式）

> **通則 SSOT＝entity-layout-law §8 C4 Fidelity**；以下 Kind 分派、PDF mirror、SpliceException 為 note 專屬。

$$\text{Kind}(s) = \begin{cases} \text{mirror} & \text{轉格式不轉內容（note-import、note-to-pdf、note-from-\{pdf,docx,pptx,xlsx,html\} 之腳本層、note-from-youtube 之字幕孿生〔vtt/srt 逐字稿〕、note-from-image 之 AI-OCR 抽取層〔可見文字逐字＝孿生，\texttt{transcribed\_by: ai-ocr}〕）} \\ \text{transform} & \text{刻意重構（formula／mermaid／canvas／xmind／notebooklm／monologue 拆檔／note-to-markdown／note-to-zh／youtube 摘要／images caption 與描述〔digest〕／notion Database 模式）} \end{cases}$$

$$\text{mirror} \Rightarrow C_4\;\text{（保留結構；禁摘要／刪減／重排／截斷〔含列數上限、去重〕）}$$

$$\text{transform} \Rightarrow \text{L2 = N/A，但 SKILL.md 須一行宣告「本 skill 為 transform，原文另由 note-import 保全」}$$

$$\text{PDF mirror（混合路線）} = \underbrace{\text{文字層逐字}}_{\text{可見 span 一字不改；被圖片遮蔽（看不見）者不輸出、只留 sidecar occluded}} \oplus \underbrace{\text{OCR 抽取層}}_{\text{只補無文字層的圖片區；provenance 入 sidecar }\texttt{\{stem\}.ocr.json}} \oplus \underbrace{\text{看圖轉錄層}}_{\text{Route B 頁（整頁圖／以圖為主）＝note-from-pdf VisionPass，逐字、禁註解、禁改字}}；\;\text{OCR／VLM}\;\textbf{不得改寫}\;\text{文字層已有之字（PDF\_FIRST）}；\;\text{frontmatter}\;\texttt{transcribed\_by: note-from-pdf/hybrid}＋\texttt{ocr\_engines}＋\texttt{ocr\_pages}＋\texttt{ocr\_review\_count}＋\texttt{ocr\_sidecar}；\;\text{正文＝結構化 md（標題／清單／GFM 表，只加標記不改字）}；\;\text{每頁整頁圖}\to\texttt{resources/\{stem\}/p\{N\}.jpg}（L6）\;\text{置於可見頁標題「\#\# 第 N 頁」下，以 HTML}\;\texttt{<img src="原樣相對路徑">}\;\text{嵌入（∵ md 圖片語法在 MPE 會雙重編碼破圖）}；\;\text{短標籤只限「頁碼：」「圖片一：」「備註：」（屬排版標記，不算改字；「圖片N：」必配正上方裁圖，整頁圖頁不標）}$$

$$\text{PDF SpliceException}: \text{note-from-*「不寫孿生」之唯一例外}＝\texttt{note-from-pdf/scripts/twin\_splice.py}\;\text{於 VisionPass 後只換 Route B 頁正文；錨點行、頁標題、頁圖行不動；被換掉的暫置正文、片段雜湊、文字層補回與取代的 OCR 審閱項全入 sidecar}\;\texttt{pages[N].vision}；\;\text{SSOT}=\text{note-from-pdf SKILL Step 2.5}$$

## L3 DirectionLaw

$$\text{note-from-*}: \text{md 忠於 resource}；\;\text{note-to-*}: \text{resource 忠於 md}；\;\text{note-import}: \text{md 為來源之潤稿孿生（L8：字同來源，僅錯字表＋標點＋排版；md 來源無 resource）}$$

## L4 ContainerLaw

$$\text{容器旗標}\;\texttt{-t/-p/-n}\;\text{同}\;\texttt{flag-registry.md}；\;\text{落點}\;\texttt{\{C\}/\{resources,references\}/}，\;C \in \{tasks/x,\;projects/x,\;schedule/x,\;notes/\{domain\}\}；\;domain\;\text{走}\;\texttt{domain-resolve.formula.md}$$

$$\text{無旗標}=\text{ContainerInfer 預設鏈}（\text{SSOT}=\texttt{note-import}\text{ Step 2}：flag \succ \text{ACS 綁定（SESSION.md task／project）} \succ \text{CWD} \succ \text{NL} \succ \texttt{notes}（\text{DomainResolve}）；\text{上下文語境先於 notes}）；\;\text{適用}=\text{note-import}\cup\text{note-\{from,to\}-*}\cup\text{note CRUD（create／read／update／sort／link；archive 除外）}$$

$$\text{CRUD 分工}: \text{寫（create）}\to\text{單一落點，多候選併入既有 Gate（首位推薦＋理由），落 task 時登記 TASK.md }\texttt{references:}；\;\text{掃（read／update 定位／sort／link 候選）}\to\text{有旗標只掃 }\texttt{\{C\}/references/}，\text{無旗標}=\texttt{notes}\cup\text{本 ACS 綁定容器，輸出標來源容器}；\;\text{update 原地改寫不搬容器}$$

## L5 ImportGate（全部 note-{from,to}-* 開頭統一）

$$\text{Step 0 ImportGate}(arg) = \text{SourceLocate}(arg)\;[\texttt{note-import/scripts/ni_locate.py}] \to \begin{cases} \text{已歸檔（位於某容器 references/ 或 resources/）} & \to \text{跳過 import，直接用} \\ \text{未歸檔} & \to \texttt{note-import}（\text{同 }\texttt{-t/-p/-n}\text{，Gate 恆顯示）} \to \text{改用歸檔後的路徑} \\ \text{歧義／找不到} & \to \text{列候選或已搜位置，停下} \end{cases}$$

$$\text{SourceLocate 順序（note-import spec §1.1 SSOT）}: \text{明確路徑} \succ \text{目前目錄} \succ \text{已歸檔容器} \succ \texttt{notes/\_inbox/**}（\text{各來源收集箱}） \succ \text{報錯}；\;\text{只給檔名即可命中收集箱，ImportGate 不需 }\texttt{--inbox}（\texttt{--inbox}\text{ 只屬 note-read／note-sort 檢視篩選）}$$

$$\text{UrlSourceLaw}: \text{參數為網址之 note-from-\{來源\}}（\text{google-ai／gemini／zhihu／youtube／bilibili…}）\Rightarrow \text{ImportGate N/A}（\text{來源不是檔}）；\;\text{落點}=\begin{cases}\texttt{--path} & \to \text{原樣覆寫} \\ \exists\,\texttt{-t/-p/-n/-s} & \to \text{存入收集箱後自動 }\texttt{note-import}\text{ 到該容器（同一旗標原樣轉交，Gate 恆執行）} \\ \text{否則} & \to \texttt{.ai-core/\{entity\}/\_inbox/\{來源\}/}\end{cases}；\;\text{來源}=\text{skill 名 }\texttt{note-from-\{來源\}}\text{ 後綴（機械推得，零環境變數）}；\;entity \in \{\texttt{notes},\texttt{images},\texttt{videos},\texttt{audio}\}（\text{目前只有 notes 有來源；他實體 }\texttt{\_inbox/}\text{ 於第一支來源寫入時才建}）；\;\neg\texttt{--chain}（\text{落點旗標即歸檔意圖}）；\;\text{收集箱}=\text{SystemDir，非 domain}（\text{domain-resolve SystemDirLaw}）$$

$$\text{UrlDedupLaw}: \text{抓取前比對 frontmatter }\texttt{source\_url:}\;\text{於整個 }\texttt{.ai-core/notes/}（\texttt{\_inbox/}\cup\text{各 domain }\texttt{references/}\cup\texttt{archived/}）\Rightarrow \text{命中} \to \text{回報既有路徑、不重抓不重轉（exit 0）}（\texttt{--force}\text{ 才重抓）}；\;\text{比對前兩側同做 UrlNormLaw（}\texttt{fetch-laws.formula.md}\text{ §4）}；\;\text{SSOT}=\texttt{notes-contract/scripts/note\_inbox.py find\_by\_source\_url}$$

$$\text{下載型來源}（\text{google-drive：先下載實體檔}）\Rightarrow \text{下載後交}\;\texttt{note-import}（\text{非 md}\to\texttt{resources/}\;\text{原檔}＋\texttt{references/}\;\text{同名 md 孿生，L1}）$$

$$\text{產物落點}: \text{note-to-*} \to \text{產出檔（pdf／html／打包）}\in\texttt{resources/}，\;\text{改寫 md（formula／mermaid…）}\in\texttt{references/}\;\text{同 stem＋後綴}；\;\text{note-from-*} \to \text{逐字孿生已由 import 產生（images：AI-OCR 逐字層；youtube：逐字字幕），自身產物}\neq\text{孿生時寫}\;\texttt{\{stem\}.digest.md}（\text{後綴白名單}），=\text{孿生時不另寫}$$

$$\text{ImportFirst}: \text{任何 note-* 需要把外部檔收進系統時}，\text{一律調用}\;\texttt{note-import}，\textbf{禁}\;\text{以 note-create 代替}$$

## L6 AssetDirLaw

> **通則 SSOT＝entity-layout-law §8 C5 AssetDir**；以下為 note 專屬的豁免細則（notebooklm 打包、`*.assets/` 舊制）。

$$\text{附屬資產（原始照片、抽出的圖片、示意圖、notebooklm 打包）} \to \texttt{resources/\{stem\}/}（\text{與同層 resource／PDF 同主幹，無後綴}）；\;\text{PairCheck 豁免}=\{\text{與同層檔案同主幹且內容全為圖片（ASSET\_EXTS）＋系統垃圾檔之目錄；notebooklm 打包子目錄整棵視為附屬}\}\cup\{\texttt{*.assets/}\;\text{舊制，只認不產}\}（\text{不需 references 孿生、不建 md 主檔}）；\;\text{同主幹但含其他檔}\Rightarrow\text{不豁免＋Gate 警告}；\;\text{md 連圖}=`[圖名](<../resources/{stem}/圖名.jpeg>)`（\text{note-to-pdf 渲染為跳到該圖的可點小籤}）$$

## L7 CJKTypographyLaw

$$\text{CJKTypo}(s) = \underbrace{\text{半形}\{,\;;\;:\;?\;!\;(\,)\} \to \text{全形}}_{\text{中文語境；}1{,}000\text{／}10{:}30\text{／純英文除外}} \circ \underbrace{\text{全形標點兩側去空白}}_{（4\text{ 天）無需補空}} \circ \underbrace{\text{中文} \leftrightarrow \text{半形英數間補一空白}}_{14\text{天}\to 14\text{ 天}}；\;\text{保護區}=\{\text{行首 md 語法標記＋語法空格}(\texttt{\#}\,\text{標題}/\texttt{- * +}\,\text{列表}/\texttt{1.}\,\text{編號}/\texttt{>}\,\text{引用}),\;\text{網址},\;\texttt{](url)},\;\text{HTML 標籤},\;\text{行內碼（md 產出時）}\}$$

$$\text{實作 SSOT} = \texttt{notes-contract/scripts/cjk\_typo.py}（\text{零 LLM、決定性；}\texttt{--selftest}）；\;\text{Pareto}: \text{機械規則 0 token} \succ \text{LLM 逐字處理（不穩定、耗 token）}$$

$$\text{適用} = \begin{cases} \text{mirror 之輸出（PDF／HTML）} & \text{顯示層保底套用（md 尚未潤稿時也一致）} \\ \text{transform／note-from-* 之 AI 產出 md} & \text{寫檔前}\;\texttt{python3 cjk\_typo.py --code < out.md}\;\text{正規化（保護行內碼）} \\ \text{references md（note-import 歸檔）} & \text{屬 L8 Polish 一環} \end{cases}$$

$$\text{RelationSpacing}: \text{中文語境的關係符號}\;= \approx \neq \leq \geq\;\text{兩側各一空白}；\;\text{算式內}\;+\,-\,*\,/\;\text{不加（算式＝一個半形詞）}；\;\text{緊鄰全形標點者不動}$$

$$\text{邊角}: \text{非千分位的逗號}\to\text{全形}；\;\texttt{...}／。。。\to\text{「……」}；\;\text{引用編號 [3, 4] 不轉}；\;\text{標題井號後的語法空格不刪}$$

## L8 PolishLaw（錯字／補標點／排版歸屬）

> **通則 SSOT＝entity-layout-law §8 C3 ResourceImmutable**（原檔永不修改、md 只放 references）。以下為 note 專屬：潤稿孿生、TypoGate、StageLaw、RewriteLaw、OcrReviewGate。

$$\text{分層}: \underbrace{\texttt{resources/\{stem\}.\{ext\}},\;ext \neq \texttt{md}}_{\text{原始檔＝逐字真相（provenance），永不修改}} \;\perp\; \underbrace{\texttt{references/\{stem\}.md}}_{\text{潤稿孿生＝下游唯一內容來源}}$$

$$\text{MdOnlyInReferences}: \text{md 只存於}\;\texttt{references/}（C_3）；\;\text{潤稿}=\textbf{直接覆寫}，\textbf{不另存}\;\text{原始 md，也不設}\;\texttt{.raw.md}\;\text{孿生}；\;\text{∵ 同名雙 md 會被當成最新檔剪回 references，潤稿遭覆蓋}$$

$$\text{Polish}(\text{md}) = \underbrace{\text{錯字更正}}_{\text{TypoGate}} \circ \underbrace{\text{補標點／換行／段落}}_{\text{插入不改字}} \circ \underbrace{\text{L7 CJKTypo}}_{\text{機械}}；\;\text{驗證}: \text{norm}(\text{原始}) \xrightarrow{\text{僅套錯字表}} = \text{norm}(\text{潤稿})；\;\text{留痕}: \text{frontmatter}\;\texttt{polished: \{date\}}＋\texttt{typos\_fixed: ["wrong→right", …]}$$

$$\text{TypoGate（事前 user gate）}: \text{LLM 只「列」不「改」} \to \text{main 預篩（口語、網路用語、英文不算錯字）} \to \textbf{使用者確認}（\text{一次列完：}\#｜\text{上下文}｜wrong \to right｜\text{理由}；0\;\text{筆} \Rightarrow \text{免問}） \to \text{機械套用}；\;\textbf{時點}=\text{任何正式 md 寫入與任何產物（PDF…）生成}\textbf{之前}，\textbf{禁}\;\text{做完才回頭問}$$

$$\text{StageLaw}: \text{Gate 前只寫 work 暫存副本}（\texttt{\{W\}/stage/}）——\text{補標點在暫存副本收斂（待加工} \to 0，\text{錯字候選跨輪累積）} \to \text{TypoGate 一次} \to \text{機械套用} \to \text{落地}；\;\Rightarrow \text{全流程至多停一次，md 與產物同源對齊}$$

$$\text{歸屬} = \begin{cases} \texttt{note-import} & \text{Polish 的 owner：歸檔時一次做完；TypoGate 併入其恆顯示 Gate（樹＋錯字表同一次確認）} \\ \texttt{note-to-*（mirror）} & \text{只呈現；遇未潤稿 md} \Rightarrow \text{先跑同一 Polish 程序（note-import spec §6.5）把 md 定稿，}\textbf{再}\text{由定稿 md 生成產物（產物生成零 LLM 文字加工）} \\ \text{機械閘} & \texttt{n2p\_writeback}\;\text{遇錯字候選而缺}\;\texttt{typos.approved.json}\;\text{即中止} \end{cases}$$

$$\text{RewriteLaw}: \text{使用者明確指示改寫（人稱改第一人稱、真名、被壓平的圖改示意圖、補回遺失的表格分隔；ASCII 流程圖改 Mermaid＝note-to-pdf DiagramLaw，標籤逐字，Gate 核可即指示）} \Rightarrow \text{該 md 脫離逐字律，直接改 references md}；\;\text{留痕}=\text{frontmatter}\;\texttt{rewritten: "\{date\} \{改了什麼\}"}；\;\text{範圍只限指示所及，其餘仍逐字}$$

$$\text{OcrReviewGate ⊥ TypoGate}: \underbrace{\texttt{ocr\_review}}_{\text{機器讀錯（OCR／VLM 誤讀、漏讀、自加）：對照原圖}} \neq \underbrace{\text{typos}}_{\text{作者錯字：恢復作者本意}}；\;\text{OCR 審閱閘併入 note-import 恆顯示 Gate（}\#｜\text{頁}｜\text{上下文}｜\text{VLM 讀}｜\text{OCR 讀}｜\text{建議；0 筆免問）}；\;\text{核可之 OCR 修正記}\;\texttt{ocr\_fixed}\;\text{不入}\;\texttt{typos\_fixed}；\;\text{原圖本身的字（含 AI 生成圖之錯字如「五告快」）屬作者層，照圖保留、要改走 TypoGate}；\;\text{簡報型 hybrid PDF 比照 pptx 略過 Polish（條列結構＋OCR 層先過審閱閘）}$$

$$\textbf{不違反原文律}: \text{原文律保護意思與用字不被 AI 改寫；錯字更正＝恢復作者本意（逐筆確認、}\texttt{typos\_fixed}\text{ 可追溯）；標點／排版＝格式，不留底}$$

## L9 NoAiPaths／NoAiRead（履歷類含個資文件不經 AI 之機械化）

$$\text{紅線}: \text{履歷類（含個資）文件不經 AI；未驗證 PII 零漏網前維持，不啟用任何匿名化管線}$$

$$\text{寫端 NoAiPaths}: \text{IsNoAi}(path) = \texttt{sensitivity.py}\;\text{is\_no\_ai}（\text{內建}：\text{履歷／身分證／個資／resume／CV 獨立詞／cv\_}；\text{名單}：\texttt{\textasciitilde/.ai-core/personas/fos/secrets/no-ai-paths.local.json}\;\text{glob，gitignored}）\Rightarrow \text{敏感：零 AI}$$

$$\text{敏感：零 AI} = \neg\text{VisionPass}\wedge\neg\text{VLM}\wedge\neg\texttt{--twin}\text{（圖片 AI 抽取）}\wedge\neg\text{AI 型子 skill}\wedge\neg\text{haiku 看圖灰區}；\;\text{只做本機逐字轉錄（L0＋L1）或只登記孿生}；\;\text{Gate 對該檔標「🔒 敏感：零 AI」＋命中原因}；\;\text{輸出 md frontmatter 恆寫}\;\texttt{sensitivity: no-ai}$$

$$\text{讀端 NoAiRead}: \text{任何 skill 要把 note 內文載入 AI 上下文前，先看 frontmatter}；\;\texttt{sensitivity: no-ai}\Rightarrow \text{只回 frontmatter 與路徑，不載入內文、不摘要、不改寫、不派 [sub] 讀}；\;\text{唯一例外}=\text{使用者當輪原話明確要求讀該檔}（\text{非前輪授權、非 AI 推論}）；\;\text{機械探測}=\texttt{sensitivity.py --fm <md>}（\text{只讀檔頭，exit 1＝no-ai}）$$

$$\text{適用}: \text{note-read／note-distill／note-to-*／note-from-note／note-revise／note-complete／note-concept-card}\;\text{等一切讀內文入 AI 之 skill，各留一行 StrongRef 引用本律}；\;\text{只改文件律，不新增 hook}$$
