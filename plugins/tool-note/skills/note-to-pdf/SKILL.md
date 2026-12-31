---
name: note-to-pdf
description: "md→PDF 三版：pocket 手機筆記版；--pc 講義版（A4）；--template brief 簡報手冊版（封面＋重點數字＋目錄）；未指定依情境選版；原文逐字，五閘驗收。"
argument-hint: "<md-path> [images-dir] [--template pocket|handout|brief] [--pc] [--out <pdf>] [--rev] [--illustrate] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}] [--help]"
user-invocable: true
layer: 5
type: conversion
context-cost: medium
iteration: eternal
blocked-by: []
blocks: []
references: [note-import, notes-contract]
related: [deck-create, text-punctuate, note-to-zh]
scope: tool
entry: note-to-note
---

# Note To PDF（v2.4）

## 定義

> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非當輪明確要求讀該檔。

$$\delta(\text{note-to-pdf}): \text{md} \mapsto \text{逐字同源的 PDF（三版型之一）} = \text{PreChain}(\texttt{note-import}?) \to \text{DupOrdinal} \to \text{LinkOnlyTurn} \to \text{TurnClean} \to \text{InlineJoin} \to \text{AttachAsk} \to \text{Scan}(\supseteq \text{QAGluePreflight} + \text{visual}) \xrightarrow{targets \neq \varnothing} \text{Polish}_{L8}(\text{暫存收斂}[sub_{sonnet} \mid main] \to \text{TypoAuto} \to \text{md 定稿，直接覆寫不備份}) \to \text{Illustrate}(\texttt{--illustrate}) \to \text{DataFill}(\text{placement}+\text{meta}) \to \text{Build}(edition) \to \text{Gates}(G_{1..5}) \xrightarrow{fail \leq 3} \text{修資料檔} \to \text{SpotView}(\supseteq\text{圖表頁}) \to \text{Deliver}(\text{桌面副本} \to \text{Drive}) \xrightarrow{回饋} \text{Iterate}$$

## 規則

$$R_1（\text{同源逐字}）:\;\text{MdFirst}: \text{PDF 恆由定稿 md 生成} \Rightarrow \text{同源對齊}；\;\text{錯字／版面改寫全自動}；\;\text{使用者至多停一次＝缺附件詢問（AttachAskLaw，0 筆免問），且必在 Build 之前}；\;\textbf{禁}\;\text{PDF 做完才回頭問}；\;\text{TextLaw}: \forall\,\text{段}: \text{norm}(\text{locale}(\text{定稿 md})) = \text{norm}(\text{成品})；\;\text{顯示層只允許} = \{\text{locale 字形轉換},\;\text{CJKTypography}（\text{note-io-laws L7}）,\;\text{DisplayView 白名單}（\text{spec §8}）\}；\;\text{標點／換行／錯字一律先進 md（Step 1.5），其餘一字不動}；\;\text{VerbatimBlockLaw}: \texttt{<!-- n2p:verbatim 檔名 -->}\cdots\texttt{<!-- /n2p:verbatim -->}\;\text{圈住的附件逐字區塊}（\texttt{n2p\_attach --merge}\;\text{文字附件自動加}；\text{SSOT＝}\texttt{scripts/n2p\_verbatim.py}）\Rightarrow \text{程式已豁免 Scan／typoscan／TypoAuto／WriteBack（Polish、L7、錯字表），G2 自然豁免}；\;\text{G1 照常逐字比對}；\;\textbf{禁}\text{為過閘改附件字（含空格、錯字）}；\;\text{InlineMathLaw}: \text{公式恆 LaTeX（KaTeX 相容子集，spec §13）}；\;\text{HardWrapLaw}: \texttt{--merge}\;\text{併入 pdf→md 後必重跑 Scan，不可直接 Build}（\text{Scan 才會標硬折}\;need=\texttt{reflow}，\text{寫法＝spec §5}）；\;∵\;\text{改字會讓使用者拿到與 md 不同的內容}；\;\text{執行者＝}\texttt{n2p\_verify.py}\;G_{1..5}$$

