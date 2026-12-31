---
name: video-thumbnail
description: "影片封面正本：4 版型依 seed 變化＋該片 AI 場景背景讓位（主角臉＋≤8 字大字）＋可讀／搶戲／出場角色閘；草圖、定稿、上架前閘"
argument-hint: "make SLUG [--stage draft|final] | check SLUG | cover SLUG | eyes SLUG | submit SLUG | layouts SLUG | yt-set SLUG"
persona: fos
layer: 5
user-invocable: true
blocked-by: [videos-contract]
blocks: [video-publish]
references: [videos-contract, cast-look-ledger]
related: [video-create, video-plan, video-publish, video-package, teach-style, epic-style, story-style]
type: tool
context-cost: light
scope: core
---

# Video Thumbnail（封面設計，v2）
## 定義
$$\text{Thumb}=\underbrace{\texttt{publish/thumb.json}}_{\text{設計 spec}}\oplus\underbrace{\text{Layout}_{seed(title)}}_{\text{4 版型}}\oplus\text{Style}_{channel\times genre}\oplus\text{Cast}_{\text{出場}\cup\text{說話}}(\texttt{room-v5.json})\oplus\underbrace{\text{Bg}_{scene}\oplus\text{Prop}}_{\texttt{v\{N\}/comp/img}\text{，讓位處理}}\to1280{\times}720\to\text{SpecGate}$$
## 規則
規格、兩頻道風格、版型表、背景讓位 SSOT＝`references/thumbnail-spec.formula.md`（本檔只定流程）。

$$\text{ShortsCoverRoute}:\;\text{本 skill}=\text{橫版 }1280{\times}720；\;\text{直版（}1080{\times}1920\text{ Shorts）封面}\Rightarrow\texttt{video-shorts-frame-template}\;R_6（\text{樣板＋推薦關鍵幀：}\texttt{native\_cover.py pick}\to\text{人挑}\to\texttt{make}\to\texttt{check}）；\;\text{其中無素材公式短片}\Rightarrow\text{同樣板 }R_7（\texttt{formula\_cover.py}\text{，一張雙語直版：英文為主、中文為輔}）；\;\neg\text{套本 skill SpecGate（尺寸、主持人臉、}\le8\text{ 字皆不適用）}；\;\text{上架完成}=\text{讀回 }\texttt{shortsAspectRatio}（\texttt{video-publish}\;R_4）$$舊 `video-publish/scripts/yt_thumb.py`（成片截圖）降為**緊急後備**：截圖封面無主角大臉、字小、與標題重複、不過 SpecGate，不得上架。

```bash
T=${CLAUDE_SKILL_DIR}/scripts/thumb.py
python3 $T make SLUG --stage draft     # 草圖 → publish/thumb.draft.jpg（+ .meta.json）
python3 $T make SLUG --stage final     # 定稿 → publish/thumb.final.{lang}.v{N}.jpg（NamingLaw；舊版自動移 publish/archive/）
python3 $T make SLUG --candidate v2-candidate   # 已廢：改 make SLUG --stage candidate --lang L --version N → publish/archive/thumb.candidate.{lang}.v{N}.jpg，不動 final
python3 $T check SLUG                  # 只跑閘；exit 0＝PASS，2＝FAIL（列 fails[]）
python3 $T eyes SLUG                   # 目視清單 publish/thumb.eyes.json：產生、列未過條目（封面換過即重置）
python3 $T submit SLUG                 # 送審閘＝cover＋目視清單；exit 2＝不得放進「待審核」
python3 $T layouts SLUG                # 同 spec 四版型各出 publish/thumb.alt-{layout}.jpg（選版、目視比較用）
~/.ai-core/venvs/youtube/bin/python $T yt-set SLUG   # 已上傳片換縮圖：閘過→thumbnails.set→讀回到自訂縮圖鍵＋影像比對才算完成（只動縮圖欄）
```

### FORBIDDEN
- ❌ 上傳截圖式封面（無 thumb.meta.json）或 v1 固定版型封面（meta 無 layout）；❌ 封面字照抄標題；❌ 為過閘調低閾值
- ❌ 背景糊（清晰度閘 FAIL 仍上架）、放大低解析來源當背景、背景只有一兩樣看不出主題的東西，或 `bg_props` 寫了畫面上看不到的元件（宣告須與目視一致）
- ❌ 臉被字壓住、字壓右下時間戳；❌ 背景退回單色深藍，或用與該片無關的圖；❌ 封面放本片沒出場也沒說話的角色（含依頻道預設補 UU；CastOnCoverLaw，spec §7）；❌ 心靈科學用 AI 大腦的黃藍配色（頻道辨識混淆）

