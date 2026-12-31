---
name: video-script-template
description: "自媒體影片文案模板 5 份：教學、心靈講解、故事劇本、照片記事、發布包裝；講稿先主旨與能量表，旁白帶表演標記。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, video-create]
related: [meme-ledger, cast-look-ledger, persona-read, text-to-template, agent-role-epic-director, agent-role-teach-director, text-to-speech, video-package]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# video-script-template（自媒體講稿＋發布包裝）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 製作目錄 `design/script.md`（講稿＋幕表）、`publish/metadata.md`（發布包裝）；TTS 用的 `design/script.tts.md` 由講稿抽出，不在本模板 |
| 讀者 | 寫稿與審稿的 AI（`agent-role-epic-director`、`agent-role-teach-director`）；使用者抽查 |
| 定位 | 五元素（`styles-contract/references/five-elements.formula.md`）落到紙面的固定骨架 |
| 目標 | 每支片照 SOP 一次寫完（SESE＋Pareto）；核心思想不變，必要時換變體 |
## 規則
$$R_1:\;\text{主旨先寫且不說破}\wedge\forall\text{幕對一個元素（空白刪或拉回）}；\;∵\;\text{主旨外露即失去觀眾自行推得的力量，無元素的幕只是特效}；\;\text{執行者}=\text{自律（自檢）}$$
$$R_2:\;\text{開頭 30 秒：重現標題關鍵詞、5 秒內開口與標題卡、禁寒暄自介、30 秒內開始兌現}；\;∵\;\text{開頭決定去留，強證據照做}；\;\text{執行者}=\text{video-audit HookGate H1–H3}$$
$$R_3:\;\text{事實只來自池或}\;\texttt{publish/sources.md}\wedge\texttt{pool\_gate}\wedge\texttt{depth\_engine}\wedge\texttt{complete\_gate}\;\text{過，否則不進 TTS}；\;∵\;\text{講稿只編排口語化，不補寫事實}；\;\text{執行者}=\texttt{pool\_gate.py／depth\_engine.py／complete\_gate.py}$$
$$R_4:\;\text{寫角色台詞前先讀人格檔與 cast-persona 帳，UU 台詞分布開頭／中段／片尾}；\;∵\;\text{口吻照定案設定，不自創成規則}；\;\text{執行者}=\text{自律＋UiGate U9／U10}$$
$$R_5:\;\text{跨片回顧只取已發布片，每片}\le1\text{ 處且}\le\text{片長 5\%}；\;∵\;\text{懸空回顧讓觀眾以為要從第一集看}；\;\text{執行者}=\texttt{video\_recall.py check}$$
$$R_6:\;\text{有口白的新片與退回片先走審閱包（無口白公式短片不寫講稿，直接做樣片），核准後才轉}\;\texttt{design/script.md}；\;∵\;\text{審過的稿才是渲染鏈唯一來源}；\;\text{執行者}=\texttt{video-review-template}\;(\texttt{review\_pack\_gate.py})$$
## 架構
`design/script.md`（講稿＋幕表）、`publish/metadata.md`（發布包裝）｜變體 5 份（explainer／mind／story／montage／publish，`/text-to-template video-script`）｜閘 `video-audit`（HookGate、`pool_gate.py`、`complete_gate.py`）、`teach-style/scripts/depth_engine.py`、`videos-contract/scripts/video_recall.py`｜帳 `meme-ledger`、`ledgers-contract` cast-persona｜下游 `text-to-speech`、`video-shot-template`
## 變體（5 份，`/text-to-template video-script --variant {v}`）
| # | 變體 | 用在 | 誰寫 |
|---|---|---|---|
| ① | `explainer` | AI 大腦教學、心靈非命理講解（六步＋TruthFrame） | teach-director |
| ② | `mind` | 心靈講解（誤解→實證→真理；八字紫微命理口徑） | teach-director |
| ③ | `story` | 故事片、改編短劇（能量表→對比→主旨→史詩→節奏） | epic-director |
| ④ | `montage` | 生活記事照片影片（介紹／抒情／快速拼貼三選一） | video-create 開發端 |
| ⑤ | `publish` | 標題、封面字（正本＝`publish/thumb.json`，規格見 `video-thumbnail`）、說明欄、配樂署名、AI 標示（`publish/metadata.md`） | video-create 開發端 → video-package |
## 講稿通則（①–④ 共用骨架開頭）
```skeleton:script
---
title / video / channel / variant / bible: production-bible-v6 / created
---
## 主旨（只給製作端，台詞不得出現這些字）
## 能量表（角色＋世界＋環境；主持人本人也算一行）
| 角色 | 能量在哪 | 推他做什麼 | 感受 | 最後想通什麼 |
## 對比（≥ 2 組）
## 幕表（每幕：秒｜內容｜對到哪個元素｜對比對象｜畫面素材｜動／靜）
## 講稿（帶表演標記；雙語行「英文 ‖ 中文」）
## 五元素檢查（審稿表貼這裡）
```
## 寫法規則
1. **主旨先寫、不說破**（R1）：寫不出主旨不准寫幕表；全文搜尋主旨關鍵字，台詞出現就改寫（含旁白最後一句的說教收尾，如「所以，孝順要趁早。」）。
2. **每幕對一個元素**（R1）：「對到哪個元素」欄空白 → 刪或拉回（PullBackLaw），不用特效補。
3. **表演標記**（text-to-speech 直接吃）：`／` 0.3 s、`／／` 0.8 s、`【重】`、`【升】`（疑問、驚訝）、`【落】`（定論）、`【輕】`（低谷、內心話）、`【情 X】`（興奮／哽咽／堅定／玩笑）、`【靜 Ns】`、行首 `【AI】`＝UU。高潮後一定要有【靜】。
3.5. **單字句不獨立成行（SoloWordLaw）**：1–2 個詞的獨立句（*Ridiculous.*、*No!*、「不用。」）配音最容易音高爆衝（ShoutGate SHOUT），寫稿就併進前後句（*That's ridiculous, right?*、*No — not really.*）；修法與案例見 `text-to-speech/references/voice-quality.formula.md` §六／§八。
3.6. **UU 反應要有情緒起手（UuOpenerLaw）**：UU 每段反應句以情緒起手語開頭（*Wait, what?!*、*Uh-oh…*、*Whoa…*、*Huh?*；詞庫＝voice-quality §五 EmotiveInterjectionLaw），疑問與驚訝句尾標 `【升】`；別冷淡敷衍句當反應（*Okay.*、*I see.*、「喔，這樣啊」）——換成追問、吐槽或考倒主持人；UU 停頓要寫成【靜】讓畫面有反應時間，不寫無聲空句。
4. **語言**：依 `creator-profile.md` `channels.{ch}.voice_lang`；所有雙語處第一稿就寫英中對照、人聲語言在前（英文人聲：字幕「英文 ‖ 中文」、上畫面的字英上中下或英左中右；中文人聲反之；擠時只留主語言），不留到渲染端閘才補（ScreenTextBilingualLaw；SSOT＝`videos-contract/references/bilingual-layout-law.formula.md`）。
5. **名字與角色口吻（PersonaReadFirst）**：主持人中英名與拼法、AI 搭檔字卡一律照 `creator-profile.md` `creator_name`／`hosts`；**寫任何角色台詞前先 Read 該角色人格檔** `personas/{人格}.formula.md` 的定案設定、語氣與句式、禁區（隱私線、句數上限、語助詞／情緒詞份量等自訂口吻律），台詞照檔寫，檔沒寫的口吻不自創。**同時讀主持人與 UU 個性特色帳（CastPersonaRead）**：`python3 {ledgers-contract}/scripts/ledger_store.py render cast-persona --persona host` 與 `--persona ai-hamster`（型別＝`ledgers-contract/references/catalog/cast-persona.yaml`；core＝核心個性、trait＝特色梗、channel＝依本片頻道取 `ai-brain`／`mind-science`／`all` 的互動模式）；能量表的主持人／UU 兩行照帳填。**UuArcLaw**：每片 UU 台詞須分布在開頭、中段（片長 15%–85%）、片尾三處，中段至少一段兩人來回（≥ 3 句，主持人↔UU），寫法照該頻道 channel 條目（AI 大腦＝零食肉肉梗＋反問＋必要時考倒主持人／給明燈；心靈科學＝UU 理性質疑、主持人說服，能量法則貫穿）；UU 只在開頭與下一步卡出聲＝退稿。主持人至少一次夢想／野望宣示。幕表把中段互動段標 `bg:'sofa'` 或 `energy`（UiGate U10），扣觀眾處境的媒體幕標 `hook_viewer`（U9）。語助詞、狀聲詞、情緒尾音寫進台詞文字（TTS 照字念），屬內容，後製不得剪。
6. **頭三秒**：第一句中文 ≤ 15 字、英文 ≤ 12 個字，不出現術語；不自我介紹。
6.5. **開頭鉤子（HookOpenLaw；機械擋＝video-audit HookGate）**：證據強弱已標，強證據照做不商量，弱證據當寫稿起始值。
   - **0–10 秒重現標題／縮圖關鍵詞**（強證據；HookGate H3 檢查前 30 秒字幕含標題關鍵詞，故事片不判）。
   - **30 秒內開始兌現承諾**：第一個答案、定義、步驟或成品在 30 秒內出現，背景介紹不占滿前 10 秒（強證據；10 秒門檻屬弱證據）。
   - **前言是結果或問題，不是寒暄**（強證據）：前 5 秒禁「大家好」「我是」「歡迎」、頻道詞與自介（HookGate H1 擋）；第一句要有內容，不留空白或純標題卡佔開頭。
   - **標題卡在 5 秒內**：片名／主題卡最晚第 5 秒出現，前 5 秒內有旁白或字幕開口（H2 擋）。
   - 幕表前 3 幕依序標「鉤／承諾／首個答案」，對應約 0–5／5–10／10–30 秒（弱證據）；寫完後把開頭 30 秒再砍 30–40%（問候、背景、鋪陳先刪）才定稿（弱證據）；3 分鐘片約 60–120 秒安排 1 次再鉤（新問題或反轉，後段兌現；弱證據）。
   - **教學片開頭公式**（弱證據）：0–3 秒成品或反差（「你以為 X，其實 Y」）→ 3–8 秒一句承諾（看完你會懂／會做 X）→ 8–15 秒痛點或誤解 → 15–30 秒第一個答案片段並預告後面還有 N 件事。優先序：成品或反差 > 痛點 > 問題 > 事實；禁先講技術史、先定義名詞、先放架構圖。
   - **故事片開頭公式**（弱證據）：0–3 秒事件中途切入（衝突時刻或不尋常的畫面／台詞）→ 3–10 秒主角處境與想要什麼 → 10–30 秒建立賭注（失去什麼），隱含「結局會怎樣」。鉤子只給衝突、不給主旨關鍵字，與規則 1「主旨不說破」衝突時以不說破優先；禁由出生背景或世界觀講起。
   - 已公開片不受此條追溯（PublishedFreezeLaw）；只對尚未公開的新稿與改稿生效。
