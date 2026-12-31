---
name: motion-explainer-style
description: "動態圖解風（簡稱圖解風｜Motion Explainer）：純旁白講解片畫面風格；旁白定稿只做 UI——每個概念就地動態演出、物件變形接力、4 秒節拍。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, references/motion-grammar.formula.md, references/motion-board.template.md, references/industry-research.md, ../teach-style/references/teach-ui-catalog.formula.md, ../videos-contract/references/bilingual-layout-law.formula.md]
style-refs: [teach-style]
related: [dialogue-explainer-style, teach-style, epic-style, style-audit, video-create, note-to-blog, video-shot-template, video-subtitle, text-to-speech, video-thumbnail, styles-contract]
type: style
media: [video, image]
context-cost: medium
iteration: eternal
scope: tool
persona: fos
---

# motion-explainer-style（動態圖解風｜Motion Explainer）

## 定義

$$\text{MotionExplainer}=\underbrace{\text{ScriptLock}}_{\text{旁白字幕已定稿}}\to\underbrace{\text{WorldMap}}_{\text{全片＝一張可縮放的世界，開場先畫全貌}}\to\underbrace{\text{MotionBoard}}_{\text{逐鏡：概念·實物·主角·運鏡·轉場·節拍·音效}}\xrightarrow{\texttt{motion\_board\_check}}\underbrace{\text{SampleGate}}_{\text{樣片使用者審}}\to\text{Render}\to\underbrace{\text{Glance}\wedge\text{Silent}\wedge\text{Recall}}_{\text{QG7}}$$

> **終點**：完全不懂、非常好動的人一看馬上安靜、入神，隨便看一看都記得起來，而且**馬上知道在講什麼、具體長怎樣**——華麗特效服務於看懂，不取代內容（原話與出處見 `resources/ledgers/cases.ndjson`）。不是拍大片（epic-style）、不是主持人＋UU 互動（要兩人客廳對談＋圖解＝`dialogue-explainer-style`；短教學＝teach-style）、不是 Shorts；講稿已審定，本風格**只管影片 UI**：動畫展示、運鏡、轉場、立體／動態特效、每鏡最易懂最難忘。
> **點名**：`--style motion-explainer-style`＝動態圖解風＝**圖解風**＝**動態風**＝Motion Explainer（`--style 圖解風` 由 `style_bind.py` 別名表解析）；`styles-contract/scripts/style_bind.py` 在 AI 判 `depth=visual`（重點在看懂結構、流程、數據，旁白就夠）時建議採用；blog 講解片預設是 `dialogue-explainer-style`（以本風格為 base）。細則 SSOT＝`references/motion-grammar.formula.md`（下稱 MG）。

## 規則

$$R_1:\;\text{ScriptLockLaw}:\text{旁白}=\text{英文字幕逐字}=\text{定稿}\;\wedge\;\neg\text{改字}；\;\text{畫面不夠講}\Rightarrow\text{加畫面}\neg\text{加旁白}；\;\text{字幕英上中下}（\text{BilingualLayoutLaw VoicePrimacy}）；\;∵\;\text{稿已逐句審過，改字＝推翻審稿}；\;\text{執行者}=\text{ScriptLockGate＋M1 ASR 對照}$$

$$R_2:\;\text{ContinuityLaw（空間＋物件恆存）}:\text{全片}=\text{一張世界地圖}（\text{區域}\geq\text{段數，鄰接}=\text{邏輯鄰接，每區有看得到的標名 label}）\wedge\underbrace{\text{OpeningMapLaw}}_{\text{第 1 鏡 region all＋act map：全貌地圖畫出、各區標名亮起，}\leq8s\;\to\;\text{第 2 鏡 dive／push 以 zoom-through／travel 進第 1 區開講}}\wedge\text{收尾拉遠全圖亮記憶錨}；\;\text{轉場}\in\text{連續類}\geq70\%,\;\text{cut}\leq\max(3,\lceil n/10\rceil)\text{ 附動機},\;\text{fade}\leq1；\;\text{同概念全片同一物件}（\text{MG §1、§3}）；\;∵\;\text{位置記憶與物件追蹤讓觀眾不迷路、看看就記得；換頁式投影片沒有位置；開場只寫 region all 卻演疊稿紙＝觀眾沒看到地圖（使用者 2026-12-17：看不出先建立全貌地圖再切第一鏡）}；\;\text{執行者}=\texttt{motion\_board\_check}\;B3,B8$$

