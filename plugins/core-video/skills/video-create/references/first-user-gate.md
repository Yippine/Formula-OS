---
source: task 260101-demo-854b90 i24／i25／i34（來源路徑見 cases FugSource）
topic: FUG 第一道使用者閘模板 v2（建議先行＋type 揭露＋迭代定型）＋ B／C 素材對照＋ D 區看樣檔次與用量
---

# First User Gate（FUG）

> 用法：問法見 FugAsk。填好的單子存製作目錄 `first-gate.md`，後續各步只讀此檔。過閘時 AI 同步把 `content_type`→主檔 `type:`、`share_scope`→主檔 `share_scope:`（new.py `--type`／`--share`）。看樣層級：V0 文字分鏡｜V1 風格定格｜V2 無聲預演｜V3 5–10 秒成品樣段。閘頂先揭露 AI 判定的片種與將執行的 skill，使用者一眼看出 AI 要走哪條路。

## 1. 模板（v2：建議先行、使用者補充）

$$\text{FugAsk}: \text{AI 依 brief＋}`types.yaml`\text{ 為每一格先給建議值＋一句理由，一次送出}\to\text{回「OK」或「格號: 新值」即過閘}；\text{禁逐題追問；沒有建議值的空白問題不出現；推不出的格給「保守預設」並在理由寫「推不出，先用保守值」}；\because\text{只需回 OK 或改}；\text{自律}$$

````markdown
---
gate: first-user-gate
version: 2
video: {yyMMdd}-{track}-{slug}
type: {slug}                 # types.yaml genre slug（主檔寫 genre:）
executor: {skill}            # types.yaml executor；目標名 pending i28 時另寫 executor_now
content_type: {entity type}  # 主檔 type:；types.yaml genre_to_type 預填
share_scope: {work|personal} # 主檔 share_scope:；A6
ratio: "{16:9|9:16|1:1}"
dur_s: {N}
use: {private|publish|commercial}
previz: [V0, V1]             # V0 文字分鏡｜V1 風格定格｜V2 無聲預演｜V3 成品樣段
previz_plan: {v1: N, v2_s: N, v3_s: N}   # PrevizScaleLaw 起始比例表算出的建議用量（§3）
allow: []                    # 例：[pexels]（非商用 key 只在使用者主動點名後加入，NcOptInLaw）
paid_budget_usd: 0
gpu_budget_min: {N}
deliver: [mp4-1080p]
status: pending              # pending → passed（使用者回覆後 AI 改寫）
suggested: {}                # 送出時 AI 的建議值快照 {格號: 值}（過閘後不改）
overrides: []                # 過閘時 AI 記錄使用者改了哪些格：[{cell: A3, suggested: 30, chosen: 45, why: "使用者原話摘要"}]
previz_actual: {}            # 收尾時 AI 記實際用量 {v1: N, v2_s: N, v3_s: N, rounds: N, rejected: [V1]}
---

# 開工前確認（建議都填好了，一次回覆即可）

> **本片判定：{name_zh}（{slug}）**；判斷依據：{輸入→op→格→discriminator 的一句話，例「只給一首歌、無實拍 → illustrate×music → 歌詞 MV」}。
> **執行：{executor}**{若 executor≠本 skill：「→ 我會自動轉交 /{executor_now}，做完回本 skill 驗收揭露」}{若 pending i28：「（目標名 {executor}，改名前由 {executor_now} 執行）」}。片種判錯的話直接回 `A1: {正確片種}`，下面所有建議會跟著重算。
>
> 全部同意請回 **OK**；要改只寫「格號: 新值」，例如 `A3: 30s`、`B2: 附上`、`D: V0,V1,V3`、`E1: 勾`。沒寫到的格子照建議。

## A｜片種與規格

