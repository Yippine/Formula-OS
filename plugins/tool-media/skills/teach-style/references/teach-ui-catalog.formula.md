---
title: "TeachUiCatalog：教學片 UI 目錄＋場景觸發表＋UiGate（能量法則排序）"
persona: fos
skill: teach-style
created: 2026-11-22
source: "使用者審片回饋；i152 R4（原話出處見 resources/ledgers/cases.ndjson law=TeachUi）"
---

# TeachUiCatalog（教學片 UI 目錄）

$$\text{TeachUi}=\forall\,\text{講解幕}:\;\text{講稿句}\xrightarrow{\text{觸發表 §2}}\text{UI 候選}\xrightarrow{\text{EnergyOrder}}\text{感受保底}\to\text{情節}(hook\_viewer)\to\text{能量}(energy)\to\text{IllustrateLaw}(I_1..I_6)\to\text{UiGate}\to\text{組片}；\;\text{字卡}=\text{最後手段}$$

> 要旨：**不改講稿與字幕，只改每幕 UI**；一定要有圖像、場景、圖表或示意，且要變化多樣（字卡吸收效率最低），最終以「最看得懂、記最深、最直入人心」為準。

## §1 EnergyOrderLaw（四層能量）

$$\underbrace{\text{思想}}_{1\,\text{頭腦＝文字語言（字卡）}}<\underbrace{\text{感受}}_{2\,\text{身體＝圖影音}}<\underbrace{\text{情節}}_{3\,\text{內心＝圖影音直擊觀眾處境}}<\underbrace{\text{能量}}_{4\,\text{靈魂＝影片與頻道主的關係}}$$

| 層 | 是什麼 | 判定單位 | spec 怎麼標 | 機械閘 |
|---|---|---|---|---|
| 1 思想 | 文字、字卡（`card`／`big`／`title`／`paper`／`next`） | 元件 | — | U1／U2（純字卡連發、比例） |
| 2 感受 | 圖影音：**媒體**（`bg:'image'／'clip'`、`prop`、`frame`、`imggrid`、`vid`）＞**圖示**（`table`、`scale`、`pie`、`bars`、`flow`、`graph`、`gantt`、`target`、`layers`、`board`、`screen`、`chat`…） | 元件 | — | U4–U6、U8（媒體下限） |
| 3 情節 | 同樣是圖影音，但畫面直擊觀眾的現況／處境／生活，像在講他自己 | **幕** | 幕加 `hook_viewer: '觀眾處境一句'`，且該幕有媒體 | U9 |
| 4 能量 | 主持人有能量（熱忱、野望、夢想宣示）、UU 有個性（吃貨＋智力怪物＋明燈），兩人有真互動 | **幕／全片** | 幕加 `energy: 'host'｜'uu'｜'duo'`；或中段 `bg:'sofa'` 互動幕 | U10 |

- 排序＝能量＞情節＞感受＞思想。**能量與情節不是元件挑出來的**：換再炫的元件也升不了層，要靠講稿與畫面扣觀眾處境（情節）、靠主持人與 UU 的人格與互動（能量）。人格與頻道互動模式讀主持人與 UU 個性特色帳（`cast-persona`，見 video-script-template 規則 5）。
- 每個講解幕至少一個 **感受層** 主視覺，媒體優先於圖示；字卡只在主題卡、真理四拍、金句停格、定義原文引用；其他幕要用純字卡須在 spec 該幕寫 `ui_ok: '理由'`。
- 教學片背景以深色都市／客廳為主，但一定融入 AI 圖像／AI 影片／去背物件（§10）；圖文影音不能少。
- 所有 UI 都是 html 程式渲染（純函數 t → 畫面，非生成影片）；新的小動畫先做成 kit 元件再用，不在單片手刻。

## §2 UI 目錄＋觸發表（講稿出現什麼 → 用哪種 UI；層別依 §1：媒體＞圖示＞字卡，情節／能量看幕標記）