7. **簽名與片尾**：片尾一律用風格 skill 的「預告對話段」（UU 追問、主持人挖坑，禁「下一步，請看〈片名〉」），再接頻道簽名；依頻道取 `creator-profile.md` 頻道表的簽名欄；無旁白的片只放畫面簽名。AI 大腦片尾＝「示範結尾語」，不用「做身體」版。心靈片片尾不接其他頻道的主題（頻道混線；一片最多呼應一句）。
8. **白話律**（v6）：不用「開宗立教」「開個教」這類書面或生僻講法，改「創立宗教」這種一聽就懂的說法；講稿寫完逐句問「國中生聽得懂嗎」。命理片口徑＝「能預測，講的是機率」，不寫「這無法被證實」。
8.5. **主體與宣稱律（SubjectClaimLaw）**：①每個動作句寫出主詞（「去維基百科查資料」→「AI 會去維基百科查資料」；「為什麼要輪流？」→ 誰跟誰輪流）；②分類舉例要周全（只說 AI turn 分三種、漏了 user turn＝退件）；③「我＋已完成」的宣稱（「我幫它裝上某功能」）要對得到本人實績或 `publish/sources.md`，沒做過就改「可以／未來要」；④功能名詞不混用（權限設定≠hook）。審稿逐句問「誰做的？真的做過嗎？」。
9. **真理密度**（v6 TruthDensityGate，教學 ①②）：原子主題不可過淺；看片前就說得出結論的題目先擴題或濃縮（`agent-role-teach-director` S1.5）；落稿跑 `python3 {teach-style}/scripts/depth_engine.py design/script.md --slate {video-slate.yaml}`（CompleteDepthEngine，SSOT＝`teach-style/references/complete-depth-engine.formula.md`）：exit 1（過薄）不進 TTS，回 formula 併相鄰原子成約 3 分鐘章節；講稿表頭「原來如此」只列機制層（操作步驟、類比不算）；教學片表頭另填 `## 概念演化鏈`（前身＋時間＋出處／邊界 ≥ 2 行／接手，各標講稿行號，LineageLaw），D8 不過＝補演化鏈段落再跑；另填 `## 主題卡`、`## 真理判準`，落稿後加跑 `python3 {video-audit}/scripts/complete_gate.py {vd}`（C1 主題卡 ≤ 22 s、C2 真理三判準 3/3；SSOT＝`video-audit/references/complete-gate.formula.md`），不過不進 TTS。
9.5. **從池子帶出**（PoolFirstLaw）：寫稿前先讀 slate topic＋covers 的全部 `notes`（其他 md 池用 `note-read`／`entity-recall` 補，命中者補進 topic notes）；講稿只做編排與口語化，事實只來自池或 `publish/sources.md`。表頭必填 `## 來源映射`（`- {note}#{小節}｜行：n,m` 或 `｜未引用：理由`；草稿 `python3 {video-audit}/scripts/pool_gate.py {vd} --draft-map`），落稿後跑 `pool_gate.py {vd} --require-map`，exit 1 不進 TTS（池不足 → `/note-complete` 補池，不在稿裡補寫；SSOT＝`video-audit/references/pool-gate.formula.md`）。
10. **幕表只寫背景模式**：每幕的背景模式、元素、運鏡、動作寫在 `design/shots.md`（`/text-to-template video-shot`），講稿幕表只留一欄代號。
11. **梗（選用，不設欄位）**：寫稿前看 `meme-ledger pick` 的候選；只放在本來就有停頓或轉折的句子（結論後自嘲、預告對話段），意思接得上本句與主題，且拿掉梗句子仍成立才算接得上；接不上一個都不用。用了的梗片後由 video-create Step 6 回寫 `used`。
12. **跨片記憶（RecallLaw）**：寫稿前跑 `python3 {videos-contract}/scripts/video_recall.py pick --video {slug}` 取可回顧的**已發布**片（前備關係排序、R3 額度、冷卻）；無候選或無額度＝不口說回顧，前備用前情句帶過，禁寫「我們之前看過／上次說過」。要用就額度照 R5、≤ 2 行（主持人 1＋UU 1），承先＞驚鴻一瞥，導引複習預設只上畫面卡與說明欄；講稿加 `## 回顧` 段逐處登記（無也寫「無」），落稿跑 `video_recall.py check design/script.md`：exit 1 不進 TTS；PASS 後 `mark --video {slug} --cite V-x:kind:行 --apply`。SSOT＝`videos-contract/references/recall-law.formula.md`。
13. **審閱包先行（ReviewPackLaw）**：新片與退回 fdef／逐字稿的片，講稿先寫在 `review-{yyMMdd}/script.md`（`video-review-template` 骨架：前備鋪陳、架構節點、畫面 UI 規格 complete 幕表＋全片語意律、圖稿狀態）與 formula-def、review 一起送審（呈現序逐字稿先行，ScriptFirstReviewLaw）；核准後才轉成本模板的 `design/script.md`（補能量表、五元素檢查）。並列選項不用 `flow`、分類先分名詞（架構）與動詞（流程）（teach-style TaxonomyLaw／teach-ui-catalog §12）。
## 自檢
把主旨那一行遮起來，只看講稿，能不能猜出這片想傳達什麼？猜得出＝主旨帶到了；講稿裡直接看得到＝說破了。
## 流程
$$\delta(\text{video-script-template})=\text{variant}\in\{explainer,mind,story,montage,publish\}\to\text{主旨}(\neg\text{說破})\to\text{能量表}\to\text{幕表}(\forall\text{幕對元素})\to\text{講稿}(\text{表演標記}\wedge\text{Read 人格檔口吻})\to\text{五元素檢查}$$
