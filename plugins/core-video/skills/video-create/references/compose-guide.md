---
title: "video-create 場景撰寫指南（S7 Compose · FOS Scene Protocol v1）"
domain: work
tags: [video-create, compose, fos-sp, de-ai]
status: published
created: 2026-10-16
---

# 場景撰寫指南（給 S7 撰寫者，Opus）

> 讀者：負責寫 `comp/index.html` 的 Opus。目標不是「能動」，是**業界水平以上、沒有 AI 味**。下限由閘擋（QG3／QG5／QG6），上限靠本指南與你的判斷。

## 0. RhythmLaw 與五元素（製作聖經 v5 §2.3；寫 comp 之前先過）

> 五元素有順序：能量 → 對比 → 主旨（不明說）→ 史詩 → **節奏最後才調**。前四個在講稿（`design/script.md`，`video-script-template`）就要定好；本節只管第五個。SSOT＝`styles-contract/references/five-elements.formula.md`。

$$\text{RhythmLaw}=\forall\,t\in\{1,3,5,10,30\}\,s:\;\text{檢查點成立}\;\wedge\;\text{每 30–45 s 一波}\;\wedge\;\text{倒數 30 s 最大高潮}\to\text{靜}\;\wedge\;\text{動：靜}=\begin{cases}60:40&\text{教學}\\50:50&\text{故事}\end{cases}$$

| 秒 | 要發生什麼 | 不過的話 |
|---|---|---|
| 0–1 s | 第一幀就是答案物件或衝突畫面（不放 logo、不自我介紹） | 換開場畫面 |
| 3 s | 問題或對比成立（觀眾心裡冒出「為什麼？」） | 把反轉提前 |
| 5 s | 承諾：這片會給你什麼 | 加一句承諾 |
| 10 s | 第一個升級（新畫面、新數字、UU 第一句） | 加升級 |
| 30 s | 兌現標題的第一個答案 | 刪背景鋪陳 |
| 每 30–45 s | 一波小高潮（新概念揭曉、畫面爆發 E3–E4） | 補一個揭曉點 |
| 倒數 30 s | 最大高潮，然後靜下來（`M.hold`＋講稿【靜 Ns】） | 調 `design/energy.json` 能量曲線 |

- **靜**＝畫面只當背景、重點放在字幕，關鍵句用高亮或閃爍帶過；**動**＝概念揭曉時畫面豐富但流暢，不炫技、不凌亂。比例以秒數算，寫在 `scenes.json` 每幕 `motion: dyn|still`，QG7 審片時對照。
$$\text{CamMotion}: \text{至少一處一鏡到底（追蹤）或快速前推後拉，用 }`M.camera`\text{ 推軌，幾何特效不代替}\;\wedge\;\text{幅度}\propto\text{情節能量（大動在揭曉點與高潮；緊湊段可一直動，方向不來回反向）}；\because\text{為動而動}=\text{晃}；\text{自律}$$
- **五元素檢查**：每幕 `scenes.json` 加 `element: energy|contrast|theme|epic|rhythm`；空值的幕刪或拉回（PullBackLaw），**不用特效補**。
- **手法庫：老虎機清單**：清單類資訊先慢寫第一條、第二條（各 ≥ 0.8 s 可讀），然後整條清單像老虎機一樣加速往下捲、越疊越多（`M.tw` 以 `expo.in` 加速、0.6–1.2 s 捲完、最後停在總數），讓觀眾感受到「多」，不必逐條讀；捲動段文字不計 V7 字級。
$$\text{AssetLaw}: \text{人物、場景、隱喻}\to\text{AI 生圖（2.5D 視差或圖生影片）}\;\wedge\;\text{程式只做字卡、HUD、真實資料疊層}\;\wedge\;\text{幾何圖形人物}=\text{R8 違規}；\because\text{R8}；\text{lint}$$