| 層 | UI | 引擎元件 | 適用情境 | 講稿觸發（出現什麼） |
|---|---|---|---|---|
| 2 感受・媒體 | **AI 圖／AI 短片整幕主視覺** | `bg:'image'`、`bg:'clip'`（逐幕用，非全片；creator-profile「禁全片 AI 圖」不衝突） | 人物、情節句、抽象狀態的具象化 | 「有人物、有畫面、有結局」、把能量抽掉、他就不存在了、某人遇到… |
| 2 感受・媒體 | **情境示意圖** | 去背生圖 `prop`＋`bg:'image'`；一類一張 | 抽象動作詞、古文定義逐類 | 潤下、炎上、曲直、從革、稼穡、抽掉、流向 |
| 2 感受・圖示 | **記憶法／意象連想** | `pillars`（字→義逐個點亮）＋`prop` 圖像；中文片可疊注音聲母小註 | 字首口訣、諧音、聲母記憶 | 夢鴿同行線、口訣、對應、諧音 |
| 3 情節（加 `hook_viewer`） ／2 感受 | 情境模擬／生圖場景 | `bg:'image'`（2.5D 視差）、`bg:'clip'` | 社會經驗、生活場景、比喻場所 | 販賣機、醫院、辦公室、旅行、「你一定遇過」 |
| 2 感受・媒體 | 去背生圖小物件 | `prop`（`video-assets cutout.py`） | 任何具體物件；可疊在任何背景（含預設、客廳） | 心臟、鬧鐘、咖啡、書、手機、零食、機票 |
| 4 能量（條件） | 角色互動 | `bg:'sofa'` | 主持人宣示夢想、UU 個性互動（吃貨梗、考倒主持人、給明燈）；一般吐槽反應不算能量 | 【AI】行 |
| 2 感受・圖示 | **標靶同心環** | **`target`**（rings 各自轉速、align 轉到正下方、中心 bubbles／pick、beam） | 多層對齊、由內向外 vs 由外向內 | 對齊、標靶、能量法則四層、目標 |
| 2 感受・圖示 | **分層＋冰山** | **`layers`**（items 由上到下、water 水線、rise_at 光點上浮、focus） | 表象 vs 深層、層級對應 | 四層、冰山、表象、靈魂、大腦／身體 |
| 2 感受・圖示 | **梗→劃掉→本意** | **`strike`**（meme、strike_at、real） | 現代誤解／梗先笑一下再導回原意 | 炎上、其實不是、原意、古書 |
| 2 感受・圖示 | 架構圖（訊息流）＋GraphEdgeKit | **`graph`**（nodes／edges／pulses；邊型 `t`＝seq／data／loop／or；`boxes` 框中框；`lanes` 泳道；`marks` 預告標記；`hl` 高亮） | 組成、誰連誰、誰決定、資料往哪流；系統架構（框中框）、完整流程（泳道＋OR 匯入＋回邊） | 架構、零件、組裝、主管／專家、網狀、外殼、系統、流程、觸發 |
| 2 感受・圖示 | 流程圖 | `flow` | 步驟、先後、迴圈 | 步驟、先…再…、叫醒→問→睡、迴圈 |
| 2 感受・圖示 | 模擬網頁／IDE／終端 | **`screen`**（`mode: ide｜web｜term`） | 操作示意、設定檔、工具呼叫、記憶檔內容 | 檔案、指令、設定、API、請求、ChatGPT Tasks |
| 2 感受・圖示 | 白板推導 | **`board`**（逐行手寫、`strike` 劃掉、`hl`） | 數學、機率、因果推論、「算給你看」 | 算、乘、等於、機率、約 N 倍、為什麼會 |
| 2 感受・圖示 | 甘特圖／時間軸 | **`gantt`**（span／lanes／now；**GanttLabelFitLaw**：格寬＝時間不拉寬，格內字量測放不下就自動移到格外上／下＋細引線、沿用格子色，多標籤不重疊、不出 96 px 安全區） | 世代演進（LineageLaw 演化鏈必配）、排程、並行時段 | 年份、世代、前身、後來、每天幾點、整晚 |
| 2 感受・圖示 | 對話泡泡 | `chat` | 誰對誰說、範例對話 | 「問…」「回…」、訊息 |
| 2 感受・圖示 | 隱喻專用 | `page` 稿紙、`shelf` 書架、`word` 字母碎片 | 上下文視窗、技能手冊、token 切分 | 稿紙、手冊、token 切字 |
| 2 感受・圖示 | **點亮＋焦點框** | **`pillars`**（lit 只增不減、focus 框隨講稿移動、dir row／col） | 依稿逐項出現、之後回頭強調某一項 | 年月日時柱、思想感受情節能量、四個、依序 |
| 2 感受・圖示 | 比較表 | **`table`**（cols／rows／win） | 比較、對比、A vs B、分界、做什麼／不做什麼、優缺點 | 比較、差在、分界、笨 vs 聰明、不是 X 而是 Y、三種 |
| 2 感受・圖示 | 尺度對照 | **`scale`**（rungs：數值→生活實物，預設線性比例） | 抽象數字變有感（token、容量、倍數、年限） | token、K／M、萬、百萬、倍、多大、上限 |
| 2 感受・圖示 | 圓餅／甜甜圈 | **`pie`** | 佔比、分配、大多數 | %、比例、佔、一半、多數 |
| 2 感受・圖示 | 長條／機率條／圓環／時鐘 | `bars`、`probs`、`ring`、`clock` | 數量對照、機率、週期、時間流逝 | 數字並列、機率、幾點、一圈 |
| 1 思想 | 字卡 | `card`、`big`、`paper`、`title` | 主題卡、真理、金句、原文引用 | — （最後手段） |

**UiPick（每幕挑法）**：讀該幕講稿句 → 依上表命中（可多個）→ **先保感受層**：能用媒體（AI 圖／AI 影片／去背 `prop`／相框影片）就不只用圖示，圖示當輔 → **再問情節**：這幕畫面能不能換成觀眾自己的處境（他的手機、他的加班夜、他的焦慮），能就換並標 `hook_viewer` → **能量交給人**：該幕若是主持人宣示或 UU 接話，標 `energy` → 標題至多一張 `card`。**必配**：比較 → `table`；量級（token、萬、倍）→ `scale`／圖表（數字換成頁數、一本書、哈利波特全集）；演化鏈 → `gantt`；組成／誰決定 → `graph`；操作／檔案 → `screen`；算式／機率 → `board`。

### 尺度對照參考值（token → 生活實物；英文約 0.75 字／token）

