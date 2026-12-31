---
persona: fos
---

# MotionGrammar（動態圖解風細則；MG）

> 消費方：`motion-explainer-style` R2–R7、`scripts/motion_board_check.py`、video-create Step 0.8／S7 撰寫者、QG7 終檢子代理。業界依據與出處見 `industry-research.md`。引擎底線（緩動曲線清單、速度檔、相機抖動上限、轉場 vector law、DOM／Canvas 協定）以 `video-create/references/compose-guide.md` §1–§3.5 為準，本檔不重述，只定 blog 講解片選哪個、為什麼、怎麼判。

## §1 WorldMap（全片＝一張世界）

$$\text{World}=\{\text{region}_1..\text{region}_k\}\subset\mathbb{R}^2\;(\text{或}\;\mathbb{R}^3)；\;k\geq\text{段數}；\;\text{adj}(r_i,r_j)\iff\text{邏輯上前後或從屬}；\;\text{鏡頭}=\text{世界裡的一台相機}$$

| 規則 | 做法 | 判 |
|---|---|---|
| 一段一區 | 每個旁白段落住在世界的一塊區域；下一段＝相機旅行到鄰區（travel），不換頁 | B8 |
| 定場（OpeningMapLaw） | 第 1 鏡＝地圖定場鏡：`region: all`＋`act: map：…`，開場 ≤ 8 s 內把全貌地圖畫出來、每區 `label` 標名依序亮起（觀眾真的看到「我們在一張大圖上、共有哪幾區」）；第 2 鏡 `cam` dive／push、`in` zoom-through／travel 穿進第 1 段的區域開講。只寫 `region: all` 卻演別的東西（疊稿紙）不算定場 | B8 |
| 拉遠收尾 | 最後 3 鏡內有一鏡 `region: all`：相機拉到全貌，每區的記憶錨依序亮起（＝回顧，loci review） | B8 |
| 鄰接即邏輯 | 從屬關係畫成「在裡面」（dive 進入），因果畫成「下游」（follow 資料流），對比畫成「左右兩區」 | QG7 |
| 錨 | `## Anchors` 每段一個記憶錨：一個具體、可一筆畫出的物件（漏斗、名牌、門閘、圓環），不是一句話 | B11 |

> 為什麼是地圖：好動觀眾不會從頭看到尾，只會隨機瞄；每一瞄都看到「同一個世界的某一區」，位置本身就是記憶的索引。換頁式投影片每頁獨立，瞄到哪頁都無法定位。

## §2 CameraGrammar（運鏡語彙＝語意）

| cam | 語意 | 何時用 | 上限 |
|---|---|---|---|
| `push` | 聚焦細節 | 從整體挑一個部件講 | 每次 ≤ 1.6× 推近 |
| `pull` | 看脈絡、揭示尺度 | 講完部件回整體；WOW 尺度揭示 | — |
| `pan`／`truck` | 同層下一個 | 並列項目逐一點名 | 平移 ≤ 1 畫面寬／2 s（快）；一般 ≤ 1 寬／4 s |
| `dive` | 穿進內部（抽象層往下） | 「它裡面是……」、從系統到單一技能 | 穿過物件表面時接 zoom-through 轉場 |
| `rise` | 升到上一層 | 從細節回到原則、從單窗到中心端 | — |
| `orbit` | 展示立體結構 | 堆疊層、環、多窗陣列；物件本身是 3D 才用 | 繞 ≤ 30°／鏡 |
| `follow` | 跟著資料流 | 交辦→拆分→回報、請求→閘→結果 | 相機速度＝流速 |
| `hold` | 靜拍 | WOW 前後、金句、數字落定 | ≤ 20% 鏡數；仍需 ≥ 1 個微動（呼吸、標註出現） |

- 一次只動一個維度；不連續反向大動；起停皆緩動（compose-guide CamEnergyLaw）。
- 運鏡幅度跟資訊量走：新概念登場用大動（travel／dive），同概念補充用小動（push 1.1×）。

## §3 TransitionGrammar（轉場＝物件恆存）

| in | 做法 | 連續類 |
|---|---|---|
| `morph` | 上一鏡主角物件直接變形成下一鏡主角（文字→公式、清單→節點、500 個點→一條曲線） | ✓ |
| `match` | 形狀／位置／運動方向相同的兩物對位切換（圓環→時鐘、門→閘） | ✓ |
| `travel` | 相機在世界地圖上移到鄰區，前後兩區同畫面出現過 | ✓ |
| `zoom-through` | 推進穿過物件（卡片、視窗、門）到它的內部世界 | ✓ |
| `wipe-obj` | 由主角物件本身擦過畫面帶出下一鏡（資料流掃過、門閘落下） | ✓ |
| `cut` | 硬切；只給「驚」或段落大轉折，`why` 欄必填 | ✗ |
| `fade` | 溶接；限片尾一次 | ✗ |

