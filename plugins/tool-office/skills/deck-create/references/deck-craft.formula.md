---
note_type: formula
tags: [AI-Core, deck, pptx, pptxgenjs, sharp, visual-qa]
---

# Deck Craft

## 一、sharp 預渲染裝飾層（漸層/插畫/光影）

$$\text{根因}: \text{pptxgenjs 官方無漸層填充（GitHub Issue \#102，2017 起未修）；多矩形拼接假漸層必現色塊接縫}$$

$$\text{正解}: \text{node + sharp 預渲染 PNG（1920×1080 全幅底圖 / 局部裝飾元素）} \to \texttt{slide.addImage} \text{ 鋪底} \to \text{文字物件疊上}$$

$$\text{一、sharp 預渲染裝飾層}: \begin{cases} \text{插畫類（如眼形、器官、產品輪廓）：SVG path 寫精確幾何再 rasterize，**禁**用基本形狀（橢圓/圓）拼裝（反例見 cases.ndjson）} \end{cases}$$
- 範本：`scripts/gen-assets.template.js`（SVG→sharp→PNG：漸層底、線條插畫）、`scripts/gen-icons.template.js`（圖示徽章圓底+符號） 可編輯性邊界：裝飾層點陣化合法；**任何承載資訊的文字必為 pptxgenjs `addText` 原生物件**

## 二、真連接線樹狀/流程圖

$$\text{反例}: \text{縮排清單充樹狀圖}；\text{正例}: \text{節點卡片} + \texttt{line} \text{ 連接線} + \text{圖示徽章}$$

- 節點 = 圓形圖示徽章（gen-icons 預渲染）+ 標籤色塊 + 說明文字；連接 = `addShape('line', {x,y,w,h}+flipV/flipH)`（語法陷阱見二b）或細長矩形 分支扇出（一對多）：從父節點底邊中點連至各子節點頂邊中點，線寬 ≤1pt、低飽和色 左文右圖複合版面：左欄垂直時間線（圓點+虛線），右欄節點流程圖，底部特色卡片列——三區各自獨立座標系，先畫格線草稿再填座標

## 二b、pptxgenjs 4.0.1 線條語法陷阱

$$\texttt{addShape('line',\{x1,y1,x2,y2\})} = \text{無效語法} \to \text{全部退化成預設 1×1 吋對角框（雜訊線）}$$

$$\text{正解}: \texttt{\{x, y, w, h\}} + \texttt{flipV/flipH}\;\text{控制方向；建議封裝}\;\texttt{drawLine(x1,y1,x2,y2)}\;\text{輔助函式換算}$$

## 一b、pptx 密度＋共用 token 律

$$\text{密度地板}: \forall\;\text{內容頁} \to \geq 1\;\text{非文字視覺錨點}\{\text{icon 節點}/\text{KPI 卡}/\text{裝置框截圖}+\text{原生 callout 圈}/\text{真連接線流程圖}\}；\text{裝飾層} \leq 40\%\;\text{頁面積}$$

$$\text{一b、pptx 密度＋共用 token 律}: \text{色票／圓角／陰影}\in`tokens.js`\text{（單一匯出）}\Leftarrow\text{import}\{`gen-assets.js`,`build.js`\}\text{（同源），兩處各寫死色碼}=\bot；\;\text{options}\in\{`shadow`,`line`,`fill`\}\xrightarrow{\text{傳入 }`addShape`/`addText`\text{ 前}}`{ ...TOKEN }`\text{ 複製}\;\because\;\text{pptxgenjs 4.0.1 陷阱 \#2（共用物件就地改寫）：重用同一引用}\to\text{疊加成天文數字 }`outerShdw`\to\text{python-pptx/LibreOffice 不報錯但**真 PowerPoint 拒開**}$$
- **icon 庫下限**：icon-led 設計全稿 ≥20 款同風格。 **截圖標註範式**：裝置外框 + 無填色 `ellipse` 色環 + 編號徽章 + 文字條（全原生 shape，不疊點陣）。 **z-order 遮蔽檢查**：`roundRect` 白底卡片外框大於視覺尺寸，緊鄰上下的獨立標籤會被靜默蓋掉——VisualQA 逐頁檢查卡片/截圖框上下方標籤可見。 封面／章節／收尾走整版 hybrid 背景（sharp 漸層或 image-create）＋原生文字。

## 三、OOXML 合規陷阱

$$\texttt{addNotes} \to \texttt{makeXmlNotesMaster()} \text{ 產出不合法 placeholder 結構（Issue \#1443/\#1449）} \Rightarrow \textbf{根本不呼叫}$$

$$\text{教訓}: \text{事後手改 XML 修 schema 順序} \to \text{PowerPoint 反而拒開（E\_FAIL）}；\text{驗收準} = \text{真 PowerPoint 能開} \succ \text{schema 驗證器}$$

$$\text{三、OOXML 合規陷阱}: \text{pptxgenjs 原始輸出}\xrightarrow{\text{PowerPoint 容錯}}\text{可開}\Rightarrow\text{**生成後不要動 XML**}；\;\Delta\text{需求}\to\text{改 build 腳本}\to\text{重生成}$$

## 四、VisualQA fallback 鏈（WSL）

$$\text{QA} = \text{轉圖} \to \text{Read 親驗} \to \text{修正} \to \text{重轉（至少一輪）}$$

1. `soffice --headless --convert-to pdf` + `pdftoppm`
2. **Fallback 正式備援律**（非臨時繞法）：`soffice` 回報 `source file could not be loaded` 時 → 自動改用 `scripts/convert/export.ps1`（PowerShell 調 Windows PowerPoint COM，`$pres.Slides.Item($i).Export("slideN.png","PNG",1920,1080)`），路徑一律以 `-InputPath`/`-OutDir` 參數傳入（避開 PowerShell 對中文路徑編碼問題，WSL 呼叫先 `wslpath -w` 轉換）；此轉圖成功本身即兼作「真 PowerPoint 能開」驗收的旁證。
3. HTML 中間產物：playwright 截圖
4. 可編輯性驗證：`unzip -p deck.pptx ppt/slides/slideN.xml | grep -c '<a:t>'`

## 五、路線邊界

$$\text{程式化天花板}: \text{資訊頁已非路線級差距}；\text{封面插畫感/光影材質 = AI 圖像模型本質優勢，向量拼裝不可逾越} \Rightarrow \text{hybrid 為預設}$$

## §engine（--engine 分支執行鏈）

$$\texttt{anthropic-pptx}: \text{官方 skill 文檔} = \texttt{.ai-core/repos/anthropics-skills/.cache/code/skills/pptx/} \to \text{pptxgenjs 從零建立} + \text{本文一~四律} \to \text{VisualQA}$$

$$\texttt{dashiai}: \text{repo} = \texttt{.ai-core/repos/dashiai-ppt-skill/.cache/code/skills/dashiai-ppt/} \to \text{SOP}(\texttt{layout:query} \to \texttt{inspect:layout} \to \text{goal.json} \to \texttt{render\_goal\_deck.sh} \to \texttt{export:pptx}) + \textbf{§dashiAI checklist 終檢強制（跳過 = 違反 skill）} + \text{跳過}\;\texttt{check\_latest\_version.mjs}$$

## §dashiAI（dashiai 引擎/指名採用時必讀）

$$\text{條件}: \texttt{--engine dashiai} \vee \text{使用者指名 dashiAI（UI 質感）} \to \text{必配 copyKeys checklist 審計鏈}$$

$$\text{dashiAI 終檢}: \text{過}\iff\text{可見內容簡體命中}=0；\;\text{手段}=\{\text{grep 渲染後 }`index.html`\text{ 簡體殘留},\;\text{解壓 pptx 數 }`<a:t>`\text{ 逐頁比對}\}，\;\text{index.html 命中先定位排除生成器內部 UI metadata 誤報}；\;\text{完整診斷}=`.ai-core/tasks/260101-demo-7dff48/resources/ppt-skills-benchmark/dashiai-v2/REPORT.md`$$

$$\text{無據數字閘（最高優先）}: \text{版式}\in\text{KPI／數字徽章／進度條／環形圖（}`value/val/level/pct`\text{ number 型，或 string 但語意為統計量）}\Rightarrow\begin{cases}\text{可用} & \text{ContentDistill／素材有明確出處數字}\\ `showXxx`\text{ toggle 關閉（留空鍵}\to\text{元件退回內建 demo 值如「58%」）} & \text{無出處}\wedge\exists\,\text{toggle}\\ \text{整頁換純字串版式：quote }`page015`／\text{chapter }`page016`／\text{cases }`page009`／`num:false`\text{ 的 }`page056`/`page058` & \text{無出處}\wedge\text{無 toggle（}`chartType`\text{ 必選）}\end{cases}；\;\text{無據宣稱律}:\{`badge`,`tags[]`,`chips[]`\}\subset\text{copy 欄位}\Rightarrow\text{功能名／技術詞（SSO、免密碼）}\mapsto\text{素材或截圖畫面文字},\;\text{版式慣例樣板詞代填}=\bot$$

$$\text{images × slots 交叉核對}: `imageCount`/`countKey`=|`images[]`|\wedge\text{候選版式槽數}\ge\text{素材數}，\text{否則阻斷（空 DROP MEDIA 框＝v1/v2 首輪缺陷）}；\;\text{media 落位}=f(`images[]`\text{ 順序})\Rightarrow\text{修位置}=\text{改 goal.json}\vee\text{換版式}\;(\neg\text{編輯器拖曳})；\;\text{layout-by-text-volume}:\text{文字多}\Rightarrow\text{留白多／裝飾少版式},\;`numLead/numTail`\le 4\text{ 字元},\;`cases[].lead`\le 10\text{ 中文字（系統 }`maxChars`\text{ 不可信，13 字即跨卡溢出）}$$

$$\text{強制 fix-and-verify}: \text{VisualQA 問題}\notin\text{已知模板簡體殘留}\;(\text{單位錯配／漏媒體／重疊／截斷})\Rightarrow\text{修一輪}\to\text{再交付}；\;\text{「先記錄不重渲染」}=\bot$$
- **攤牌時機=選頁前**：layout:query 後即比對規格 vs 候選版式能力，不合（複合版面/金色系/插畫封面）→ 先輸出一行攤牌再繼續，勿等渲染後 每個選用 layout 跑 `inspect:layout --compact`，**copyKeys 清單當 checklist 逐項打勾**（headCn/chain[] 等「看似裝飾」欄位最易漏，漏填=渲染簡體預設文案）；**fixedLength 契約**（如 rows[].cells[] 強制長度）同表列出，缺項會 validate 失敗 （解析 deck-view-model JSON 此路不通，該檔不存在） 版式庫無複合版面/金色系 = 產品邊界，規格含此類需求時事前告知妥協或改走 code 路線（規格不合硬套不攤牌＝禁）；禁只信 validate:goal-copy/swiss 的 passed。用 `inspect:layout` 時建議看 `hasNumericBadge`。 **黑名單（theme07）**：簡體裝飾字 `page007`「重点」、`page009`「重点」、`page065`「嵌入点」、`page035`「亿」；隱藏單位格式化 `page042`/`page045`（`segments[].value` 附「億」）、`page035`；已知版位衝突 `page071`（`closing`+`contacts[]` 重疊）、`page026`（頭像格充資料表）。

> scripts/ 慣例：`*.template.js` 複製至工作目錄後**去 `.template` 後綴**再改再跑（範本恆不動）。

## §pptx-md（pandoc reference-doc 設計系統路線）

$$\text{一次投入}: \texttt{design.pptx}（\textbf{只含母片＋版式，設計必須落在 slideMaster/slideLayout 層}） \to \text{之後每份}: \text{Markdown} \xrightarrow{\texttt{pandoc -t pptx --reference-doc design.pptx --slide-level=2}} \text{原生 pptx} \to \text{後處理三件套}$$

$$\because\;\text{內容頁畫在 Blank 版式＋自由 TextBox 的 pptx 當 reference-doc} \Rightarrow \text{母片版式 0 設計、Office 出廠色票} \Rightarrow \text{pandoc 忠實輸出「模板沒套用」}$$

$$\text{**reference-doc 建置 SOP（}\texttt{`scripts/pptx-md/`}\text{）**}$$
$$\text{pptx-md SOP}=\begin{cases}\text{B. }`build_design_pptx.py` & \text{python-pptx + lxml 直改 }`theme1.xml`\text{ }`a:clrScheme`\text{（12 色全換）、}`slideMaster1.xml`\text{ 背景＋}`<p:txStyles>`\text{ 各層 }`<a:defRPr>`\text{ 補 }`<a:latin>`+`<a:ea typeface="微軟正黑體"/>`\text{＋色／字級＋項目符號／1.2 行距}；\;7\text{ 版式}\leftarrow\text{裝飾 shape（色帶／accent 線／頁腳／品牌點；Title Slide／Section Header 滿版深色＋白字）}；\;`LayoutShapes`\not\ni`add_shape`\Rightarrow\text{scratch slide 產合法 }`<p:sp>`\to\text{deepcopy 進 layout spTree}；\;\text{Content with Caption：文字欄 ≈40% 寬 ≥18pt、圖片欄 ≈55%}\\ \text{D. 閘門 }`check_reference_doc.py` & \text{FAIL}\iff\text{出廠色票殘留（1F497D/EEECE1/4F81BD/…）}\vee\text{目標版式 }`<p:sp>`\le 1\vee`txStyles`\text{ 缺 }`a:ea`；\;\neg\text{PASS}\Rightarrow\text{禁入 pandoc}\end{cases}$$
- A. 底稿：`pandoc --print-default-data-file reference.pptx` 或任一含 7 個英文版式名的 pptx。 C. 清空 slides（`_sldIdLst`）存成純母片檔。 E. 後處理三件套順序：`fix_ea_font.py` → **`fix_rpr_order.py`**（`rPr` 子元素依 schema 重排：fill 群組必在 `latin/ea/cs` 前；順序錯 PowerPoint 靜默丟整組格式化 → 深底標題隱形，結構檢查全綠但真人看到空白）→ `fix_dark_slide_text.py`（保險）。

$$\text{版式選擇}（`{layout="X"}`\text{ 語法不存在：被靜默忽略，雙行寫法產孤兒空白頁}）=\begin{cases}\text{Title Slide} & \text{YAML metadata}\\ \text{Section Header} & \text{高於 slide-level 的 }`#`\\ \text{Two Content／Comparison} & `::: columns`\\ \text{Content with Caption} & \text{文字後接圖片或表格（圖片前補一行說明文字即觸發）}\\ \text{Title and Content} & \text{其餘}\end{cases}$$
$$\text{pptx-md 書寫}: \text{項目符號}\iff\text{真 Markdown list（}`- `\text{）}；\;\text{流程圖}\to\text{**先預渲染 PNG**（}`images-contract`\text{ §十一 FigureKit }`fig(…, preset='deck')`\text{，以 XpkgSh }`xpkg images-contract scripts/fig_handdraw.py`\text{ 定位；原始 HTML 與 PNG 同存）}\to`![](path)`,\;\text{縮排文字充流程圖}=\bot；\;\text{無逐頁背景語法}\Rightarrow\text{換氛圍}=\text{換版式}$$
- 適用邊界：純文字＋單圖、版型重複、後續只改字；需多圖拼貼／真連接線 → 改 `pptx`。 可編輯性驗證同 pptx 類（`<a:t>`）。

## §html-deck（`--type html` 引擎）

$$\text{html-deck 交付義務}: \text{「頁碼}\mapsto\text{31 版式其一／組合」逐頁對照表}\wedge\text{生成前讀該版式 HTML/CSS 作藍本}\wedge\text{Explain 註「此格式無法在 PowerPoint 編輯，改字請改 HTML；需 pptx 請改 }`--type pptx`\text{」}$$

$$\text{html-deck 密度地板}: \text{內文}\ge 20\text{px（1920 基準）},\;\text{標題}\ge 48\text{px},\;\forall\,\text{頁}\ge 1\text{ 強視覺錨點（截圖框／多卡流程／彩色表格／滿版漸層）}；\;\text{截圖欄寬}\ge 50%\text{（建議 55–60%）＋窗框＋兩行 caption（畫面＋操作狀態）},\;\text{尺寸}=`aspect-ratio`+`object-fit:contain`\;(\text{只設 }`width:100%`\to\text{溢出裁標題})；\;\text{封面／收尾 }`--grad`\text{ 滿版}；\;\text{流程節點}\Rightarrow\text{貫穿連接線}；\;\text{長英文字串}\to`overflow-wrap:anywhere`$$

$$\text{html-deck 離線／零依賴}: \{\text{CDN},\;\text{emoji 字型依賴}\}=\bot\;(\because\text{headless 無 color-emoji}\to\text{豆腐；改 CSS badge／→↓✓})；\;\text{自證}=\text{headless Chromium 截圖}\succ\text{人眼瀏覽器}$$
- 視覺基底：擷取 `.ai-core/repos/html-ppt-skill/.cache/code/assets/themes/`（36 主題 token）與 `templates/`（31 版式 CSS）到工作目錄**內嵌**單檔 HTML；不 `npx skills add`、不引 CDN 字型（離線可開）。 翻頁／簡報者模式：自寫 ≤100 行 vanilla JS（鍵盤／點擊／hash 頁碼）；不整包複製 runtime.js。 PDF：`chrome --headless --print-to-pdf`（或 playwright `page.pdf`），`@media print` 每頁 `page-break-after: always`；驗 `pdftotext` 非空。 **無 pptx 出口**（任何 HTML→pptx 都是截圖包殼，屬 FORBIDDEN 宣稱可編輯）。 **≥3 主題 A/B 地板**：生成前以 36 主題中 ≥3 款（白名單 swiss-grid／minimal-white／arctic-cool／japanese-minimal／corporate-clean，避 neon/vaporwave/cyberpunk）各出 2–3 頁小樣截圖，記錄取捨再定稿；v1「醜」＝跳過此步素胚硬刻。

## §ContentDistill（決策表＋dry-run 錨點）

| Goal × 時間壓力 | 骨架 | 逐頁 |
|---|---|---|
| 會操作 × 高 | Tell-Show-Do | Assertion-Evidence |
| 會操作 × 低 | Gagné 九事件 | Assertion-Evidence |
| 決策/核可 × 任一 | SCQA 開場＋Pyramid | Assertion-Evidence |
| 混合 | SCQA 共同動機 → 分軌 | Assertion-Evidence |

$$\text{ContentDistill dry-run 錨點}: \text{「幫我做 API 平台教育訓練簡報給醫護，30 分鐘」}+\text{既有素材}\to 19\text{ 頁}\times\text{一句主張},\;0\text{ 題追問（task <專案> }`agents/13-w4-content-distill-sop.md`\text{ §4）}$$

教材類加碼：最後附一頁 job aid（步驟編號＋截圖＋一行提示），可獨立照做。

## §QualityGates（全格式通用品質檢查閘）

$$\text{QualityGates} = \text{AudienceWordingCheck} \wedge \text{ImageTextCoherenceCheck} \wedge \text{SimplifiedCharScan}_{\forall type} \wedge \text{ScreenshotCropByActualSize} \wedge \text{NoUnsourcedClaim}_{\forall type}$$

$$\text{QualityGates 裁切}: \forall\,\text{格式}:\text{截圖 placeholder 裁切框}=f(\text{來源圖實際尺寸})；\;\text{寫死固定框比例}=\bot$$
簡體字掃描（含 theme07 黑名單機制）與無據數字／宣稱閘適用全 type（pptx／pptx-md／pptx-html／html／image），簡體字於 VisualQA 轉圖後全文掃。教材型（`--mode teach`）額外規則 → `references/teach-deck.formula.md`。
