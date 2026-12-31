---
name: video-shot-template
description: "影片鏡頭卡模板：每幕定背景模式（沙發／HTML／AI 圖／AI 短片）× 元素 × 運鏡 × 動作；短片循環撐滿、運鏡幅度跟能量走、說話才露頭像。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, video-create]
related: [text-to-template, video-script-template, image-character-template, video-assets, video-clip, agent-role-teach-director, agent-role-epic-director]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# video-shot-template（每幕鏡頭卡）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 製作目錄 `design/shots.md`（一支片一份；講稿 `design/script.md` 寫完、備素材之前寫） |
| 讀者 | `video-create`（合成：每幕用哪種背景骨架）、`video-assets`／`video-clip`（備哪些素材）、教學／史詩導演（審幕表）；使用者抽查 |
| 定位 | 四個維度（背景模式 × 元素 × 運鏡 × 元素動作）是**同一張卡的四個欄位**，不是四支 skill（i29 truth §一）；素材照舊由既有 skill 生 |
| 目標 | 背景跟內容走（R1）；元素疊在背景上看得清楚 |
## 規則
$$R_1:\;bg\;\text{依內容：機制／清單／數字}\to html，\text{故事}\to image，\text{高潮}\to clip，\text{對話}\to sofa；\;\neg\text{全片同一種背景}；\;∵\;\text{背景跟內容走才看得清元素}；\;\text{執行者}=\text{UiGate U8＋自律}$$
$$R_2:\;\text{頭像只在說話時出現，介紹卡貼頭頂且名字只出現一次}；\;∵\;\text{常駐頭像與重複名字干擾辨識說話者}；\;\text{執行者}=\text{SpeakerGateLaw／NameCardLaw（自律）}$$
$$R_3:\;\text{clip 整段在播：首選無縫循環}\;(\texttt{flf-loop})，\text{否則}\;\texttt{pingpong}\;\text{同速（無因果）或}\;\texttt{hold}\;\text{停末格再播}；\;∵\;\text{非無縫片直接重播有跳針感}；\;\text{執行者}=\texttt{scripts/clip\_loop.py check}$$
$$R_4:\;\text{運鏡有理由才動，幅度}\propto\text{能量，一次一個維度、不連續反向大動}；\;∵\;\text{無理由的大幅運鏡造成晃與暈}；\;\text{執行者}=\text{CamEnergyLaw（自律）}$$
$$R_5:\;\text{素材未定案不進成片：}\;sofa\;\text{素材未標定案則改}\;html／image\;\text{暫代，主持人外型未定稿用佔位立板}；\;∵\;\text{未定案外型上片後難回收}；\;\text{執行者}=\text{SofaGateLaw／HostPlaceholderLaw（自律）}$$
$$R_6:\;\text{每張卡最後一欄對到五元素之一，對不到就刪}；\;∵\;\text{每幕須服務敘事元素而非炫技}；\;\text{執行者}=\text{自律}$$
$$R_7:\;\text{教學片先查 TeachUiCatalog 保感受層圖影音，連續 3 幕純字卡或純字卡}>50\%\;\text{即 FAIL}；\;∵\;\text{字卡堆疊不等於講清楚}；\;\text{執行者}=\texttt{teach-style/scripts/ui\_gate.py}$$
## 架構
`design/shots.md`（本卡）｜`scripts/clip_loop.py`（plan／check／seam）、`references/loop-hold.formula.md`｜`teach-style/scripts/ui_gate.py`、`teach-ui-catalog.formula.md`｜`cast.md`、`cast-look-ledger`｜素材交 `video-assets`／`video-clip`／`image-create`｜合成 `video-create`（`FOS.loopClip`、`assets/room-kit/`）
## 四個維度（代號）
| 維度 | 代號 | 什麼時候用 | 素材從哪來 |
|---|---|---|---|
| 背景模式 `bg` | `sofa` 沙發對話 | 開場、兩人對話、吐槽、承上啟下（觀眾要「看人」） | 固定客廳背景（日系暖木＋窗外賽博龐克夜景，一個頻道一張，跨片共用）＋`cast.md` 坐姿素材 |
| | `html` HTML 講解 | 機制、複雜概念、清單、數字、比較（畫面要乾淨） | `fos-motion.js` 程式繪製；卡片、圖解、資料條、去背小物件 |
| | `image` AI 圖片 | 講故事、講背景、歷史、隱喻場景 | `image-create`（S1 賽博龐克）→ 2.5D 視差（`depth_layers.py`） |
| | `clip` AI 短影片（生成 3–4 s，LoopHoldLaw 填滿該段） | 關鍵幀、高潮、轉場 | `video-clip`／WAN 2.2 i2v **720p 原生**（首尾同幀＝無縫循環；做不到用 `clip:hold`）；每片 2–4 段（故事片 4–6 段） |
| 元素 `el` | `host` 主持人、`pet` AI 搭檔、`prop` 去背小物件、講解 UI（教學片依 catalog §1 感受層圖示選；情節／能量看幕標記 `hook_viewer`／`energy`：`graph` 架構圖、`flow` 流程、`screen` 模擬網頁／IDE、`board` 白板推導、`gantt` 時間軸、`table` 比較表、`scale` 尺度對照、`pie`／`bars` 圖表；`card` 字卡最後選）、`fx` 光效；**v6 媒體元件**（teach-ui-catalog §9）：`frame` 相框／拍立得證物圖、`vid` 影片區（frame／pip／pop、可 `tilt`）、`imggrid` 圖卡網格／前後對照、`annot` 標註（圈／箭頭／放大鏡） | 任何背景都能疊 | `cast.md`（人物）、`video-assets cutout.py`（小物件）、程式（v6 kit 元件／fx；目錄＋觸發表＝`teach-style/references/teach-ui-catalog.formula.md`） |
| 運鏡 `cam` | `hold`（靜＋微呼吸）、`push`、`pull`、`pan`、`parallax`、`orbit`、`oner`（一鏡到底） | 比例跟能量曲線走、不鎖死（參考：教學動 60：靜 40、故事 50：50）；幅度要有理由（CamEnergyLaw） | `M.camera`／depth layers |
| 元素動作 `act` | `enter`、`exit`、`idle`（呼吸眨眼）、`talk`（說話輕跳；只動嘴）、`glance`（轉頭看對方）、`point`、`react`（wow／smug／oops）、`swap`（換表情）、`carry`（拿物件）、`walk` | 誰說話誰 `talk`；沙發幕兩人偶爾 `glance` 互看；`react` 只放笑點或揭曉點 | 程式 2.5D 人偶（分層＋軸心）；`walk`、大幅手勢、表演才用 i2v |
**風格**：四種背景一律賽博龐克（霓虹、青洋紅輪廓光、全息 UI、雨夜）；`sofa` 是暖木客廳加賽博龐克窗景與全息小燈，暖中帶酷，**背景本身會動**（雨、窗外燈火、燈籠微閃；用頻道共用的無縫循環背景影片，不用靜態圖）。
## 背景配比（rec，不鎖死；寫進「背景配比」段）
| 片種 | sofa | html | image | clip |
|---|---|---|---|---|
| 教學（AI 大腦、心靈講解） | 20–30% | 50–60% | 10–20% | 2–4 段 |
| 故事 | 0–10% | 0–10% | 60–70% | 4–6 段 |
## 骨架
```skeleton
---
title / video / variant: explainer|mind|story|montage / script: design/script.md / cast: design/cast.md / created
---
## 背景配比
sofa N%｜html N%｜image N%｜clip N 段（對照上表，偏離寫一句理由）

**每片背景配比表（教學片必填，寫 spec 時自檢；UiGate U8 同門檻，teach-ui-catalog §10）**

| 項目 | 幕數／個數 | 門檻 | 自檢 |
|---|---|---|---|
| html（深色都市） | N 幕（N%） | ≤ 60%（>75% FAIL） | ☐ |
| sofa | N 幕 | 只給吐槽反應幕 | ☐ |
| image（AI 圖整幕） | N 幕 | image＋clip ≥ 3 | ☐ |
| clip（AI 動畫整幕） | N 幕 | 同上；開場鉤子優先 | ☐ |
| prop（去背小物件） | N 個 | ≥ 4（建議 6–10） | ☐ |
| frame／imggrid／vid／annot | N／N／N／N 個 | frame／imggrid／vid 每 2 個折抵 1 幕 image／clip（至多 1） | ☐ |

## 鏡頭卡
| 幕 | 秒 | 內容（講稿第幾句起） | bg | el（位置） | cam | act | 素材 | 對到哪個元素 |
|---|---|---|---|---|---|---|---|---|
| s1 | 0–8 | 手機輸入法猜字 | html | card（中）、prop 手機（右下 1/4） | push | card enter、prop react | 程式＋cutout | ① 能量 |

## 說話者與介紹卡
- 頭像：誰說話才出現誰（SpeakerGateLaw，`FOS.speaker(spans,t)`；資料＝segments-timeline role）
- 介紹卡：每個角色第一次出場那一幕貼頭頂（NameCardLaw，寫法見寫法規則 5）
- 沙發幕：兩人都在畫面上，說話者 `talk`、另一人 `idle`，每 6–10 s 至少一次 `glance` 互看，不另放頭像

## 素材清單（交 video-assets／video-clip）
| 代號 | 種類 | 生成路徑 | 幾秒／尺寸 |
```
## 寫法規則
0. **UiPickLaw（教學片）**：每個講解幕先讀講稿句查 TeachUiCatalog 觸發表，先保感受層圖影音（媒體＞圖示＞字卡），再把畫面扣到觀眾處境並標 `hook_viewer`（情節），主持人宣示／UU 互動幕標 `energy`（能量）；四層原義＝思想頭腦文字＜感受身體圖影音＜情節內心觀眾處境＜能量靈魂頻道主關係（catalog §1）；比較型內容必出 `table`、量級必出 `scale`；講稿語型 → 圖解照 catalog §13 IllustrateLaw（細項以該節為準），審稿幕表已定者原樣搬進鏡頭卡；組片時 `teach-style/scripts/ui_gate.py` 自動把關（純字卡 > 50% 或連續 3 幕純字卡＝FAIL，見 R7；比較無表＝FAIL）。無凍結：`ui_legacy` 已取消，所有教學片追溯，`video-audit` 的 `Ui` 閘同跑。
1. **背景跟內容走**（BackdropByContentLaw，對應 R1；寒暄亦 → `sofa`）：**禁**全片同一種背景（特別是全片 AI 圖當背景）。
2. **元素要看得清楚**：`image`／`clip` 背景疊互動元素時，背景先壓暗或虛化（亮度 ≤ 45%、或景深模糊），元素放最空的一側；背景很花就改 `html`。
3. **小物件要小**：`prop` 高度 ≤ 畫面高 1/4、去背、有落點（桌上、手上、角色旁），不浮正中央。
4. **SpeakerGateLaw**：`host`／`pet` 頭像只在該角色說話時出現（橋接 ≤ 0.6 s 換氣，前 0.18 s 淡入、後 0.3 s 淡出）；**禁**常駐右下角。
5. **NameCardLaw**：介紹卡貼該角色頭頂上方；字卡文字取 `cast.md`「介紹卡」欄，格式「角色 · 名字」（例 `AI 寵物 · UU`／`AI Pet · UU`；主持人寫 `{中文名} {英文名}`），**名字只出現一次**，不寫物種。
6. **clip 要省**：每段生成 3–4 秒、只放在關鍵幀；其餘用 `image`＋2.5D 視差；同一幕不疊兩段 clip。
   **LoopHoldLaw（取代 LoopClipLaw／LoopFillLaw 的循環段，所有影片套用）**：clip 幕整段都在播影片，禁「播完定格成起始圖」；短片不夠長時只准兩種填法：
   $$\text{fill}(clip)=\text{① 無縫循環}(\texttt{flf-loop}｜\texttt{loop}：\text{首格}=\text{末格}，src=t\bmod dur，\text{首選，生成時用 WAN FLF 起始圖＝結束圖})\;\vee\;\text{② }\texttt{hold}(\text{見下表})；\;\neg\text{非無縫片直接重播}$$
   | 做法 | 標記 | 適用 | 規則 |
   |---|---|---|---|
   | 首尾同幀生成（WAN FLF） | `clip:flf-loop` | 全部（首選） | 動作要回到原姿勢；`clip_loop.py seam` 驗首末格差 ≤ 6 才算無縫 |
   | 交叉淡化尾疊頭 | `clip:xfade` | 只限環境動態（雨、光、呼吸、群眾） | 屬 ①；方向性動作禁用（殘影） |
   | 同速倒放（乒乓） | `clip:pingpong causal:false（理由）` | 已生成、不想重生、倒放仍合理的動作（坐著、呼吸、隨風擺、鏡頭緩推；〈颱風夜〉2:03 坐地＝正例） | **ReverseSafeLaw**（細節見 formula）：同速反序、折返點 ±0.15 s 減速，禁快退；涉因果動作（倒水、落下、走路前進等）禁用；新生成的片先做 `flf-loop` |
   | 播一次停末格 | `clip:hold` | 人物大動作、方向性動作、首末格對不上 | 停 1.5 s（可調 1.2–2.0）＋停留中 ease-out 微推 1.2%（≤ CamEnergyLaw E1–E2 的 1.5%）＋最後 0.4 s 溶回首格再播；幕尾放不下完整一輪就停到切鏡，不半途重播；一幕 ≤ 3 輪，再長拆鏡 |
   - 停留秒數依據與 Formula：`references/loop-hold.formula.md`（hold\*、ReverseSafeLaw；研究報告在發片卡 i152 R2）。
   - 選法順序：新生成 → `flf-loop`；已生成且無因果方向 → `pingpong`；其餘 → `hold`。倒退只准 `pingpong` 同速，`hold` 必停滿再溶回（〈颱風夜〉0:05 末格沒停滿就快退＝反例）。
      - 實作：合成頁一律呼叫 `FOS.loopClip(t, {dur, mode, span})`（fos-motion ≥ 1.6；`mode:'pingpong'` 同速倒放；`mode:'hold'` 回傳 `src`、`zoom`、`back`＝首格疊加透明度），Python 端同式 `scripts/clip_loop.py plan()`；**禁** `min(幀, 末幀)` 夾住或直接 `t mod dur` 播非無縫片。
   - 鏡頭卡 `素材` 欄必寫 `clip:{flf-loop|loop|xfade|pingpong|hold}`；排查＝`python3 ${CLAUDE_SKILL_DIR}/../video-shot-template/scripts/clip_loop.py check <製作目錄>`（未標循環法、hold 幕過長、pingpong 缺 `causal:false（理由）` 或含因果動作、寫了倒放卻非 pingpong 即 FAIL）。QG4 接觸印樣自審：clip 幕最後 1 秒的格不得與下一幕首格是同一張來源圖；要結束循環只能切到不同鏡頭。
   - 溯及既往：所有已上傳片排查（i152 R2 排查清單），重渲時套用。