## 1. 協定（硬性，違反＝渲染失敗或閘 FAIL）

$$\text{FOS-SP} = \texttt{fos-motion.js} \to \texttt{FOS.init(\{dur,fps,w,h,seed\})} \to \text{註冊}(\texttt{tw/stagger/cue/scene/transition/hero/impact/hold}) \to \texttt{M.render}(t\mapsto\text{畫面}) \to \texttt{M.ready([fonts, images])}$$

$$\text{PureFrame}: \text{畫面（}`t`\text{）}=f(t)\text{ 純函數，同一 }t\text{ 同一格，不依賴「上一格」的狀態（多 worker 平行渲染、任意跳格）}；\text{禁 }`Math.random`\text{（用 }`M.rng(salt)`\text{）、}`Date.now`、`performance.now`、`requestAnimationFrame`、`setInterval`\text{ 動畫、CSS animation／transition（不受時鐘控制）、iframe、GSAP}$$
$$\text{FileBoundary}: \text{素材只用 }`comp/`\text{ 內相對路徑且已入帳（video-assets }`ledger.py add`\text{）；外部請求只准 Google Fonts（OFL）；}`fos-motion.js`\text{ 由 }`new.py`\text{ 複製到 }`comp/`\text{ 不改；原始碼／產生器／備份放 }`design/`\text{，}`comp/`\text{ 只放實際頁面與素材（lint 只掃 }`comp/index.html`\text{）}$$
$$\text{BodyChildren}: \text{JS 不操作 }`<body>`\text{ 的直接子節點（}`insertBefore`／`appendChild`\text{ 到 body），動態節點加到自己的容器 div}；\because\text{渲染時 adapt.py 把 body 內容包進 }`#root`\text{，該類程式在 HF 內丟錯（stills 與 meta 跑未包裝頁，抓不到）}$$
- 動態都經 `M.tw()`／`M.stagger()` 取得 0→1 進度（寫進 motion-log 供 lint），插值用 `M.lerp`；聲音事件都經 `M.cue(t, kind, {tag,intensity,scene})` 釘在時間上（video-soundtrack 依此放音效，A9），kind：`whoosh｜hit｜impact｜click｜tick｜riser｜pop｜shutter｜swell｜drop`；場景、轉場、主角手法、全畫面衝擊、關鍵停留都要註冊：`M.scene`、`M.transition`、`M.hero`、`M.impact`、`M.hold(t0,t1,'brand')`。

## 2. DOM vs Canvas（重要）

- **文字優先用 DOM**（絕對定位的 div，於 render(t) 內設定 style.transform／opacity）：HF `check` 的對比（WCAG）、溢出、遮擋檢查**只看 DOM 文字**，canvas 上的字它看不到；DOM 字也更銳利。
- 幾何、粒子、光暈、連線、圖表用 canvas 或 SVG。
- 每格 render 只改「會變的屬性」；用 `el.style.transform = 'translate3d(..)'`，避免觸發版面計算的屬性（width／top）大量變動。
- 顯示／隱藏保留原 display（存原值；∵ `display:block` 覆蓋 grid 會讓 logo 歪掉）。透明度要**乘法傳遞**（外層淡出時內層也要乘上外層 alpha；∵ 內層 globalAlpha 絕對賦值會讓淡出失效）。

## 3. 去 AI 味（生成時就做到，lint 只是下限）