| token | 約略字數 | 生活實物 | 出處 |
|---|---|---|---|
| 2K | 約 1,500 英文字 | 三頁短文 | OpenAI Help Center「1 token ≈ ¾ word」 |
| 100K | 約 75,000 英文字 | 一本小說（《哈利波特：神秘的魔法石》約 77,000 字） | Anthropic〈Introducing 100K Context Windows〉2023-05-11 |
| 1M | 約 750,000 英文字 | 哈利波特全集七本約七成（全集約 108 萬字） | 同上換算；全集字數為常見統計 |

## §3 UiGate（`teach-style/scripts/ui_gate.py`；build_v6.py 組片時自動跑）

| 碼 | 判 | 門檻 |
|---|---|---|
| U1 字卡連發 | 講解幕連續純字卡（沙發幕不打斷） | ≥ 2 WARN、≥ 3 FAIL |
| U2 字卡比例 | 純字卡講解幕 ÷ 講解幕 | > 34% WARN、> 50% FAIL |
| U3 比較無表 | 幕內容命中比較觸發卻無 `table` | FAIL（該幕 `cmp: False`＋`ui_ok` 理由可豁免） |
| U4 數量無尺度 | 講到量級卻無圖影音／圖示元件 | WARN（建議 `scale`） |
| U5 多樣性 | 全片圖影音／圖示元件種類 < 3 | WARN |
| U6 心靈密度 | `channel: mind-science`／`variant: mind` 片，有圖影音／圖示的幕數 < ⌈片長 ÷ 30 s⌉ | FAIL |
| U7 字卡底 | image／clip 幕的 `title`／`big` 寫 `plate: False` | FAIL |
| U8 背景多樣性（BgMixLaw） | 都市幕佔比、AI 圖＋動畫幕數、`prop` 數 | 見 §10（門檻＝`U8_*` 常數） |
| U9 情節連結 | 講解幕中情節層幕（有媒體且標 `hook_viewer`，§1）的幕數 | 0 幕 FAIL；< ⌈片長 ÷ 90 s⌉ WARN |
| U10 能量出現 | 中段（片長 15%–85%）的 `bg:'sofa'` 互動幕或標 `energy` 的幕數 | 0 幕 FAIL（UU 只在開頭與下一步卡出聲＝FAIL）；< 2 WARN |
| U11／U12 v7 動態 | 只判 spec `arch:'v7'` | 見 §11 |
| U13–U16 可讀律 | U13 英主中輔、U14 內部代號、U15 空殼圖／小一戳（三者全片種）；U16 資訊密度預算（只判教學片） | U13–U15 FAIL；U16 見 §14 |

- 豁免幕：含 `title`（主題卡）、content 含「主題卡／真理／片尾／結尾語」、空 `el`、標 `ui_ok`。
- exit：PASS 0／WARN 3／FAIL 5；`build_v6.py` 遇 FAIL 中止組片；**`video-audit` 的 `Ui` 閘（audit_all）同樣跑全部 U 碼**，成品過 audit 才能上傳。
- 輸出每個純字卡幕的「建議換成」：依 §2 觸發表自動推。

## §4 適用範圍與凍結（FreezeLaw）

- 所有教學片（AI 大腦、心靈科學講解片，variant explainer／lecture）新做與重出都套用。
- **無凍結**：追溯範圍＝全部現成教學片（含舊 AI 大腦片），都進 `video-audit` 的 `Ui` 閘、套 U8 全閘，不過者依建議改 spec 重出；`ui_legacy`、`U8_SINCE`、`u8_strict` 已移除／忽略。
- 排查方法：`python3 ${CLAUDE_SKILL_DIR}/../teach-style/scripts/ui_gate.py scan .ai-core/videos/ai-brain/resources/{slug}/{版本}`…（多片一次）→ 每片 verdict＋逐幕建議 → 依建議改 `design/spec.py` 的 `el`，講稿與字幕不動。

## §5 元件位置與寫法

- 引擎 SSOT：`.claude/skills/video-create/assets/v6-kit/v6-engine.{js,css}`（`build_v6.py` 組片時複製進各片 comp）。
- 示例：`kit/demo-ui/make_demo.py`（七種新元件各一幕：scale 2K／100K／1M、table 笨 vs 聰明心跳、graph 主管叫專家＋訊息流、board 0.9⁵、screen 記憶檔、gantt 稿紙世代、pie 稿紙佔比）；spec 寫法照抄該檔 `SC`。
- 錨點：元件內 `at`、`*_at` 與 `rows／rungs／segs／lanes／nodes／edges／pulses／lines` 內的 `at` 都可寫講稿片語，由 `build_v6.py anchor()` 對到詞級時間。
- **prop 真縮放退場（PropShrinkLaw）**：`prop` 可選 `shrink_at`（錨點，與 `at`／`until` 同格式：片語或 `[片語, 秒偏移]`）＋`shrink_to`（縮放比例，預設 0.45）＝原位縮小；`exit:'shrink'`＝到 `until` 時縮到 0 並淡出（預設仍是只淡出）。三欄皆不給＝行為與舊版逐位元相同。換道具寫法：舊道具 `until:[片語,0.1], exit:'shrink'`，新道具 `at:[片語,0.1]`；不再需要第三個過渡 prop。測試＝`video-create/assets/v6-kit/tests/test_prop_shrink.py`。

