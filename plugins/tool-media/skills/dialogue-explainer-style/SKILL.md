---
name: dialogue-explainer-style
description: "對談圖解風（簡稱對談風｜Dialogue Explainer）：主持人與大 UU 客廳對談＋全螢幕動態圖解，兩種畫面直接切；圖解中兩人持續對話。適合要講道理的長文講解片；blog 影片預設，其他由 AI 判定後附理由採用。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, motion-explainer-style, ../motion-explainer-style/references/motion-grammar.formula.md, references/dialogue-board.template.md]
style-base: [motion-explainer-style]
style-refs: [teach-style]
related: [motion-explainer-style, teach-style, style-audit, video-create, video-shot-template, text-to-speech, video-subtitle, video-soundtrack, persona-read, styles-contract]
type: style
media: [video]
context-cost: medium
iteration: eternal
scope: tool
persona: fos
---

# dialogue-explainer-style（對談圖解風｜Dialogue Explainer）

## 定義

$$\text{DialogueExplainer}=\underbrace{\text{ScriptLock}}_{\text{審定的是對白稿}}\to\underbrace{\text{Room}}_{\text{互動、轉折}}\;\overset{\text{直接切}}{\rightleftarrows}\;\underbrace{\text{Board}}_{\text{全螢幕動態圖解；兩人只有聲音，對話不停}}\xrightarrow{\texttt{motion\_board\_check}}\text{SampleGate}\to\text{Render}\to\text{QG7}$$

$$\text{本風格}=\texttt{motion-explainer-style}\;(\texttt{style-base}\text{，條文與 Review 全部生效})\;\oplus\;\Delta(\text{本檔})；\;\text{衝突聽本檔}（\text{MixLaw }P\succ B）$$

> **終點**：觀眾像坐在客廳聽兩個人聊，聊著聊著就看懂了；內容深度不降，也不會看到睡著。
> **本檔只寫和母風格不同的地方**。沒寫到的（節拍、重點鏡、實物、配樂音效、英主中輔、文章圖）照 `motion-explainer-style`，不在此重抄。
> **點名**：`--style dialogue-explainer-style`＝對談圖解風＝對談風＝教學動態風（`style_bind.py` 別名）；固定做法：blog 講解片未點名時預設用它，AI 大腦其他講解片由 AI 依 styles-contract AtomStyleAskLaw 三選一、附一行理由直接採用（使用者反對才改）。

## 規則

$$R_1:\;\text{TwoSceneLaw}:\text{畫面}\in\{\text{客廳},\text{全螢幕動態圖解}\}，\neg\text{第三種}（\text{深色都市底、AI 圖、白板、圓形頭像、圖解裡的人物皆不用}）；\;\text{客廳}=\text{窗外雨夜都市原樣}\wedge\text{窗、牆、空中不放圖或字卡}；\;\text{圖解}=\text{主持人與 UU 只有聲音}；\;∵\;\text{兩種畫面各做一件事，觀眾不用學；客廳一放圖就小到看不清，圖解一放人就擋圖}；\;\text{執行者}=D1＋\text{抽格 V1}$$

$$R_2:\;\text{ContentShareLaw（佔比由內容決定，不是配額）}:\forall\,\text{一拍}:\begin{cases}\text{要看圖才懂（結構、數量、流程、對照、公式、實物）}&\Rightarrow\text{圖解，一律}\\\text{提問、抓包、吐槽、認錯、安靜、轉折}&\Rightarrow\text{客廳}\end{cases}；\;\text{客廳}\;25\text{–}35\%=\text{參考值}；\;\text{內容不夠裝}\Rightarrow\text{加片長}\succ\text{砍圖解}\vee\text{砍互動}；\;∵\;\text{技術文大半要圖才懂，硬湊比例會把該畫的講成口白，或把聊天灌水；細則見〈客廳要多少〉}；\;\text{執行者}=\text{審稿逐拍判}＋D2,D5（\text{只警告}）$$