| 面向 | 規則 |
|---|---|
| ease | 依角色：進場 `.out`、離場 `.in`、移位 `.inOut`；同一場景同一 ease 的獨立 tween ≤2；全片單一 ease ≤35%；可用 `bezier(x1,y1,x2,y2)` 自訂；禁 bounce／elastic；`back.out(1.4–1.7)` 可。可用名稱完整清單：`power1`–`power4`、`quad`／`cubic`／`quart`／`quint`（＝power1–4 別名，fos-motion 1.3 起）、`sine`、`circ`、`expo`（皆可接 `.in`／`.out`／`.inOut`）、`back.in(s)`／`back.out(s)`、`bezier(x1,y1,x2,y2)`、`spring(ζ,ω)`；bounce／elastic 禁用 |
| 速度 | 快 0.15–0.3s＝能量；中 0.3–0.5s；慢 0.5–0.8s＝份量；極慢 0.8–2s＝情緒。場景長度最慢 ≥ 最快 3 倍 |
| 方向 | 進場方向混用（左、右、縮放、純淡入、字距展開、遮罩擦出）；最多的方向 ≤50% |
| 起點 | 第一個動作延後 0.1–0.3s（hype 可在拍點上） |
| 節奏 | 每幕 build（0–30%）→ breathe（30–70%，只有一個有意義的持續動作）→ resolve（70–100%，離場比進場快，約 0.75×） |
| 編舞 | 先動的＝最重要的；依重要性錯開而非 DOM 順序；整組 stagger 總長 ≤0.5s；主導元素先動、附屬延遲 20–50ms |
| 高潮 | 高潮前停 0.3–0.75s（stillness before climax） |
| 轉場 | 全片 2–3 種並重複使用；切點兩側都在運動、同軸同向（vector law）；硬切＝驚醒、交叉淡化＝延續 |
| 手法 | 一種手法全片只當一次主角（`M.hero`）；全畫面衝擊（閃白、震動、RGB split）全片 ≤3 處 |
| 停留 | 品牌字標 ≥1.0s；一陣密集動作後靜止 ≥0.5s（`M.hold`） |
| 暫停測試 | 任一秒暫停，內容層要有「有意義的東西」在變；環境動畫（呼吸、漂浮）只准在低不透明度背景層 |
| 版面 | 每支片 ≥3 種版面姿態（置中英雄、左右分割、滿版數據、邊緣錨定清單、全幅大字…）；每幕 ≥2 個焦點、≥3 層（背景處理／前景內容／點綴） |
| 字型 | 禁 Inter、Roboto、Open Sans、Noto Sans（拉丁）、Lato、Poppins、Syne 等訓練資料預設；繁中用 Noto Sans TC／Noto Serif TC、LXGW WenKai TC（霞鶩文楷）、Huninn（jf 粉圓）、Iansui（芫荽）；拉丁可用 Space Grotesk、IBM Plex Sans／Mono、JetBrains Mono、Archivo、Oswald、Anton、Fraunces、Instrument Serif 等；跨類配對（襯線＋無襯線，或無襯線＋等寬）；字重對比 ≥500。霞鶩文楷（LXGW WenKai TC）部分字採舊字形（如「為」顯示成「爲」），正式字卡改用 Noto Serif TC／Noto Sans TC；字幕可續用文楷但先查用字。數字＋單位的關鍵讀數用等寬字（Fraunces 的「0 B」會讀成「OB」） |
| 色彩 | 一個背景、一個前景、一個強調色（＋必要的語意色）；不用純 #000／#fff（往強調色色相偏）；不用深底紫漸層、漸層文字、emoji icon |
| 字級 | 16:9 全螢幕：內文 ≥28px、標題 ≥72px；9:16 手機：內文 ≥40px、標題 ≥110px；安全區 9:16 上 200／下 350／右 150 px |
| 圖片 | 不准平貼：每張圖都要有動態處理（Ken Burns 1→1.04、透視傾斜、裝置框、視差、遮罩揭示）；同一元素不要同時兩個 transform 動畫（拆父子層） |
| 照片空間化 | 照片幕只有 Ken Burns＋HUD 疊字＝投影片：照片先 `depth_layers.py` 切三層做走路／轉頭／推近視差；敘事主角（列車、纜車、船）用 `split_object.py` 拆層讓它**真的移動**並被前景遮擋；物件移走的空位從切點同一格就要被覆蓋。做法與參數上限見 `references/depth-parallax.md` |
| 特效 | 掃光每鏡頭 ≤1；同一後製特效持續疊加的鏡頭 ≤50% |
| 文案 | 不寫「不是 X 而是 Y」「不僅…更…」、硬湊三點、金句、賦能／閉環／無縫／打造；寫具體名稱與具體收益；換題測試：把主題名換掉片子還成立＝失敗 |