| 格 | 項目 | 建議 | 理由（一句） | 可改成 |
|---|---|---|---|---|
| A1 | 片種 | {name_zh}（{slug}）→ 內容類別 {content_type} | {brief 命中的 aliases／輸入形態} | types.yaml active；incubating 需 `--experimental`；類別：genre_to_type.allowed |
| A1.1 | 風格（只有 AI 大腦講解片才出現） | {教學片｜動態圖解風｜對談圖解風} | {`style_bind.py variant=explainer channel=ai-brain depth=theory` 的 advice.why（單一想法改 depth=idea，看懂結構流程就好改 depth=visual）}；AI 已直接採用，這格不等回覆，反對才改 | 教學片／動態圖解風／對談圖解風 |
| A2 | 比例 | {ratio} | {目標平台，例「要上抖音 → 直式」} | {type.ratio.allowed} |
| A3 | 時長 | {dur_s} 秒（{track}） | {素材量／歌長／平台習慣} | {type.track.allowed} |
| A4 | 用途 | {private｜publish｜commercial} | {AI 依題材判斷：公司產品／客戶案＝商用；個人練習、研究他人作品＝自用} | 自用（private）／公開但不營利（publish）／商用（commercial） |
| A5 | 口白／字幕 | {voice off｜TTS｜你的錄音}；字幕 {燒入｜軟字幕｜無} | {…} | — |
| A6 | 分享範圍 | {work｜personal} | {§1.1 規則命中哪條} | 可給公司看（work）／只限個人（personal） |

## B｜素材清單（以頂尖製片水準列出：有了效果更好）

> 「必要」沒有就無法開工或要換路線；「加分」沒有也能做，我們會用 C 區的方法補。只要寫你**有**的那幾格。

| 格 | 素材 | 等級 | 為什麼有差 | 建議 |
|---|---|---|---|---|
| B1 | {依 type，見 §2 對照表} | 必要 | {…} | {你已給：檔名｜沒有 → 用 C1 補} |
| B2 | … | 加分 | … | {沒有也行，C2 補} |

## C｜缺素材時我們怎麼補（依序嘗試，免費可商用優先）

| 格 | 對應 | 建議（第 1 選） | 第 2 選 | 最後手段 | 授權 class |
|---|---|---|---|---|---|
| C1 | B1 | {…} | {…} | {…} | {B／O} |

> class B＝免費、可商用、可改作，直接用；O＝有附加條件，需你在 E 區勾選；X＝授權不明，永不使用。

## D｜生成前要不要先看樣（storyboard 等）

| 層 | 內容 | 建議用量（§3 比例表） | 你會看到 | 預估時間 | 建議 |
|---|---|---|---|---|---|
| V0 | 文字分鏡（逐幕／逐鏡說明） | {scenes} 幕 | 一張表 | 數分鐘 | ✅ 恆做 |
| V1 | 風格定格 | {v1} 張 | 用本片同一引擎渲染的定格靜圖 | 數分鐘 | {✅｜☐} |
| V2 | 無聲預演（低保真全片） | {v2_s} 秒 | 定格依分鏡時長排成的粗略影片 | {N} 分鐘 | {✅｜☐} |
| V3 | 成品樣段 | {v3_s} 秒 | 一小段成品 | {N} 分鐘 | {✅｜☐} |

> 建議 {V0+V1｜V0+V1+V3｜V0–V3}，理由：{片種／時長／幕數／你給的素材量，一句話}。勾了 V1–V3 的話，我做完會先停下來給你看，你說 OK 才做整支。{若 FORCED：此片種要用影片生成模型，建議不要略過；要略過請明說，我會記錄為例外。}

## E｜授權開關（建議全關；需要才勾）

| 格 | 開關 | 用途 | 授權 | 建議 |
|---|---|---|---|---|
| E1 | Pexels／Pixabay／Unsplash／Mixkit | 實拍 b-roll、照片 | O：可商用但有附加限制（不可單獨轉售、商標人物風險自負） | {☐｜✅，理由} |
| E2 | CC-BY-SA 素材 | 照片、音樂 | O：成品須同樣以 BY-SA 釋出 | ☐ |
| E3 | 雲端付費影片模型（Kling／Seedance／Veo） | 生成鏡頭 | O＋付費：依平台條款 | ☐（需同時填 F2） |
| E4 | 其他：{AI 依需求列出的 O 層來源} | — | — | ☐ |