$$R_3:\;\text{CutLaw}:\text{客廳}\leftrightarrow\text{圖解}、\text{客廳內換鏡}=\text{一句話講完直接切}\wedge\text{新畫面的聲音早約 }0.3s\text{ 進來}；\;\neg\{\text{穿窗},\text{溶接}\}；\;\text{進圖解第一格}=\text{剛剛講到的那樣東西}；\;\text{連續轉場比例與硬切上限只算圖解內部}；\;∵\;\text{一般對談節目的剪法，觀眾零學習成本，也不必做新特效}；\;\text{執行者}=B3＋\text{V3}$$

$$R_4:\;\text{TalkOnLaw（圖解裡對話不停）}:\text{對談感}=\text{兩條聲線一來一往}\not\equiv\text{客廳畫面}；\;\text{主持人連講}\leq20s\wedge\text{圖解連續}\leq60s\text{ 就回客廳}；\;\text{UU 的反應由圖解本身演}（\text{例：UU 猜成冰淇淋，字母就變成冰淇淋}）；\;\text{分辨說話者}=\text{聲線}＋\text{字幕顏色（主持人白、UU 金）}；\;∵\;\text{圖解只剩主持人講就變回旁白片}；\;\text{執行者}=D2,D3＋\text{V4}$$

$$R_5:\;\text{RoomLiveLaw}:\forall\,\text{客廳鏡}:\langle\text{誰},\text{什麼表情},\text{對什麼反應}\rangle\text{ 必填}\wedge\text{每 }5s\text{ 內換鏡頭或表情}\wedge\text{聽的人也有反應（晚半拍）}\wedge\text{環境音預設無（}\neg\text{程式合成噪音墊底；要雨聲只用實錄素材）}；\;\text{停留}:\text{一次 }7\text{–}25s，\text{全片轉折可到 }35s；\;\text{進出理由輪流換（提問、抓包、吐槽、認錯、安靜），}\neg\text{每次都是「所以呢？」}；\;∵\;\text{舊片客廳與字卡停住不動，是呆板的主因}；\;\text{執行者}=B2,D1,D2＋\text{V5}$$

$$R_6:\;\text{UuUseLaw}:\forall\,\text{UU 句}:use\in\{\text{提問},\text{追問},\text{誤解},\text{抓漏洞},\text{動手試},\text{換句話說},\text{補充},\text{吐槽}\}\wedge\text{同一種不連續 3 句}\wedge\text{吐槽}\leq2\wedge\text{只有驚嘆}\Rightarrow\text{刪}；\;\text{句數不限}；\;\text{個性照人格檔（}\texttt{persona-read}\text{）：不互相貶低、不只當提問機}；\;∵\;\text{UU 替觀眾卡住、試錯，才值得佔四成句數}；\;\text{執行者}=D4＋\text{審稿}$$

$$R_7:\;\text{FORBIDDEN}:\text{改審定的對白}\vee\text{客廳放圖或字卡}\vee\text{在客廳解釋要看圖才懂的事}\vee\text{為湊佔比加客廳或砍圖解}\vee\text{圖解裡出現主持人}；\;∵\;\text{各條都會讓片子退回「旁白片」或「看不懂的聊天」}；\;\text{執行者}=\texttt{motion\_board\_check}＋\text{QG7}$$

### 客廳要多少（R2 細則）

| 客廳佔比 | 意思 | 怎麼做 |
|---|---|---|
| 25–35% | 參考值；第一支對白稿逐拍判完自然落在 33% | 不用調 |
| 15–25% | 內容幾乎每拍都要圖。**可以往下走**，四個條件要同時成立 | ① 開場、全片轉折、收尾都有客廳 ② 圖解連續不超過 60 秒 ③ 圖解裡兩人照樣一來一往 ④ 每次回客廳都有真互動 |
| 低於 15% | **等於失去對談感**：舊教學片只有 8–14%，客廳對談出現得太少 | 檢查程式警告；加短的來回（7–12 秒），不刪圖解 |
| 高於 35% | 不警告 | 逐拍看客廳有沒有在解釋「要看圖才懂」的事，有就搬去圖解 |