## §7 kit 律（SSOT 程式＝`video-create/assets/v6-kit/teach-plan.js`＋`v6-engine.js`，示例＝`demo-ui/make_demo.py` 的 b7–b14）

- **RingCwLaw**：`ring` 指針累加角度只增不減，跨 12 點（水→木）、剋跳兩格（水剋火、金剋木）都順時針；同格不動。不提供逆時針選項。
- **LitFocusLaw**：`pillars`／`layers` 的 `lit[{k,at}]` 點亮後保留；`focus[{k,at}]` 只移焦點框；同一時刻 focus 事件優先。`at` 寫講稿片語，由 `anchor()` 對到詞級時間，**跟字幕同步**。`flow` 只有單一 `on`，要「點亮＋換焦點」一律用 `pillars`。
- **TargetAlignLaw**：`target` rings 由外到內（思想 10 類 → 感受 → 情節 → 能量 1 類＝目標），轉速外快內慢（外圈像老虎機，可逆轉 `speed<0`）；先 `bubbles` 冒候選目標→`pick` 刻字→情節、感受、思想依序 `align` 轉到正下方（沿自轉方向，不倒轉）→`beam_at` 光束。標籤恆正立。
- **TargetSentenceLaw**：標靶演示帶出兩句經句（`card`／`big` 疊在 target 旁，不蓋標靶；講稿片語當 `at`、同步念出；各一次、不重複）——中心刻字（選定目標）後出「你的能量在哪裡 你的世界就會如實呈現」，全環對齊、光束出現時出「不是還沒到來 而是正在到來」。
- **LayersLaw**：`layers` 思想層＝大腦（水上、看得到）→感受＝身體→情節＝內心→能量＝靈魂（最深）；冰山浮出小、水下巨大；`rise_at` 光點由靈魂層往上浮＝「靈魂層先顯示」。
- **StrikeLaw**：`strike` 梗停 ≤ 2 s 就劃掉，本意接著出。
- **CardAvoidLaw**：引擎首格量測所有元件矩形；新元件進場且與仍在場的舊元件重疊 → 舊元件淡出（預設 yield），`avoid:'shift'` 改上移讓位，`avoid:false` 或 spec `avoid: False` 關閉；`prop／sig／next／word` 不參與。
- **CardPlateLaw**（bilingual-layout-law §十四）：`title`／`big` 恆描邊陰影；疊在 `image`／`clip` 背景（或 `plate:true`）自動灰底膠囊（同字幕灰）；`card`／面板元件本身有深底。UiGate U7 擋 image／clip 幕關底。
- **UiOneLineLaw**：`card／big／title／strike／pillars` 的短語行，自然寬 ≤ 可用寬 ×1.15 → 縮到剛好（最小 0.87 倍）單行；更長＝整段，照常換行。`wrap:true` 關閉、`maxw` 限寬。
- **驗收**：`python3 demo-ui/make_demo.py {輸出目錄}` → browser-verify 逐格 `__seek` 斷言（指針角度單調、lit／focus 類名、對齊格在 180°、灰底色、`data-fit=shrink`、舊卡 opacity 0）。

## §8 教學片目標與拍大片子集（所有心靈科學片）

- **目標**：不是讓觀眾「學完整」，而是覺得主持人很有趣、大 UU 很有趣、更想認識這個人；內容要打入內心、像在講他——用醍醐灌頂、直擊內心，不用戳破。完整度讓位給共鳴（仍守 AtomLengthLaw 3 分鐘）。
- **EpicCraftSubset**：心靈科學教學片自動加載 `epic-style` 的 Craft 子集——畫面要動（每幕有運動或變化）、冷開場、關鍵處用 AI 圖／AI 短片當整幕主視覺（§2 能量層），不只用預設深色程式背景加小物件。
- **英文人聲的中文字記憶法**（夢鴿同行線）：畫面同時放中文字與英文對應詞（`pillars` 逐字點亮：夢→goal、鴿→resonance、同→experience、行→action、線→belief），旁白講意象連想版本；注音聲母只放中文字幕小註（TermNoteLaw 顯示不念）。逐片時以此為預設案，`-w audit -> chain` 再評估。

## §9 媒體元件與標註（v6-kit `W_.frame／vid／imggrid／annot`）

共通欄位：`t0`／`t1`、`tilt`（斜擺度）、`enter`（`drop` 落下｜`pop` scale-in｜`slide` 滑入）、`sfx`／`cue:false`、`sway`（微擺度，0＝不擺）。進場音效預設 frame／imggrid／annot＝click、vid＝whoosh。

