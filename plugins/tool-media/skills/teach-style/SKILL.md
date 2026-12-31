---
name: teach-style
description: "教學片風格（＝mece＋truth）：原子主題＋前備拆分＋complete（3W／時間／空間），生成前先產內容 formula 停等使用者審，終點「這就是宇宙真理」。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, references/complete-depth-engine.formula.md, references/humor-tone.formula.md, references/teach-ui-catalog.formula.md, references/mind-stance.formula.md, ../styles-contract/references/five-elements.formula.md]
style-refs: [epic-style]
related: [epic-style, motion-explainer-style, dialogue-explainer-style, style-audit, video-audit, agent-role-teach-director, video-script-template, note-prereq, note-to-topics, video-slate-ledger, video-create]
type: style
media: [video, image]
context-cost: medium
iteration: eternal
scope: tool
persona: fos
---

# teach-style（教學片風格）

## 定義

$$\delta(\text{teach-style})=\text{AtomLaw}(\text{原子}+\text{前備拆分})\to\text{complete}(3W\oplus\text{時間}\oplus\text{空間})\to\text{DepthGate（過薄併題）}\to\underbrace{\text{ContentFormulaGate}}_{\text{first user gate，停審}}\to\text{Script}(\text{teach-director}：\text{TruthFrame}+\text{六步})\to\text{Look}\to\text{Review}\to\text{「這就是宇宙真理」}$$

> **參考大片**：`style-refs: [epic-style]`，只借其 Lend 段（能量含主持人求真能量、對比與寧靜節拍、MirrorTest、主旨不說出口）；EpicGate、英雄弧、母題不適用，epic 列只當優化點、不擋片（styles-contract §5 MixLaw）。
> **心靈科學教學片**：目標是共鳴重於完整，並自動加載 `epic-style` Craft 子集（SSOT＝`references/teach-ui-catalog.formula.md` §8；UI 依 §2／§7，閘＝UiGate U6／U7）。

## 規則

$$R_1（\text{原子與片長}）:\;\text{AtomLaw}:\text{一部＝一個原子主題}；\;\text{前備}\notin\text{頻道基準線}\Rightarrow\text{拆成更前面的原子主題，拆到不可再拆}；\;\neg\text{系列名}（\text{片名不掛、不寫「A 系列之一」}）；\;\text{脈絡由發片帳本}\;\texttt{video-slate-ledger}\;\text{承載}；\;\text{DepthGate}:\text{拍片單位}=\text{章}=\{\text{相鄰原子}\}；\;\texttt{scripts/depth\_engine.py}\to\text{過薄}\Rightarrow\begin{cases}D1\,\text{片長}\vee D2\,\text{機制層原來如此}&\text{併相鄰原子成約 3 分鐘章節（MergeLaw）}\\D8\,\text{概念演化鏈}&\text{補演化鏈（LineageLaw），有所本，不併題}\end{cases}；\;\neg\text{灌水}（\text{用 UU 吐槽、重講隱喻、操作清單補長度}）；\;\text{門檻與併章寫帳}=\texttt{references/complete-depth-engine.formula.md}\;\S1\text{–}2；\;\text{AtomLengthLaw}:\approx3\,\text{min}（\text{目標 }180\,s；>195\,s\text{ 警告；}>225\,s\text{ FAIL}）；\;\text{complete}\wedge\text{接近 truth 必須在 3 分鐘內達成，不准為了 complete 拉長}；\;\text{量法}=\text{寫稿}\;D9\to\text{成片}\;\texttt{complete\_gate.py}\;C5；\;\text{超標}\Rightarrow\text{LongTriage}：B1\;\text{先砍枝節}\to B2\;\text{仍}>225\,s\vee\text{一片含}\geq2\text{ 個可各自成立的真理}\Rightarrow\text{SplitLaw}（\text{砍法}=\texttt{video-audit/references/complete-gate.formula.md}\;\S3.5）；\;\text{ChapterMergeLaw}:\text{併章的唯一決策者}=\text{本 skill}；\;\text{併定即 AutoChain}\;\texttt{video\_slate.py chapter}；\;\text{觸發}=\text{video-create Step 0.2／0.9}\vee\text{video-update SlowTriage A1}；\;∵\;\text{一片只講一個原子主題，太薄先併、太多先拆，才能 3 分鐘帶出真理}；\;\text{執行者＝note-prereq／video_slate.py split／merge；DepthGate 自律}$$

