---
type: cinematic
status: incubating
source: task 260101-demo-854b90 i20（來源路徑見 cases CinematicSource）
---

# cinematic（電影短片）結構範本

> 孵化中：`new.py --genre cinematic --experimental`。轉 active 須 1 支樣片過 G-Read＋QG7 PASS＋使用者 QG8（TypeLaw G_b）。
> 失敗模式：純程式光點主角＋線框世界 → 觀眾無人物可代入；可讀性到 QG7 才驗＝太晚（案例見 cases）。

## 八階段（MECE、SESE；回修只回最近的閘）

$$\text{FUG} \to S1\,\text{立意} \to S2\,\text{聖經} \to S3\,\text{參考圖} \xrightarrow{\text{G-Char}+\text{PVG-V1}} S4\,\text{鏡頭表} \xrightarrow{\text{G-Shot}} S5\,\text{起始幀＋無聲 animatic} \xrightarrow{\text{G-Read}+\text{PVG-V2}} S6a\,\text{樣段 1–2 鏡} \xrightarrow{\text{PVG-V3}} S6b\,\text{i2v 批次} \xrightarrow{\text{G-Motion}} S7\,\text{合成} \to S8\,\text{QG2–QG8}$$

> 看樣（storyboard）為 FORCED：使用者看過風格定格、無聲預演、1–2 鏡成品樣段都 OK，才批次生成（∵ 免得生成效果不是想要的、浪費大量 token）。

| 階段 | 交付物 | 執行 |
|---|---|---|
| S1 | `design/script.md`（`video-script-template --variant story`；舊名 `story.md`）：主旨一句（不說破）、能量表、對比 ≥ 2、史詩場面、logline、拍點表 5–8 拍（想要→阻礙→選擇→後果；每拍「觀眾此刻知道什麼」） | Opus 載入 `agent-role-epic-director` |
| S2 | `bible.yaml`：角色（剪影特徵一行、服裝、色票）、3–5 主場景、單一美術風格（先風格化動畫，寫實真人列進階） | Opus |
| S3 | `refs/char_*/`（正／側／背＋表情 ×3）、`refs/loc_*/` 定場圖 | `image-create`（Z-Image Turbo［現役 t2i，Apache-2.0，ComfyUI `zimage.api.json`］＋固定角色描述字串＋固定 seed 系列；Qwen-Image-Edit 待下載後升級，屬多圖參考）[sub]，入帳 |
| S3 閘 | 角色表＋3 張風格定格交使用者（PVG-V1）；OK 才寫鏡頭表 | Opus 彙整 |
| S4 | `shots.json`：逐鏡景別、機位、運鏡、時長（2–4s 為主）、敘事功能、角色、場景、轉場、聲音 cue、`exceptions` | Opus |
| S5 | `frames/shot_NN.png`（角色＋場景參考圖多圖合成；字不靠生圖）＋`animatic.mp4` | 生圖 [sub]＋`scripts/animatic.py <製作目錄>`（幕表 `scenes.json` 無時長時自動讀 S4 的 `shots.json`；定格加 `--stills frames`，檔名＝鏡頭 `id`；產 `out/{slug}.animatic.mp4`） |
| S5 閘 | G-Read-80 通過後 animatic 交使用者（PVG-V2）；看不懂或不喜歡 → 回 S1／S4 | Opus |
| S6a | 最具代表性 1–2 鏡做到成品級（i2v＋調色＋配樂）約 5–10 秒，交使用者（PVG-V3） | `video-clip` [sub]＋Opus 合成 |
| S6b | PVG-V3 OK 後才批次：`clips/shot_NN_take_K.mp4`：WAN 2.2 i2v，>3s 鏡用 FLF2V 首尾幀續接，每鏡 2–3 take 擇優；動作幅度中低 | `video-clip` 批次 [sub]（待建 shots 批次＋take 管理） |
| S7 | 成片：剪接（clock＝story／事件對齊，不吸附拍點）、字卡片名、調色、顆粒、配樂主題動機、音效 | 本 skill 合成層（fos-sp）＋`video-soundtrack` |
| S8 | QG2／QG5／QG6／QG7／QG8＋揭露表列每個生成素材的模型／授權／prompt／seed | 腳本＋[sub, opus] |