延伸閱讀（Apache-2.0，可直接讀）：`~/.ai-core/repos/heygen-hyperframes/.cache/code/skills/hyperframes-creative/references/{motion-principles,house-style,typography,beat-direction,visual-styles,story-spine}.md`（GSAP 語法部分忽略，原則照用）。

## 3.5 美術／動態／細節三檔（fos-motion 1.2；每條附「為何」與檢查方式）

> 只借標竿片原理（來源與對照數據見 cases StyleSource）。

| 面向 | 規則 | 為何 | 檢查 |
|---|---|---|---|
| 主角物件 | 每幕（≥2 s）一個會被「建構」的主角物件：線稿寫出（`FOS.draw.writeOn`，筆尖熱點）、組裝、長出、變形；登記 `M.subject(scene, kind, {built})` | 背景＋置中字＝投影片；觀眾記住的是物件怎麼長出來 | lint V8 |
| 字綁幾何 | 至少一處展示字沿曲線／弧／波形走（`FOS.draw.textOnPath`）或貼在 3D 平面（`cam.project` 後的折線）；內文仍用 DOM | 字浮在幾何上＝兩層互不相干；字長在幾何上＝同一個世界 | QG7 |
| 鏡頭 | 每幕一台活的相機：`M.camera(scene, keys, {shake})`，推軌／繞行 2–4% 以上；手持只加旋轉（0.15–0.3°、0.3–0.4 Hz 三層頻率），不加位移；**幅度跟能量走、動要有理由**：不連續反向大動、一次只動一個維度、平移不快於一個畫面寬／7 s、緩動起停（video-shot-template CamEnergyLaw） | 靜止鏡頭＝平面設計；位移抖動在 30 fps 讀成網路 LAG；連續大動＝晃 | lint M15；QG7 |
| 景深 | 線寬 ∝ 1/z、透明度隨距離指數衰減（`FOS.depthCue`）；遠景地面／網格必加 | 不花成本就有空間感；同粗同亮＝貼紙 | QG4 接觸印樣 |
| 緩動 | 建構類 1–2 s（`dir: 'draw'|'grow'|'assemble'`，lint 不受 0.8 s 上限）；落定用 `spring(ζ,ω)`（ζ 0.6–0.85，ζ·ω ≥ 4.6）；附屬部件 `M.lag(p, 2–6 格)` 跟隨 | 同時起同時停＝機械；彈簧落定＝有質量；ζ<0.5 像果凍（禁） | lint M5 |
| 數據誠實 | 彈簧可過衝，**顯示的數字不可過衝**（`Math.min(1,p)` 再乘真值） | 數字跑超過真值＝資料錯誤 | QG7 |
| 交接 | 交接物件延續：上一幕最後一格的形狀／位置＝下一幕第一格的起點（推近成框、線變軸、點變粒子）；同向運動 | 換頁式交接是 AI 味主因之一 | `film_metrics.py carry`（只量不擋，D36.1） |
| 落拍 | 切點、衝擊、段落起點的下一格必須有主體（物件或字），不准空白紙面 | 落拍空白會被審片扣分；carry 的 landing 能自動抓到 | `carry` landing |
| 註記層 | 每個主角物件 3–5 個引線標註（`FOS.draw.callout`：45° 斜腳＋水平腳＋mono 標籤），至少 1 個帶即時數值；字級三階約 1 : 0.6 : 0.4 | 「細節程度」的最大來源；標竿片細線占比是我方 2 倍 | `breakdown` fine_ratio |
| 光 | 強調色只給「正在發生」的東西；發光只吃亮部（`--post film` bloom 門檻 0.62）；`--tone filmic` 抬黑位、壓高光 | 死黑＋硬白讀成螢幕截圖；有肩部才像被拍下來 | `breakdown` tone |
| 動態模糊 | `--samples 4 --shutter 0.5`，平均在線性光做（預設） | gamma 域平均讓亮線拖尾變暗變髒 | manifest `motion_blur.linear_light` |
| 著色器 | 雜訊雜湊用 `FOS.glsl.hash`（無 sin）；`fract(sin(…))` 禁用 | 該寫法在實體 GPU 與軟體繪圖結果不同（同一格 PSNR 15.8 dB、GPU 出現方塊雜訊） | lint DET2 |