7. **人物會動**：先用程式 2.5D 人偶（呼吸、眨眼、說話輕跳、抬手）；走路、大手勢、表演才用 i2v，每片 ≤ 2 段。
8. **對到元素**（R6）：五元素見 `styles-contract/references/five-elements.formula.md`。
9. **CamEnergyLaw 運鏡心法**（「一動一靜」只是說法，重點是幅度、比例與情節能量配合；依據：RED 平移 7 秒規則、motivated movement、VIMS 研究、Murch Rule of Six）：
   - **有理由才動**：跟主體、揭露資訊、情緒逼近（推）、孤立／揭示全局（拉）；說不出理由就 `hold`（靜也是一種選擇）。`cam` 欄寫成 `push 3%｜逼近揭曉`。
   - **幅度跟能量走**：E1–E2 `hold`／微動 ≤ 1.5%；E3 2–4%；E4 高潮可 > 4%、可快，但大動 2–3 s 內要落定。比例不鎖死：緊湊段可以連續動、平靜段可以整段靜，同一片要有對比。
   - **防晃四條**：①平移不快於一個畫面寬／7 秒（有主體跟隨可略快）；②不連續反向大動（左搖接右搖、推接拉反覆）；③一次只動一個維度（推或搖，不同時推＋搖＋轉；旋轉最容易暈）；④緩動起停，不急起急停。
   - **一次一個運動來源**：元素大動（人物動作、短片高潮）時鏡頭穩；鏡頭大動時元素少動。
   - 自檢：`cam` 連續兩格大動要說得出理由且方向一致或有主體可跟；說不出就降一格。
