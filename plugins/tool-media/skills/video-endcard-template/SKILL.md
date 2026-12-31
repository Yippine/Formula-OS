---
name: video-endcard-template
description: "影片片尾卡模板：簽名照＋AI 搭檔投幣孔噴發物（金幣預設、紙鈔、可加變體）＋頻道簽名標語＋音效；另含片尾段一條龍（下一步鏡頭 next.js＋收尾卡、挖坑小卡、標語逐句亮、xfade 接片）。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, video-create]
related: [teach-style, story-style, meme-ledger, text-to-template, video-shot-template, image-character-template, video-soundtrack, self-management-contract]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# video-endcard-template（片尾卡）
## 定義
$$\text{EndcardTemplate}=\text{cfg}(\text{defaults}\prec\text{profile}\prec\text{channel}\prec\text{spec}\prec\text{set})\to\texttt{render\_endcard.py}\to\{\text{html},\text{mp4},\text{peak.png}\}；\;\text{片尾段}=\text{OutroCardLaw}\to\texttt{outro.mp4}\xrightarrow{\text{xfade}}\text{成片}$$
| 項 | 內容 |
|---|---|
| 對象 | 單片設定 `design/endcard.yaml`（可省略）→ `scripts/render_endcard.py` 產 `{name}-html/`＋`{name}.mp4`＋`{name}-peak.png` |
| 讀者 | `video-create`（片尾段掛點）、使用者（改參數、發想新變體） |
| 定位 | 參數化機制；簽名照、搭檔圖、標語、音效素材庫、座標全在使用者層 `personas/ray/ledgers/creator-profile.md`「片尾卡」段 |
## 規則
$$R_1:\;\text{個人素材（照片、真名、搭檔圖、錄音素材庫、座標）}\notin\text{skill（含 }\texttt{`assets/`}\text{）}，\text{只在 creator-profile}（\text{PersonalAssetLaw}）；\;∵\;\text{skill 會被發布}；\;\text{自律}$$
$$R_2:\;\text{同參數}\Rightarrow\text{同畫面}；\;\text{改 spawn 撒法}\to\text{換新變體名（新題材不直接改 }\texttt{`coins.js`}\text{）}；\;∵\;\text{舊片重渲不變}；\;\text{自律}$$
$$R_3:\;\text{軌跡避臉且不出卡}；\;\text{細線條純色}；\;\text{聲音跟畫面收}；\;∵\;\text{這些缺陷只有看 peak.png 與聽 mp4 才抓得到}；\;\text{自檢}$$
$$R_4:\;\text{片尾}=\text{預告對話}\oplus\text{頻道結尾語}\to\text{一個 HTML}\to\texttt{outro.mp4}\xrightarrow{\text{xfade}}\text{成片}；\;\text{主持人圖只一次、字幕不中斷、片長跟聲音、禁停格}（\text{OutroCardLaw}）；\;∵\;\text{停格與硬切破壞片尾連續性}；\;\texttt{splice\_outro.py}\text{／video-audit OutroSigLaw}$$
$$R_5:\;\text{人聲語言在上、中英同字級、標語依人聲時間逐句亮}；\;\text{缺輔語言行拒渲}；\;∵\;\text{雙語版面 SSOT＝bilingual-layout-law}；\;\texttt{render\_outro.py}$$
$$R_6:\;\text{署名只用 creator-profile}\;creator\_name，\;forbid\_terms\to\text{拒渲}；\;\text{版權聲明固定帶，僅使用者點名可關}；\;∵\;\text{署名與版權屬使用者層}；\;\texttt{render\_endcard.py}$$
$$R_7:\;\text{檔名含}\;\texttt{.candidate.}\;\text{的預錄音檔不進預設，退回逐片 TTS}\;\wedge\;\text{OutroVoiceGate：頻道有核可預錄收尾人聲}\Rightarrow\text{片尾自介段必用預錄檔、不准逐片 TTS（OV1 講稿缺自介句渲前擋／OV2 成片 cues 無 prerecorded\_sig／OV3 呼叫 splice\_outro 的鏈須解析 --print-outro-voice＋--sig-intro＋--outro-voice 且頻道不寫死）}；\;∵\;\text{讀音未經本人聽感核可}\;\wedge\;\text{素材備好但鏈沒接＝規則無稽核閘必退化（案例見 video-audit cases）}；\;\texttt{render\_outro.outro\_voice}\text{＋}\texttt{video-audit/scripts/outro\_voice\_gate.py}\text{（audit\_all OutroVoice）}$$
### 寫法規則
1. **決定論補充**：`R()` 取用順序屬於變體定義；軌跡穿過 `face`（＋變體 `faceMargin`）或飛出卡片上緣就重抽。
2. **聲音跟著畫面收**：最後一波後 `tail` 秒開始淡出，畫面淡出時一定靜音；不留拖尾。
3. **細線條保持純色**：搭檔圖嘴巴等 1–2 px 線條縮圖＋yuv420 會被染色，`pet.ink` 把筆畫壓成純黑並外擴 1 px。
4. **標語不在單片改**：取頻道 `tagline_lines` 或頻道表「簽名」欄（compose-guide §4.5 簽名段）。
### EndcardInvariantLaw＋OutroVoiceLaw（SSOT＝`videos-contract/references/bilingual-layout-law.formula.md` §十三）
- **PitAnchorLaw（AI 大腦教學 serial ≥ 6 預設開；`endcard.yaml` `pits_anchor: true|false` 或 `serial: N` 控制，前五部不改）**：三張挖坑小卡在主持人講到它的那句開頭才顯示（`pits[].at`＝講稿片語；省略則以 pit 文字與 cue 關鍵詞重疊自動配，依序往後配，配不到拒渲），字幕維持置中（`sub_left: true` 才改左半區 `#sub.left`）。一條字幕可配多張：後一張只用前一張之後的子句；第一張＝字幕起點，同條第二張起＝該子句第一個詞的時間（`outro_cues.py` 帶入 `audio/voice/word-timeline.json`，缺則按字元比例）；`scripts/pit_match.anchor_pit_times`。
- **PitSyncLaw（主持人講到哪個提示，畫面才出現哪個）**：新生成的 AI 大腦教學長片一律套 PitAnchorLaw，`render_outro.py` 自動開，不靠手填 `serial`／`pits_anchor`；缺提示、缺時間軸、配不到那句話＝拒渲；這類片不可寫 `pits_anchor: false`。自動配錯句時補 `pits[].at`。片尾渲染前就要過：有新鮮字幕（`subs/*.clauses.json` 不比配音舊）＋`work/build.json`（不比字幕舊）時，用渲後同一套片尾 cue 判定；否則把講稿做成估計時間軸、經 `clause_cues` 切字幕再判定（起點＝`design/spec.py` 片尾幕 `at`，中間夾【靜】照算）。沒講到的提示不放。帳本已排程、已公開、已捨棄的片，與 `scripts/pit_sync.py` `LEGACY` 清單所列版本不追溯（唯一判定；不看檔案時間、上傳時間與 `approved` 狀態，渲染鏈會改寫；重做的新版本照樣強制）。核對＝`video-audit/scripts/pit_sync_gate.py`（PS0–PS4）。
- **不變**：簽名照、大 UU 噴金幣、字幕樣式與**字級**（鎖 `tagline.lock_px`＝**同頻道**統一值、可頻道層各自定，不依行長縮字；超寬語義折 ≤ 2 行 `wrap_rows`；缺輔語言行拒渲，SSOT＝bilingual-layout-law §十四）、版權、收尾人聲。**可客製**：`next.fx` html 特效（星星／問號……）、渲染方式。
- 收尾人聲＝預錄固定音檔（讀音依 creator-profile `creator_name` 的 TTS 讀音），由 creator-profile `endcard.outro_voice` 指向，全片直接播放。
**實作**：`tagline.lock_px`（defaults.yaml，預設 36）在 `render_outro.tag_rows` 生效，超寬擋下（`lock_check`）。`render_outro.outro_voice(cfg, lang)` 解析 `outro_voice.{en,zh}`（預設 `{assets_dir}/outro-voice/`）；`splice_outro.py --outro-voice <wav>` 把正片混音在 `cues.sig[0]` 截斷、預錄檔從該點進場（未給＝舊行為）。**鏈接線**：`rerun_v6_chain.sh`／`chain.template.chain` 以 `render_outro.py --print-outro-voice` 解析，有檔才先 `outro_cues.py --sig-intro`（sig[0]＝自介句「I'm {host}／我是{host}」起點；寫 `prerecorded_sig:true`）再傳 `--outro-voice`；解析不到或找不到自介句＝舊行為。NameReadingGate 見 `prerecorded_sig` 即略過 sig[0] 之後的逐片 TTS 段。**錄製**（一次性）：`voice_preset.py render host-{en,zh} --text 逐句…`（英文唸法依設定檔）→ ASR 回聽（asr_check）→ **本人聽感核可**後才填 `outro_voice.{lang}`；未核可前維持 null、片尾退回逐片 TTS 並在揭露表註明。核可後各片 TTS 講稿須剔除結尾語。
- **NameReadingLaw**：`render_outro.outro_voice` 對 R_7 的 `.candidate.` 檔回 None；本人聽感核可後才去掉檔名 `.candidate` 並填 `outro_voice.{lang}`。測試：`scripts/tests/test_outro_layout.py::test_outro_voice_rejects_candidate_recording`。
## 架構
`scripts/render_endcard.py`／`render_outro.py`／`splice_outro.py`／`outro_cues.py`／`endcard_compare.py`／`endcard_sfx.py`；`assets/presets/*.js`／`assets/next-fx/*.js`／`assets/defaults.yaml`／`template.yaml`；使用者層 creator-profile；`resgate_client`（錄影租約）；上游 video-create，驗收 video-audit／style-audit；references＝templates-contract、video-create。
### 參數（覆蓋序：`assets/defaults.yaml` < creator-profile `endcard` < `channels.{key}` < `design/endcard.yaml` < `--set`）
| 參數 | 預設 | 說明 |
|---|---|---|
| `variant` | `auto` | `coins`（預設）｜`bills`（講錢、創業）｜`coins-lux`／`bills-lux`（精緻版，點名才用）｜任何 `assets/presets/{name}.js`；`auto`＝`--topic` 中 `variant_by_topic` 關鍵字。**長片一律傳 `--variant coins`**，紙鈔只在使用者點名時用 |
| `channel` | profile `default_channel` | 決定標語 `tagline_lines`；沒寫就自動拆頻道表「簽名」欄 |
| `photo` | profile | 簽名照路徑＋照片座標：`face`（噴發物避開）、`ledge`（金幣可落的平台，可省） |
| `pet` | profile | 搭檔圖、`height`、`foot`、`foot_x`、`slot`（投幣孔）、`ink`（細線墨色修正）、`grade`、`shadow` |
| `duration`／`fade_len`／`t_start` | 5.0／0.4／0.5 s | 噴發節奏固定在前 2.6 s；加長只延長停留 |
| `seed` | 變體預設 | 換整數＝同變體另一種撒法 |
| `card`／`palette`／`grade` | 見 defaults | 照片卡大小位置、底圖暗度、霓虹框色；粒子層調色（預設陰天：偏冷、柔光、低對比） |
| `tagline.styles` | lead 白 54／hook 金 58／en 淡青 30 | 標語字級、顏色、行距 |
| `audio` | −20 LUFS | `tail`／`tail_fade`（最後一波後收尾）、`flip_window`（紙片翻面聲時窗）、`enabled` |
```skeleton
variant: {auto}
channel: {ai-brain}
```
### 新增噴發變體
複製 `assets/presets/coins.js` 成 `{name}.js`，改 `EndcardPresets.{name}` 的 `waves`、`spawn`、`pos`、`draw`（介面見 coins.js 檔頭）；專屬音效在 `scripts/endcard_sfx.py` 加 `sfx_{name}`，否則用 `sfx_generic`。新變體先 `--html-only` 看高峰 png，再進 `variant_by_topic`。
精緻版 `coins-lux`、`bills-lux`：撒法、物理、種子同 `coins`／`bills`（同一批軌跡），只精緻外觀（金屬反光、正反面不同圖樣、邊緣高光、落地火花、紙面起伏、出孔噴口閃光）。同家族以連字號命名，音效沿用連字號前的 `sfx_{家族}`；原檔不動，舊片重渲不變。
## 流程
```
python3 scripts/render_endcard.py --channel ai-brain --variant auto --topic "片名" --out {製作目錄}/out --name endcard
python3 scripts/render_endcard.py ... --html-only            # 只出可編輯 HTML＋高峰 png（改設計、試參數）
python3 scripts/render_endcard.py ... --set seed=7 --set audio.tail=0.6 --set palette.ring=[255,120,200,230]
python3 scripts/endcard_compare.py compare.jpg A-peak.png "A 版" B-peak.png "B 版"
```
- `{name}-html/index.html` 以瀏覽器開＝即時預覽（改 `config.js`／`presets/*.js` 後重整）；`?manual=1` 給錄影用。
- 錄影段經 `resgate_client` 取全機租約（他人持 GPU／render 鎖就排隊）；禁設 `RESGATE_DISABLE` 繞過。
### 片尾段一條龍（OutroCardLaw）
| 項 | 做法 |
|---|---|
| 對話內容 | 由風格 skill 的「預告對話段」定（`teach-style`／`story-style`）；本 skill 只管渲染。本 skill 不另加梗（梗已於寫稿時由 `meme-ledger pick` 處理） |
| 進場 | 正片到 `t0`（outro 起點）為止，幕表該列 `bg: outro`＝正片不渲染、留黑佔位；`splice_outro.py` 以 `xfade`（預設 0.5 s）交疊接上，禁 concat 硬切 |
| 畫面 | 簽名照卡（照片裡已有主持人＋搭檔，**對話期間不另放說話者頭像**）；底部字幕逐句出；每個挖坑方向浮出一張「？」小卡；結尾語開口時小卡收起、標語（HTML 文字層，非烘圖）逐句亮起當字幕，底部字幕隱藏；金幣在結尾語起點噴 |
| 片長 | `voice_end + tail(1.5 s) − (t0 − xfade)`；全程背景慢推（`zoom`，預設 0.035）、不停格、不 `tpad`；最後 `fade_len` 淡出黑 |
| 聲音 | 人聲留在正片混音不動；outro.mp4 只帶金幣音效，`splice_outro.py` 依 `t0−xfade` 對齊疊上，補靜音到總長 |
| 出處列 | `design/endcard.yaml` 的 `credit`（配樂署名＋AI 合成揭露一行）常駐右下角 |
| 每片參數 | `design/endcard.yaml` 新欄：`pits: [{zh, en, t?}]`（**3 張**；1 張須 `pits_core`、2 張須 `pits_reason`，禁 ≥ 4；NextQuestionsLaw；`t` 省略＝在挖坑段平均排開）、`credit`、`zoom`、`lang`；接片流程一律傳 `--spec` |
| 人聲語言（VoicePrimacy） | `lang`＝cues json `lang`（取自 clauses.json `voice_lang`）≻ spec／頻道 profile `lang` ≻ zh。底部字幕、挖坑小卡、版權聲明都是**人聲語言在上**；底部字幕中英**同字級**（`next.sub.size`，預設 40 px） |
| 收尾卡標語（OutroRevealLaw） | 左半部標語＝字幕：中英**都**依人聲時間比例逐句亮；句數相同 → 成對上下排（人聲語言行沿用 lead／hook 樣式、輔語言行 `tagline.pair.sub`），不同 → 主語言塊在上、輔語言塊在下；**不另加底部字幕** |
| 署名（NameLaw） | 署名、出處列、標語含 creator-profile `endcard.forbid_terms` → `render_endcard` 拒渲；署名只用 `creator_name`（頻道名，不帶姓） |