$$R_2（\text{版型鎖定}）:\;\text{StyleLock}: \text{版面／配色／字級} \equiv \texttt{scripts/style-\{pocket,handout,brief\}.css} \cup \texttt{n2p\_build.py} \cup \texttt{n2p\_brief.py}；\;\text{LLM 只寫資料檔}\{\text{text},\text{placement},\text{meta}\}，\textbf{MUST NOT}\;\text{逐案改 CSS／HTML}；\;\text{改風格} = \text{skill-update}；\;\text{EditionLaw}: edition \in \{\texttt{pocket},\texttt{handout},\texttt{brief}\}（\text{旗標＝Step 0，規格＝spec §1／1b／1c}）；\;\text{要照抄指令}\Rightarrow handout；\;\text{EditionPickLaw}: \text{版型} = \begin{cases}\text{顯式旗標}\;\texttt{--template}\mid\texttt{--pc} & \to \text{照旗標} \\ \text{請求語意（LLM 判，換成旗標傳入）：要給主管／主管／老闆／客戶／廠商／同事團隊、寄出／交付／會議／提案／報告；或原話說「pc／電腦版／A4／列印」} & \to \texttt{--pc} \\ \text{原話說「手機版／自己看」} & \to \texttt{--template pocket} \\ \text{皆無} & \to \text{不帶旗標，由}\;\texttt{n2p\_common.pick\_edition(md)}\;\text{判}：\text{frontmatter}\;\texttt{n2p\_edition}（\text{照其值}）\succ\texttt{kpi1}（\to brief）\succ\texttt{audience／recipient／收件人／對象}\;(\neq\text{user／自己})\succ\texttt{notes/work/}\succ\text{標題關鍵字}\;\texttt{EDITION\_PICK\_KW}\to\text{A4}；\text{否則 pocket}\end{cases}；\;\text{task 的 role: work 不當訊號（近九成 task 皆是，無鑑別力）}；\;\text{Deliver 行附版型與理由；只產一版，不自加另一版}；\;∵\;\text{版型與配色字級鎖定，才不會每次產出漂移}；\;\text{執行者＝CSS＋}\texttt{pick\_edition}$$

$$R_3（\text{列印版面}）:\;\text{一頁放得下的整塊不拆，放不下才拆且首尾列行不孤立}；\;\text{內容恆不溢出內容框}；\;\text{寬表／圖表依可讀性自動換形，字不變}；\;\text{各律判準與門檻＝spec §16（程式判定，LLM 不介入；G4 敗才依閘名修資料檔）}；\;∵\;\text{分頁、圖表與表格溢出會讓閱讀斷裂}；\;\text{執行者＝}\texttt{n2p\_build.py}＋\texttt{n2p\_layout.py}\;\text{量測、}\texttt{n2p\_verify.py}\;G_4$$