> **A5 選 TTS（edge-tts）時**：E 區授權例外自動勾 `edge`（edge-tts 屬 class O，QG2 需 `--allow edge`；已 allow 時 QG2 LG6 為 warn），揭露表註明「微軟線上朗讀服務合成」。
>
> **NcOptInLaw**：非商用 class N（MMAudio、F5-TTS、Fish-Speech、MusicGen、RMBG-2.0、FLUX.1-dev、*-NC-* 素材）預設關閉，本閘 B／C／E 區與任何建議**一律不列、不提責任**，只推免費＋開源＋可商用（B）的選項。只有使用者主動點名要用（例「想用用看 MMAudio」）時，AI 才回一句「此模型禁止商用，責任由你承擔」，使用者確認即 `--allow <key>` 放行；QG2 以 warn 放行、揭露表恆列「⚠ 非商用授權」一行，並記進 `overrides[].why`。

## F｜預算與交付

| 格 | 項目 | 建議 | 理由 |
|---|---|---|---|
| F1 | 本機 GPU 時間上限 | {N} 分鐘（超過先停下來報告） | {預估生成量} |
| F2 | 付費額度 | US$0（不使用任何付費 API） | 預設不花錢 |
| F3 | 期限 | 無 | — |
| F4 | 交付格式 | {mp4 1080p {ratio}}；另加：{9:16 版／SRT／封面圖／揭露表} | {目標平台} |
````

$$\text{GatePassWrite}: \text{過閘時 AI 必做：① }`status: passed`\text{；② 改動的格寫進 }`overrides`\text{（沒改＝}`[]`\text{）；③ 新偏好（例見 cases FugOverrides）同時記進 }`overrides[].why`；`suggested`\text{ 是送出當下的快照、之後不改}；\because\text{才能比對}$$

## 1.1 A6 分享範圍（ShareScopeLaw）

`share_scope` 管「誰可以看」，與 `domain`（內容領域、決定 work／life 目錄）正交，不搬目錄。AI 預填規則（先中先得）：
1. 畫面有真人／他人肖像且非公開授權素材（親友、路人、網紅片段）、私人研究學習、家人生活 → `personal`
2. 公司產品、教學、技術說明、對外作品集 → `work`
3. 判不出 → `personal`（從嚴，同 media_backup `default_scope`）

- **Drive 備份**：`video-package/scripts/media_backup.py` 依 `share_scope` 上傳到備份根下 `Work／`、`Personal／` 子資料夾；缺欄位＝Personal。公司共用只分享 `Work／`。

## 2. B＋C 素材對照（依 type 帶入）

授權 class 沿用 `video-assets` Class（B／O／N／X）；N＝非商用，依 NcOptInLaw 不入本表，使用者主動點名才提示責任並放行。

#### 共用補法（各片種引用）

