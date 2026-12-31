---
name: deck-create
description: "規格/一句話→簡報：--type 五類+--mode teach|show+ContentDistill+版式家族+四閘機械QA+看圖三步。Trigger: 做簡報, PPT, deck"
argument-hint: "[spec|主題] [--type pptx|pptx-md|pptx-html|html|image|auto] [--mode teach|show] [--editable] [--route image|code|hybrid] [--engine anthropic-pptx|dashiai|pandoc|html-deck] [--help]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
references: [skills-contract]
related: [image-create]
scope: tool
entry: note-to-note
---

# Deck Create

## 定義

$$\delta(\text{deck-create}) = \text{Parse} \to \{\texttt{--help}|\varnothing \to \text{SelfDescribe}\} \mid \text{TypeResolve}(\texttt{--type}_5 \perp \texttt{--editable} \to \{\texttt{pptx},\texttt{pptx-md}\}；\texttt{--route} \subset \texttt{pptx}) \times \text{ModeResolve}(\texttt{teach}|\texttt{show}) \to \text{ContentSpecGate}?(N \geq 3) \to \text{ContentDistill}(\text{Audience} \to \text{ArtDirection} \to \text{CTA} \to \text{Clarify}_{\leq3} \to \text{Frame} \to \text{Outline} \to \text{Assertion} \to \text{Plain} \to \text{SelfCheck}) \to \text{TemplateSelect}(\text{家族} \geq 3) \to \text{SpecDistill} \to \text{Generate}(type, mode；\texttt{pptx} \to \S P1\text{–}P5) \to \text{MechGates}_4(\text{exit }0) \to \text{VisualQA}(\geq1，\text{看圖三步}) \oplus \text{QualityGates} \oplus \text{SubagentFactCheck} \oplus \text{SharedGates} \to \text{GeomFeedback}?(\Delta = 0) \to \text{IterateAfterHandTune}?(\texttt{cp v}_{n+1}) \to \text{Deliver} \oplus \text{Explain}(\leq5\text{ 行})$$

$$\text{落點分層律}: \text{方法論／流程} \to \text{共用（全 type）}；\;\text{讀 .pptx XML 之檢測器} \to \text{條件性（pptx／pptx-md／pptx-html）}；\;\text{改 pptxgenjs／tokens.js 之修法} \to \texttt{pptx}\;\text{專屬}\quad(\text{表格／常數／腳本用法 MUST 讀 } \texttt{references/deck-quality-gates.formula.md})$$

## 規則

$$R_1:\;\text{無參數／`--help` 時生成檔案（只自述）；`image` 作為 auto 預設或 `--editable` 下的選擇；宣稱可編輯但文字被點陣化（pptx 類文字恆原生物件）；pptx 類任何整頁貼圖（裝飾層除外）、`addNotes`、多色塊假漸層、縮排清單充樹狀圖；`image` 交付前跳過逐頁中文筆畫校對}；\;∵\;\text{自述／可編輯是 type 選型的承諾，破約即交付不可用}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{稀疏 prompt 不卡住追問（先用預設出大綱）；`--mode teach` 先 MECE 環節大綱、不先估頁數拼內容、截圖不用示意圖冒充真實操作畫面；資訊圖／查核頁須過 Content Spec Gate（區塊 ≥3）、全篇家族 ≥3 種、不單一骨架複製}；\;∵\;\text{outline-first 才不會卡人且不留白}；\;\text{執行者}=\text{自律}$$
$$R_3:\;\text{`pptx` 不用 `fill.type:'gradient'`（COM 不渲染）；座標／padding 不硬編字面值，一律入 `tokens.js LAYOUT`；不信任 `sizing:cover/contain`，須自算 w/h；`pptx-md` 未過 `check_reference_doc.py` 閘不進 pandoc}；\;∵\;\text{字面值與引擎預設在 PowerPoint 真機會失真}；\;\text{執行者}=\text{`check_reference_doc.py`｜自律}$$
$$R_4:\;\text{四閘任一 FAIL 不進目視或交付；不只憑程式碼註解／量測數字判定「應該沒問題」，須走看圖三步；跳過 QualityGates（受眾用詞／圖文語意對應／簡體字／截圖裁切）不交付，不限 pptx-html；`soffice` 轉圖失敗不放棄或手動繞過，須走 `export.ps1` 正式備援；任何 type 不以無出處數字／功能宣稱填充 KPI、徽章、chips（無據律）}；\;∵\;\text{機械量測與肉眼看圖是兩種盲區，缺一即假綠燈}；\;\text{執行者}=\text{`scripts/gates/*.py`｜自律}$$
$$R_5:\;\text{使用者手調存檔後不直接覆寫 v{n}、不重跑 build 產新版（手調被還原），須 `cp v{n}→v{n+1}` 局部改；`geom-diff` 兩檔張數不一致不當 Δ=0 通過；網頁截圖不以 1× 入頁、簡報與報告書同圖須同源}；\;∵\;\text{手調是使用者資產，覆寫即不可逆損失}；\;\text{執行者}=\text{`pptx-geom-diff.py`｜自律}$$
$$R_6:\;\text{子代理初稿須經 main 對 SSOT 逐頁核（編號／月份／條號）才交付；示意圖數字標記不只標部分可定位項（孤標）；驗收／成果類簡報不用「須／將」未完成式描述已交付項，不加「正式環境實截」類不言自明的來源備註}；\;∵\;\text{子代理易編造編號與日期，成果措辭須與事實同態}；\;\text{執行者}=\text{自律}$$
$$R_7:\;\text{交付須含 Explain 段落（≤5 行）；刪減指令只作用於明確指定之產出物，不跨產出物類推（簡報指令連動砍報告書），連動刪除須列清單逐項確認}；\;∵\;\text{說明義務與刪除範圍是使用者可控性的底線}；\;\text{執行者}=\text{自律}$$