$$\text{UIShot}: \text{UI 截圖上鏡}\to\text{HTML 重建該介面放進鏡頭平面（可動、可貼字、銳利），點陣截圖不貼}$$

## 3.6 實作補遺

### 光與字型

$$\text{FlashLight}: \text{閃光／點燈}=\text{亮部光暈層 }`globalCompositeOperation='lighter'`\text{ 疊加（只加在本來就亮的地方），約 3 幀升、8 幀衰減；暗場全幅 screen 半透明填色禁止}；\because\text{會變灰褐霧}$$
- 人臉／照片上的掃光（光帶掃過臉）**不用 `lighter`**：`lighter` 會把瞳孔、髮色等暗部每像素抬 +44～66，看起來眼睛半透明、髮際線灰帶（像鬼影）。改 `soft-light`（或先做亮度遮罩再 `screen`），而且要畫在照片**同一張畫布**上；疊在另一張透明畫布的 soft-light 不會和照片混色。`lighter` 只留給閃白與純光暈。
- DOM 文字元素預設隱藏（`.t{opacity:0}` 之類，由 render 每格設定；條件分支沒 put 的元素會以不透明殘留在 (0,0)）；Google Fonts 繁中是 unicode-range 分片，`FOS.draw.fonts()` 的樣本字須用全片實際用字（腳本字串＋字幕資料去重），否則渲染時可能閃回退字型。

### 相機與座標

- 相機手性：`M.camera` 看 +z 時 right＝世界 −x，直接 `project([x,y,0])` 會左右鏡像；平面版面／圖表用 fos-motion 1.3 的 `cam.screen(x, y, z)`（作者螢幕座標，+x 向右、+y 向下）。3D 遠景 DOM 標籤會隨景深縮到 12–16 px 並互疊：遠處標籤改 2D 固定清單同步點亮、世界內只留編號；引線標籤只標邊緣列、往物件外伸。

### canvas 文字登記與碰撞檢查

- canvas 自繪文字要登記 bbox：`FOS.draw.callout`／`textOnPath` 已自動登記；自己 `fillText` 的標籤在之後呼叫 `FOS.draw.mark(cx, text, x, y)`；meta.py 每 0.5 s 檢查 canvas 字 × 字幕條（`#sub`／`#subs`／`.sub`／`[data-fos-sub]`）／彼此碰撞與出界，lint V9 報出，字幕條請用上述選擇器之一。

### 口白片（clock＝voice）手法

- 口白先行：先合成 TTS（幕內停頓 0.3 s、換幕 1.1 s）→ 由 `word-timeline.json` 產 timeline（段落、字幕切行、詞級時間）→ 畫面 tween 以「念到某片語」的實測秒數為錨（例：`Wd(段, '片語')`），改稿只需重跑 TTS＋build。
- edge-tts 詞界是斷詞後的詞，錨點要用串接字串比對，不能逐詞相等；切點放段落間隙中點；每幕切點後 0.3 s 內要有段落標題或主體（新幕主體的 enter tween 起點設在 t0 之前 0.3–0.8 s）；`render.py stills auto` 會多取每幕 t0＋0.1 s 的 LAND 格檢查落拍空白。