$$R_4（\text{問答匯入}）:\;\text{MechClean}: \text{DupOrdinal／LinkOnlyTurn／TurnClean／InlineJoin}\;\text{於 Scan 前機械執行、直接改 md、免 Gate}（\text{判準＝spec §18}）；\;\text{AttachAskLaw}: \texttt{n2p\_attach.py <md>} \to pending \neq \varnothing（\text{提問段有附件移除提示且未裁}）\Rightarrow \text{Build 前一次問完，}\textbf{預設只問檔名}（\text{不必上傳本體}）\to \begin{cases}\text{給檔名} & \to \texttt{--name }k\text{ <檔名>}（\text{提示換「📎 附件：檔名」}）；\text{新格式提示已帶檔名者用}\;\texttt{--name-auto K|all} \\ \text{給檔} & \to \texttt{--merge }k\text{ <檔>}（\text{md/txt 逐字、圖內嵌；pdf/docx 先 note-from-* 轉 md}；\text{刪提示，PDF 不再顯示附件未擷取}） \\ \text{不給} & \to \texttt{--decline }k（\text{提示保留}）\end{cases}；\;\text{旗標細節＝spec §12}；\;\text{AskRowLaw}: \text{Gate 缺件段} = \forall\,r \in \texttt{n2p\_attach.py}\;\texttt{ask}\;\text{逐筆一行}「\text{網址｜第 }k\text{ 輪｜你當時問：「提問原文」｜缺：檔名或缺什麼｜來源：你上傳}\mid\text{Google AI 回覆自帶}」＋\text{該筆要你做什麼}；\;\text{附件}（kind{=}attachment）\to\text{附 }ai\_hint\text{ 幫你認檔，請給路徑}；\;\text{圖片}（kind{=}image，\text{note-from-google-ai ImgMarkLaw 留〔圖片未擷取〕}）\to \text{明講「Google 回覆裡的圖，不是你上傳的」，可選給截圖路徑（以 }\texttt{--merge}\text{ 圖檔方式手動置於佔位處）或維持佔位}；\;\textbf{禁}\text{只寫輪號不附網址與提問原文}；\;\text{CaptionLaw}: \text{圖說 }\texttt{![…]}=「\{\text{圖名}\}（\{\text{類型}\}）」\text{或只寫圖名}；\;\text{類型}\in\{\text{互動圖表},\text{示意圖},\text{照片},\text{截圖},\dots\}；\;\textbf{禁}\text{寫來源或補圖過程}（\text{「使用者截圖補上」「Google 回覆自帶」「手動補圖」等}），\text{只記 frontmatter }\texttt{image\_added}；\;\text{佔位〔…未擷取…〕替換成圖時一併適用}；\;\text{ChartFigLaw}: \text{問答 md 以命盤 md 取代附件} \Rightarrow \begin{cases}\text{有已歸檔的「一頁式圖版」命相分析 md} & \to \text{優先併入}（\text{命盤 skill 的 chart-figs 產的八字總覽／五行力量／紫微十二宮 SVG＋基本資料＋無敵律數}） \\ \text{無圖版}\wedge\text{有出生資料}\wedge\text{本機有命盤 skill（個人 skill，不隨 FOS 包發布）} & \to \text{用其 chart-figs 腳本產圖至}\;\texttt{resources/\{stem\}/}，\text{出生地缺 ⇒ 圖下註明換算口徑} \\ \text{無出生資料}\vee\text{本機無該 skill} & \to \text{併表格版（MatrixFitLaw 排版）}\end{cases}；\;\text{圖未涵蓋的文字（無敵律數等）保留}；\;\textbf{不改}\text{命盤 skill 本身}；\;∵\;\text{連結輪、附件提示與拒答輪不處理會汙染成品}；\;\text{執行者＝}\texttt{n2p\_dupord／linkonly／turnclean／inlinejoin／attach}$$

$$R_5（\text{插圖}）:\;\text{IllustrateLaw}（\text{僅}\;\texttt{--illustrate}）: \forall\,\text{處} \in \text{Pick}（\text{main 通讀定稿 md，選「有圖明顯更好懂或更有感」處；寧缺勿濫，禁裝飾性配圖}）\to \text{Route}（\text{SSOT＝}\texttt{images-contract}\;\S\text{十 FigureRouteLaw；以下只列本 skill 落地}）：R1\,\text{含字資訊圖}\to\text{手刻（}\texttt{images-contract}\;\S\text{十一 FigureKit，Playwright 轉 PNG）}；\;R2\,\text{實況圖}\to\text{不生成，略過或請使用者提供}；\;R3\,\text{無字意象}\to\text{手刻}\succ\text{生圖（}\texttt{image-create}\;\texttt{--template zimage}\text{）}；\;∵\;\text{插圖只在使用者要求時補，且原文一字不動}；\;\text{執行者＝自律＋G1／G3}$$

$$R_6（\text{交付與版次}）:\;\text{DesktopCopyLaw}: \text{Gates}_5\;\text{全過} \Rightarrow \texttt{python3 \$(python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-to-docx/scripts/mirror\_locate.py) --desktop \{pdf\} --new-dir \{子目錄\}}；\;\text{既有副本}（\text{真桌面＋假桌面}\;\texttt{AI\_CORE\_DESK\_DIR}\text{ 兩層內，同檔名或同版號鏈}）\to\text{就地更新原副本所在資料夾（舊版移除），}\neg\text{另開資料夾}；\;\text{查無} \to \text{真桌面}/\{子目錄\}/\;\text{新放}；\;\text{禁手動 cp}；\;\text{未明說也要做，免問}；\;\text{子目錄} = \text{同批共用一個}，\text{名}=「\{\text{批次主題詞}\}\;\{\text{來源，如 Google AI；非外部抓取則省}\}\;\{\text{版型標籤}\}」（\text{例「天干地支 Google AI 手機筆記版」，單份亦建}）；\;\text{Deliver 行附腳本印出的副本路徑}；\;\text{DriveBackupLaw}: \text{DesktopCopy 後} \Rightarrow \text{一律上傳}，\text{不分 work／personal}，\text{至使用者層 Drive 登記}\;\texttt{personal-ai-conversation-pdf}\;\text{依其 routing 選子目錄（查無歸類放根）}；\;\text{Drive 名}=\texttt{\{yyMMdd\}-\{主題\}.pdf}（\text{去版型後綴}）；\;\text{同名已在}\to\text{同 file id 更新內容}；\;\text{目錄一律以 folder\_id 定位，禁依名稱搜尋}；\;\text{Deliver 行附 Drive 位置}；\;\text{RevLaw／ExtRevNameLaw}: \text{重生既有成品} = \texttt{--rev}；\;\text{任何既有 PDF 的修訂版沿原檔名進版次鏈}（\text{spec §14}）；\;\text{MetaCarryLaw}: \text{重出時封面與小標由 md 標記}\;\texttt{n2p}\;\text{帶回}（\text{程式，spec §14}）；\;\text{build 印 WARN（缺 title／rounds、或 rounds 多於現有輪數）} \Rightarrow \text{依提示補 meta 或核對小標}；\;∵\;\text{重出與交付須保留封面與小標、副本與備份路徑一致}；\;\text{執行者＝resources-mirror --desktop；drive-upload}$$