$$R_2（\text{complete}）:\;\text{CompleteLaw}:\texttt{-w complete}\;\text{在三軸都齊}=\underbrace{3W}_{\text{What·Why·How}}\oplus\underbrace{\text{時間結構}}_{\text{誕生節點·上一代主流·世代改良}}\oplus\underbrace{\text{空間結構}}_{\text{上下限·邊界·適用／不適用·衍生下一代}}；\;\text{每格一兩句即可，求齊不求長}；\;\text{GenerationLaw}:\forall\,\text{世代}\;g_i:\{\text{誕生時間},\;g_{i-1}\;\text{的主流},\;\text{比}\;g_{i-1}\;\text{好在哪},\;\text{缺點}\;\vee\;\text{上下限／邊界},\;\text{適用範圍}\}\Rightarrow\text{邊界}\to\text{衍生}\;g_{i+1}；\;\text{寫稿}=\texttt{agent-role-teach-director}\;(\text{TruthDensityGate}+\text{TruthFrame}+\text{六步 15/15/20/20/20/10})\to\texttt{/text-to-template video-script --variant explainer|mind}\to\texttt{design/script.md}；\;∵\;\text{三軸與世代遞迴齊備，講稿才有深度與可核對的演化鏈}；\;\text{執行者＝depth_engine.py／complete_gate.py}$$

$$R_3（\text{先審再做}）:\;\text{ContentFormulaGate（CFG）}:\text{PrereqGate}\to\texttt{video\_slate.py fdef}\;(\text{帳本 slate.fdef，LaTeX 中文}\leq5\text{ 列})\to\texttt{review}\;\text{總表}\to\textbf{STOP}\to\begin{cases}\text{OK}&\to\texttt{fdef --ok --quote}\to\text{FUG}\to\text{Script}\\ \#n\;\text{改}&\to\text{改欄位再 review}\\ \#n\;\text{不拍}&\to\text{帳本 hold／換題}\end{cases}；\;\text{CFG 未過}\Rightarrow\neg\{\text{FUG},\text{寫稿},\text{渲染}\}；\;\text{審閱包未核准}\Rightarrow\neg\{\text{轉成}\;\texttt{design/script.md},\text{渲染}\}（\text{包內}\;\texttt{script.md}\;\text{照寫，送審用}）；\;\neg\text{使用者 OK}\Rightarrow\neg\texttt{cfg\_gate.py approve}；\;\text{ReviewPackLaw}:\text{新片}\vee\text{退回 fdef／逐字稿}\Rightarrow\texttt{review-\{yyMMdd\}/}\{\text{formula-def},\text{script},\text{review}\}+\texttt{diagrams/}\;(\texttt{video-review-template})\to\texttt{review\_pack\_gate.py submit}\;(\text{審片帳對照}\wedge\text{稿面閘})\to\textbf{STOP}\;\text{使用者審}；\;\text{PrereqGate}:ch\in\{ai\text{-}brain,mind\text{-}science\}\wedge\text{brief 為主題／note}\Rightarrow\text{讀或 AutoChain}\;\texttt{/note-prereq \{目標\} --channel \{ch\}}\to\text{formula 的「前備」欄＋FUG 閘頂一行}；\;\neg\text{擋片}；\;\text{SSOT}=\texttt{notes-contract/references/note-prereq.formula.md §6}；\;∵\;\text{內容先經使用者審，前備未鋪先揭露}；\;\text{執行者＝cfg_gate.py check／review_pack_gate.py submit}$$