| 代號 | 缺什麼 | 第 1 選 | 第 2 選 | 最後手段 | class |
|---|---|---|---|---|---|
| S-IMG | 照片／插圖 | 本機庫（sha 命中）→ Openverse CC0／BY（`openverse_image.py`）、Wikimedia Commons CC0／BY | 本機 Qwen-Image／Qwen-Image-Edit（`image-create`，Apache-2.0） | 程式手刻（幾何、圖表、UI） | B（Commons BY-SA 為 O） |
| S-VID | 實拍 b-roll | Wikimedia Commons、NASA 等公有領域影片（逐支查授權） | 本機 WAN 2.2 i2v（`video-clip`，Apache-2.0）；或 2.5D 視差（`depth_layers.py`） | 程式動畫 | B；Pexels／Pixabay 影片為 O（E1） |
| S-BGM | 配樂 | `video-soundtrack` 策展曲庫 | Incompetech（CC BY 4.0，片尾署名）、Free Music Archive／ccMixter 逐首篩 CC0／BY | 程式合成主題動機（《兩小時》已驗證可行） | B；Pixabay Music 為 O（NC 曲目不列） |
| S-SFX | 音效 | Freesound 篩 CC0（BY 需署名） | 程式合成 | 無音效（只留配樂） | B（BY-NC 不列） |
| S-FONT | 字型 | Google Fonts（OFL） | — | — | B |
| S-VOX | 口白 | 使用者錄音 | `text-to-speech`（依該 skill 的模型授權揭露） | 無口白＋字卡 | 依模型 |
| S-STEM | 歌曲分軌 | 使用者提供 | Demucs `htdemucs_ft` 本機分離（MIT） | 只用混音整軌做 beat 分析 | B（衍生自使用者歌曲） |
| S-LYR | 歌詞文字／時間碼 | 使用者提供 | faster-whisper 轉寫（MIT）＋人工校對一次 | — | B |
| S-REF | 參考片／參考圖 | 使用者給連結 | AI 依描述列 3 個候選請使用者選 | 不用參考 | 僅參考、**不入片**，不需授權 |

#### explainer（說明片）

| 格 | 素材 | 等級 | 為什麼有差 | 缺時補法 |
|---|---|---|---|---|
| B1 | 主題要點＋事實與數字的出處 | 必要 | 說明片的價值在正確；出處讓 AI 不必猜 | AI 查證後列出處給你核對 |
| B2 | 品牌套件（logo 向量檔、色票、指定字型） | 加分 | 一眼像你家的片 | 程式重繪簡化標誌；S-FONT |
| B3 | 產品截圖／實拍畫面 | 加分 | 真畫面比示意圖可信 | S-IMG、S-VID |
| B4 | 口白稿或錄音 | 加分 | 真人聲最自然；有稿可直接對時 | S-VOX |
| B5 | 原始數據表 | 加分 | 圖表數字精準 | 從 B1 出處擷取 |
| B6 | 參考片 1–2 支 | 加分 | 風格最快對齊 | S-REF |

#### hype（卡點短片）

| 格 | 素材 | 等級 | 為什麼有差 | 缺時補法 |
|---|---|---|---|---|
| B1 | 配樂（原檔，WAV 或高位元率） | 必要 | 卡點片的時間軸就是音樂 | S-BGM |
| B2 | 主角素材：高解析照片 8–15 張（多角度、含動作、主體清楚） | 必要 | 照片數量決定能不能每拍換畫面；高解析才撐得住推鏡與拆層 | S-IMG（主角若是真人，只能用你提供的） |
| B3 | 現場短影片 2–5 段 | 加分 | 真動態最能撐高潮（drop）段 | S-VID 或照片拆層（`split_object.py`） |
| B4 | 人物肖像同意 | 必要（若有可辨識真人） | 帳上 `identifiable_person` 必填 consent | 無替代：改用無臉構圖 |
| B5 | 標語／字卡文字 | 加分 | 具體標語過 C3 閘 | AI 擬 3 個給你挑 |
| B6 | 參考卡點片連結 | 加分 | 節奏與轉場風格對齊 | S-REF |
| B7 | 分軌（鼓組） | 加分 | 打點更準 | S-STEM |

#### footage-fx（實拍特效）

| 格 | 素材 | 等級 | 為什麼有差 | 缺時補法 |
|---|---|---|---|---|
| B1 | 原片（最高畫質；沒有平台浮水印與片尾的原檔最好） | 必要 | 畫質與去浮水印難度直接決定成品上限 | 用平台下載檔，走 `livefx_probe.py` 去片尾、保浮水印 |
| B2 | 原音軌或指定 BGM | 加分 | 變速錨點吃拍子 | 沿用原片音軌 |
| B3 | 想要的效果參考片 | 加分 | 「更動態」的程度最難用文字說 | S-REF |
| B4 | 指定高潮時間點 | 加分 | 炸裂點放對位置 | AI 依能量包絡推 |
| B5 | 人物肖像同意 | 必要（若非本人） | 同 hype B4 | 無替代 |