$$R_7（\text{迭代}）:\;\text{IterateLaw}: \text{Deliver 後使用者回饋}\{\text{版面微調}\mid\text{分頁／頁碼位置}\mid\text{圖落點}\mid\text{小標／關鍵字}\mid\text{錯字／標點}\}\;\text{或明說「再改」「迭代」} \Rightarrow \text{進入}；\;\text{每輪} = \text{Classify}(\text{回饋})（\text{spec §15}） \to \text{只改受影響者}\{\texttt{placement.json}\mid\texttt{meta.json}\mid\text{md 文字}（\text{走}\;\texttt{n2p\_writeback}\;\text{cmp 守衛}）\} \to \text{Build}\;\texttt{--rev} \to \text{Gates}_5\;\texttt{--mark} \to \text{SpotView}（\text{僅回饋所指頁}\cup\text{必看頁}） \to \text{回報差異}；\;\text{WriteBack}: \text{凡修正可由資料檔表達} \Rightarrow \text{同輪寫回來源 md}（\text{文字進 md 正文；落點／meta 隨}\;\texttt{--mark}\;\text{寫入 frontmatter}\;\texttt{n2p}）；\;\text{下輪從 md 重建，不依賴暫存}；\;\text{SkillLoop}: \text{回饋屬 StyleLock（CSS／版面規則／渲染）或缺能力} \Rightarrow \textbf{自動}\;\text{skill-update} \to \text{skill-audit} \to \texttt{n2p\_common --selftest}＋\text{spec §10 回歸（輸出只在暫存區）} \to \text{Build --rev} \to \text{Gates}_5 \to \text{SpotView 前後對照截圖} \xrightarrow{\text{無效}} \text{續修}；\;\text{不停下提醒、不另問}；\;\text{Exit}: \text{使用者表示滿意／驗收} \vee \text{連 3 輪同一閘敗}（\text{回報閘名＋原因}）\vee \text{內容衍生（改寫／擴充）}（\to \text{改 md stem，非迭代}）；\;\text{結束時固定回報}\;\{\text{輪數},\text{各輪改動檔},\text{最終版次 vN}\}；\;\text{舊版 PDF 恆保留}；\;∵\;\text{修正不寫回來源 md 並回灌 skill，下次就重犯}；\;\text{執行者＝skill-update＋skill-audit}$$

## 架構

| 格 | 內容 |
|---|---|
| scripts | `scripts/n2p_{scan,attach,linkonly,dupord,turnclean,inlinejoin,build,verify,brief,typoscan,typoauto,writeback,backfill}.py`、`style-pocket.css`、`scripts/presets/` |
| references | `references/note-to-pdf-spec.formula.md`、`notes-contract/references/note-io-laws` |
| ledgers | `resources/ledgers/cases.ndjson`（事故、日期與原話） |

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{mirror}（\text{md 逐字轉 PDF，TextLaw 逐字閘}）$$

> `references/note-to-pdf-spec.formula.md`（版型、色槽、資料檔 schema、落點、派工模板、閘門修法、踩坑、顯示白名單、腳本旗標、圖表公式、版次、迭代分類、版面律、匯入清理）**MUST** 於 Step 1.5 前讀完。