```
# 1) cues：一鍵產 design/outro.cues.json（t0 讀 video-create v6-kit build_v6 輸出的 work/build.json 的 outro_t0，免手算；結尾語預設＝最後一句，多句用 --sig-start）
python3 ${CLAUDE_SKILL_DIR}/scripts/outro_cues.py --clauses subs/{slug}.clauses.json --build work/build.json --out design/outro.cues.json
# 產出格式（無 build.json 的舊片可手寫或加 --t0）：
{"t0": 200.7, "xfade": 0.5, "voice_end": 218.2, "tail": 1.5, "sig": [213.1, 218.2], "pit_from": 204.0,
 "cues": [{"t0": 202.0, "t1": 204.6, "zh": "…", "en": "…"}]}
# 2) 渲染（片尾段 HTML 一次錄完；--html-only 只出可編輯 HTML＋三張預覽 png）
python3 scripts/render_outro.py --channel {ch} --spec design/endcard.yaml --cues design/outro.cues.json --out {製作目錄}/out --name outro
# 3) 接片（不改舊腳本 render_endcard.py／splice_endcard.py：新檔另立，舊片重渲不變）
python3 scripts/splice_outro.py --main 正片.mp4 --outro out/outro.mp4 --cues design/outro.cues.json --out 成品.mp4
```
- 預覽：`out/outro-html/index.html`（錄影用 `?manual=1`）；`outro-{pit,burst,end}.png` 為三張自檢圖。
- 無對話的片（造型短片等）不走本流程，仍用上方單張片尾卡。
### 下一步鏡頭 NextShotLaw（OutroCardLaw 的前半段模板化）
$$\text{outro.html}=\underbrace{\texttt{next.js}}_{\text{下一步鏡頭：本地 }0\to sig_0}\oplus\underbrace{\texttt{endcard.js}+\texttt{outro.js}}_{\text{收尾卡：手指大 UU、噴金幣}}；\;\text{同一張 canvas，seam 秒內退場}\Rightarrow\text{無縫}；\;\text{片尾以收尾卡那一幕為止}$$
| 項 | 做法 |
|---|---|
| 自動載入 | 走 OutroCardLaw 的長片（AI 大腦教學片必走）由 `render_outro.py` 自動帶入 `next.js`＋`outro.js`＋`endcard.js`，產物 `{name}-html/` 可直接開瀏覽器調；不出中間 mp4 |
| 禁放 | 下一步鏡頭**不放主持人放大照／說話者頭像**；畫面只有收尾卡底圖＋下一步效果 |
| 參數（`next` 區塊，覆蓋序同上；`--set next.fx=none`） | `dim`／`blur`（對話期間照片卡暗化／模糊）、`seam`（退場秒）、`fx`／`fx_count`（背景特效）、`pit`（小卡 icon、色、位置、`p_size` 人聲語言／`s_size` 輔語言字級）、`sub`（底部字幕位置、`size` 中英同字級、`c1`／`c2` 顏色、字型）、`props`（物件圖層 `[{src,x,y,w,a,b,rot}]`）；噴發物沿用 `variant`（coins／bills／新變體） |
| 版權聲明（CopyrightLaw） | 下一步卡＋收尾卡（`outro.html`、單張 `endcard.html`）固定帶 `assets/copyright.js`：右上角中英對照小字「© {year} {owner} 版權所有，未經授權禁止轉載／© {year} {owner_en}. All rights reserved. No reposting without permission.」（人聲語言那行在上）；模板字串與樣式在 defaults `copyright`，署名在 creator-profile `endcard.copyright`；只有使用者點名才 `copyright.enabled=false` |
| 結尾語 | 標語逐字取頻道 `tagline_lines`（AI 大腦現行「示範結尾語」）；舊版標語禁用，`style-audit` G6／`video-audit` OutroSigLaw 擋 |
| 結尾語版本 | AI 大腦 003起片尾只念一句「I'm {host_name}. {tagline_en}」／「我是{主持人名}。{tagline_zh}」：在 creator-profile `channels.{ch}.tagline_versions: [{from_slug, tagline_lines}]` 設定；`--slug`（render_endcard／render_outro／outro_sig／outro_sig_gate）依 slug 字串序取 ≤ 的最新版，無 slug＝舊 `tagline_lines`（001／002 已公開凍結）。「下一部卡」不算片尾。`outro_min_seconds`（defaults.yaml，預設 null）＝片尾長度下限，只警告不擋 |
| 精緻特效 | `assets/next-fx/{kind}.js` 以 `window.NextFX[kind]={init(root,cfg,R),draw(state,t,k)}` 註冊（`k`＝下一步強度 1→0），`render_outro.py` 自動載入。現有 `sparks`（投幣孔飄散金色光點）、`qmarks`（立體金問號，同名覆蓋 `next.js` 內建占位版）、`glyphs`（中英文字碎片漂浮）；共用 `next-fx/_kit.js`（`NextFXKit`） |
| 精緻特效參數（`next.fx_*`，皆可省略） | 共用：`fx_count`、`fx_color`（`'r,g,b'`／`[r,g,b]`／`"#rrggbb"`；`--set` 用 `r,g,b`）、`fx_speed`、`fx_area`（`[x,y,w,h]`）、`fx_aura`（投幣孔柔光束 0..1）、`fx_pit`（小卡精緻化）、`fx_pit_icon`（`bulb`｜`check`｜`none`）、`fx_seam`（轉場：粒子吸進投幣孔＋光掃；`false`＝只淡出）。`sparks`：`fx_dust`（細塵倍數）、`fx_link`／`fx_link_dist`；`qmarks`：`fx_char`；`glyphs`：`fx_glyphs`（字庫）、`fx_shard`（碎片比例）。 |
| 精緻特效守則 | `k≈0` 整層清空並隱藏（與 `fx=none` 逐像素相同）；只用傳入的 `R()` 與 `t`（禁 `Math.random`、禁讀時鐘）；特效層在小卡、標語、字幕、版權聲明之下；`sparks` 軌跡在 init 重抽到不穿過 `face` |
### 自檢
看 `{name}-peak.png`／`outro-{pit,burst,end}.png`：臉有沒有被擋、粒子有沒有飛出卡片、搭檔嘴巴是不是純黑？聽 mp4：最後一波後 1 秒內收乾淨了嗎？
$$\delta(\text{video-endcard-template})=\text{cfg}(\text{defaults}\prec\text{profile}\prec\text{channel}\prec\text{spec}\prec\text{set})\to\text{base}(\text{photo}\oplus\text{tagline})\oplus\text{pet}(\text{ink})\oplus\text{preset}_{variant}(\text{spawn},\text{pos},\text{draw})\xrightarrow{\text{resgate}}\text{mp4}\oplus\text{sfx}_{variant}(\text{tail})\oplus\text{peak}$$