$$\text{連續率}=\frac{|\{s:\text{in}(s)\in\text{連續類}\}|}{n-1}\geq0.70；\;\text{cut}\leq\max(3,\lceil n/10\rceil)；\;\text{fade}\leq1$$

- 第 1 鏡的 `in` 寫 `open`（不計入）。
- 交接格：上一鏡最後一格的主角形狀／位置＝下一鏡第一格起點（compose-guide §3.5 交接）；`film_metrics.py carry` 量。

## §4 ShotComposition（鏡構成與縱深）

| 規則 | 判準 |
|---|---|
| 一鏡一概念 | `concept` 一句（≤ 8 英文詞或 ≤ 16 中文字），講不成一句＝拆鏡 |
| 主角物件 | `hero` 必填；觀眾眼睛第一個落點；其餘元素壓暗至 ≤ 60% 亮度 |
| 同時移動 | 主 1＋副 ≤ 2；其餘靜止或只做背景層呼吸 |
| 三層縱深 | 背景（網格、遠景粒子，線寬 ∝ 1/z）／中景主角／前景（標註、近鏡粒子）；相機動時三層異速＝視差 |
| 3D 時機 | 只給結構本身立體者：層（layers）、堆疊、圓環循環、多窗陣列；平面概念用 2.5D 卡片傾斜即可 |
| 鏡長 | 3–15 s；> 15 s 必拆，或在同鏡內以 `beats` 撐住節拍 |

## §5 Impact（數據與 WOW）

**數據＝物件**

| 數字型 | 畫法 |
|---|---|
| A → B（226 → 513） | 兩堆同單位方塊，B 堆從 A 堆長出；計數器 0 → 真值（`Math.min(1,p)` 不過衝） |
| 比率（0.16×、−15%） | 兩物並排，大的縮成小的，縮放比＝真值；口徑標籤英上中下 |
| 大數（上萬、成千上萬） | 先秀 1 個，相機 pull 揭示成千個（WOW 候選） |
| 日計（102 窗） | 窗格逐一開，最後一格落定時計數器停在 102 |

- `## Shots` 若 `beats` 含數字事件，`number` 欄寫 `真值@口徑`（例 `513@skills`），B9 查格式。

**WOW**

$$\forall\,\text{段}:|\text{WOW}|=1；\;\text{WOW 前一鏡 beats 末事件到 WOW 起點}\geq0.5s（\text{靜}）；\;\text{WOW 後}\geq0.8s\text{ 停留}；\;\text{全畫面衝擊（閃白、震動、RGB split）全片}\leq3$$

- 好 WOW：尺度揭示（pull 到成千節點）、爆開（一張卡爆成 513 張）、收合（雜亂收成一條公式）、穿越（zoom-through 進入大腦）、對撞後被閘擋下（火花＋門閘落下）。
- 壞 WOW：無意義的光暈、粒子雨、鏡頭狂轉——不承載概念的特效都不算 WOW。

## §6 Legibility（可讀性與雙語）

| 項 | 底線 |
|---|---|
| 字幕 | 英上中下、同字級；單語一行（BilingualLayoutLaw SingleLineLaw）；字幕帶＝畫面下 20%，UI 不進入 |
| UI 字 | 英主（大、上、亮）中輔（0.6× 字級、下、淡）；擠的時候刪中文（teach-ui-catalog §14 UiLangLaw）；只在必要處加中文：標題卡、數字口徑、易混名詞 |
| 長度 | 單一標籤 英 ≤ 7 詞／中 ≤ 12 字（`text_en`／`text_zh` 欄，B7） |
| 停留 | ≥ max(1.5 s, 英文詞數 / 3 + 0.5 s) |
| 字級 | 16:9：內文 ≥ 28 px、標題 ≥ 72 px（compose-guide） |
| 對比 | 文字對背景 ≥ 4.5 : 1 |
| 閃爍 | ≤ 3 Hz（光敏安全） |
| 代號 | 不露內部代號、卡號、檔名中的日期碼（teach-ui-catalog §14 InternalCodeLaw） |

**文章圖活化（FigureAlive）**：`## Figures` 列文章每張圖對到哪一鏡（`fig` 欄）；那一鏡以逐步長出（build／write-on）呈現，終格構圖、色票與文章圖一致，讀者在文章看到同一張圖會認出來（B10）。

## §8 Specimen（具象實物；R3 ShowTheThingLaw）

$$\text{產物名詞}\in\texttt{ARTIFACTS}\Rightarrow\texttt{specimen}=\text{「來源：摘錄要點」}；\;\text{轉換類}\Rightarrow\text{摘錄要點}=\text{before 實物}\to\text{after 實物}；\;\text{數字}\prec\text{實物}$$