### 好用手法與題材自查

$$\text{Carry}: \text{一個 3D 物件（如黃道環）貫穿多幕當交接物件；承接幕用上一幕物件的一部分開場}；\text{LoreCheck}: \text{命理／曆法題材事實另列核對清單（例：太歲對應依《淮南子》序號；不得暗示木星實際位置），QG7 前自查}；\text{數字誠實見 §3.5 數據誠實}$$

### 成片與重渲

- `--post film` 成片：render.py 現以 `--post-crf 21`、`--post-maxrate 12M` 重編，未後製版存 `work/{slug}.raw.mp4`；ffmpeg 執行緒：`render.py`／`qa.py` 接 `--threads N`，未給時用租約依設備給的 `RESGATE_THREADS`。
$$\text{ResGateQueue}: \text{stills／full／--only}\to\text{render.py 內建 resgate 租約排隊（ResourceAdmissionLaw）}；\text{多 worker 並行時 QG4 stills 可用 }`--gpu off`\text{，但它不是繞過閘的手段}$$
- 單幕修正：`render.py full <vd> --only s3[,s4] --splice [--post film]` 只重渲該幕並把幀回寫成片（有 work raw 則回寫 raw 後重跑後製）；段落已渲好、只差回寫：`render.py full <vd> --only s3 --splice-from work/{slug}.only-s3.mp4` 直接回寫（幀數不符 exit 2）；皆免全片重渲。

## 4. 片種範本

> 片種（type）清單、狀態與預設值以 `types.yaml` 為準（TypeLaw）；本節只放 explainer／hype 範本。footage-fx 見 `live-action-fx.md`；孵化中 type 見 `types/{slug}.md`（cinematic、lyric-mv）。

### explainer（16:9，說明片）
$$\text{ExplainerArc}: \text{Hook（第 1 秒就有結果或問題）}\to\text{問題}\to\text{機制（1–2 個核心概念，每幕一件事）}\to\text{證據（真實數字，查證後才用，不編）}\to\text{收束（品牌字標停留 }\geq1\text{s＋一句具體行動）}$$
- 時鐘：無口白＝plan clock，切點盡量落在配樂的小節線上（讀 `audio/bed/beats.json` 的 downbeats）。
- 適合手法：kinetic type、圖解生長（線→節點→網）、公式／程式碼逐字顯影、矩陣填充、數字滾動、前後對照分割。

### hype（9:16，卡點短片）
- 時鐘＝音樂：所有切點吸附到 `beats.json` 拍點（誤差 ≤3 幀）；鏡頭長 2–4 拍；落拍（drop）前停頓。
- 結構：hook（≤1.5s）→ build → drop（唯一一次最大衝擊）→ 蒙太奇 → outro 片尾卡（≥1s 停留）。
- 全畫面衝擊全片 ≤3，其他拍點用局部強調（字放大、邊框閃、局部位移）；drop 的內容要是**主角本身的動作**（物件衝出、穿越、展開），閃白＋速度線只是加成；只有閃白的高潮會被 QG7 判「列車沒動」。
- 第一人稱 POV：每拍一步的鏡頭上下晃（abs sin）＋半拍搖頭、近景視差 ×1.6；情緒可用 HUD 生理數值（心率）隨景點升高、片尾回落表現。
$$\text{RealPhoto}: \text{只留主角（路人去除）；開場 0.3s 內主角的臉占畫面寬一半以上，大面積黑畫面＋窄縫開場不用；身體部位特寫、性暗示文案、捏造事實、有浮水印的圖皆不用}$$
$$\text{FrameFace}: \text{人像只露出一部分的任何一幀（進場、離場、遮罩、裁切欄位）}\Rightarrow\text{看得到臉；進場改用「從臉開始」的遮罩擦出或從臉位置滑入}；\text{文字不壓腰線以下身體部位（會把視線帶過去），主字放胸口以上或頭側空白}$$（逐幀臉部律）