- **英文主字＋模糊提醒**：`thumb.json` `text` 可寫英文（3–5 詞建議，超過只提醒）；`check` 輸出 `warnings`（不影響 pass）／`bg_lap_var`；背景 Laplacian 變異數偏低＝FAIL（BgSharpLaw）；見 spec §1。
## 架構
腳本＝`scripts/thumb.py`、`scripts/thumb_render.py`；references＝`references/thumbnail-spec.formula.md`；契約／依賴＝videos-contract、cast-look-ledger
## 流程
## Step 1: Design（寫 `publish/thumb.json`）
$$spec=\{text[\le2\text{ 行}],\;hl,\;channel,\;genre,\;title,\;host,\;pet?,\;layout?,\;seed?,\;bg?,\;bg\_image?,\;bg\_props_{[2..4]},\;obj?,\;hl\_style?\}；\;text=\text{好奇缺口}\;\wedge\;text\not\subset title\;\wedge\;\le8\text{ 字}$$

- 封面字＝標題沒說的那一半（反差、數字、問句），非標題縮寫；表情與封面字情緒一致（驚訝字配 shocked／surprised，懸念配 smug／think）。
- `host`／`pet`＝cast 去背檔名（`host-face-*`、`uu-face-*`），清單見 `room-v5.json` 指向的 cutouts 目錄。
- **誰上封面（CastOnCoverLaw，spec §7）**：只放本片**有出場或有說話**的角色；頻道只定配色字體、不定角色。證據＝配音分段 role 自動推導；只出場不說話或推不出 → 寫 `publish/cast.json`（`{"cast":[{"role":"host|pet","evidence":"哪段台詞／哪一幕"}]}`）。沒證據就不放（`pet` 省略）；版型依實際上封面的角色挑。
- **人物圖從圖庫挑（GalleryPickLaw）**：封面用主持人／UU 圖前先 `python3 "$(xpkg cast-look-ledger scripts/cast_look.py)" gallery-find {persona} --cat pose|actexp`（cast-look-ledger 在 core-image 包，`xpkg`＝XpkgSh v1，定義同 task-run WorkModeGate 定位段）（依需要：全身姿勢＝pose，表情／上半身動作＝actexp）；圖庫登記的成圖＋描述挑最貼封面字情緒者。該類無圖（exit 3，stderr「缺圖」）→ 輸出提示「圖庫缺 {persona} {類別}，請先依 image-character-template GalleryLaw 生圖並登記」，退回 cast 去背檔，不自行生圖。
- `publish/metadata.md`「封面字」段同步此檔（metadata 只當人讀摘要，正本＝thumb.json）。
- **版型與背景（spec §3–§4）**：省略 `layout`／`bg`／`obj` 就由標題 seed 決定（可重現）；要指定就寫 `layout`（classic｜mirror｜costar｜banner）、`bg`（場景名，如 `E3`；挑主題最貼切、細節豐富的）、`obj`（去背道具 png，`false`＝不放）。拿不定先跑 `layouts` 看四張再定。

- **背景不糊＋主題元件 2–4 個（BgSharpLaw／BgPropsLaw，SSOT＝spec §5）**：有場景背景的封面必寫 `bg_props`（一眼看得出本片主題的背景元件 2–4 個；字串，或 `{"name","box":[x0,y0,x1,y1]}`——寫了 box 閘就驗它沒被人／字／UU 蓋掉一半以上）。過不了清晰度閘（場景圖多淺景深，常只剩失焦桌面）就用 `image-create`（本機 ComfyUI，R3 無字意象）**重生專用背景**——原生 ≥ 1280×720、全景深、元件擺在版型留白區——存 `publish/thumb.bg-clean.png` 並寫 `bg_image`；**閘世代**：meta 的 `gate_v ≥ 2` 才判 FAIL，舊封面（無 `gate_v`）只進 `warnings`＋`pending`（「待重生背景」／「待補 bg_props」），不擋排程片上架，下次重出封面即納管（`bg_image` 原樣使用，不糊、不放大；無字無人，中英文共用）。**背景要豐富不要繽紛（RichNotGaudyLaw，spec §5）**：元件多、細節密、沿四周畫框分布、背景清晰；色彩克制（主色 2～3 個、同色系層次，禁多色拼貼牆／彩虹色塊）；字區留深色素面板；禁「元件全掛一側＋另一側雙色漸層」。閘：背景色彩度 > 75 只 warn（003 v3 約 90＝反例，v2 約 60）。