## 流程

## Step 0: Parse（`--help`／無參數 ⇒ 只自述下表，不產檔）

| 參數 | 意義 | 預設 |
|---|---|---|
| `<md-path>` | 來源 md，**可只給檔名**（依 note-import SourceLocate：明確路徑→目前目錄→已歸檔容器→收集箱＝`.ai-core/notes/_inbox/**`）；以獨立一行 `---` 分段 ⇒ 問答模式（偶數段＝提問、奇數段＝AI 回覆），否則文件模式 | 必填 |
| `[images-dir]` | 配圖目錄（遞迴，含子資料夾）；慣例＝`resources/{stem}/`（無 `.assets` 後綴，note-io-laws L6） | 無 ⇒ 不附圖 |
| `--template` | `pocket`＝手機筆記版（108×192 mm 彩色）；`handout`＝講義版（A4 標楷體深藍灰）；`brief`＝簡報手冊版（A4，封面＋重點數字＋目錄頁碼＋步驟卡片）。只收這三個值；舊名 fancy／pro／pc／mobile 非旗標，僅讀舊 md 標記時自動正規化 | 依 EditionPickLaw |
| `--pc` | 電腦版（A4）＝A4 族預設版型，目前暫指 `handout`（不警告）；日後 A4 多版型時仍指 A4 預設，細選用 `--pc --template <A4 版型>`（現可 `--pc --template brief`）；與 `--template pocket` 並用＝參數衝突報錯 | 無 |
| `-t/-p/-n` | 容器旗標（task/project/domain，同 flag-registry SSOT），配合 PreChain 決定歸檔＋輸出容器 | 無 ⇒ 依 PreChain 判定或沿用來源容器 |
| `--illustrate` | 補插圖／示意圖（IllustrateLaw）：AI 逐處判斷手刻或生圖，原文一字不動；未帶此旗標行為不變 | 無 ⇒ 不補圖 |
| `--out` | 輸出 PDF 路徑，顯式指定時覆蓋 PreChain 之預設落點 | 見 PreChain；檔名＝OutputNameLaw（spec §1） |
| `--rev` | 版本迭代輸出（RevLaw，spec §14） | 無 |

$$\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <md-path>} \to \begin{cases} \text{已歸檔（在某容器 references/）} & \to \text{跳過歸檔，PDF 輸出至同層 sibling}\;\texttt{resources/} \\ \text{未歸檔（如 inbox 檔）} & \to \text{直接調用}\;\texttt{note-import}\;(-t/-p/-n)\;\text{→ 以歸檔後 references md 續行，PDF 同 basename 入該容器}\;\texttt{resources/} \\ \text{歧義／找不到} & \to \text{列候選或已搜位置，停下} \end{cases}；\;\texttt{--out}\;\text{仍可覆蓋}$$

前置：腳本一律以 venv 的 python 執行（`N2P_PY=~/.local/share/aicore-n2p-venv/bin/python`）；venv 不存在或 import 失敗（如缺 `bs4`／`PIL`）⇒ 先裝：`python3 -m venv ~/.local/share/aicore-n2p-venv && ~/.local/share/aicore-n2p-venv/bin/pip install -r ${CLAUDE_SKILL_DIR}/scripts/requirements.txt && ~/.local/share/aicore-n2p-venv/bin/playwright install chromium`（依賴清單 SSOT＝`scripts/requirements.txt`，換機器照此重建）；`fc-list | grep -i "Noto Color Emoji"` 無 ⇒ 依 spec §7 安裝後再續；md 含 ```` ```mermaid ```` ⇒ 需 `~/.local/share/note-to-pdf/mermaid.min.js`；含 ```` ```math ````／`$…$`／`$$…$$` ⇒ 需 `~/.local/share/note-to-pdf/mathjax-tex-svg.js`（spec §13）。

## Step 1: Scan（零 LLM） → R_4

```
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_dupord.py <md>     # 0 行 ⇒ 不動檔
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_linkonly.py <md>   # 0 輪 ⇒ 不動檔
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_turnclean.py <md>  # 拒答／催促／重問／重複輪；多網址：--merge <out> <a.md> <b.md>…
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_inlinejoin.py <md> [--dry-run]  # InlineJoinLaw／TripleQuoteLaw：行內詞拆行接回、""" 分隔符移除
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_attach.py <md>   # pending 輪 ⇒ 進 Gate 問附件
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_scan.py <md> [--images <dir>] [--work <dir>]
```