10. **GlanceLaw 互看**：沙發幕兩人不一直盯鏡頭；聽的人每 6–10 s 看說話者一次（0.8–1.5 s，頭轉 ≤ 8°＋眼神），說話者在笑點／反問時回看對方；其餘時間看鏡頭。
11. **TalkMouthLaw 只動嘴**（表情拆太多、挑眉、臉被拉長很奇怪）：`talk` 只換嘴部局部差分（閉／微開，開口高度 ≤ 嘴寬 30%），眉毛、臉型、頭部輪廓與閉嘴圖逐像素一致；禁整張換成另一次生成的「說話圖」。
12. **SofaGateLaw 素材定案閘**：`sofa` 幕的素材（客廳循環背景、`cast.md` 主持人／AI 搭檔坐姿與說話差分）在 `cast.md` 標「定案」前，`sofa` 幕**不進要發布的成片**，該幕改 `html`／`image` 暫代並在鏡頭卡備註「待 sofa 定案」。例外：主持人用佔位立板（下條）視同主持人素材已定案，客廳＋立板＋AI 搭檔的 `sofa` 幕可以發布。
13. **HostPlaceholderLaw 主持人佔位立板**：主持人**全身**外型未定稿前，`cast.md` 主持人的**客廳／沙發場景造型**（坐姿／坐姿說話／坐姿手勢）一律填 creator-profile `host_placeholder`（灰黑人形＋大問號＋「主持人外型打造中」標牌；VoicePrimacy（i120）：依片人聲語言取 `bilingual-en`（英文在上）／`bilingual-zh`（中文在上），英文人聲片用中文在上版＝錯）；立板單張靜態，`talk` 不換圖（只允許整體輕微上下浮動），`glance` 省略；**禁用第一版主持人**（黑色工裝坐姿與其說話差分）。**頭像（說話圓框）不用立板**：已定案就照 `cast-look-ledger show {主持人格}` 的 profile「頭像」路徑放進每支片（帳上標「定案」才算）。全身定稿後才換回真人造型；YouTube 未公開的片重出，已公開者不重渲不重傳（`videos-contract/references/published-freeze-law.formula.md`）。
14. **RoomKitLaw 動態客廳立繪疊加**（正本＝`video-create/assets/room-kit/`）：主持人／UU 外型以**多姿勢設定表**定案後，客廳幕走 room-kit——HTML 客廳底圖（窗內程式雨＋玻璃水珠、霓虹呼吸、檯燈忽明忽暗；不用 AI 影片）＋設定表逐格去背切件（全身站姿＝客廳座標接地；半身手勢／思考＝只在主持人近景用、畫面下緣出框）；說話者高亮（聽者降亮）＋依該角色人聲振幅輕跳；每句一個鏡頭意圖 `two｜host｜pet`（0.7 s 推拉＋景深，近景時非焦點角色模糊、字幕讓到右側）；**表情＝貼紙**：頭側 pop-in 圓角卡＋速度線（約 1.9 s，不覆蓋角色臉；設定表的特寫與身體不同光、不可換臉）；段落間以燈閃熄滅轉場；劇情句可加 `flicker`。比較試驗用同腳本同配音（`build_room.py` 從來源片 `combined*.wav` 剪段），只換 `cast.dir`。
   - **v2 增補**：①**SubSafeLaw**：字幕區依鏡頭定（`SHOT[shot].sub={l,r,b,align}`），主持人半身近景人物放左（`halfLayout.x≈540`）、字幕進右側空欄並與人物留 ≥ 50 px，禁貼在人旁邊。②**GroundLaw**：全身立繪一律腳底 AO 接觸陰影＋柔影；寵物／吉祥物放**沙發坐墊上**（腳底＝坐墊中深度，不是坐墊前緣）並加靠背投影（燈在左→影子右後），身高對照沙發靠背定比例（UU ≈ 靠背高 0.6）；雙人鏡頭兩角色朝向互看（`cast.face`＋`poseFace`，原生朝向不符就翻轉）。③**CutoutSR**：設定表切件近景放大 > 1.2× 前先過 `upscale_cutouts.py`（Real-ESRGAN，卡通＝anime、寫實＝general，2×）並逐張看 before｜after 對照，臉部扭曲即退回原圖。④**RoomMixLaw**：配樂底＝人聲 −7 LU、口白時段再閃避 6 dB（字幕時間決定性產生）、雨聲床保留、−14 LUFS／TP ≤ −1.5，CC-BY 曲自動寫 `out/credits.txt`。⑤**段落開頭語意**：剪段第一句不可是前文未出現的接續語（A manual:、Then…）；往前補一句或換段。⑥**LifeLite**：無分層素材只做呼吸縮放、說話微傾向對方＋振幅晃、聽者在對方每句開頭點頭；**不做眨眼**（表情特寫與全身不同光，換圖必穿幫）。⑦**IconSticker**：表情特寫差異不足時改用姿勢（托腮／攤手）＋向量貼紙 `sticker.icon∈{sweat,heart,spark,dots,!?,!!,?}`，不再用幾乎相同的特寫卡。
