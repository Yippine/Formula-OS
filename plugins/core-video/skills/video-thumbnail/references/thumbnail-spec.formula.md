---
persona: fos
---

# 封面規格與頻道風格（video-thumbnail SSOT，v2）

## §1 業界要素 → 可機械檢查的規格

| 要素 | 依據（業界共識） | 本規格（`thumb.py gate`） |
|---|---|---|
| 人臉＋明確情緒 | 熱門片多含人像、可見情緒（Buffer 引 2020 熱門片分析：72% 含人；vidIQ 500 部爆款 69%） | 主持人高度 ≥ 60% 畫面；表情檔名須對應封面字情緒 |
| 大字、極少字 | 3–5 字以內（vidIQ、Toptal）；短語勝整句 | ≤ 8 個中文字、≤ 2 行；字高 ≥ 100 px（14% H，手機 168×94 時 ≥ 13 px） |
| 高對比 | 互斥色勝相近色（vidIQ、Snappa）；高對比被視為更專業 | 字色 vs 字框底 WCAG 對比 ≥ 4.5；粗描邊（≥ 字高 1/14）＋投影，或強調行色塊底 |
| 構圖／留白 | 三分法；主體一側、字一側，不重疊；臉約占 1/4–1/3 | 4 版型（§3）依 seed 變化；字框自動避開主持人頭肩；字不得壓臉／UU |
| 避開 UI 遮擋 | 右下角是時長標籤 | 字與道具禁入右下 300×110 px |
| 與標題互補 | 封面＋標題講同一件事的兩半 | 封面字不得是標題的連續子字串 |
| 一致×變化 | 單一模板會單調；少數版型家族＋固定字體配色、每支換主體（Pixelixe、Pixflow、Rizzle） | 頻道配色／字體／角色固定（§2）；版型、大小位置、強調樣式、場景依 seed 變（§3） |
| 背景讓位 | 背景糊化或降飽和讓主體跳出；互補色對比（1of10、Snappa、Photoroom） | 主題場景景深＋提彩＋字側遮罩＋互補背光（§4）；閘：字底 σ ≤ 30、搶戲比 ≤ 0.8、背景清晰度 ≥ 2.5、背景色彩度 ≥ 28、背景亮度 ≥ 40 |
| 亮度 | 太暗／過曝在首頁會沉 | 平均亮度 40–200 |

來源：vidIQ〈YouTube Thumbnail Design Tips 2026〉、Buffer〈How to Create Scroll-stopping YouTube Thumbnails〉、Toptal〈thumbnail-for-youtube-guide〉、1of10、Snappa、Photoroom、Pixelixe、YouTube Blog〈Thumbnails: Your video's billboard〉。多為創作者／廠商經驗談，非同儕審查；閾值為本頻道工程化取值，靠 YouTube Studio「測試與比較」A/B 迭代。

$$\text{英文主字}:\;\text{主標英文 }3\text{–}5\text{ 詞、}\le2\text{ 行；詞數超出只進 }`warnings`\text{ 不擋，不套「≤ 8 中文字」}；\;\text{BgBlur}:\;\mathrm{Var}(\text{Laplacian}(bg\setminus\{\text{字},\text{人},UU,\text{道具}\}))_{640×360}<`LAP_VAR_MIN`(40)\to\text{FAIL}\;(\text{§5 BgSharpLaw；草圖無場景不適用})$$

## §2 頻道風格（不變的骨架）

$$\text{頻道風格只管配色字體，不決定誰上封面（誰上封面＝§7 CastOnCoverLaw）}$$
$$\text{AI 大腦·教學}=\{\text{Noto Sans CJK Black 白字＋圍巾黃}(255,199,44)\text{ 強調},\;\text{青色 rim}(120,220,255),\;\text{補彩 青→洋紅}\}$$
$$\text{心靈科學·教學}=\{\text{Noto Serif CJK Black 米白字＋暖金}(245,199,107)\text{ 強調},\;\text{金色光暈},\;\text{補彩 紫→金}\}$$
$$\text{故事片（兩頻道）}=\{\text{劇照背景滿版},\;\text{襯線大字},\;\text{補彩 暖橘↔冷藍}\}$$
$$\text{氛圍}:\;\text{AI 大腦}=\text{霓虹繽紛底＋黃字（鬧騰教室）}；\;\text{心靈科學}=\text{紫金光＋襯線金字（靜心講堂）}；\;\text{人物表情跟封面字情緒，人物本身依 §7}$$
$$\text{表情}:\;\text{問句／反常識}\to smug,surprised,shocked；\;\text{方法／步驟}\to point,explain；\;\text{情感／故事}\to serious,think,smile；\;\text{主持人與 UU 同上封面（兩者皆有出場證據）時表情反差（主持人得意}\to UU\text{ 驚嚇）}$$
$$\text{角色素材正本}=`~/.ai-core/config/creator-assets/cast/room-v5.json`\text{ 的 host／pet dir（換造型只改那裡）}；\;\text{素材約 450 px 高}\xrightarrow{1.6\times}\text{補銳利；高解析表情組為後續升級項}$$