起手長度：60–90s 無對白預告片；G-Read 穩定過關後才擴長片。

## 閘

| 閘 | 時點 | 判準 |
|---|---|---|
| G-Five | S1 後（先於 G-Story） | 五元素閘（v5，SSOT＝`styles-contract/references/five-elements.formula.md`）：能量表每個角色（含世界）一行且有能量轉移；對比 ≥ 2 組；主旨一句寫得出、台詞沒說破；每幕過海報測試；每幕對到一個元素（否則刪或拉回，不用特效補）。`agent-role-epic-director` 審稿模式出六欄表 |
| G-Story | S1 後 | 拍點四要素齊；主角有可辨識的臉或身體語言（非人主角須具眼睛／姿態／視線之一） |
| G-Char（擴為 G-Bible） | S3 後、S6 後 | 跨角度剪影、髮型、服裝、色票一致（對聖經逐項打勾）；成片每鏡中間幀對照參考圖，不一致重生。G-Bible＝角色＋主道具＋主場景：`shots.json` 每鏡加 `props: [...]`、`loc: ...`，生成時把 bible 的 prop／loc 描述字串逐字拼進 prompt；群眾鏡 prompt 加 `extras wear colors different from the protagonist`；需單色道具時生成後做局部改色 |
| G-Say | S6 後 | 旁白動詞對畫面：鏡頭表每鏡列「旁白承諾的動作」，S6 後逐鏡抽格驗證該動作確實可見；與 G-Bible 前移後，QG7 才能專心看美感與節奏 |
| G-Read-80 | S5 後（核心閘） | 全新上下文審片者不看劇本、只看無聲 animatic 複述劇情；對拍點表命中 ≥80% 才進 S6。分兩型：無對白預告＝純畫面讀劇情；旁白片＝帶字幕讀劇情，另測「關字幕仍能讀出情緒弧線」≥60%（`animatic.py` 原檔不含字幕＝關字幕版；帶字幕版以 ffmpeg `-vf subtitles={srt}` 另燒一份） |
| G-Shot | S4 後 | 景別有分布、180 度線、視線一致、大場面與極靜鏡各 ≥1、可刪鏡頭刪除 |
| G-Motion | S6 後 | 抽格查變形、手部、穿模、閃爍、身分突變；命中即換 take |
| PVG-V1／V2／V3 | S3／S5／S6a 後 | 使用者看樣 OK；FUG 勾選略過者記入 `exceptions` |
| G-Brief | 全程 | brief 的刻意例外（冷開場黑場、長靜止）寫入 `exceptions`，所有 QG 讀得到 |

$$\text{ReadabilityRegress}: \text{QG7 加查：成片可讀性不得比 G-Read 時的 animatic 退步}$$

## 素材分工（v5 §7.1）

| 素材 | 誰做 |
|---|---|
| 場景、人物、隱喻圖 | 本機 AI 生圖（Z-Image Turbo、Qwen-Image-Edit-2511）→ 2.5D 視差＋程式光效；每片最多 1 個英雄鏡頭 WAN 2.2 i2v（≤ 3 秒） |
| 小型 3D 素材（人物動作、小物件、一小段音樂） | fable 5.2（純程式噪聲渲染、不依賴素材檔；只做非常小的物件或一小段，不做 3A 大作；開發端模型放寬屬他卡設定） |
| 其他開發、組織、合成 | opus |
| 幾何圖形人物 | 禁用（R8） |

風格模板：場景 S1 賽博龐克／S2 日系暖木 × 角色 C1（工裝／軍裝／忍者／運動／嘻哈，前刺髮型），一片一組、系列內固定；prompt 骨架見 `styles-contract/references/style-templates.md`。

## 零素材人物／場景（推薦序）