## 4.5 合成模板（製作聖經 v6 §3–§4；鏡頭卡 `design/shots.md`、角色卡 `design/cast.md`）

### 背景模式骨架（每幕依鏡頭卡 `bg` 選一種；BackdropByContentLaw：禁全片同一種背景）

| 模式 | 用在 | 版面骨架 | 必守 |
|---|---|---|---|
| **沙發對話**（`sofa`） | 開場、兩人對話、吐槽、承上啟下 | 固定客廳背景，**用無縫循環背景影片**（日系暖木＋窗外賽博龐克夜景；窗外雨會下會飄、霓虹窗燈閃爍、燈籠自然微閃 ±2–3%，不要太閃；一個頻道一支跨片共用，`<video loop muted>`）；主持人與AI 搭檔坐姿全身／半身（`cast.md` 姿勢組，程式 2.5D 人偶：呼吸、眨眼、說話只換嘴部局部差分、偶爾轉頭互看） ；底部字幕 | 兩人都在畫面上 → 不另放頭像；說話者 `talk`、另一人 `idle`；每 6–10 s 一次 `glance` 看對方（GlanceLaw），不一直盯鏡頭；`talk` 禁挑眉、禁換整張臉（TalkMouthLaw）；大動作才用 i2v（每片 ≤ 2 段）；`cast.md` 未定案前不進要發布的成片（SofaGateLaw） |
| **HTML 講解**（`html`） | 機制、複雜概念、清單、數字、比較 | 深色賽博龐克底（網格、霓虹細線、低對比雜訊）＋卡片／圖解／資料條＋去背小物件；1106 四步那批的卡片元素式 | 背景乾淨、主體一次一件事；小物件高 ≤ 畫面 1/4、有落點 |
| **AI 圖片**（`image`） | 講故事、講背景、歷史、隱喻場景 | 全幅生圖（S1 賽博龐克）＋2.5D 視差；疊互動元素時背景壓暗或景深模糊（亮度 ≤ 45%） | 背景太花就改 `html`；字卡放背景最空的一側 |
| **AI 短影片**（`clip`） | 關鍵幀、高潮、轉場 | WAN 2.2 i2v **1280×720 原生**生成 3–4 秒全幅（832×480 再放大＝糊）；整幕由 **LoopHoldLaw**（詳 `video-shot-template`）填滿：①首選無縫循環（WAN FLF 首格＝末格；環境動態可 xfade、對稱小動作可乒乓）→ `t mod dur`；②做不到就 `clip:hold`：播一次→末格停 1.5 s＋微推 1.2%→溶回首格 0.4 s→重播；**禁**非無縫片直接重播（跳針）、禁播完定格成起始圖；一律 `const c = FOS.loopClip(t - t0, {dur, mode, span})` 取 `c.src`／`c.zoom`／`c.back`（fos-motion ≥ 1.5） | 每片 2–4 段（故事片 ≥ 4 段，KeyClipGate）；同一幕不疊兩段；hold 一幕 ≤ 3 輪，再長就切幕 |

### 元素層（疊在任一背景上）