| 元件 | spec 寫法 | 用於 |
|---|---|---|
| **frame** 相框／拍立得／螢幕框 | `{w:'frame', src:'img/x.png', style:'polaroid'｜'photo'｜'screen', x,y,wpx, ratio(高/寬，預設.75), caption, tilt:-5, enter:'drop'}` | 文物、案例照片、截圖、AI 圖當證物 |
| **vid** 影片區（預抽幀，不用 `<video>`） | `{w:'vid', clip:'D4', mode:'frame'｜'pip'｜'pop', x,y,wpx,ratio, corner:'br'｜'bl'｜'tr'｜'tl'（pip 預設 br）, tilt, caption, loop}`；`clip` 須在 `SP.clips` 登記（同 `bg:'clip'` 幀序列） | frame＝相框內播；pip＝角落畫中畫；pop＝彈出 scale-in |
| **imggrid** 圖卡網格／前後對照 | `{w:'imggrid', items:[{src,cap,at}] (2–4 張), cols, wpx, ratio, gap, tilt}`；`compare:true`＋`labels:['BEFORE','AFTER']`（2 張）＝前後對照，第二張以 `items[1].at` wipe 揭開，中間 VS | 多例並列、改前改後 |
| **annot** 標註層（整幕 SVG，畫面座標 1920×1080） | `{w:'annot', marks:[{type:'circle', circle:{x,y,rx,ry}, at, label, color:'amber｜cyan｜mag｜red'}, {type:'arrow', arrow:{from:{x,y},to:{x,y}}, at}, {type:'lens', lens:{x,y,r,src,zoom,fx,fy,iw,ih}, at}]}`；lens 的 `src`＋`fx/fy`（來源圖焦點 0..1）＋`iw/ih`（來源圖在畫面上的顯示寬高）決定放大哪一塊 | 圈出重點、箭頭指向、放大鏡看細節；疊在 frame／screen／image 背景上 |

- 圖路徑相對 comp 根（同 `prop`）；`vid` 與 `bg:'clip'` 共用 `comp/clips/{id}/f_NNNN.jpg`，不另抽幀。
- `annot` 不參與 CardAvoid 讓位；frame／vid／imggrid 預設參與，常駐的畫中畫請加 `avoid:false`。
- **TintRotateLaw**：深色都市（`bg:'html'`）未寫 `tint` 的幕自動輪替 cyan→violet→amber→mag→green；明寫但與前一 html 幕同色者也會被換。要固定寫 `tint_lock:true`，整片關閉 `SP.tint_rotate:false`。

## §10 背景配比與媒體用法（BgMixLaw）