$$R_4（\text{UU 與片尾}）:\;\text{Outro}_{teach}=\text{〈OutroBlock〉模板}，\text{總長 15–22 s；渲染機制}=\texttt{video-endcard-template}\;\text{OutroCardLaw}；\;\text{下一步卡只接同頻道的片（NextCardLaw）}；\;\text{UuGraspLaw}_{mind}=|\text{UU 句}|\in[6,10]\;\wedge\;\geq1\times\langle\text{UU 不懂}\to\text{追問}\to\text{主持人用 UU 聽得懂的比喻（食物、肉肉）}\to\text{UU 懂了／複述}\rangle\;\wedge\;\forall\,\text{新概念}:\text{UU 發問或複述}\geq1；\;∵\;\text{UU 聽得懂才算講完}；\;\text{執行者＝bilingual-layout-law 之閘；humor_lint.py／person_lint.py}$$

$$R_5（\text{UI}）:\;\text{TeachUiCatalog}:\forall\,\text{講解幕}:\text{講稿句}\xrightarrow{\text{觸發表}}\text{UI}\to\texttt{ui\_gate.py}；\;\text{每幕至少一個感受層主視覺，字卡}=\text{最後手段}；\;\text{SSOT}=\texttt{references/teach-ui-catalog.formula.md}（\text{全檔}）；\;∵\;\text{字卡吸收效率最低}；\;\text{執行者＝ui_gate.py check（build_v6.py 組片自動跑，FAIL 擋）}$$

$$R_6（\text{語氣與立場}）:\;\text{MindStanceLaw}\wedge\text{HumorToneLaw}\wedge\text{EngageLaw}\wedge\text{PersonShiftLaw}：\text{教學片主持人連講}>40\,s\Rightarrow\text{必要時補一處吐槽或互動，專業教學優先}；\text{心靈科學片不說「未經科學驗證」、不洩漏住處與財物、主持人不嗆大 UU、對 UU 說「你」後先過「我們」再對觀眾}；\;\text{見 }\texttt{references/mind-stance.formula.md}\text{、}\texttt{references/humor-tone.formula.md}；\;∵\;\text{把本人體悟講成定論或嘲笑角色會傷害信任}；\;\text{執行者＝mind_stance_lint.py／humor_lint.py／person_lint.py}$$

## 架構

| 格 | 內容 |
|---|---|
| scripts | `scripts/ui_gate.py`、`cfg_gate.py`、`depth_engine.py`、`complete_gate.py`、`review_pack_gate.py`、`humor_lint.py`、`person_lint.py` |
| references | `references/{complete-depth-engine,humor-tone,mind-stance,teach-ui-catalog}.formula.md` |
| ledgers | `resources/ledgers/cases.ndjson`（逐案條文與 FORBIDDEN 原文）、發片帳本 topics／fdef |

### Scope

| 項 | 值 |
|---|---|
| 頻道 | AI 大腦（必套）、心靈科學講解片（套）；旅遊生活預設不套（見 ChannelFit）。歸屬看講法：一般科學解釋的大腦／神經→AI 大腦；哲學／宗教／玄學／本人可實踐框架（能量法則、夢鴿同行線）→心靈科學；凡記憶與提升腦力→AI 大腦（SSOT＝`videos-contract` ChannelRouteLaw 講法軸） |
| 片種 | `explainer`、`lecture`（`video-create/references/types.yaml`） |
| 媒介 | video（講稿、幕表）＋ image（隱喻圖 look） |

### Look

- 隱喻圖：AI 大腦用 S1 賽博龐克、心靈用 S2 日系暖木（`styles-contract/references/style-templates.md`）；一片一組。
- 背景模式偏好：講概念＝html 圖解；講世代演進＝時間軸圖解（世代左→右）；講邊界＝上下限刻度圖。
- 選 UI 照 teach-ui-catalog：四層與字卡例外＝§1，觸發表與必配＝§2 UiPick，媒體元件＝§9，語型→圖解＝§13，畫面同步＝§15；只改 UI、不改講稿字幕。