## 反例
- ✗ 12 幕全是 AI 生圖背景，上面再疊卡片（背景太花，卡片互動看不清）
- ✗ 主持人頭像整片掛在右下角，AI 搭檔說話時也在
- ✗ 主持人外型未定稿就用舊版造型（第一版黑色工裝坐姿）上片；應換問號佔位立板（HostPlaceholderLaw）
- ✗ 頭像已在外型帳標定案，說話圓框卻還放問號立板（立板只管客廳場景造型）
- ✗ 介紹卡寫 `AI 寵物 UU · UU · AI`（名字重複；正解 `AI 寵物 · UU`）
## 自檢
只看鏡頭卡的 `bg` 欄，能不能猜出哪幾幕在講解、哪幾幕在講故事、高潮在哪？猜得出＝背景有跟內容走。再看 `cam` 欄：大動是否都有理由、幅度配能量、無反向來回？
## 流程
$$\delta(\text{video-shot-template})=\forall\,\text{幕}:\;bg\in\{sofa,html,image,clip\}(\text{依內容})\times el\times cam\times act\to\text{SpeakerGate}\wedge\text{NameCard}(\text{角色 · 名字})\wedge\text{LoopClip}\wedge\text{CamEnergy}(\text{理由}\times\text{幅度}\propto\text{能量})\wedge\text{SofaGate}\to\text{配比對照}\to\text{素材清單}$$