$$\text{BgMix}=\underbrace{\tfrac{\#html}{\#scenes}\le60\%}_{>60\%\,\text{WARN},\;>75\%\,\text{FAIL}}\wedge\underbrace{\#image+\#clip\ge3}_{<3\,\text{FAIL}}\wedge\underbrace{\#prop\ge4}_{<4\,\text{WARN}}\wedge\text{BgmRotate}(N{=}5)\wedge\text{SfxRotate}$$

- **每片背景配比下限**（UiGate U8 機械擋）：html＝深色都市幕；image＝AI 圖（含遠中近三層視差）；clip＝AI 動畫；prop＝去背圖件，建議 6–10 個。客廳（sofa）不算講解背景（不計都市佔比的講解 UI），但它是能量層載體：中段兩人互動幕計入 U10。**新元件折抵（U8_MEDIA_WIDGETS／U8_CREDIT_EVERY／U8_CREDIT_MAX）**：`frame`／`imggrid`（圖片使用）與 `vid`（影片使用）每 2 個折抵 1 幕 image／clip，至多折抵 1 幕；不折抵 prop 數、不改都市佔比（承載幕仍是 html）。
- **寫 spec 先自檢**：shots 模板「每片背景配比表」逐欄填（html／sofa／image／clip 幕數＋prop 數＋frame／imggrid／vid／annot 個數），對照上列門檻再動工。
- **圖片三種用法**：①AI 圖整幕當背景（像故事片；隱喻幕、情境幕、開場鉤子優先）；②保留深色都市，畫去背小物件／小圖案／小場景（`prop`，`cutout.py` 去背）；③相框／拍立得當證物（`frame`、`imggrid`，§9）。
- **影片四種用法**：①整幕背景（`bg:'clip'`）；②深色都市中的一塊區域——相框播影片（`vid mode:'frame'`）；③突然秀出影片區域（`vid mode:'pop'`／畫中畫 `pip`）；④斜擺影片（`vid` 加 `tilt`）。開場鉤子預設用 AI 動畫。
- **BGM 不得連續片重複**（BgmRotationLaw）：`video-soundtrack mix.py --bgm auto` 讀各片 `assets.ledger.json`（`used_in: bgm`，含剪輯床 `derived_from` 原曲），近 5 片（`--bgm-recent N`，0＝關）用過的曲往後排；同頻道（video-slate 帳本 channel）近期用過者最先排除；全被用過取最久以前那首。手選 `--bgm ID` 不受限，但不得與同頻道上一片同曲。
- **音效多樣化**（SfxRotationLaw）：v6-engine 元件→音效改候選清單（card＝whoosh／pop／click 輪），依該元件第 n 次 cue 的 hash 取；`mix.py` 同 kind 內多檔依出現序號 hash 輪用、不與上一個同 kind 樣本重複，不跨到替補類。spec `sfx` 指定者照舊。
- **舊片補幕挑選律（RetrofitPickLaw）**：舊片補 `bg:'image'` 幕時，優先挑講稿有具體時代／器物／自然景象的段落（例：商代甲骨、主題卡的那把尺、六十甲子輪盤、立春日出），不挑純數學推導幕（留給 board／pie）；圖主體靠右下、左上留暗給字卡，far 層壓暗（亮度約 0.55）加模糊，主體去背當 mid 層；同批順手生 4 個去背 `prop`（灰底單物件 → `cutout.py`）掛在仍是深色都市的幕；每種圖各用獨立 `--out` 目錄（ComfyUI 檔名是全域流水號，混放難對號）。
## §11 v7 動態層（V7ArchLaw；只套 spec arch:'v7' 新一波）

$$\text{UI}_{v7}=\underbrace{\text{背景}}_{\text{都市(CityWalk)}\,|\,\text{客廳}\,|\,\text{AI 圖(縮放平移)}\,|\,\text{AI 動畫}\,|\,\textbf{白板 board}}\perp\underbrace{\text{元件}}_{\text{靜態}+\text{float／pulse／hl\_at}\;\oplus\;\textbf{build 展示場}}；\;\text{層別}：\text{媒體}\succ\text{展示場}\approx\text{白板}\succ\text{圖示}\succ\text{字卡}$$

- 白板 `bg:'board'`：複雜概念／架構圖由主持人或 UU 手繪，逐筆描出、可擦可重畫；層別＝感受層（BG_TIER 2）。寫法見 video-create SKILL.md V7ArchLaw。
- 展示場 `build`（tpl building／relay／pipeline／stack）：演示架構、流程、規則、定義的「逐步建構」；層別＝感受層（TIER 2），U11 另計展示場幕數。
- U11 動態覆蓋：展示場幕（build 或白板）0 FAIL、< ⌈片長÷60 s⌉ WARN；含動態元件講解幕 <50% FAIL、<70% WARN；思想層講解幕 >20% WARN；平均能量層 <2.0 WARN。
- U12 背景動態感：無白板幕 WARN；白板 <3 筆或描畫 <30% 幕長 WARN；`still:true` 的 AI 圖／動畫且無 fx、`walk:false` 的都市且無 fx WARN。

## §12 EdgeSemanticsLaw（連線代表什麼）

$$\rightarrow=\text{時間先後}；\;\text{並排匯入同一節點}=\text{OR}；\;\circlearrowleft=\text{迴圈回邊}；\;\text{框中框}=\text{包含}；\;\text{虛線}=\text{資料往來}；\;\text{顏色}=\text{執行零件}$$

| 語意 | 畫法 | 禁 |
|---|---|---|
| 依序 seq | 實線箭頭 `flow`／graph edge `t:'seq'`（跨泳道用 `elbow:'hv'｜'vh'`） | — |
| 並列 or（任一即可） | 同一欄、同一 x、無編號，多線匯入同一節點，旁標「任一 ANY ONE」＝graph edge `{t:'or', from:[…], b, label}` | 用 `flow` 橫排編號箭頭（觀眾以為依序執行） |
| 包含 contains | 框中框，無箭頭＝graph `boxes[{id,x,y,w,h,in}]` | 用箭頭連「整體→部件」 |
| 迴圈 loop | 弧形回邊，標「迴圈」與條件＝graph edge `t:'loop'`（`bend` 正負換邊） | 只用直線往回連 |
| 資料 data | 虛線無箭頭＝graph edge `t:'data'`（`via` 指定繞行路徑） | 用實線箭頭（會被讀成先後） |

- 每片 formula-def `## UI 語意律` 宣告一次，script 幕表開頭照抄「全片語意律」；審片照此判。
- 機械閘＝`video-audit/scripts/review_pack_gate.py` E1（並列用 flow）／E2（`cmp: False` 無 `cmp_why`）。ui_gate.py 選元件仍看觸發詞，**觸發詞命中「叫醒」不代表該畫 flow**：入口是並列就畫 graph 匯入。
- GraphEdgeKit（G7）：graph 邊型 seq／data／loop／or、`boxes` 框中框、`lanes` 泳道（`lane_x` 左方留道外欄，如觸發欄）、菱形節點 `shape:'dia'`、`marks` 預告標記（課程節點掛系統節點，G4）、`hl` 高亮、`scale` 縮圖重用；幾何純函數＝`kit/teach-plan.js` edgeGeo／boxNest／laneCheck；示例＝`kit/demo-ui/make_demo.py` b17（框中框）／b18（泳道＋OR＋回邊）；測試＝`kit/tests/test_graph_edge_kit.py`。圖稿（`review-*/diagrams/`，DiagramReviewLaw）未核准前，complete 圖用本 kit 畫。

## §13 IllustrateLaw（圖解律：講稿語型 → 必有的圖解）

$$\text{Illustrate}=\forall\,\text{講稿行 }\ell:\;\text{語型}(\ell)\in\{\text{過程},\text{物件},\text{拆解},\text{列舉},\text{數據},\text{易混}\}\Rightarrow\text{涵蓋 }\ell\text{ 的幕}\ni\text{對應圖解}；\;\text{字卡}\not\models\text{圖解}$$

| 碼 | 講稿出現什麼（自動判斷） | 畫面必須有 | 範例 |
|---|---|---|---|
| I1 可畫過程 | 變化過程（變糊、顏色變少、變成一團）、公式（平方、次方、半徑、面積、π）、比大小（A 比 B 還多）、數量 A→B（28 GB 變成 3.5 GB、變兩倍） | **動態圖解**：`board` 推導、`scale`／`bars` 數量對照、`imggrid compare` 前後對照、`build` 逐步長出，或節點欄寫明動畫過程；只放字卡或靜態 AI 圖不算 | 照片四格逐格像素化（程式繪製、角標示意）；圓半徑拉長、面積格子變四倍；12 吋 vs 兩個 8 吋披薩面積疊合 |
| I2 具體小物件 | 場景裡的具體物件（手機與白底黑字訊息、照片、披薩、信、便當、筆電、日曆） | 首次提及畫成場景小物件（`prop`／`screen`／`chat`／`frame`）；**之後別幕再提 → 重現同一物件**（節點欄寫「重現」；沙發幕與全片主題物免逐幕重現） | 手機亮起白底黑字 → 行 23「那行字一跳出來」同一支手機再跳出（併 X09 回扣開頭例子） |
| I3 整體拆解 | 前半段把一個整體拆成 N 份（兩半、各拆兩層、分成三層、five parts） | **開頭先秀整體結構圖**（`pie` 圓餅／`layers`／`graph` 框中框，先畫好再逐塊講）；**結尾用同一張圖拼回＋亮起效果**（頭尾呼應）；中間怎麼畫自由 | 情感圓餅：開頭完整亮出 → 逐片講 → 結尾四片合攏整圈亮起 |
| I4 列舉感官／分類 | 五官五覺、兩種以上感官並提；≥ 3 項短名詞並列（喜、怒、哀、樂；木、火、土、金、水） | 每項一個圖示、分界畫清楚：感官一律逐項圖示（眼→視覺、耳→聽覺、鼻→嗅覺、舌→味覺、皮膚→觸覺）；一般並列可用 `pillars`／`imggrid`／`flow`／`graph` 節點逐項 | 五官五格逐格點亮；情緒五張小臉 |
| I5 數據來源 | 幕表 `table`／`###` 子表呈現實測或推算數據（品質、價格、%、速度）；講稿引用論文／報告的數字（34 %、10 個百分點） | 推算＝角標「示意」；有出處＝依據欄／來源（論文年份、arXiv、網址）；**可截圖者截圖**：論文圖表頁、官方文件頁、公告頁用 `frame` 截圖入片並框出那個數字（取用合規見 `video-assets` CiteShotLaw），算出來的數字附算式（`board`）；不截圖者標 `示意 illustrative` | 量化片 s10 分析表加依據欄；ReAct 片「34 與 10 個百分點」放論文表格截圖＋框選 |
| I6 易混分界 | 把兩個本片名詞（「」括起）對照區分（才是／不是／只管），或寫分界、歸在、算 A 還是 B | **畫分界線**：兩欄、分隔線、`table`、左右半、外框 | 觸覺歸「感覺」（皮膚外框）、身體內部訊號歸「感受」（框內）；圓餅左半「感」右半「情」 |

- **英文圖表首字大寫（EnglishCapsLaw，與 I1–I6 同屬圖稿律）**：`diagrams/*.en.*` 每個標籤以及任何分隔符號（含冒號、「·」）後首字大寫，括號內小寫；專有名詞縮寫照寫（AI、Anthropic）；元件名可 title case（`Writer + Checker`）。機械閘＝`review_pack_gate.py` D2（預設 WARN、`--require`／`submit`／渲前 `require` FAIL）。
- **名詞首字大寫（TermCapsLaw）**：圖與畫面字的 Token 首字大寫，中文版也算；規則、例外 SSOT＝`video-audit/scripts/term_caps.py`，機械閘 D5（圖）／D6（畫面字）。
- **落點**：審稿階段寫在審閱包 `script.md` 的 `## 畫面 UI 規格` 幕表（元件欄＋節點欄）；核准後原樣轉 `design/shots.md`／`spec.py`（video-shot-template UiPickLaw）。講稿不必為了圖解改字（口白只點名、骨頭在畫面）。
- **豁免**：幕列寫 `免圖解：理由`（理由必填，例：金句停格）；主題卡、真理四拍、片尾佔位幕免 I1／I2／I4／I6；沙發幕免 I4／I6 與 I2 重現；非教學片種（story／montage）不判。
- **機械閘**：`video-audit/scripts/illustrate_gate.py`（由 `review_pack_gate.py check` 呼叫：預設 WARN；`--require`／`submit` 交審 FAIL；`audit_all --prerender` 的 ReviewPack 閘照報 WARN）。觸發詞表＝該檔 `PROCESS`／`OBJECTS`／`SPLIT_RE`／`SENSE_RE`／`ENUM_RE`／`DATA_RE`／`BOUND_WORD`；新物件或新語型先補表＋測試（`tests/test_illustrate_gate.py`），不在單片手判。
- 與既有律分工：U3（比較必表）／U4（量級必尺度）看 spec 元件；本律看審稿幕表的「語型 → 圖解」對應，兩者都過才算。X07（N 招逐一點名）、X08（數量跳躍交代換算）、X09（回扣開頭例子）仍走審片帳對照。

## §14 LegibleUiLaw（可讀律：英主中輔＋不洩代號＋不放空殼＋資訊密度預算）

$$\text{LegibleUiLaw}=\text{UiLangLaw}\wedge\text{InternalCodeLaw}\wedge\text{ShellDiagramLaw}\wedge\text{DensityLaw}；\;\text{機械閘}=\texttt{ui\_legible.py}\;(\text{UiGate U13–U16，build\_v6 與 audit\_all Ui 閘同跑})$$

$$\text{UiLangLaw}:\;lang{=}en\Rightarrow\forall\,\text{上畫面字串}\ni\text{中文}:\;\exists\,\text{英文}(\text{同字串英文詞}\vee\text{同層 en 欄})；\;\text{擠}\Rightarrow\text{只留英文}；\;\text{只有中文}=\text{FAIL}；\;\text{圖稿}：\text{中英成對產出（社群圖共用）}，\;lang{=}en\text{ 片引用 }\texttt{diagrams/\{x\}.png}\text{（中文版）}=\text{FAIL}\to\texttt{\{x\}.en.png}$$
- 英文欄＝同層英文欄或 `{鍵}_en`。英文是主文（大、上、亮），中文是輔（小、下、淡）；**擠的時候刪中文、不刪英文**。表格格子、四柱副標、邊標籤、圖上標記、板書行都算 UI 文字——不是只有標題要英文。
- 中文人聲片（`lang:'zh'`）依 BilingualLayoutLaw VoicePrimacy 反向，本律不判。

$$\text{InternalCodeLaw}:\;\text{上畫面}\not\ni\{\text{片號 001}，\text{yyMMdd-NNN}，\text{slug}，\text{V-x}，i\text{／}W\text{ 帳本號}，\text{turn 號}\}$$
- 要提前情（回顧別支片）就用觀眾聽得懂的白話（例：Recall: the word game），或乾脆不提。

$$\text{ShellDiagramLaw}:\;\text{圖}\Rightarrow\text{有字}\wedge\text{可讀}；\;\text{節點過半沒字}=\text{空殼}\to\text{不顯示}；\;units\ge8\;\text{的圖}\vee\ge3\;\text{列的表}\Rightarrow\text{實寬}\ge1000\,px$$
- 禁縮圖重用（右半區小格放前面的滿版圖）：小格放不下字＝空殼。要回顧就**整幕**重放同一張圖（高亮／標記換重點），不算新大圖。

$$\text{DensityLaw}:\;\begin{cases}\#table\le\max(1,\lfloor D/120\rfloor)\\\#\text{首見大圖}\le\max(2,\lfloor D/30\rfloor)\\\text{同幕同時大圖}\le1\\\text{同時可讀單位}\le16\;(\text{WARN})\,/\,24\;(\text{FAIL})\\\text{連續大圖幕}<3\;(\text{3 WARN、4 FAIL})\\\text{大圖幕}\div\text{講解幕}\le70\%\;(\text{WARN})\end{cases}\quad D=\text{正片秒數（build.json outro\_t0）}$$
- 大圖＝table、文字單位 ≥ 6 的 graph／flow、≥ 3 行 board、≥ 4 項 pillars（主題卡除外）、layers／gantt／page／imggrid／build。文字單位＝節點＋框＋泳道＋邊標籤＋標記＋表格格＋列項。
- 數字理由（審美判斷）：一張大圖觀眾要 20–30 s 才吃得下（掃結構＋對字幕），所以每 30 s 最多一張新圖；表格是最燒腦的形式（要橫豎對讀），每 2 分鐘最多一張，三分鐘片只留「最關鍵那張對照」；一張滿版泳道圖約 20 單位，是一次能看的上限，所以 24 FAIL；連續三幕大圖沒有沙發／輕幕喘息，觀眾開始放棄讀圖；至少三成講解幕是輕的（卡、道具、對話、媒體），讓字幕與人聲帶節奏。
- 遮擋與疊圖另由 video-create lint V12 擋（卡×卡、卡×大字、卡×prop 皆 error；整圖框只丟 ≤ 50 px² 輕觸）。

## §15 UiSyncLaw

$$\forall\,\text{講稿行 }\ell\text{ 首次說出概念 }c:\;\text{畫面在 }t(\ell)\pm0.5\,s\text{ 長出 }c\text{ 的元素}（\texttt{lit}／\texttt{at}／\texttt{build}\text{ 逐項，錨講稿片語}）；\;\text{講解幕連續}\ge12\,s\text{ 無新元素}=\text{空窗}；\;\text{計量元件}\ni\text{數字}\Rightarrow\text{unit}$$

- **依句增列**：階梯、長條、清單不一次全亮——講到 100K 才出 100K 那階、講到 1M 才出 1M（chats-dumber v12 s5 scale／rungs 依句增列）；同一張圖第二次出現改高亮重點，不整張重畫。
- **不留空窗**：講解幕 12 s 內至少一個新元素（點亮、焦點移動、標註、數字跳出皆算）；長段只有字幕在跑＝改拆成 `build` 逐步或插一個道具／媒體幕。主題卡、金句停格、沙發幕不判。
- **單位必寫**：bars／scale／table 的數字都帶單位或`% used (illustrative)`這類說明（機械閘已有 K11 CardUnitGate）。
- 機械閘：單位＝K11（`video-audit/scripts/flash_gate.py`）；同步與空窗目前靠審稿幕表節點欄的 `at` 錨點自查，`ui_gate.py` 空窗 WARN 為待補（見 §6）。

## §6 尚未做成元件（下一輪）

UiSyncLaw 空窗 WARN（`ui_gate.py`：講解幕 ≥ 12 s 無新元素）、多格情境漫畫（分鏡條）、文氏圖、樹狀圖、前後對照滑桿、地圖標點；需要時先補 kit 元件＋示例，再登記到 §2。