#### cinematic（電影短片）

| 格 | 素材 | 等級 | 為什麼有差 | 缺時補法 |
|---|---|---|---|---|
| B1 | 一句話故事（logline）或想法 | 必要 | 沒有故事就沒有電影 | AI 擬 3 個給你挑 |
| B2 | 角色設定：外觀描述、參考照片、服裝 | 加分（影響最大） | 角色一致性是在生成前用參考圖決定的（i20） | S-IMG：Qwen-Image 出角色正／側／背＋表情表給你核可 |
| B3 | 場景照片或地點描述 3–5 處 | 加分 | 有真實地點感，世界才可信 | S-IMG（定場圖）＋2.5D 視差 |
| B4 | 參考片 2–3 支（風格、調色、鏡頭語言） | 加分 | 「電影感」的定義每人不同 | S-REF |
| B5 | 美術風格指定（風格化動畫／寫實） | 加分 | 預設風格化，較能掩蓋身分漂移（i20） | 預設：風格化動畫 |
| B6 | 劇本或拍點 | 加分 | 省一輪 G-Story | AI 依 B1 寫 5–8 拍 |
| B7 | 配樂主題或參考曲 | 加分 | 主題動機決定情緒 | S-BGM |
| B8 | 片名、字卡文字 | 加分 | 字不靠生圖，程式排版 | AI 擬 |

#### lyric-mv（歌詞 MV）

| 格 | 素材 | 等級 | 為什麼有差 | 缺時補法 |
|---|---|---|---|---|
| B1 | 歌曲原檔（WAV 最佳） | 必要 | 歌就是主時間軸 | 無替代 |
| B2 | 歌曲授權說明（自己的歌／已授權／Suno 付費方案…） | 必要（公開時） | 他人歌曲只能本機研究；Suno 免費方案非商用 | 無替代：A4 改自用 |
| B3 | 歌詞文字 | 必要 | 逐字對時的基礎 | S-LYR |
| B4 | 分軌（人聲／鼓／貝斯／其他） | 加分 | 對時更準、能做分軌反應畫面 | S-STEM |
| B5 | LRC 或時間碼 | 加分 | 省對齊時間 | S-LYR 強制對齊 |
| B6 | 歌手照片／影片、專輯封面、視覺識別 | 加分 | 像這位歌手的 MV，而不是通用歌詞片 | S-IMG（不可生成真人歌手） |
| B7 | 參考 MV | 加分 | 字體排印風格對齊 | S-REF |
| B8 | 段落標記（主歌／副歌／橋段）與 BPM | 加分 | 場面強度配段落 | `beats.py` 自動分析 |

## 3. D 區看樣：檔次＋用量（PrevizScaleLaw）

### 3.1 檔次（要不要看）

| type | 條件 | 預設 | 檔次 |
|---|---|---|---|
| cinematic | 恆 | V0＋V1＋V2＋V3 | FORCED |
| 任何 type | 預估生成 GPU >30 分鐘，或 F2 > 0 | V0＋V1＋V2＋V3 | FORCED |
| lyric-mv | 恆 | V0＋V1＋V3（副歌） | RECOMMENDED |
| explainer | >60 秒 | V0＋V1＋V2（temp 口白） | RECOMMENDED |
| explainer ≤60 秒、hype、footage-fx | — | V0＋V1 | OPTIONAL |
| 任何 type | 使用者授權 AI 全程自決 | AI 自審 V1（角色定裝表）＋i2v 試跑一鏡代 V3 | 記 `exceptions[].why`＝授權原話 |