$$R_3:\;\text{ShotLaw＋ConceptActLaw}:\text{每個關鍵概念／知識點}=\text{一個就地演出的動態隱喻}（\texttt{act}=\text{動詞：具體動態，如講到高樓}\to\text{rise：大樓拔地而起}）\wedge\text{名詞念出即開演}；\;\text{地圖只是容器、運鏡只是到站}，\neg\text{到站看靜態圖}；\;\text{一鏡}=\text{一概念}+\text{一主角物件}\wedge\text{同時移動}\leq1\text{ 主}+2\text{ 副}\wedge\geq3\text{ 層縱深＋視差}\wedge\text{3D 只給立體結構}（\text{MG §4}）；\;∵\;\text{：圖解必須動態演出概念，不是切來切去的靜態地圖；Mayer coherence／signaling；縱深給震撼又不搶概念}；\;\text{執行者}=B4,B12＋\text{QG7 抽格}\;\oplus\;\text{ShowTheThingLaw（具象實物律）}:\text{旁白／畫面提到具體產物}（\text{會議逐字稿／紀錄、規格書、公式、skill 檔、程式碼、log、提示詞、名牌……；清單 SSOT＝}\texttt{ARTIFACTS}）\Rightarrow\text{畫面秀出它實際長什麼樣的可讀摘錄（真實或代表性的幾行，停留}\geq\text{ LegibleLaw 讀完時間）}；\;\text{轉換類（A 變 B）}=\text{先秀 A 的實際內容}\to\text{演出變形}\to\text{秀 B 的實際內容}（\text{例：三行會議紀錄}\to\text{一行公式}）；\;\text{字數／倍率等數字}=\text{緊接實物以大字演出（實物讓數字可信、數字讓差距有感，兩者並重，數字不縮小）}，\neg\text{取代實物}；\;\text{摘錄去機敏、不含公司資料（SecretHygiene）}；\;∵\;\text{只列「幾個字變幾個字」觀眾仍不知道會議紀錄、公式長怎樣，就體會不到 FOS 的魅力與重要性（使用者 2026-12-17）}；\;\text{執行者}=B13（\texttt{specimen}\text{ 欄}）＋\text{QG7 抽格 M17}$$

$$R_4:\;\text{BeatLaw}:\text{視覺事件間隔}\leq4s\;(>6s\;\text{FAIL})\wedge\text{首事件}\leq1s\wedge\text{名詞首次念出}\pm0.3s\text{ 長出}；\;\text{PaceLaw 例外：旁白空話段（無新名詞）標 }\texttt{pace=filler}\text{、WOW 後或情緒留白標 }\texttt{breath}\Rightarrow\text{門檻放寬 6 s WARN／8 s FAIL，用低調事件（}\texttt{\textasciitilde}\text{ 開頭 beats：緩推、呼吸光、粒子、回顧前一錨）撐節拍，}\neg\text{硬塞新東西；兩者合計}\leq15\%\text{ 片長}；\;\text{運鏡}\in\text{語意語彙}（\text{MG §2}）\wedge\text{單一運鏡}\leq50\%\wedge\text{hold}\leq20\%；\;∵\;\text{temporal contiguity；好動觀眾 4 s 空窗就飄走；空話段硬塞新畫面反而干擾；運鏡帶語意才不晃}；\;\text{執行者}=B2,B5$$