### Lend（被參考時只借這幾項，不帶閘）

| 借出 | 對應列 |
|---|---|
| UI 律：EdgeSemanticsLaw、IllustrateLaw、LegibleUiLaw、UiSyncLaw（`references/teach-ui-catalog.formula.md` §12–§15）＋尺度對照參考值（§2） | T15、T17 |

> CFG、AtomLaw、DepthGate、TruthFrame、UU 對話與預告對話段、片長閘不借出：借用方（如 `motion-explainer-style`、`dialogue-explainer-style`）的稿另有來源與審核。長文的兩人對談講解片用 `dialogue-explainer-style`；本風格管一個概念的短教學。

### ChannelFit

| 原則 | AI 大腦 | 心靈科學 | 旅遊生活 |
|---|---|---|---|
| 原子主題＋前備拆分 | 必要 | 適用 | 不適用（記事片非知識鏈） |
| complete 3W | 必要 | 適用 | 選用（地點介紹） |
| 時間結構（誕生／上一代／世代） | 必要（架構天然迭代） | 適用，寫「源流」（例：八字的起源與流派） | 選用（地點歷史一句） |
| 空間結構（上下限／邊界／適用範圍） | 必要 | 必要（「機率不是判決書」本身就是邊界） | 選用（季節、人群適合度） |
| 不綁系列名＋帳本推下一部 | 必要 | 適用 | 適用（帳本推下一個地點即可） |
| CFG first user gate | 必要 | 必要 | 不設（不套 teach-style） |

## 流程

### 法則

> **選題就要先估片長（AtomSizing）**：CFG §6「深度預估」必填，含「預估片長」；一個原子＝一句真理＋一條演化鏈＋≤ 3 個機制層原來如此就夠撐 3 分鐘。題目一看就要講兩條演化鏈（例：「為什麼變笨」＋「三級解法」）＝兩個原子，先拆再各自併到 3 分鐘；預估過薄先併題再送審，不送單薄原子給使用者。
> **SplitLaw**：把多出來的真理／演化鏈拆成新原子（`video_slate.py split A B --axis focus --why` 或 `add` 新 idea），原片只留一條主線；拆出的原子進帳本排下一部，不在原片預告以外重講。

> 為何不綁系列名：系列名受限於當下知識（例：RAG、知識圖譜一演進整個系列就過時）；原子主題可獨立講完，前後脈絡靠前備樹與帳本串起來。例外：領域明確且穩定（如物理定律）才可在說明欄標系列，片名仍不掛。

> 缺點一時找不到 → 改找上下限與邊界（適用哪些範圍、哪些不適用），邊界自然導出下一代。架構／流程類題目最適合；單一概念至少寫出「誕生節點＋上一代主流＋邊界」。

- **送審件＝極簡 formula def（MiniDefLaw，SSOT＝`videos-contract` 同名律＋`references/fdef.template.md`）**：每部一塊 `$$\textbf{\#n}\;\begin{aligned}…\end{aligned}$$`，五列＝片名｜頻道｜片長、真理 ¬X∧Y、選材 {講}∖{不講}、拍點 →、？一題（可無）；全中文 `\text{}`。使用者只看這張總表，不看長表、白話檔、storyboard、草片。
- 原子範圍、併章、前備、演化鏈年份與出處、上下限、主題卡秒數、真理四拍細句——**不進送審件**：分別在帳本 topics（原子／前備／merged_into）、SourceGate、CompleteGate、講稿表頭由機器管。
- **機械閘**：`cfg_gate.py check` 讀 `fdef.state`（ok 過；pending／redo exit 5 擋寫稿與 `render.py full`）；改 fdef 內容自動回 pending＝重審，重出內容不變則維持 ok 不必重送。舊 `design/formula-def.md` 長表與 `content-formula.template.md` 詳版已停產，封存於 `references/archived/`（只供已核准舊片）。
- 批次規劃：`video-slate-ledger` 推下一批片時，逐部 `fdef` 入帳 → 一次 `review --out` 產一張總表送審（編號只屬該視圖，`map` 在檔頭）。
- 已生成未審的舊片：從 `design/script.md` 反推 formula 補審，審出缺口才重做。
- 真理判準先行（TruthCheck）：formula 就要寫出真理一句＋三判準（常識＝…；本片＝…／轉到人那句／接回身體｜內在），講稿表頭照抄成 `## 真理判準` 並標行號；三判準缺一不送審。真理段照四拍模板寫（TruthTemplate），片長吃緊時不砍。SSOT＝`video-audit/references/complete-gate.formula.md` §2／§2.5。