| 規則 | 做法 | 判 |
|---|---|---|
| 秀實物 | 講到會議紀錄就秀 3–5 行像真的會議紀錄（誰說了什麼、決議）；講到公式就秀那一行公式；講到 skill 就秀名牌與它的說明兩行；講到程式就秀擋下它的那三行程式 | B13 |
| 來源 | repo 相對路徑（真實摘錄，例 `.claude/skills/x/SKILL.md`）或「代表性虛構」（自寫但要像真的）；不用真實會議內容、公司資料、人名、金鑰（SecretHygiene；金鑰用遮罩假值 `sk-******`） | B13 |
| 轉換 | A 變 B（逐字稿→公式、提示詞→技能、名牌正面→說明書背面）：A 的實際幾行先停留可讀 → 變形演出（morph／compress／pour）→ B 的實際內容落定；字數、倍率緊接著以大字、計數器演出（數字會說話，實物讓數字可信：兩者並重，數字不縮小） | B13＋QG7 |
| 停留 | 摘錄每行停留 ≥ LegibleLaw 讀完時間（§6）；行數多就只放關鍵 3–5 行、其餘模糊成紙張紋理 | QG7 |
| 特效服務內容 | 縮放、光束、粒子只用來把眼睛帶到那幾行字，不蓋住、不搶讀 | QG7 |

> 為什麼：只演「一堆字變少」觀眾看到的是動畫，不是 FOS；看到這三行會議紀錄變成這一行公式，觀眾才懂公式是什麼、為什麼厲害。

## §9 Sound（聲音設計；R5 SoundLaw）

| 層 | 做法 | 判 |
|---|---|---|
| bed（`bgm`） | 全片一條背景音樂墊底：`video-soundtrack` 選曲（explainer 90–110 BPM、低調 pad／鋼琴／輕電子，無人聲、無搶耳主旋律），人聲時段 ducking 讓人聲高 12–14 dB（QG6 A3）；motion-board frontmatter `bgm` 填 `auto（選曲原則）` 或曲庫 id；`off`＝B14 FAIL | B14 |
| 轉場／運鏡 | `whoosh`（travel、dive、zoom-through、pan）；短促、跟相機速度同步 | B14 |
| act 演出 | 疊紙／翻紙 `paper`、標籤長出 `pop`、卡合／印章 `click`／`thud`、門鈴 `bell`、亮起 `chime`、蓄勢 `riser`／`swell` | B14 |
| WOW | 必含衝擊類 `impact`／`hit`／`boom`／`drop`（或 `riser`→ 衝擊）；前靜拍＝音效也靜 | B14 |
| 計數器 | 必含 `tick`／`click`（滾動時逐格 tick、落定一聲） | B14 |
| 寫法 | `sfx` 欄逗號分隔，可加 `@秒` 標落點（`whoosh@6.0,tick@8.5`）；語彙 SSOT＝`motion_board_check.py` `SFX`，對應 `video-soundtrack` mix 的 cue kind；`paper` 等庫內缺者 mix 記 unmatched → Assets 階段補入曲庫或 `sfx_synth.py` 合成保底 | B14 |
| hold 鏡 | 非 WOW、無數字的 hold 可只靠 bed（不強制 sfx） | B14 |

## §7 反例（出現就改）

| 反例 | 為何不行 | 改法 |
|---|---|---|
| 投影片換頁（每鏡新背景、新版面） | 觀眾每次換頁都要重新定位，好動者直接放棄 | 同一世界 travel |
| 字卡念稿（畫面就是旁白文字） | 重複通道（Mayer redundancy），眼睛讀字就沒在看圖 | 字只留標籤，概念畫成物件 |
| 滿片特效、每鏡都爆 | WOW 失去稀有性＝噪音 | 每段一次 |
| 相機一直飄 | 沒語意的動＝暈 | hold 靜拍＋語意運鏡 |
| 數字跳出就停 | 看不出大小 | 畫成量、滾動、並排 |
| 縮圖重用前面的大圖 | 小格放不下字＝空殼 | 整幕重放並換高亮 |
| bounce／elastic 緩動 | 卡通感、廉價 | `spring` ζ 0.6–0.85 或 `power3.out` |
| 主持人頭像角落常駐 | 分走視線，本片是畫外音 | 不放 |
| 只演「幾個字變幾個字」 | 觀眾不知道會議紀錄、公式實際長怎樣，華麗也看不懂 | 先秀 before 實物、再變成 after 實物，接著用大字數字收尾（§8） |
| 開場 `region: all` 卻演別的 | 觀眾沒看到地圖，後面的 travel 沒有座標 | 第 1 鏡畫全貌＋區名，第 2 鏡穿進第 1 區（§1） |
| 無聲動畫、只有人聲 | 運鏡轉場沒有聲音顯得空 | bed＋每個轉場／演出／WOW／計數器配音效（§9） |