- **為什麼下限落在 15% 附近**：圖解最長 60 秒就回客廳一次、每次約 12 秒，算起來是 12 ÷ 72 ≈ 17%；每次只有 7 秒則約 10%，已經掉回舊片水準。
- **圖解多不等於沒有對談感**：觀眾聽到的是兩個人一直在聊（第一支稿 UU 佔四成多的句子），客廳負責讓人看見表情與關係。先守 R4，再看比例。
- **比例緊張時先放長片長**：講道理的長文跟著稿子走，不設上限；多出來的時間讓互動和圖解都裝得下，不必互搶。
- 佔比只算有對白的範圍，片尾卡與附錄卡不進分母（D5）。

## 架構

| 格 | 內容 |
|---|---|
| references | `references/dialogue-board.template.md`（逐鏡表多的欄位、`## Lines`、可過閘的小範例） |
| 檢查 | 共用 `../motion-explainer-style/scripts/motion_board_check.py`：鏡頭表 frontmatter 寫 `style: dialogue-explainer-style` 才進對談模式（B 系列改算法＋D1–D5）；測試 `test_dialogue_board.py` |
| ledgers | `resources/ledgers/cases.ndjson`（原話與迭代回饋） |
| 客廳引擎 | `video-create/assets/room-kit/`；底圖與人物圖路徑讀使用者層 `config/creator-assets/cast/`，不寫進本 skill |
| 聲線 | 使用者層 `config/voices/` 的主持人與 UU 配方（`text-to-speech` VoicePresetLaw） |

### Scope

| 項 | 值 |
|---|---|
| 片源 | 已審定的**兩人對白稿**（由文章或旁白稿改寫） |
| 片種 | `explainer`；要講道理、只有旁白容易聽到睡著的長文 |
| 片長 | 跟稿走，不設上限；不套 teach-style 的片長警告與 DepthGate |
| 語言 | 對白英文兩條聲線；字幕英上中下 |
| 不適用 | 一個概念的短教學（teach-style）、旁白就夠的技術文（motion-explainer-style）、故事片 |

### 和兩個母風格的差異

| 母風格條文 | 本風格 |
|---|---|
| 動態圖解風 R7：主持人與 UU 都不出鏡 | 客廳可出場；圖解裡仍只有聲音 |
| 動態圖解風 R1：旁白鎖定 | 保留，鎖的是對白稿 |
| 動態圖解風 R2／B8：第 1 鏡＝全貌地圖 | 改成**第一個圖解鏡**；影片可以從客廳開場 |
| 動態圖解風 B3：連續轉場 ≥ 70%、硬切上限 | 只算圖解內部 |
| 動態圖解風 B4、B12、B14：概念、主角、動作、音效 | 圖解照舊；客廳鏡改查誰、表情、對什麼反應，環境音預設無，要用只用實錄素材 |
| 動態圖解風 R3：講到實物就秀出來 | 保留；全部放圖解 |
| 教學片：AI 圖／影片至少 3 幕、深色都市上限、白板警告、片長上限、內容大綱先審 | 不套（對白稿已審） |
| 教學片 R4 片尾：UU 追問、主持人丟 3 個方向、不報片名 | 保留 UU 追問；系列片直接報下一支 |
| 教學片：兩人個性、不互相貶低 | 照用 |

### 目前的預設（不是鐵律，使用者想改就改）

- 圖解角落不放探頭的人物；之後覺得無趣可以加回來試，改這一行與 R1 對應字即可。
- UU 的英文聲線、人物造型跟著使用者層設定走，換版不必改本 skill。

### PreGates

**ScriptLockGate**（同 `motion-explainer-style`）：鎖定對象＝使用者審過的對白稿；未核可就停。CFG 不適用。