## Step 2: Timing（ThumbTimingLaw，三段）
$$\underbrace{\text{講稿＋標題定稿}}_{\text{①草圖 draft}}\to\text{與 fdef／講稿一同送審}\to\underbrace{\text{渲後閘全過}}_{\text{②定稿 final（post\_render 自動）}}\to\underbrace{\text{上架前}}_{\text{③ check 閘}}$$

- ① **草圖**：`video-create` 講稿＋`publish/metadata.md` 標題定稿當下（ScriptWithPlanLaw 送審同輪）出 `--stage draft`；使用者看封面與標題是否互補——封面在拍之前定，才能反推冷開場與關鍵畫面。
- ② **定稿**：`v6-kit/post_render.py` 閘全過即自動 `make --stage final`（用本版成片素材當背景；無 thumb.json 印提醒）；手動重渲亦同。
- ③ **上架閘**：`video-publish` build／upload 前 `check SLUG` 必 PASS；已上傳片換封面用 `yt-set`。

## Step 3: Gate（SpecGate，機械）
$$\underbrace{\text{cover}(host,pet)\subseteq\text{Cast}_{\text{出場}\cup\text{說話}}\neq\varnothing}_{\text{CastOnCoverLaw：make 不出圖／check 一律 FAIL}}\wedge\{1280{\times}720,\le2MB\}\wedge text\le8\,字\le2\,行\wedge glyph\ge100px\wedge cast_h\ge60\%H\wedge contrast_{WCAG}\ge4.5\wedge\neg(\text{字}\cap\text{右下 300×110 時間戳區})\wedge text\not\subset title\wedge40\le\bar L\le200$$

$$\wedge\;layout\in meta\wedge\text{字}\cap\{\text{臉},UU\}=\varnothing\wedge\text{道具}\cap\text{臉}=\varnothing\wedge\sigma_L(\text{字底})\le30\wedge\tfrac{E_{bg}}{E_{fg}}\le0.8\wedge E_{bg}\ge2.5_{\,有場景}\wedge M_{bg}\ge28\wedge\bar L_{bg}\ge40\wedge\underbrace{\sigma^2_{Lap}(bg)\ge40}_{\text{BgSharpLaw}}\wedge\underbrace{2\le|bg\_props|\le4\wedge vis(prop_{box})\ge50\%}_{\text{BgPropsLaw}}\wedge\underbrace{mono\le0.17}_{\text{BgMonoLaw：同色相且無細節的格占比；gate\_v}\ge3}\wedge\underbrace{edge\_bars=\varnothing}_{\text{FullBleedLaw：四邊無整條黑邊}}$$

- FAIL → 改 thumb.json（換字／換表情／換 bg／換 layout；背景偏糊或元件不足 → 重生專用背景圖＋`bg_image`／`bg_props`）重跑，不改閾值；PASS 後仍**目視一次**（Read 圖檔）：臉清楚、字一眼讀完、手機 168×94 仍認得主角、背景豐富（色彩克制）但沒搶過人和字、沒糊成一片（見 spec §4）。
- 改了 thumb.py 後，已上傳的片要重出＋`yt-set`（seed 不變，但參數變了圖就會變）。
- 套用範圍：**可發布片**＝立即 final＋已上傳者 `yt-set`；**非可發布片**＝寫 thumb.json＋批次 final，之後每次重渲由 post_render 自動重出。

$$\delta(\text{video-thumbnail})=\text{子代理可跑 make／check；yt-set 只動縮圖欄，與 metadata／排程改動分屬不同 API 欄位，可並行}$$

- **CoverSubmitGate（送審前必過）**：$\text{長片（所有頻道）}\Rightarrow\{en_{\text{主}},zh\text{-}TW,zh\text{-}CN\}\text{ 三版齊}\wedge\text{字與語言相符}\wedge\text{三張各過規格閘}\wedge\text{近單色格占比}\le0.20\wedge\text{目視清單逐條有結果}$；`python3 $T cover SLUG`＝程式能判的（稽核用）→ `eyes SLUG` 產清單、逐張看圖填 `publish/thumb.eyes.json` → `submit SLUG` exit 0 才進「2 - 待審核」（`drive_gate`、`video_slate mark／stage` 會擋）；已公開片只提醒。細節見 `references/thumbnail-spec.formula.md` §6。