1. 本機 Z-Image Turbo（現役 t2i，Apache-2.0，ComfyUI `zimage.api.json`；固定角色描述字串＋固定 seed 系列；Qwen-Image-Edit 待下載後升級，屬多圖參考）＋WAN 2.2 i2v（Apache-2.0，可商用；RTX 5080 16GB 每鏡 ≤3s／49 幀）——預設。
2. 2.5D 照片視差（`depth_layers.py`）——定場鏡、空鏡輔助。
3. 純程式（fos-sp）——只做片頭、字卡、HUD，**不當主角與世界**。
4. 雲端付費 i2v（Kling／Seedance／Veo）——O 層，須 `--allow` 且使用者親口同意。
5. 不採：3D 引擎角色綁骨（人工過重）、HoloCine（學術授權，class X）。

## 角色一致性與生成實務

- 角色描述寫可量測特徵並加否定句（例：hair cut above the ears so both ears are fully visible, no long hair）；每鏡 2–3 seed 拼對照表，以開場鏡為基準挑；WAN i2v 只取前 60–70% 幀（後段臉型漂移）；背影鏡用 `back view, he is facing away from the camera, we see the back of his head and jacket`。

## S6／S7 合成與環境聲

- WAN 片段進 FOS-SP 合成目前做法：腳本把 clip 依鏡長慢放（`setpts`＋`minterpolate mci`）成 30 fps jpg 序列放 `comp/clips/{id}/`（已被 gitignore，可由 `assets/clips/*.mp4` 重建），頁面以 `floor(u*30)` 查幀；`FOS.draw.sequence` 正式 API 待後續。
- WAN 生成鏡解析度 ≤ 懸崖律、1080p 成片偏軟：可選 video-upscale，或成片 `--post film` 顆粒掩蓋並在揭露表註明。
$$\text{AmbNoDoubleCue}: \text{劇情環境聲預先鋪進 amb 底軌}\Rightarrow\text{comp 不要再 }`M.cue`\text{ 同一事件，改在 }`index.html`\text{ 註明音效在 amb 事件表；正式 }`prebaked`\text{ cue 待後續}；\because\text{否則 QG6 A9 FAIL 或重複放音}$$

## 生成模型做不到的動作

$$\text{MechMotion}: \text{機構運動（旋轉橋、開橋、閘門、旋轉門）一律俯瞰正射／正視拆層＋2D 旋轉；順序＝固定件全留原畫}\to\text{只拆真正會動的部件}\to\text{洞只補在單一材質區（水面）＋}`cv2.seamlessClone`\text{ Poisson 融合；轉軸放水中、轉角收小使端點不掃過建築；生成模型遮罩重繪只當最後手段（}\because\text{遮罩若涵蓋岸上會改畫岸邊）；「直向複製」補底板只適用純直向河道}$$
- 易失真的瞬間物理事件（泡泡破、碎裂）改程式疊加：生成片段只到事件前一格，事件那刻淡切到修好的乾淨底圖（inpaint 去主體），再疊程式光環／水珠／局部暖光；能沿用片頭同構圖做首尾呼應更佳。
- 背景道具不連戲救援：u2net_human_seg（Apache-2.0）逐幀人像遮罩＋前後幀平滑，合成到主道具定場圖的散焦裁切上。
- 深度三層視差在「背光背影＋淺色天空」構圖會在人物外圍產生霧邊，這類鏡改單層緩推。
- WAN「走向鏡頭」要把位移寫成結果與相機狀態（`getting much closer with every step until his face and chest fill the frame… Static camera, he approaches the lens`）；`turns to look back` 可能被做成轉身離開，可整支倒放。
- 新物件入鏡的 0.3 s 內最容易出半透明鬼影：合成取段避開入鏡前 0.3 s，或先出 fps=8 接觸印樣給 Opus 審。

## 待補缺口（轉 active 前）

- `bible.yaml` schema、`shots.json` 擴充欄位、拍點表模板（本檔暫代）
- shots → video-clip 批次＋take 管理
- image-create 角色多角度表／多圖合成 template
- 生成 clip 入帳（ledger `origin=generated`）