### Script

- 不寫新內容。對白稿逐場標【客廳】【圖解】，UU 每句標作用（R6）；改寫自旁白稿時，事實與數字以文章為準。
- `design/motion-board.md` 照 `references/dialogue-board.template.md`：客廳鏡填 `who`／`face`／`react`，圖解鏡照母風格欄位；配完音把每句實測時間填進 `## Lines` 再跑檢查。
- OutroBlock：客廳收尾（UU 追問 → 主持人報下一支）→ 地圖拉遠＋片名卡 → 附錄卡（選填）。

### Look

- 客廳：現有底圖、姿勢與表情圖；鏡頭＝兩人同框、單人近景、慢推。
- 圖解：同 `motion-explainer-style` Look。封面照 `video-thumbnail`，不受「不用 AI 圖」限制。

### Lend（被參考時只借這幾項）

| 借出 | 對應列 |
|---|---|
| 圖解中兩人持續對話（R4）、UU 每句有作用（R6） | V4、V6 |

## 流程

$$\text{ScriptLockGate}\to\text{配音（兩聲線）}\to\text{motion-board}＋\texttt{Lines}\;(R_1..R_6)\to\texttt{motion\_board\_check}\to\text{SampleGate}（\text{全片縮影：客廳開場}＋\text{地圖}＋\text{第 1 段實速}＋\text{每段一關鍵鏡}＋\text{收尾}；\text{另附全部鏡頭定格表}）\to\text{使用者審}\to\text{Render}\to\text{QG7}(M1\text{–}M18\oplus V1\text{–}V8)\to\text{cases}$$

樣片裡客廳、圖解、兩者互切各出現至少兩次；形式與缺段閘的 SSOT＝`video-create/references/sample-gate.formula.md`。

### Review（母風格 M1–M18 照判；M1、M2、M3 依上表差異解讀）

| # | 問 | 過 | 證據 |
|---|---|---|---|
| V1 | 只有客廳與圖解兩種畫面，客廳沒有圖或字卡、圖解裡沒有人物？ | 是 | D1＋抽格 |
| V2 | 每個要看圖才懂的點都在圖解講，客廳沒在解釋複雜的東西？ | 是 | 對白稿逐拍 |
| V3 | 客廳進出都是一句講完直接切、聲音早約 0.3 秒，進圖解第一格就是剛講到的東西？ | 是 | B3＋抽格與聽 |
| V4 | 主持人連講 ≤ 20 秒、圖解連續 ≤ 60 秒，圖解裡聽得到兩人一來一往？ | 是 | D2、D3 |
| V5 | 客廳每 5 秒內換鏡頭或表情、聽的人有反應，進出理由沒有連續重複？ | 是 | B2、D1＋每次客廳第一句 |
| V6 | UU 每句有作用、同一種不連 3 句、沒有只有驚嘆的句子？ | 是 | D4 |
| V7 | 全片「幾乎沒動」的時間 ≤ 10%，且沒有連續 4 秒以上（標明靜默的除外）？ | 是 | 每 0.5 秒比一次畫面，變動面積 < 1% 算沒動；遮掉字幕區與客廳窗戶再量 |
| V8 | 閉眼分得出兩人；字幕主持人白、UU 金？ | 是 | 試聽＋抽格 |

### 迭代

每次成片或使用者回饋 → `resources/ledgers/cases.ndjson` 記一列 → 同一條被否決 ≥ 2 次就改本文或檢查門檻。第一支成片已過，現為 blog 講解片的預設。

---

$$\delta(\text{dialogue-explainer-style})=\text{motion-explainer-style}\oplus\{\text{兩種畫面直接切},\;\text{客廳只放互動與轉折（佔比由內容決定）},\;\text{圖解中兩人對話不停},\;\text{客廳鏡}\langle\text{誰},\text{表情},\text{反應}\rangle,\;\text{UU 每句有用}\}\to\text{樣片審}\to M\oplus V$$