## §3 版型（同原則下的變化；seed＝sha1(標題)[:8]，thumb.json 可指定 `layout`／`seed`）

| 版型 | 字 | 主持人 | UU | 道具 |
|---|---|---|---|---|
| `classic` | 左上 ≤ 2 行 | 右 cx 0.73–0.78，高 1.02–1.12H | 左下 0.32–0.40H | 字與人之間下方 |
| `mirror` | 右上 ≤ 2 行 | 左 cx 0.24–0.28，翻轉讓視線朝字 | 字下中間 0.32–0.40H | 右下（避開時間戳） |
| `costar` | 左上 | 右 cx 0.75–0.79 | 左下 0.52–0.60H，下半身出框 | 無 |
| `banner` | 頂部一列置中 | 中右 cx 0.60–0.68，頭頂接在字下 | 左下 0.40–0.46H | 有 UU 放人右，無則左下 |

$$\text{版型選擇（依實際上封面的角色，非頻道）}:\;\text{封面無 UU}\to\{classic,mirror,banner\}；\;\text{封面有 UU（§7 有證據）}\to\text{四選一}；\;`hl_style`\in\{`color`(\text{強調行換色}),`box`(\text{色塊底＋深字})\}\text{，seed 約 4 成 box}；\;\text{骨架（字體、配色、描邊）不變，位置、大小、場景每支不同}$$

## §4 背景讓位（該片自己的 AI 圖，繽紛但不搶戲）

$$\text{Bg}=\text{場景}_{\text{色彩度前二}|spec}\xrightarrow{\text{軟圖取景}}\xrightarrow{(far\,糊10,\;mid\,糊3,\;單層糊5)\times k(\text{細節度})}\xrightarrow{飽和\times1.55}\xrightarrow{色調10\%}\xrightarrow{\text{補彩}}\xrightarrow{\text{字側遮罩}}\xrightarrow{\text{暗角}}\xrightarrow{\text{字底讓位}(\sigma\le22.5)}\xrightarrow{\text{互補背光}}\oplus\text{道具}$$
$$\text{場景}=`v{N}/comp/img/*.jpg`\;(\text{排除 sofa 與 }`-far`)；\;`-far.jpg`+`-mid.png`\to\text{做景深}；\;\text{道具}=\text{同目錄去背 png（排除 }`-mid`/`-near`\text{）：放不下}\to\text{先縮小}\to\text{再左右挪}\to\text{仍放不下就不放}$$
$$\text{糊化量自適應}:\;\text{AI 場景圖自帶淺景深，細節度 }d=\text{原圖（1280×720）平均邊緣能量，實測 2.8–8、銳利圖約 17}；\;k=\mathrm{clip}\!\left(\tfrac{d-6}{16-6},0,1\right)：d\le6\to\text{不再疊糊},\;d\ge16\to\text{全量}；\;k<1\to\text{「軟圖取景」試左右翻轉×9 個取景位置，把清楚主體擺進版型留白區（不被主持人欄／字區蓋掉）}$$
$$\text{閘}:\;\text{成品背景清晰度（扣字／人／UU／道具框，320×180 邊緣能量）}\ge2.5\;(\text{草圖漸層底不適用})$$
$$\text{補彩}=\text{頻道雙色對角漸層 screen 疊上，逐段加到背景色彩度}≥ 48,\;\text{亮度 }≥ 62\;(\text{最多 }44%)；\;\text{背光}:\;\text{冷色背景}\to\text{暖光（強調色）},\;\text{暖色背景}\to\text{頻道光}$$

## §5 背景不糊＋主題元件（BgSharpLaw／BgPropsLaw）

$$\text{BgSharp}=\sigma^2_{Lap}\big(bg\setminus\{\text{字},\text{人},UU,\text{道具}\}\big)_{640\times360}\ge40；\quad\text{BgProps}=2\le|bg\_props|\le4\;\wedge\;\forall p_{box}:\;vis(p)\ge50\%；\quad\text{NativeRes}=bg\_image\ge1280{\times}720\;(\text{只縮不放})；\quad\text{FullBleed}=\forall e\in\{\text{四邊}\}:\neg(w_{\text{黑邊}}(e)\ge8px\wedge\Delta L_{\text{交界}}\ge12)\;(`edge\_bars`，\text{不分閘世代})$$