$$R_5:\;\text{ImpactLaw}:\text{每段恰 1 個 WOW 鏡（前靜}\geq0.5s\text{、後停}\geq0.8s）\wedge\text{全畫面衝擊}\leq3；\;\text{數字}\Rightarrow\text{看得見的量}＋\text{0 滾到真值不過衝}＋\text{口徑}（\text{MG §5}）；\;∵\;\text{震撼靠對比與稀有；數字畫成量才記得住}；\;\text{執行者}=B6,B9\;\oplus\;\text{SoundLaw（聲音律）}:\text{講解片必有背景音樂墊底}（\text{走 }\texttt{video-soundtrack}；\text{blog 講解片預設 bed：explainer 90–110 BPM、低調 pad／鋼琴、無人聲、不搶旁白，ducking 人聲上 12–14 dB}）\wedge\text{運鏡／轉場／act 演出／WOW／計數器各有對應音效}（\text{語彙 SSOT＝}\texttt{SFX}：\text{whoosh 轉場與運鏡、impact／hit WOW 與落定、tick／click 計數器與打字、pop 標籤長出、paper 稿紙、chime／bell 提示、riser／swell 蓄勢}）；\;\text{樣片也不免聲音}；\;∵\;\text{動畫展示、運鏡轉場沒有聲音就顯得空、不完整（使用者 2026-12-17）}；\;\text{執行者}=B14（\texttt{bgm}\text{ 必填、}\texttt{sfx}\text{ 欄）}＋\text{video-soundtrack QG6}＋\text{QG7 M18}$$

$$R_6:\;\text{LegibleLaw}:\text{UI 英主中輔（中文 0.6× 字級、必要才加）}\wedge\text{標籤 英}\leq7\text{ 詞／中}\leq12\text{ 字}\wedge\text{停留}\geq\max(1.5,\,w/3+0.5)s\wedge\text{字幕帶（下 20\%）UI 禁入}\wedge\text{閃爍}\leq3Hz\wedge\text{對比}\geq4.5{:}1；\;\text{文章每張圖片中以長出版出現一次、終格}\approx\text{原圖}（\text{MG §6}）；\;∵\;\text{讀得完才看得懂；文章與影片互相喚起記憶}；\;\text{執行者}=B7,B10＋\texttt{ui\_legible.py}$$

$$R_7:\;\text{FORBIDDEN}:\text{改旁白}\vee\text{主持人出鏡／UU}\vee\text{純字卡鏡}\vee\text{只列數字不秀實物}\vee\text{無聲樣片／無配樂成片}\vee\text{無動機溶接}\vee\text{縮圖重用}\vee\text{bounce／elastic}\vee\text{數字過衝}\vee\text{UI 入字幕帶}\vee\text{露內部代號}；\;∵\;\text{各條都是讓觀眾分心或看不懂的已知反例（MG §7）}；\;\text{執行者}=\texttt{motion\_board\_check}＋\text{QG7}$$

## 架構

| 格 | 內容 |
|---|---|
| references | `motion-grammar.formula.md`（MG：地圖、運鏡、轉場、鏡構成、數據與 WOW、可讀性、反例）、`motion-board.template.md`（逐鏡表格式，閘照此解析）、`industry-research.md`（業界調研、策略樹、出處）、`example-overview.motion-board.md`（第一個套用：FOS 總覽影片，閘 PASS 樣本） |
| scripts | `scripts/motion_board_check.py`（B1–B14，exit 1＝FAIL；鏡頭表寫 `style: dialogue-explainer-style` 才進對談模式，本風格不受影響）、`scripts/tests/` |
| ledgers | `resources/ledgers/cases.ndjson`（原話與每次迭代回饋，styles-contract §8 計數） |
| 引擎 | `video-create` explainer（`types.yaml` variant `blog`）；緩動、相機、轉場實作底線照 `video-create/references/compose-guide.md` §3／§3.5，本風格只定「選哪個、為什麼」 |

### Scope

| 項 | 值 |
|---|---|
| 片源 | `note-to-blog` 技術文（總覽文、各篇細講）＋已定稿英文旁白稿（純旁白；兩人對白稿走 `dialogue-explainer-style`） |
| 片種 | `explainer`（variant `blog`，clock＝speech：旁白決定時間軸） |
| 語言 | 英文主持人畫外音；字幕英上中下；UI 英主中輔；片尾標題英上中下或英左中右 |
| 片長 | 跟稿走（3–8 分鐘）；不套 teach-style 片長與 DepthGate |
| 製作目錄名 | `{yyMMdd}-long-{英文代號}`（同影片目錄格式，日期＝製作起始日）；發片結果檔 `publish/yt.result.json` 帶同名 `slug`＋`channel`（預設 ai-brain），公開後由 `video-archive` R7 自動上雲 |
| 媒介 | video（主）＋ image（縮圖、關鍵格、文章圖同步） |
| 不適用 | 兩人對白稿（`dialogue-explainer-style`，以本風格為 base）、需寫稿的教學片（teach-style）、故事／預告（story／epic）、Shorts（`video-shorts-frame-template`） |