- **FourFaceLaw（G2）**：$\forall\,\text{片}:\{\text{定義},\text{架構},\text{流程},\text{規則}\}\subseteq\text{formula-def 段}\wedge\subseteq\text{畫面幕}$；非系統題某面寫「不適用：理由」。四面是「系統長什麼樣」，與 CompleteLaw 的三軸是兩回事，兩軸都要齊。
- **TaxonomyLaw（G1）**：片內任何「N 個零件／N 種」分類先定分類軸——架構＝名詞（沒在跑也在）、流程＝動詞（會發生）；規劃、迴圈、觸發屬流程。架構段附窮盡＋互斥各一句；講稿出現清單外同層新項＝退件。
- **講稿簡單提、畫面放 complete（R5）**：口白只點名；架構圖、流程泳道、規則標註、定義對位在畫面完整呈現。complete 等級圖以程式精雕（SVG／matplotlib／kit graph）輸出到 `review-*/diagrams/`，**DiagramReviewLaw**：`manifest.yaml` status＝approved 才准進影片（D1）。
- **術語兩側分工**：formula 與畫面標籤用系統正名（例：流程尾「停止」），口白可用比喻（「睡」），主旨段註明對應；避免預支下游系列的專有詞（心跳系列的睡／作夢）。

### PreGates

PrereqGate → ContentFormulaGate（停）。新做在 video-create Step 0.2、重出在 video-update Step 0.5 執行，CFG 通過（`cfg_gate.py check` exit 0）後才進 FUG／寫稿；渲染端由 `render.py` 再擋一次。

### Script

- 時間結構 → 六步「用途／為什麼用」；空間結構 → 「上下限／碰到邊界／怎麼突破」；衍生下一代 → 「挖坑預告（不講片名）」。
- LinkRatioLaw、頭三秒、梗、命理口徑照 five-elements §3；名字、簽名、語言讀 creator-profile。

### 預告對話段 OutroBlock（教學版）

```
【靜 1.0s】
【AI】【升】{UU 挖出的問題}          ← 本片沒回答、觀眾一定會想問的；中 ≤ 18 字／英 ≤ 14 words；從本片機制或邊界長出來，非泛問（「下一部拍什麼」）
{主持人承認是坑}／{方向一}，／{方向二}，／{方向三}。   ← 3 方向（＝3 張小卡，NextQuestionsLaw）、每個 ≤ 12 字；禁〈〉片名、禁「下一部就是」「請看」
【AI】{UU 收尾句}                    ← ≤ 10 字／8 words：接住三個方向做反應——吐槽（「三個坑？你在挖地道吧」）、反問、接本片梗、選邊或耍賴，每片不同；禁套句「我都想聽／兩個都要聽／I want both」
{頻道結尾語}                         ← 逐字取 creator-profile 頻道簽名欄，不在單片改
【靜 1.5s】
```

| 段 | 秒數 |
|---|---|
| UU 問題 | 2.5–4 |
| 主持人挖坑 | 5–8 |
| UU 收尾 | 1.5–2.5 |
| 結尾語 | 4–6（頻道固定） |