產出 `{work}/manifest.json`（分段／角色／圖清單／`placement_guess`／`unplaced`）＋`{work}/targets.json`（需加工單元 `{key:{text,need:[punct|breaks|paras]}}`）。`{work}` 預設 `$CLAUDE_JOB_DIR/tmp/note-to-pdf/{stem}`。

## Step 1.5: Polish（note-io-laws L8；`targets=∅`＝md 已潤稿 ⇒ 整步略過）

**MUST** 於本步開始前讀 note-import spec §6.5 並執行同一程序（「既有 references md 補潤稿」），`{W}` 沿用本 skill 的 work：

$$\texttt{cp md} \to \{W\}/\text{stage/} \to \underbrace{\text{scan} \to \text{DataFill}(\texttt{text.json}+\texttt{typos.json}) \to \texttt{n2p\_verify --data} \to \texttt{n2p\_writeback --defer-typos}}_{\leq 3\;\text{輪，暫存副本收斂；錯字候選累積}} \to \texttt{n2p\_typoauto}（\textbf{TypoAuto}，\text{不停}） \to \texttt{n2p\_writeback} \to \text{Commit}（\texttt{cmp}\;\text{守衛後覆寫 md}） \to \text{重跑 Step 1}（targets=0）$$

$$\text{Dispatch}(\texttt{text.json}) = \begin{cases} \text{targets.chars} > 3000 & \to [sub,\;sonnet]\;\text{spec §5 模板} \\ \text{else} & \to \text{main 自做} \end{cases}$$

- `text.json` 派工 MUST 帶 spec §5 模板全文（含 ⑥–⑫）。

$$\text{VisualRewriteLaw}（\text{spec §13}）: \forall\,c \in \texttt{manifest.visual}（\text{ascii}\mid\text{aligned}\mid\text{formula}\mid\text{formula-inline}）: \text{Polish 站逐筆裁「改／不改」，不送使用者}；\;\text{ascii 不改者由 AsciiFitLaw 自動處理}；\;\text{採用者寫}\;\texttt{rewrites.approved.json}\;\text{由}\;\texttt{n2p\_writeback}\;\text{套用}（\text{cmp 守衛、frontmatter}\;\texttt{rewritten}\;\text{留痕}）；\;\text{候選全數裁定才可 Build}，\textbf{禁}\text{只改一部分、餘者留到 UI 驗收才被抓}$$

- **ApplyHitLaw**：核可錯字每筆須在 md 中比中，否則 `n2p_writeback` 中止 ⇒ 修正 `typos.approved.json` 後重跑；套用後它自動逐筆複核「改字在、原字不在」並列印結果。
- **TypoAutoLaw**：末輪 `n2p_typoscan.py {W} && n2p_writeback.py {W} --defer-typos && n2p_typoauto.py {W} && n2p_writeback.py {W}`，全程不停、不給使用者看錯字表。站點仍只列候選不改字，`typos.json` 依 TypoTierLaw（note-import spec §6.5）標 tier；口語／網路用語／英文／疊詞不算錯字（口語強調疊詞預設保留，最多列 unsure、建議不改）。裁定由 `n2p_typoauto` 執行（判準＝spec §18）；保留者寫 frontmatter `typos_unsure`（機器可讀，Deliver 不列、不問）。
- 未歸檔來源已由 Step 0 → note-import 潤稿（錯字同走 TypoAutoLaw），到此 `targets=∅`。

## Step 1.7: Illustrate（僅 `--illustrate`；md 定稿後、DataFill 前） → R_5

$$\text{IllustrateFlow}: \text{圖存}\;\texttt{[images-dir]}（\text{無則}\;\texttt{resources/\{stem\}/}，\text{語意命名}）\to \texttt{placement.json}\;\text{逐張}\;\texttt{after\_line}\oplus\text{CaptionLaw 圖說}\to \text{原文不動}（\textbf{禁}\text{把圖或 mermaid 寫進 md 正文，G1 照舊比對}）；\;\text{生圖每處 3 seed，main 親看挑一，餘檔刪除}；\;\text{旗標即同意，免 image-create 攤牌 Gate}；\;\text{生圖一律}\;\texttt{comfyui\_generate.py --out}（\text{屬本筆記資源，不另建 images 主檔}）；\;\text{server 未起}\to\text{依 image-create 環境 Gate 自行啟動，用完關閉}；\;\text{起不來}\to\text{該處改手刻或略過，Deliver 列明}；\;\text{SpotView 必看全部新圖}；\;\text{Deliver 逐張列 圖名｜手刻／生圖｜落點}；\;\text{GeminiBan 恆適用}$$