- **BgSharpLaw**：有場景背景（`meta.bg` 非空）時 Laplacian 變異數 < 40 ＝ FAIL（∵ 淺景深場景圖唯一清楚的主體會被「軟圖取景」翻到人後面、再被字側遮罩＋暗角壓暗；只提醒不擋就照樣上架；校準與實案見 cases.ndjson）。
- **BgPropsLaw**：`thumb.json` 的 `bg_props` 宣告 2–4 個「一眼看得出本片主題」的背景元件（太少＝單調、太多＝雜亂搶戲）；元件寫成 `{"name","box"}` 時，閘算該框扣掉字／人／UU／道具框後的露出比，< 50% ＝ FAIL（元件在但被擋住＝等於沒有）。元件數是人工宣告、機器只驗數量與遮擋，**宣告須與 Read 圖檔目視一致**。
- **專用背景圖（`bg_image`）**：片中場景圖過不了就重生——`image-create` 本機 ComfyUI（Z-Image，無字意象），提示詞寫明「全景深、無散景」與元件位置；元件擺進版型留白區（mirror＝字右側與右下、classic＝左下……）。存 `publish/thumb.bg-clean.png`（無字無人，中英文封面共用），`bg_image` 指它。合成時原樣使用：不糊、不翻轉、不提彩；字側遮罩峰值降為 18%、暗角 22%（背景已為字留白，免把元件壓暗）；未明寫 `obj` 就不再疊去背道具。原生解析 < 1280×720 直接拒絕（禁放大來源）。
- **直式元件組接法**：直接生 16:9 時元件會散到字後面；改生直式 768×1152 的緊湊元件組（右側機械手臂握扳手＋齒輪、下方終端機＋鍵盤），等比縮到高 720 貼右側，左側以牆面／桌面逐列色＋同量顆粒延伸（反正在主持人後面）。
- **豐富非繽紛（RichNotGaudyLaw）**：多色拼貼牆（色彩度約 90）過度繽紛，約 60 才是對的量級。專用背景要**豐富**＝主題元件多、細節密、沿四周畫框式分布（左上、頂邊、右上、右側、底邊各有主題物件）、全畫面都有東西、背景清晰不糊；但**色彩克制**＝主色 2～3 個、同色系深淺層次，禁多色拼貼牆／彩虹色塊（不得 ≥ 5 個互不相鄰色相）。版型字區仍放一塊深色素面板（如深靛黑板，提示詞寫明「upper center-right large empty deep navy rounded panel」），白／黃字對比自然 ≥ 4.5、字底 σ 不必再糊。驗收：背景色彩度落 28–75（`COLOR_MAX`＝75，超過只進 `warnings`、不 fail）；`bg_props` 可用字串宣告被人框蓋住、但目視露得出的左側元件。
- **專用背景字底只壓暗不糊**：`bg_image` 時 `text_pad` 逐行（與閘同口徑）量 σ，超過 `BUSY_MAX` 才壓暗、**不做高斯糊**；舊做法以字聯集框＋羽化 36px 糊化，會把面板外框與周邊元件糊成一圈光暈（看起來又糊了）。
- **閘世代（`gate_v`）**：`make` 產出的 meta 寫 `gate_v: 3`；`gate_v ≥ 2` 才對 BgSharp／BgProps 判 FAIL、`≥ 3` 才對 BgMono 判 FAIL。舊封面（meta 無 `gate_v`）一律降為 `warnings`，並在 `check` 輸出的 `pending` 列「待重生背景」／「待補 bg_props」，`pass` 不受影響——不擋既有排程片上架；已公開片凍結不動，其餘在下次 `make` 時自動納管（屆時須補 `bg_props`，糊的同輪重生背景）。

## §6 CoverGate／CoverSubmitGate：送審前必過

$$\text{CoverGate}=\underbrace{\text{長片}\Rightarrow\{zh\text{-}TW,zh\text{-}CN,en\}\subseteq\text{covers}}_{\text{三語齊備}}\;\wedge\;\underbrace{\tfrac{|\{cell:\ \max_c\sigma_c(cell)<\text{HOLLOW\_CELL\_STD}\}|}{16\times9}\le\text{HOLLOW\_RATIO\_MAX}}_{\text{背景不空洞}}\;；\;\text{published}\Rightarrow\text{僅 WARN（PublishedFreezeLaw 凍結不改）}$$

