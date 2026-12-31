---
name: video-review-template
description: "影片審閱包模板：script（逐字稿先行）＋formula-def＋review 三檔＋diagrams 圖稿；新片與退回 fdef／逐字稿階段的片一律照此送審。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, video-script-template, teach-style, video-audit]
related: [video-plan, video-update, video-create, agent-role-teach-director, text-to-template, video-slate-ledger]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# video-review-template（影片審閱包：逐字稿・定義・審查）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 製作目錄 `review-{yyMMdd}/` 三檔（呈現順序即此序）：`script.md`（逐字稿＋逐幕 UI 規格）、`formula-def.md`（極簡 formula：定義／架構／流程／規則）、`review.md`（審查：不一致／根因／閘缺口）；另 `diagrams/`（complete 等級圖稿 PNG＋`manifest.yaml`） |
| 讀者 | 使用者（審 script 逐字稿與 diagrams 圖稿；formula-def 為 AI 自審底稿，使用者不需審）；寫稿 AI（`agent-role-teach-director`）；稽核 `video-audit/scripts/review_pack_gate.py` |
| 定位 | 「重新回到 formula def／逐字稿階段」與「新片立項」的唯一送審格式；樣本＝006 AI 代理片 `.ai-core/videos/ai-brain/resources/260101-demo-929938/review-261126/`（三檔骨架各照同名檔） |
| 目標 | 使用者幾分鐘內看出：這部片在講什麼系統（四面）、口白講什麼、畫面放什麼完整圖、哪裡不一致 |
## 規則
$$R_1:\;\text{新片}\vee\text{退回 fdef／逐字稿}\Rightarrow\texttt{review-\{yyMMdd\}/}\{\text{script},\text{formula-def},\text{review}\}+\texttt{diagrams/}，\text{範圍}=\text{有口白的片（已公開片只補文件不重渲）}；\;\text{無口白公式短片}\Rightarrow\text{不送講稿，直接送樣片}；\;∵\;\text{使用者需對照最新版內容；沒有口白的片看講稿判斷不了，看樣片最快}；\;\text{執行者}=\texttt{review\_pack\_gate.py}$$
$$\text{FormulaShortRoute}:\;\text{無口白公式短片的製作與送樣前自檢}\Rightarrow\text{Read }\texttt{video-script-template/references/formula-short-law.formula.md}；\;\text{派工單附其全文}$$
$$\text{ReviewLinkLaw}:\;\text{請使用者看樣片／正片／封面}\Rightarrow\text{同一則給 Google Drive 資料夾網址＋檔名（連結格式 }[檔名](url)\text{）；審稿檔給完整路徑；}\neg\text{只寫「到某視窗看」}；\;∵\;\text{使用者在卷軸裡回覆，沒有連結不知道去哪看}$$
$$R_2:\;\text{三檔}\;\texttt{\#\#}\;\text{段主名與順序}=\text{骨架}，\neg(\text{刪段}\vee\text{改序}\vee\text{自加段})；\;∵\;\text{固定骨架才能幾分鐘內看出不一致}；\;\text{執行者}=\texttt{review\_pack\_gate.py}\;T1\text{–}T3$$
$$R_3:\;\text{交審}\Leftarrow\texttt{submit}\;\text{exit 0}\wedge\texttt{ready}\;\text{exit 0}，\text{判準}=\text{審片帳三源，衝突以新為準}；\;∵\;\text{稿未過閘就送審等於讓使用者重複評論}；\;\text{執行者}=\texttt{review\_pack\_gate.py}\;L0\text{–}L5\text{＋}\texttt{audit\_all.py}$$
$$R_4:\;\text{呈現序}=\text{script}\prec\text{formula-def}\prec\text{review}\prec\text{diagrams}，\text{只排順序，審核範圍照 ApprovalTickLaw}；\;∵\;\text{使用者讀逐字稿最快抓到問題；減少高階模型消耗、防止上下文汙染}；\;\text{執行者}=\texttt{review\_pack\_gate.py}\;O1$$
$$R_5:\;\text{生片／重渲}\Leftarrow\text{script、diagrams 皆}\;approved\wedge hash\text{相符}，\text{只有使用者明示審過才勾}；\;\text{審過後改的每一句}\Rightarrow\text{寫進}\;\texttt{script-changes.json}\;\text{並在送審訊息列原句與新句}（\texttt{script\_diff.py film｜pack}）；\;∵\;\text{勾綁內容版本，改稿自動失效}；\;\text{執行者}=\texttt{review\_pack\_gate.py require}\;(\text{exit 8})$$
$$R_6:\;\text{formula-def 四面齊（定義／架構／流程／規則），架構＝名詞、流程＝動詞，圖稿未 approved 不入片}；\;∵\;\text{寫不出一面代表系統未想清}；\;\text{執行者}=\texttt{review\_pack\_gate.py}\;F1\text{／}F2\text{／}D1$$
## 架構
`video-audit/scripts/review_pack_gate.py`（check／submit／ready／stamp／approve／revoke／require）＋`audit_all.py`｜骨架 `references/{script,formula-def,review}.md`｜帳 `video-slate.yaml`、`review-notes.json`、`review-lessons.yaml`｜案例 `resources/ledgers/cases.ndjson`｜入口 `video-plan`、`video-update`、`/task-run -w review`
## 何時產生（ReviewPackLaw）
- 入口：`video-plan` Step 5（新片）、`video-update` Step 0.5（重出回 fdef／講稿）、`/task-run -w review`（審片退回）、使用者要求補齊。
- **範圍（R₁ 全部片）**含已公開、已渲染未公開片：供使用者對照最新版內容，只補文件、不重渲、不改 YouTube。
- 帳本 `slate.fdef` 是審核狀態正本（`state`／`quote`／`ts`）；`formula-def.md` 是內容正本，`fdef` 欄位寫它的摘要。使用者 OK 後跑 `review_pack_gate.py stamp {審閱包}` 記內容指紋（FdefRedoOnDrift）。
- 核准後同一輪排進渲染名單：`script.md` 講稿段＋幕表照 `video-script-template` 轉成 `design/script.md`（渲染鏈只讀 design/），審閱包留作出處不再改；渲染名單每次從審稿勾勾狀態重算（`review_pack_gate.py require` OK 且未渲），不照抄交接文字。

## 落點與骨架鎖（ReviewPackLocationLaw／TemplateLockLaw）
$$\text{ReviewPackLocationLaw}:\;\text{落點}=\texttt{\textasciitilde/.ai-core/videos/\{domain\}/resources/\{slug\}/review-\{yyMMdd\}/}\{\texttt{script.md},\texttt{formula-def.md},\texttt{review.md},\texttt{diagrams/}\}；\;\text{最新版}=\max(\text{日期})；\;\text{舊版保留不刪}$$
$$\text{TemplateLockLaw}:\;\forall\,\text{三檔}:\;\text{`## ` 段主名（括號前文字）與順序}=\texttt{references/\{script|formula-def|review\}.md}\text{ 骨架}；\;\text{寫不出}\to\text{「不適用：理由」／「無」}；\;\neg(\text{刪段}\vee\text{改序}\vee\text{自加段})$$
- 額外資訊（版本差異、事實查證、改了什麼）放 `review.md` 既有段內；條件段只有 script 的「架構節點」「概念演化鏈」可省。
- 機械閘：`review_pack_gate.py` T1（缺段）、T2（順序錯）、T3（自加段），預設 FAIL。審閱包階段（尚無 `design/`）時 `audit_all.py` 的 `script_of` 退讀最新 `review-*/script.md`。

## 交審閘（SubmitGateLaw＋LedgerMapLaw）
$$\text{交審}(P)\Leftarrow\texttt{submit}(P)=\underbrace{\texttt{check --require}}_{\text{結構＋L0–L4}}\wedge\underbrace{\texttt{audit\_all --script }P/\text{script.md}}_{\text{稿面閘：Complete・Pool・Source・Bilingual・Barrier・Depth・Recall・Stance・Route・Card・Persona}}；\;\text{送審訊息前 }\texttt{ready}(P)=\text{戳記 pass}\wedge\text{hash}=h(\text{三檔本文}+\text{圖})\wedge\text{圖閘 D2–D4 現跑過}$$
- **起稿**：講稿從上一個「已審、已改好」的版本出發（上一版審稿包＋其後審片意見），不從成片 `design/script.md` 照抄；`review.md` 的 `## 審片帳對照` 逐條寫怎麼改。
- **審片帳三源（單一來源各一）**：①該片 `review-notes.json` 全條（含已關，RN:R{n}）②帳本 `video-slate.yaml` 該片 `feedback[]` 意見事件、尚未併入 RN 者（FB:{序}，accept／hold／drop 不算）③跨片審片律 `~/.ai-core/videos/review-lessons.yaml` 規則帳＋案例流水帳 `review-lesson-cases`（XL:X{nn}＝案例 id，`review_lessons.py list` 讀出；依 channels／genres／from_slug／except 選適用條，新片也套）。審片意見含「所有影片／每一部／之後都／不再贅述」→ 同輪加一條跨片律；沒寫這些字的有用建議，也由開發端同輪判落點（`review-notes-law` LandRule）。
- **判準＝符合審片帳內容；衝突以新為準**（ConflictNewerWinsLaw）：同主題意見互相衝突 → 舊條判定寫「已被 {新條帳號} 取代」，不算未符合，閘不因舊條擋；取代方不在帳、本身未符合或比舊條早 → L5。
- **閘碼**：L0 缺對照表｜L1 帳本適用條未列｜L2 判定非「符合／已修／不適用」｜L3 符合缺講稿位置、不適用缺理由｜L4 跨片律 forbid 命中或缺 require（機械抽查，表上寫符合照擋；已被取代者免）｜L5 取代無效。`check` 預設 WARN（舊包在 audit_all 只提醒）、`--require`／`submit` FAIL。
- **稿面閘讀審稿包講稿**：`audit_all.py {製作目錄} --script {包}/script.md` 建影子目錄（最新版本目錄 symlink、`design/script.md` 換新稿、`work/` 空），不寫戳記、不碰原片；改稿後已過期的舊字幕／組片秒數／成片不帶入影子目錄；成片 design 稿過閘不代表審稿包講稿過閘。
- **送審掛點**：入口同〈何時產生〉，另含任何「請使用者審稿」的 turn／plain：先 `review_pack_gate.py submit {包}` exit 0（含圖：中文版齊 D3（先送中文圖，稿與圖通過後才做英文圖，時點＝ok-flow-law）、`review.md` `## 產物` 自動附圖連結 D4、首字大寫 D2），列入送審清單前 `ready {包}` exit 0；`approve` 遇未過 `ready` 仍照使用者意思打勾但印 ⚠。
## 呈現順序（ScriptFirstReviewLaw）
$$\text{ScriptFirstReviewLaw}:\text{送審呈現序}=\texttt{script.md}\prec\texttt{formula-def.md}\prec\texttt{review.md}\prec\texttt{diagrams/}；\;\text{只排順序，審核範圍照 ApprovalTickLaw}$$
適用送審的審閱包、T1／turn／plain 引用審閱檔、審查清單逐部給連結、`review.md` 的 `## 產物` 段：逐字稿路徑一律在前。formula-def 由 AI 自審、不請使用者看；寫稿仍可先定 formula-def 再寫逐字稿（製作順序不受限）。機械閘：`review_pack_gate.py` O1（`## 產物` 段 formula-def 排在 script 前 → 預設 WARN、`--require` FAIL）。
## 待審清單（ReviewPathsLaw）
$$\text{ReviewPaths}(n{=}5)=\text{未公開}\wedge\text{未勾（講稿／圖任一）}\wedge\text{交審閘過}\;\text{依 }U\times I\text{（research score）}\to\forall V:\;\text{理由}\prec\text{逐字稿}\prec\text{審查}\prec\forall j:\text{圖}_j(\text{中}\to\text{英})；\;\neg\text{圖}\to\text{缺圖表＋原因}$$
- 入口＝發片系列帳 `/video-slate-ledger`：`video_slate.py review --paths [-n 5]`；案例見 `resources/ledgers/cases.ndjson`。
## 審稿勾勾（ApprovalTickLaw）
$$\text{ApprovalTickLaw}:\;\text{使用者審}=\{\texttt{script.md},\texttt{diagrams/}\}\;\wedge\;\texttt{formula-def.md}=\text{AI 自審（F1／F2／S2／DR1 機械閘，不要求勾）}；\;\text{生片／重渲}(V)\Leftarrow\text{最新 review-pack 逐字稿與圖皆 }\texttt{approved: true}\wedge\text{hash 與本文／圖檔相符}；\;\text{未勾}\vee\text{勾後本文或圖改}\Rightarrow\text{擋（exit 8）}$$
- **UserReviewScopeLaw**：使用者只審逐字稿（含幕表）與圖表；formula-def（每幕呈現／定義架構流程規則）是分鏡與 AI 自審項，`require` 不看它的 `approved`，不得因它未勾擋渲或請使用者回「formula OK」；`slate.fdef` 不再列使用者待審。已勾的舊片不受影響（欄位保留）。
- **欄位**（不過度設計，pareto；script 與 formula-def 各自 frontmatter（formula-def 的勾僅舊片殘留、不再要求）；圖記在 `diagrams/manifest.yaml` 頂層，同三欄、hash 算 `diagrams/` 頂層中文版 svg／png，`*.en.*` 不算）：`approved: false｜true`、`approved_at: YYYY-MM-DD`、`approved_hash: {本文 sha1 前 12 碼}`。新稿預設 `approved: false`；缺欄＝未勾（舊審稿包自然未勾，不批次代勾）。
- **approval 綁內容版本**：hash 只算 frontmatter 以外的本文（status 等 frontmatter 改動不影響）；本文被改或圖重產即失效、要重審：照常改稿，使用者再次審過才重勾。
- **誰能勾**：只有使用者明示審過（講稿＋圖都看過；或明示授權）才由 AI 跑下列指令；AI 自行勾＝違律。使用者也可手改 `approved: true`，閘於下次檢查補寫 hash（首次採信，之後綁內容）。
- **指令**：`python3 {video-audit}/scripts/review_pack_gate.py approve {片代號} [script|formula-def|diagrams|all]`（預設 all＝script＋diagrams；formula-def 可點名但不要求；圖閘 D2／D3 不過拒勾）；拿勾 `revoke`；查 `require {片代號|製作目錄|vN}`。
- **閘掛點**（`require` 同擋圖未勾／失效與圖閘 D2／D3 不過）：`video-create` 的 `run_v6.sh`（exit 8，最前段）、`rerun_v6_chain.sh`（exit 8，clause_cues 之前）、`video-audit` 的 `audit_all.py --prerender`（排渲入口，報 `Approval` 不過）。無越過變數。
$$\text{PendingMarkLaw}: \text{審稿期 AI 改 script.md}\to\text{同輪 }\texttt{note\_pending.py mark}（\text{藍底新、黃底刪除線；對上次審過稿累加}）；\;\text{首改前 mark 立基底}\mid\texttt{--base-rev}；\;\text{大改}=\text{clean}\to\text{改}\to\text{mark}；\;\text{有標記}\to\text{tick=pending}；\;\text{使用者審過}\to\texttt{approve}（\text{自動歸零}）$$
- **豁免**：展示片（`design/room.json`／spec `'demo': True`）；無審稿包的舊片（不適用，下次退回 fdef／逐字稿補包時起算）。
- 與既有的關係：帳本 `slate.fdef` 與 `review_pack_gate.py stamp`（DR1）照舊；本勾勾是渲染前的總閘，逐檔、逐字稿也要勾。
## 骨架（三檔，`/text-to-template video-review --variant {script|fdef|review}`）
| 檔 | 骨架 | 必有段 |
|---|---|---|
| `script.md` | `references/script.md` | 主旨、回顧、主題卡、真理判準、TruthDensityGate、前備鋪陳、講稿、畫面 UI 規格、圖稿、片長估算（入口片加架構節點；教學片加概念演化鏈） |
| `formula-def.md` | `references/formula-def.md` | 主題、定義、架構、流程、規則、分類定案理由、UI 語意律、真理、節拍／範圍 |
| `review.md` | `references/review.md` | 結論、不一致清單、根因、閘為何沒擋、建議補的閘、審片帳對照（交審必有，L0）、產物 |
## 寫法規則
1. **四面齊（FourFaceLaw，R₆）**：formula-def 的 `## 定義`、`## 架構`、`## 流程`、`## 規則`，題目不是系統類（例：單一事實、心靈實踐）某面寫不出 → 該段寫一行 `不適用：{理由}`。
2. **架構＝名詞、流程＝動詞（TaxonomyLaw）**：架構段列「沒在跑也擺在那」的零件；規劃、迴圈、觸發這類「會發生的事」一律進流程。架構段要附一行**窮盡**（系統裡任何東西都屬其中一類）與一行**互斥**（兩兩職責不重疊）；講稿同層出現清單外的新項（第五種）＝退件。
3. **觸發並列寫 OR**：多個入口任一即可 → formula 寫 `(\text{A}\lor\text{B}\lor\text{C})_{\text{並列 OR}}`，畫面三格同一欄、同一 x、無編號、匯入同一節點；禁用編號箭頭（`flow`）畫並列選項（EdgeSemanticsLaw）。
4. **講稿簡單提、畫面放 complete 完整圖（R5）**：口白只點名；架構圖、流程泳道、規則標註、定義對位四面都要有一幕畫面（`## 畫面 UI 規格` 幕表的幕名含「架構／流程或泳道／規則／定義」），細節全在畫面。
5. **UI 語意律**：formula-def `## UI 語意律` 一行定義每種線的意思（→ 時間先後；並排匯入＝OR；↺＝迴圈；框中框＝包含；虛線＝資料往來；顏色＝哪個零件）；script `## 畫面 UI 規格` 開頭照抄成「全片語意律」，每幕守。
6. **covers 不再標「接下來」（CoverConsistency）**：帳本 covers 已併入本片的主題，`## 前備鋪陳` 處理欄不准寫「預告」；只預告未併入的主題。
7. **術語兩側分工**：formula 與畫面標籤用系統正名（例：停止）；口白可用比喻（例：「睡」），但 script 主旨段要註明對應，避免下游系列專有詞（心跳系列的「睡／作夢」）被預支。
8. **圖稿先審（DiagramReviewLaw，R₆ 未 approved 不入片）**：（2 張以上架構／流程圖＝教學動態風，逐字稿檔頭寫 `style: dialogue-explainer-style`，SVG 分組照 `motion-explainer-style` DiagramOneSourceLaw；ST1／ST2 提醒）complete 等級圖以程式精雕（SVG／matplotlib／kit graph 皆可；產生器放 `diagrams/src/`）輸出 PNG 到 `diagrams/`，`manifest.yaml` 每張 `status: pending`。先送中文圖（`{x}.png`），稿與圖通過後才做英文圖（`{x}.en.png`），渲前須中英成對（ok-flow-law）；英文版圖（`*.en.svg／.png`）首字大寫（EnglishCapsLaw）：每個標籤以及任何分隔符號（含冒號、「·」）後首字大寫，括號內小寫；專有名詞縮寫（AI、Anthropic）照寫；改產生器重產，禁手改 PNG；機械閘 review_pack_gate D2（大寫）／D3（送審查中文版、渲前查成對）。中文版圖、英文版圖與畫面字裡的 Token 首字一律大寫（TermCapsLaw，D5／D6；規則與例外 SSOT＝`video-audit/scripts/term_caps.py`）。
9. **review.md 每條自帶時間或行號**：不一致清單格式＝`{時間或行號} {幕／元件}｜{錯在哪}`；根因用 R1…；閘缺口指到 `skill/檔:行`；建議閘用 G1…，只描述不實作（實作另走 skill-update）。
10. **語型必圖解（IllustrateLaw，SSOT＝`teach-style/references/teach-ui-catalog.formula.md` §13）**：講稿出現可畫過程（變糊、公式、比大小、A→B）→ 該幕動態圖解；具體小物件 → 畫成 prop／screen，後文再提「重現」；拆解整體 → 開頭先秀整體結構圖（圓餅等）、結尾同圖拼回＋亮起；列舉感官／分類 → 每項圖示；表格數據 → 標「示意」或附來源；易混分類 → 畫分界線。寫在 `## 畫面 UI 規格` 元件欄＋節點欄；刻意不畫寫 `免圖解：理由`。
11. **可讀律（LegibleUiLaw，SSOT＝`teach-style/references/teach-ui-catalog.formula.md` §14）**：英文片 UI 每個中文都配英文、擠就只留英文（只留中文＝禁止）；畫面不放片號／帳本號（回顧別片用白話）；不放縮圖空殼（要回顧就整幕重放）；資訊密度預算——三分鐘片表格 ≤ 1、首見大圖 ≤ 6、一幕一張大圖、連續大圖幕 < 3，不是每句都配 UI。幕表寫完先想「觀眾這 20 秒讀得完嗎」；機械閘＝UiGate U13–U16。
12. 中文全形標點、中英數間空格；formula 用 LaTeX、內容中文（MiniDefLaw）；不另產白話檔（videos-contract R7：本包三檔即使用者審閱面）。
## 反例
- ✗ 架構段列「記憶、工具、計畫、迴圈」再加「觸發」→ 名詞動詞混列、第五項無處放（006 v3 R1）
- ✗ 三種觸發用 `flow` 橫排編號箭頭（觀眾以為依序執行）；幕上寫 `'cmp': False` 關掉比較閘卻不留理由
- ✗ 入口片的「完整架構圖」畫成以 AGENT 為中心的課程星狀圖（應是系統本身的架構，課程節點掛在系統節點上）
## 自檢
只看 formula-def 四段，能不能畫出這個系統的架構圖與一圈流程？只看 script 幕表，能不能說出每一幕畫面上每條線代表什麼？兩題都能＝合格。
## 機械閘
`python3 {video-audit}/scripts/review_pack_gate.py check {review-yyMMdd 目錄|製作目錄}`（SSOT＝`video-audit/references/review-pack-gate.formula.md`）：RP1 三檔齊、F1 四面、F2 窮盡互斥、S1 UI 規格四面幕、S2 語意律、E1 並列用 flow、E2 cmp 無理由、C1 covers 標預告、D1 圖稿未核准入片、D2／D3／D4 英文首字大寫／中文版齊（渲前中英成對）／審稿頁圖連結、DR1 核准後內容漂移、T1／T2／T3 骨架鎖、O1 逐字稿先行、I1–I6 語型必圖解、L0–L4 審片帳對照（O1／I／L 於 `--require` 時 FAIL）。exit 1 不送審、不進 TTS。
## 流程
$$\delta(\text{video-review-template})=\text{新片}\vee\text{退回 fdef／逐字稿}\to\texttt{review-yyMMdd/}\{\text{script}(\text{口白點名}+\text{complete 幕表})\prec\text{formula-def}(\text{定義・架構・流程・規則・語意律})\prec\text{review}\}+\text{diagrams}(\text{pending}\to\text{approved})\to\texttt{review\_pack\_gate submit}(\text{審片帳對照}\wedge\text{稿面閘})\to\texttt{ready}\to\text{使用者審}$$