$$\text{SpeakerGateLaw}: \text{主持人／AI 搭檔頭像只在該角色說話時出現：}`const g = FOS.speaker(spans, t)`\text{（spans＝}`segments-timeline.json`\text{ 該 role 的 [起, 迄]，橋接 }\leq0.6\text{ s 換氣、前 0.18 s 淡入、後 0.3 s 淡出；}`g.talk`\text{ 驅動說話輕跳），}`el.style.opacity = g.alpha`\text{；常駐右下角禁；fos-motion }\geq1.4$$
$$\text{NameCardLaw}: \text{角色第一次出場，介紹卡貼在該角色頭頂上方（頭像或全身的 bbox 上緣 }-12\text{ px，水平置中）；文字取 }`cast.md`\text{「介紹卡」欄，格式「角色 · 名字」（}`AI 寵物 · UU`\text{），名字只出現一次、不寫物種；程式自動拼接名字或英文角色禁}$$
$$\text{CastPathLaw}: \text{頭像、全身、表情圖讀 }`design/cast.md`\text{ 的路徑（AI 搭檔新造型審過後只改 }`creator-profile.md`\;`cast`\text{），}`comp/index.html`\text{ 不寫死檔名}$$
- 頭像大小：小圓框 1080p 直徑 180–220 px，左右看哪邊空；兩人同時說話（搶話）時兩個都出現，不重疊。**AvatarFramingLaw**：圓框大小不變、取景放大——臉高約圓框直徑 40–50%，頭頂髮型完整入框（髮頂距框上緣 ≥ 8%），可帶到肩膀；用 `cast.md` 頭像原圖重裁，不是把圓框變大；**圓框內要填滿照片、不留底色邊**——原圖不夠大就縮小取景半徑，不補底色。
- 片尾段（OutroCardLaw）：幕表 `bg: outro` 不渲染（留黑佔位），由 `video-endcard-template` 的 `render_outro.py`＋`splice_outro.py` 接上；`next`／`sig` 簽名幕元素棄用。舊式簽名段如下僅供未改版舊片參考：
- 簽名段：主持人照片＋AI 搭檔同框可放大到半身（不大於畫面高的一半）；照片取 `cast.md`「簽名照」欄（生活照，例：旅遊手指鳥那張），**不用頭像頭貼**；標語取 `creator-profile.md` 頻道「簽名」欄，不在單片自改。片尾卡（簽名照＋AI 搭檔噴金幣／紙鈔＋標語＋音效）由 `video-endcard-template` 渲染（`render_endcard.py`；個人素材與座標在 creator-profile「片尾卡」段）。

### 其他片種骨架（沿用 v5）

| 模板 | 用在 | 版面骨架 | 必守 |
|---|---|---|---|
| **史詩故事**（`epic-story`） | 故事片（cinematic） | `image` 為主、關鍵幀 `clip`（`types/cinematic.md` 八階段）；字卡片名；字幕置底 | 場景 S1／S2＋`cast.md` 一片一套穿搭；動靜 50：50；結尾一個畫面 |
| **造型 hype**（`look-hype`） | 造型短片（9:16） | 本人 T4 照全幅、臉先入鏡；字卡 ≤ 12 字置胸口以上；卡點切 | 逐幀臉部律；不做身體部位特寫；無旁白或內心話 1–3 句 |
| **照片蒙太奇**（`photo-montage`） | 生活記事（16:9 或 9:16） | 照片三層視差＋拆層移動；地點／年份小字；快速拼貼段卡點 | 照片幕不得只有 Ken Burns＋疊字；不放本名 |

- 每種背景模式第一次照 v6 實作時，把 `comp/index.html` 對應段落另存 `video-create/references/compose-templates/{sofa,html,image,clip}.html` 供後續複製。

## 5. 工作循環（QG4 自審，最多 3 輪）

```
new.py → （照片）depth_layers.py／split_object.py →（有參考片）film_metrics.py breakdown 參考片 → 寫 comp/index.html → meta.py → lint.py（QG3，error 必修）→ render.py stills auto（看 qa/contact-stills.jpg）
→ 自審清單：版面姿態數、焦點、安全區、字級、配色、是否有 AI 味 → 修 → 重來（≤3 輪）
→ video-soundtrack mix（cue-sheet → mix.wav）→ render.py full --audio → qa.py（QG5）→ film_metrics.py carry（量交接與落拍，不擋）→ qg6 → 獨立終檢 QG7 → disclosure.py
```

看接觸印樣時用「使用者會不會截圖分享這一格」當標準，不是「有沒有東西在畫面上」。