- **三語檔名**：本機 `publish/thumb.final.{zh-TW|zh-CN|en}.v{N}.jpg`（NamingLaw，各語取最高版）；Drive 審核子目錄＝`封面-英文（主）`／`封面-繁中`／`封面-簡中`（drive-upload ReviewFolderLaw）。頻道＝`videos/{channel}/resources/{slug}` 的 `{channel}`（無此結構才讀 spec／yt.json 的 channel）。缺任一版 → FAIL，訊息列缺哪版。**所有頻道的長片都要**（英文為主、繁中簡中為輔）；短片（slug 含 `short`／`micro`）與實驗頻道不要求。英文版的字須以英文為主、中文版須有中文（`lang_fails`）。
- **背景空洞**：整張 1280×720 切 16×9＝80×80 格，格內 RGB 各通道標準差取最大 < `HOLLOW_CELL_STD=8.0` 即近單色格；占比 > `HOLLOW_RATIO_MAX=0.20` 即空洞（舊世代「太空」封面：暗底大片單色）。理由與校準：JPEG 雜訊約 1–3、平滑景深漸層 4–7、有物件紋理 >10，故 8 切在「平滑」與「有內容」之間；59 張實片占比 0.01–0.26，細節足者 <0.15、暗底空白世代 0.21–0.26，0.20 落在其間。字與人本身高變異，不需扣框；只量不改圖。
- **公開狀態**：`is_published`＝`videos-contract/scripts/publish_freeze.py` 的 frozen（已公開）；排程中、未上 YouTube、找不到帳本一律視為未公開（從嚴）→ FAIL；已公開片只印 WARN。
- **入口**：`thumb.py cover SLUG`＝CoverGate＋三張各過單張規格閘（舊規格封面的「僅提醒」在長片送審一律擋）；`video-audit` `audit_all.py` 的 Cover 閘（渲後才判，渲前預檢略過）呼叫之。`thumb.py check`（未指定 `--file`）併入 CoverGate。

$$\text{CoverSubmitGate}=\underbrace{\texttt{thumb.py cover}}_{\text{程式能判的}}\wedge\underbrace{\forall k\in\texttt{EYES\_ITEMS}:\;ok_k\wedge note_k\ge6\text{ 字}\wedge note\text{ 互異}\wedge sha256(covers)=\text{紀錄}}_{\text{目視清單 }\texttt{publish/thumb.eyes.json}}；\;\text{未過}\Rightarrow\neg\text{進「2 - 待審核」}$$

- **流程**：`thumb.py eyes SLUG` 產生清單 → 逐張開圖（含 168×94 縮圖）→ 每條填 `ok` 與看到什麼 → `thumb.py submit SLUG` exit 0。封面換過，紀錄自動失效。
- **清單正本**＝`thumb.py` `EYES_ITEMS`（7 條，使用者歷次意見，各附 turn）；使用者再提新意見：程式能判的加進閘，不能判的加一條。
- **擋的位置**（都呼叫 `videos-contract/scripts/cover_submit.py`）：`drive_gate.py`（上傳前，原因碼 `cover-fail`）、`video_slate.py mark --to in_review`（`--force` 不可越過）、`stage --to ready`。半成品 `--wip`、短片、實驗片、已公開片不擋。

## §7 CastOnCoverLaw：誰有出場誰有說話，才上封面

$$\text{CastOnCover}:\;\forall c\in\text{cover}=\{host,\;pet_{\,\text{有寫才放}}\}\;(\text{素材名或目錄 }uu\text{-}*\Rightarrow pet):\;c\in\text{Cast}\neq\varnothing,\;\text{否則 FAIL}；\;\neg(\text{頻道}\to\text{角色})$$
$$\text{Cast}=\underbrace{\{ROLE(seg.role)\mid seg\in\text{配音分段（segments-timeline／narration／script，片目錄＋最新 }v\{N\}），seg.text\neq\varnothing\}}_{host|narrator|main\to host;\;ai|uu|pet\to pet}\cup\underbrace{\texttt{publish/cast.json}\;\{"cast":[\{"role","evidence"\}]\}}_{\text{只出場不說話或推不出；缺 evidence＝FAIL；片尾品牌卡不算}}$$
$$\text{閘位}:\;make／layouts\xrightarrow{FAIL}\text{不出圖（不頂掉舊 final）}；\;check\xrightarrow{FAIL}\text{一律擋（含 }--file）；\;cover\,(\text{audit})=\begin{cases}FAIL&\text{未公開}\\WARN&\text{已公開（凍結只列不改）}\end{cases}$$