## 架構

`references/deck-quality-gates.formula.md`／`deck-craft.formula.md`／`teach-deck.formula.md` ＋ `scripts/gates/{measure-whitespace,check-overlap,check-aspect,check-overflow,pptx-geom-diff}.py` ＋ `scripts/convert/export.ps1` ＋ `check_reference_doc.py`／`build_design_pptx.py`；Step 4 依 type 呼叫 `image-create`（image 類）。

## 流程

## Step 0: SelfDescribe（`--help`／`-h`／無參數 ⇒ 輸出下表＋選型規則，不產任何檔案）

| `--type` | 最終產物 | 中介 | PowerPoint 可編輯 | 引擎（`--engine` 預設） | 適用 |
|---|---|---|---|---|---|
| `pptx`（auto 預設） | 原生 .pptx | 無 | **是**（文字恆原生；hybrid 僅裝飾層點陣） | anthropic-pptx | 同事要接手改／列印成冊 |
| `pptx-md` | 原生 .pptx | Markdown | **是** | pandoc `--reference-doc` 模板（設計系統一次投入，之後只填字） | 同版型多頁、長期維護、改字最省 |
| `pptx-html` | 原生 .pptx | HTML | 部分（文字映射 ≈0.85，未映射處為圖） | dashiai（AGPL-3.0，僅內部使用） | UI 質感優先且可接受少量不可編輯 |
| `html` | HTML 網頁簡報 | 無／Markdown | 否（改原始碼；瀏覽器列印 PDF 有文字層；**無 pptx**） | html-deck（html-ppt-skill 36 主題／31 版式為視覺基底，不安裝）；Marp 可選 | 網頁投影／線上分享，不需 PowerPoint |
| `image` | 整頁點陣圖 | 無 | 否（改字＝整頁重生） | image-create | 定稿後絕不改字的一次性視覺稿 |

$$\text{選型規則（auto）}: \text{需 PowerPoint 改字} \to \texttt{pptx}\;(\text{同版型} \geq 8\;\text{頁} \to \texttt{pptx-md})；\;\text{只在瀏覽器放} \to \texttt{html}；\;\text{不改字且純視覺} \to \texttt{image}；\;\textbf{image 永不為 auto 預設}$$

## Step 1: TypeResolve

$$\text{Type} = \begin{cases} \texttt{--type} \neq auto & \to \text{直取；}\texttt{--engine}\;\text{只能在該 type 引擎集合內覆寫} \\ \texttt{--editable} & \to \text{Type} \in \{\texttt{pptx},\texttt{pptx-md}\}（\text{與 } \texttt{--type image|html} \text{ 衝突} \to \text{ABORT 一行說明}） \\ auto & \to \text{依選型規則；}\texttt{--route}\;\text{只在 } \texttt{pptx} \text{ 內生效（hybrid 預設）} \end{cases}$$

$$\text{Mode} = \begin{cases} \texttt{--mode} \neq \varnothing & \to \text{直取}\{\texttt{teach},\texttt{show}\} \\ \text{未指定} & \to \text{ContentDistill.AudienceInfer 判定 Goal=「會操作」} \to \texttt{teach}；\text{否則} \to \texttt{show}（\text{預設}） \end{cases}$$（教材型密度規則 → `references/teach-deck.formula.md`）