$$\text{SampleFirstLaw}:\;\text{上表}\to\text{V1–V3 看不看}；\;\text{SampleGate（整支渲染前的樣片審）}\perp\text{D 區勾選}，\text{AI 全程自決亦同}；\;\text{免樣片}\Leftarrow\texttt{sample\_verdict.py waive}（\text{附原話}）；\;\text{SSOT}=\texttt{references/sample-gate.formula.md}$$

### 3.2 用量（看多少）：起始比例表＋每片記實際，資料夠了再校準

參數 SSOT＝`types.yaml` 的 `previz_scale`（本表是白話版，數字以 yaml 為準）。

| 層 | 用量怎麼算 | 例：hype 17 秒 8 幕 | 例：explainer 120 秒 14 幕 | 例：cinematic 90 秒 18 鏡 | 例：lyric-mv 200 秒 5 段 |
|---|---|---|---|---|---|
| V0 | 每幕（cinematic 每鏡）一列 | 8 列 | 14 列 | 18 列 | 5 段＋各段幕 |
| V1 | 起手張數＋每 N 幕加 1 張，上限因 type；使用者已給參考片／品牌套件／主角素材齊 → 少 1 張（至少 1） | 1 | 1＋⌈14/8⌉＝3 | 2＋⌈18/6⌉＝5 | 1＋⌈5/4⌉＝3（每段落 1 張為上限 4） |
| V2 | 全片低保真；只在條件成立時做 | 不做 | 120 秒 | 90 秒 | 不做 |
| V3 | 片長 × 比例，夾在上下限 | 不做（v1 成片即樣段） | 不做 | 9 秒（1–2 鏡） | 15 秒（副歌） |

$$\text{PrevizEngine}: \text{本專案的片是 HTML／three.js（FOS-SP）／Blender 程式化渲染}\Rightarrow\text{預演先用同一個引擎出低保真畫面：V1＝}`render.py stills`\text{ 關鍵幕；V2＝同一批定格依 }`dur_plan_s`\text{ 排上時間軸（或 }`render.py full --only`\text{ 低取樣）；Blender 片用 Eevee 低取樣；生圖模型（Qwen-Image 等）只在 engine 含 gen-i2v（cinematic）時用}；\because\text{預演畫面是成片的前身，不會預演很美、成片長不一樣；gen-i2v 的起始幀本來就是生成管線的必經產物}$$

**每片記錄**：收尾（QG8 前）AI 在 `first-gate.md` 的 `previz_actual` 寫實際張數／秒數、來回輪數、被否決的層。

## 4. 迭代律（FUG 模板定型＋比例表校準）

$$\text{FugIterLaw}: \forall\,\text{片}\;\texttt{first-gate.md}\ni\{suggested,overrides,previz\_plan,previz\_actual\}\xrightarrow{\texttt{fug\_stats.py}}\text{彙整}；\;\text{同 type 同格}\;n\geq5\wedge\text{改向一致}\geq60\%\Rightarrow\text{改該 type 建議預設}；\;|actual-plan|/plan\geq30\%\;(n\geq5)\Rightarrow\text{校準 previz\_scale}$$

```
python3 scripts/fug_stats.py --plan <type> --dur S --scenes N [--asset-rich]   # 送閘前：算 D 區建議用量 → previz_plan
python3 scripts/fug_stats.py [--type hype] [--min-n 5] [--json]    # 掃全部 first-gate.md，列「使用者常改的格」與「預演用量偏差」
```

- **定型**：某 type 某格被改到門檻 → 改 `types.yaml`（ratio／track／dur_default_s／previz_scale）或本檔 §2 對照表的預設值；從此 AI 的建議就是使用者的習慣。
- **不足門檻**：照舊用起始值，但 AI 建議時可參考同 type 最近一次的 `overrides`（例：上次把時長從 30 改 45，這次建議 45），理由欄寫明出處。
- `version: 1` 的舊單子沒有 `suggested`／`overrides`，統計時略過，不回補。

---