- 教學版的問題＝六步「碰到邊界／怎麼突破」之後仍開著的那一格（formula 空間結構的「衍生下一代」）；方向只講題材或疑問，系列順序表只給製作端看。
- 收尾句重複由 `video-audit` BilingualGate Q3 擋（套句、跨片相似 ≥ 0.8）。
- 寫稿前先問「UU 聽得懂嗎」：原子主題的講法以 UU 能懂為準；理解回合不是枝節，LongTriage B1「UU 超 2 句」不砍它（吐槽配額另計）。
- UU 的喜好梗（什麼都愛吃、最愛肉肉、聞到口水直流）可當比喻素材與反應，一片 ≤ 2 次，不搶主線。
- 回扣＋挖坑三句 ≤ 片長 10%（LinkRatioLaw）。UU 用中文 preset 或依片語言；語音、字幕、收尾卡一條龍渲染見 `video-endcard-template`，講稿只負責寫對話與 `design/endcard.yaml` 的 `pits`。

### Review（`style-audit` 逐列判；QG7 加看）

| # | 問 | 過 |
|---|---|---|
| T1 | 只講一個原子主題？片名無系列名？ | 是 |
| T2 | 極簡 formula def 已過 CFG（`cfg_gate.py check` exit 0：帳本 `slate.fdef.state＝ok`）？ | 是 |
| T3 | formula 3W／時間／空間三軸每格都有內容？ | 是 |
| T4 | 講稿每幕都對到 formula 一格，且無 formula 外新事實？ | 是 |
| T5 | TruthDensityGate 三問全過、機制層「原來可以這樣」≥4？`depth_engine.py` verdict≠過薄（含 D8 概念演化鏈三欄皆過）？ | 是 |
| T6 | 前備未鋪已揭露或補前情句？ | 是 |
| T7 | 回扣＋挖坑預告 ≤ 片長 10%？ | 是 |
| T8 | 終點有豁然開朗那一刻、梗在收尾？ | 是 |
| T9 | 片尾用預告對話段（UU 追問、主持人挖坑、無〈片名〉、方向＝3（1 須 pits_core）、UU 收尾句非套句）後接頻道結尾語？`bilingual_gate.py` Q1–Q3 | 是 |
| T10 | 跨片回顧 `video_recall.py check` PASS（≤ 1 處、≤ 片長 5 %、只引已發布、頻率與冷卻內，`videos-contract/references/recall-law.formula.md`）？ | 是 |
| T11 | 主題卡 ≤ 22 s（講稿 `## 主題卡` 宣告行，目標 ≤ 15 s）？`video-audit/scripts/complete_gate.py` C1 | 是 |
| T12 | 真理判準 3/3：顛覆常識、能轉到人、接回十年夢想（組裝 AI 的身體｜內在；心靈科學接主持人自身實證）？C2＋人工核定 | 是 |
| T13 | 片長 ≈ 3 分鐘：`complete_gate.py` C5 ≤ 225 s（> 195 s 警告→LongTriage 砍或拆）？ | 是 |
| T14 | 文獻 `source_gate.py` PASS：事實列主來源 L1／L2、說明欄複製區齊、無待查？ | 是 |
| T15 | UI 依能量法則：`ui_gate.py check` 非 FAIL（門檻＝teach-ui-catalog §3）？ | 是 |
| T16 | 審閱包齊且過交審閘：`review_pack_gate.py submit` PASS（check --require＋稿面閘以審稿包講稿重跑全過，含 Persona P1b；碼表＝`video-audit/references/review-pack-gate.formula.md`）？ | 是 |
| T17 | 邊語意：並列選項不用 `flow` 編號箭頭、`cmp: False` 必附 `cmp_why`（E1／E2；teach-ui-catalog §12）？ | 是 |
| T18 | 畫面用到的 complete 等級圖稿都已 approved（D1）？ | 是 |
| T19 | 入口片完整圖＝被介紹系統本身的架構／流程，課程節點掛在系統節點上（no-barrier-law EntryLaw G4）？ | 是 |