$$\text{攤牌律}: \text{指定 type/engine 與素材不合（如 dashiai} \times \text{插畫封面）} \to \text{一行標注妥協點後仍執行}；\text{FORBIDDEN 不因指定豁免}$$

## Step 2: ContentDistill（SpecDistill 之前；稀疏 prompt 也要出稿）

$$\text{ContentSpecGate}（\text{資訊圖／查核／機制頁強制}）: \text{內容表，區塊} \geq 3\;(\text{MUST} \to \texttt{deck-quality-gates} \S S1)$$

$$\text{ContentDistill} = \text{AudienceInfer} \to \text{ArtDirection} \to \text{Goal/CTA} \to \text{Clarify}_{\leq 3} \to \text{FrameSelect} \to \text{OutlineSkeleton} \to \text{PageClaim} \to \text{PlainLanguage} \to \text{SelfCheck}$$

- **AudienceInfer**：$\text{Role}\times\text{TimePressure}\times\text{PriorKnowledge}\times\text{Goal}$；無線索 → 預設「操作者・高時間壓力・不熟術語・目標＝會操作」；**既有素材（手冊／剪裁稿／截圖）恆覆蓋預設**；此步同時決定 `--mode`（見 Step 1）與是否套用 `AudienceWordingCheck`（受眾用詞檢查，內部術語轉譯 → `references/teach-deck.formula.md` §用詞轉譯字典）。
- **ArtDirection**：產 1 份視覺主題卡｛主視覺意象詞／情緒基調／色彩語意分組／禁用元素｝，為生圖、裝飾層、icon 批次的唯一依據（`deck-quality-gates` §S2）。
- **Goal/CTA**：一句「看完後學員／聽眾能 ＿」；寫在大綱首頁供一眼否決，不另開問答。
- **Clarify ≤3 題**，每題附預設值、可整組跳過；素材足夠 → 0 題。**禁止卡住等回覆**，先用預設出完整大綱（outline-first）。
- **FrameSelect**：會操作＋忙 → Tell-Show-Do；會操作＋不忙 → Gagné 九事件；決策 → SCQA＋Pyramid；混合 → SCQA 開場後分軌。**逐頁標題一律 Assertion（完整主張句，非名詞標題）**。
- **OutlineSkeleton**：$pages = \lceil minutes / mpp \rceil$（講解 1.5–2、示範含截圖 2–3、結構頁 0）；封面／CTA／收尾三頁永不刪；緊縮先刪技術細節頁。
- **PageClaim+Evidence**：先寫主張句再配證據；素材有原句就剪裁不重寫，AI 補句標「AI 生成待覆核」。
- **PlainLanguage**：主動語態、3 秒讀懂、術語首現附白話、每頁 ≤5 點、被動改「你可以…」；不過 → 重寫該頁。
- **SelfCheck**：Content（每頁可溯源）／Coherence（故事線＋時間加總＝時長）／Plain；Design 交 VisualQA。

> 決策表與 dry-run 範例 → `references/deck-craft.formula.md` §ContentDistill。

## Step 3: TemplateSelect → SpecDistill

$$\text{TemplateSelect}: \forall\;\text{頁} \to \text{家族} \in \{A\;\text{資訊圖},\;B\;\text{單截圖},\;C\;\text{雙截圖},\;D\;\text{指標清單},\;E\;\text{結構頁}\}，\;|\text{家族}(deck)| \geq 3；\;\text{尺寸／字數上限與各 type 實作 MUST 依 } \texttt{deck-quality-gates} \S S3$$

$$\text{Spec} = \forall\;\text{頁} \to \{\text{Assertion 標題},\;\text{家族名},\;\text{視覺元素},\;\text{配色},\;\text{量化標籤}\}$$

## Step 4: Generate（依 type）

$$\text{Mode}=\texttt{teach} \to \text{視覺風格} + \text{MECE環節大綱先行} + \text{Pareto篇幅+受眾子集metadata} + \text{SESE文案律}\;(\to \texttt{teach-deck.formula.md})；\;\text{視覺風格 MUST 讀其 §視覺風格}$$