### 與 teach-style 的邊界（組合，不取代）

| 面 | teach-style | motion-explainer-style |
|---|---|---|
| 管什麼 | 內容：原子主題、CFG、TruthFrame、UU 對話、預告對話段 | 畫面：世界地圖、運鏡、轉場、節拍、縱深、WOW |
| 稿從哪來 | 自己生成並停審 | 已定稿（ScriptLock），不改 |
| 角色 | 主持人＋大 UU | 只有主持人畫外音 |
| 組合 | 本風格 `style-refs: [teach-style]` 只借其 Lend（UI 律 §12–§15、尺度參考表）；CFG／UU／片長閘不生效 | 教學片可 `--style teach-style+motion-explainer-style` 借本風格 Lend |

### PreGates

**ScriptLockGate**：旁白稿 frontmatter `status` ∈ {final, approved, 定稿} 或已明確核可旁白字幕 → `first-gate.md` 記一行 `旁白鎖定：{稿路徑}＠{sha256 前 8 碼}`；未鎖 → 停、回稿件 skill，不進 Plan。CFG 不適用（內容已在文章端審過）。

### Script

- 不寫新稿。Step 0.8 改產 **`design/motion-board.md`**（格式＝`references/motion-board.template.md`；frontmatter 必填 `bgm`）：`## World`（區域、鄰接與地圖上的標名 `label`）→ `## Anchors`（每段一個記憶錨）→ `## Figures`（文章圖對應鏡）→ `## Shots`（逐鏡表；時間取旁白實測，未錄先以 177 wpm 估）。
- 第 1 鏡是地圖定場（`map`），第 2 鏡穿進第 1 區開講（R2 OpeningMapLaw）。
- 每鏡先寫「觀眾要記住哪一個東西」（concept），再挑主角物件、運鏡、轉場；畫面欄寫物件怎麼變，不寫形容詞；提到產物就在 `specimen` 寫出畫面上真的秀的那幾行（R3 ShowTheThingLaw），每個運鏡／轉場／演出在 `sfx` 配音效（R5 SoundLaw）。
- 寫完跑 `python3 scripts/motion_board_check.py design/motion-board.md`；FAIL 不進 Assets／Compose。
- 整支正式渲染前先出樣片交使用者審（`video-create` SampleFirstLaw，SSOT＝`video-create/references/sample-gate.formula.md`）：本風格樣片＝地圖定場＋第 1 區講解＋一個 WOW 的連續段（含 bed＋音效）＋全鏡定格表。
- OutroBlock：無對話；片尾＝拉遠全圖（R2）→ 片名卡（英上中下）→ 連結列。

### Look

- 色票、字型沿用該系列文章圖（`note-to-blog` `blog_figure.py` 主色＋強調色）；背景＝深色藍圖網格（縱深衰減）或文章圖淺底，一片一種。
- **DiagramOneSourceLaw（圖一份原始檔、兩種輸出）**：先畫圖不妨礙動態，把圖轉成 PNG 再貼進片才會變靜態。做法＝同一份 SVG，每個節點、連線、標註各包一個有名字的 `<g id>`（例 `d1-memory`）：①影片把 SVG 直接放進頁面，照旁白逐組長出、連線描出、講到哪組哪組亮，最後停在完整圖；②同一份 SVG 另輸出中英靜態 PNG（`diagrams/{x}.png`、`{x}.en.png`），給 FB、IG、Threads 發文與審稿。片中不貼整張 PNG；講解順序與分組寫在鏡頭表，不為動畫另畫一張圖。
- 主角物件語彙：卡片、節點、管線、門閘、圓環、堆疊層、粒子流；同一概念全片同一物件。
- 不用 S1／S2 照片 look；縮圖＝本片 WOW 鏡關鍵格＋英文大字（`video-thumbnail`）。

### Lend（被參考時只借這幾項，不帶閘）

| 借出 | 對應列 |
|---|---|
| 物件連續＋連續轉場語彙（R2 後半、MG §3） | M3 |
| 4 秒節拍＋語意運鏡（R4） | M5、M6 |
| 每段一 WOW＋靜拍（R5 前半） | M9 |