手刻工具定位（FigureKit 在 core-image 包，XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; FK=$(xpkg images-contract scripts/fig_handdraw.py) || exit 3`；`fig(…, preset='pocket')`（預設版，600px 畫布，主框字約 11–12pt）｜`--pc` 講義版與 `brief` 簡報手冊版用 `preset='report'`；原始檔放 `resources/{stem}/src/`，`python3 "$FK" render` 截到 `resources/{stem}/`（PNG 為配圖，src/ 原始檔可重產）。

## Step 2: DataFill（對定稿 md；兩檔 schema 見 spec §3）

- `placement.json`：依 spec §4 落點律**逐張複核** `placement_guess`；每張圖恰一筆，同類照片同段（`after_line` 以定稿 md 行號為準）。
- 配圖命名（AssetNameLaw，spec §3）；PairCheck 於 Build 後跑。
- `meta.json`：標題、每輪 ≤16 字小標、`ai_label`、本文件關鍵字 ≤4 類（任何主題皆由此供詞；色槽固定）。
- **InlineDedupLaw**：md 已原地內嵌的圖不再寫 placement（`n2p_scan` 自動移出含 MetaCarry 帶回的舊落點，`--mark` 不寫回；G3 擋同圖重複放置）。
- 標點集與字形依 `.ai-core/personas/ray/ledgers/locale.json`（`n2p_common.locale_converter`），不寫死語系。

## Step 3: Build → R_3

```
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_build.py <work> [--template pocket|handout|brief | --pc] [--out <pdf>] [--rev]
```

`brief` 由 build 轉交 `n2p_brief.py`，Step 2 只在 `--illustrate` 時寫 `placement.json`，免寫 meta（BriefLaw）。

同時寫出 `out.{profile}.html` 與 `layout.{profile}.json`（溢出量測）。

## Step 4: Gates（exit 1 ⇒ 依閘名修**資料檔**後重跑 Step 3，≤3 輪；G2 未加工＝md 尚未潤稿 ⇒ 回 Step 1.5；仍敗 ⇒ 回報閘名＋原因，不交付）

```
python3 ${CLAUDE_SKILL_DIR}/scripts/n2p_verify.py <work> [--template pocket|handout|brief | --pc] --mark
```

G1 原文一致（套 spec §8 顯示視圖；Mermaid 圍欄改驗標籤＋svg，spec §13）｜G2 標點覆蓋｜G3 圖片覆蓋｜G4 無縮版＋字級下限（ReadFloorLaw）｜G5 字形一致（判定與修法見 spec §6）。

## Step 5: SpotView

PyMuPDF 轉 PNG 親看：封面、首張附圖頁、最長 AI 回覆頁 ∪ **SpotViewLaw**`n2p_verify` 印出的「👁 SpotView 必看」全部頁（Mermaid／公式／未改寫 Visual 候選）＋表格改寫頁；檢查標題可讀、圖不裁切、無方框字、術語色槽有上色、圖表一眼看懂（圖內字 < 8pt 或分岔擠成一排 ⇒ 改圖再出，不交使用者驗）。

## Step 6: Deliver → R_6

一行路徑＋桌面副本路徑＋頁數＋圖數＋五閘結果＋LinkOnlyTurn 刪除輪號（有刪時）＋推定落點（若有 spec §4 第 5 條）＋未補標點之刻意保留項（如條列樹）＋錯字一行計數「自動改 N 筆／保留 M 筆」（TypoAutoLaw；不列清單、不列保留項）＋TurnClean 清理輪號（有清時）＋md 改動行數（Step 1.5 有跑時）＋版次（`n2p` 標記，MUST 以 `--mark` 寫入）＋有跑 spec §10 回歸時固定附句「回歸測試：只驗證新規則，輸出在暫存區，不改舊 PDF 和 md」。

## Step 7: Iterate（迭代模式；預設不進入，不改預設 pocket） → R_7