$$\texttt{pptx}: \text{官方 pptx skill 律} + \text{增強四律}\{\text{sharp 裝飾層},\;\text{真連接線},\;\neg\texttt{addNotes},\;\text{文字恆原生}\} + \text{密度地板／共用 token}\;(\to \texttt{deck-craft} \S1\text{–}3,\;\S\text{一b}) + \S\text{pptx 專屬}\{\texttt{LAYOUT}\;\text{常數化},\;\neg\texttt{fill.gradient},\;\text{contain 自算},\;\text{框高公式},\;\text{手校常數}\}\;(\text{MUST} \to \texttt{deck-quality-gates} \S P1\text{–}P5)$$
$$\texttt{pptx-md}: \text{Markdown 大綱} \to \texttt{build\_design\_pptx.py}\;\text{reference-doc（設計落在母片／版式層）} \to \textbf{\texttt{check\_reference\_doc.py} 閘} \to \texttt{pandoc -t pptx --reference-doc} \to \text{後處理三件套}(\texttt{fix\_ea\_font} \to \texttt{fix\_rpr\_order} \to \texttt{fix\_dark\_slide\_text})\;(\to \S\text{pptx-md})$$
$$\texttt{pptx-html}: \text{dashiai SOP} + \textbf{copyKeys checklist 終檢強制} + \textbf{無據數字／宣稱閘} + \text{images×slots 核對}\;(\to \S\text{dashiAI})$$
$$\texttt{html}: \geq 3\;\text{主題 A/B 小樣} \to \text{逐頁版式對照表} \to \text{單檔 HTML（主題 token＋版式 CSS 內嵌，密度地板）} \to \text{playwright/Chrome} \texttt{--print-to-pdf} \text{ 出有文字層 PDF}\;(\to \S\text{html-deck})$$
$$\texttt{image}: \text{image-create 逐頁} \to \text{逐頁校中文筆畫}$$

## Step 5: VisualQA（強制 ≥1 輪 fix-and-verify）

$$\text{轉圖}（\to \texttt{deck-quality-gates} \S S12，\text{備援 MUST 讀 }\texttt{deck-craft} \S\text{四}，\text{路徑以參數傳入}） \to \text{Read 圖親驗} \to \text{修} \to \text{重轉}$$
$$\text{驗收雙準}: \text{真 PowerPoint 能開} \succ \text{驗證器}\quad\wedge\quad \text{pptx 類解壓數 } \texttt{<a:t>}\;\text{證可編輯}；\;\texttt{html}\;\text{類 PDF } \texttt{pdftotext} \neq \varnothing$$
$$\text{QualityGates}_{\forall type}\;(\text{MUST 逐項} \to \texttt{deck-craft.formula.md} \S\text{QualityGates})；\;\text{SharedGates}_{\forall type}\;(\text{MUST 逐項} \to \texttt{deck-quality-gates} \S S4\text{–}S10)$$
$$\text{SubagentFactCheck}（\text{子代理建頁}，\text{MUST} \to \S S13）；\;\text{成果類措辭}\;(\to \S S14)$$

$$\text{MechGates}_4（\text{轉圖後、目視前；任一 FAIL 禁進目視}）: \underbrace{\text{留白}}_{\text{PNG，全 type}} \wedge \underbrace{\text{重疊} \wedge \text{長寬比} \wedge \text{溢出}}_{\text{僅 .pptx 三型}} = \texttt{scripts/gates/\{measure-whitespace,check-overlap,check-aspect,check-overflow\}.py} \to \text{exit } 0\;(\to \S C1)$$

$$\text{IterateAfterHandTune}（\text{使用者已於 PowerPoint 手調並存檔}） \to \S C3；\quad\text{GeomFeedback}（\exists\;\text{使用者手校版}） \to \S C2,\;\S P6$$

## Step 6: Deliver + Explain（說明義務，≤5 行，不深不多）

$$\text{Deliver} = \{\text{路徑},\;type,\;engine,\;\texttt{<a:t>}/\text{文字層計數},\;\text{QA 輪次},\;\text{四閘紀錄}+\text{看圖親驗局部裁圖}\} \;\oplus\; \text{Explain}\;(\text{刪減範圍} \to \S S11)$$

$$\text{Explain} = \begin{cases} \text{選了哪個 type、為什麼（依需求推得的判準一句）} \\ \text{可編輯範圍（哪些能在 PowerPoint 直接改、哪些不能）} \\ \text{額外操作提示（例：SVG 需「轉換為圖形」；目錄 F9；image 頁改字需整頁重生；dashiai AGPL 僅內部）} \\ \text{一句替代建議（若需求變，改用哪個 type）} \end{cases}$$