> ScriptLockGate、世界地圖、`motion_board_check` 不借出：教學片有自己的稿與 UI 閘。

## 流程

$$\text{Step 0.2 ScriptLockGate}(R_1)\to\text{Step 0.8 motion-board}(R_2..R_6)\to\texttt{motion\_board\_check}\to\text{PVG 關鍵格停審}\to\text{Compose}\to\text{SampleGate}（\text{樣片＋全鏡定格表，使用者核可才整支渲染}）\to\text{Render}\to\text{QG7}(M1\text{–}M18)\to\text{cases}\to\text{迭代}$$

### Review（`style-audit` 逐列判；QG7 加看）

| # | 問 | 過 | 證據 |
|---|---|---|---|
| M1 | 旁白鎖定且成片字幕與定稿逐字一致？ | 是 | first-gate.md、ASR 對照 |
| M2 | 有世界地圖（區域 ≥ 段數）、開場前幾秒真的畫出全貌地圖且各區標名看得到、再穿進第 1 區開講、收尾拉遠全圖且每區記憶錨亮起？ | 是 | B8、B11＋抽格 |
| M3 | 連續轉場 ≥ 70%、cut ≤ 上限且有動機、fade ≤ 1？ | 是 | B3 |
| M4 | 每鏡一概念一主角，主動物件 ≤ 1 主 2 副？ | 是 | B4＋抽格 |
| M5 | 視覺事件間隔 ≤ 4 s、首事件 ≤ 1 s、名詞念出 ±0.3 s 長出？ | 是 | B2＋抽格 |
| M6 | 運鏡都在語彙內、單一運鏡 ≤ 50%、hold ≤ 20%？ | 是 | B5 |
| M7 | 每鏡 ≥ 3 層縱深＋視差；3D 只給立體結構？ | 是 | 抽格 |
| M8 | 數字都畫成量、0 滾到真值不過衝、帶口徑？ | 是 | B9＋抽格 |
| M9 | 每段恰 1 個 WOW、前靜後停、全畫面衝擊 ≤ 3？ | 是 | B6 |
| M10 | UI 英主中輔、長度與停留達標、不入字幕帶、無內部代號？ | 是 | B7＋`ui_legible.py` |
| M11 | 文章每張圖都以長出版出現一次？ | 是 | B10 |
| M12 | 邊語意照 teach-ui-catalog §12、語型→圖解照 §13？ | 是 | `illustrate_gate.py` |
| M13 | GlanceTest：隨機抽 5 段 5 秒，每段都說得出畫面在展示什麼且有東西在動？ | 是 | QG7 子代理 |
| M14 | SilentTest：靜音只看畫面，說得出每段主角與結論？ | 是 | QG7 子代理 |
| M15 | RecallTest：看完只憑記憶畫出世界地圖與 ≥ 70% 記憶錨？ | 是 | QG7 子代理 |
| M16 | 閃爍 ≤ 3 Hz、文字對比 ≥ 4.5:1、無 bounce／elastic？ | 是 | lint＋抽格 |
| M17 | 提到產物的鏡都秀出看得懂的實物摘錄（停留夠讀）、轉換類先秀 before 再變成 after、數字緊接實物以大字演出（兩者並重）？ | 是 | B13＋抽格 |
| M18 | 全片有配樂墊底且不搶人聲、運鏡／轉場／WOW／計數器都有對應音效？ | 是 | B14＋QG6＋使用者聽感 |

### 迭代

每次成片、使用者建議、審片回饋 → 先寫 `resources/ledgers/cases.ndjson` 一列（law、date、quote、why）→ 同一條被否決 ≥ 2 次就改本文、MG 或 `motion_board_check.py` 門檻（styles-contract §8；由 `/task-run -w iterate` 執行）；第一版成片出來先等使用者看，不自動連開下一版。

---

$$\delta(\text{motion-explainer-style})=\text{旁白鎖定}\to\text{世界地圖（區域＝段、錨＝記憶點）}\to\text{開場畫全貌}\to\forall\,\text{鏡}:\langle\text{一概念},\text{實物摘錄},\text{一主角},\text{語意運鏡},\text{連續轉場},\text{節拍}\leq4s,\text{音效}\rangle\to\text{每段一 WOW}\to\text{拉遠看全圖}\to\text{樣片審}\to M1\text{–}M18$$
