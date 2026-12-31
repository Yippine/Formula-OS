---
name: epic-style
description: "大片風格（又稱拍大片風／大片風；好萊塢級史詩鉅作，非古代題材）：能量鏈、四層對比衝突、名場面閘、技法只當載具、主旨不說破卻非傳達不可；迭代只在大片軸突破。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, ../styles-contract/references/five-elements.formula.md]
related: [story-style, teach-style, style-audit, agent-role-epic-director, agent-role-attraction-law, video-script-template, video-shot-template, video-create, video-soundtrack]
type: style
media: [video, image]
context-cost: light
iteration: eternal
scope: tool
persona: fos
---

# epic-style（大片風格｜拍大片風）
## 定義

$$\text{Epic}\equiv\underbrace{\text{好萊塢級大片／史詩鉅作}}_{\text{場面震撼·磅礡·熱血·帶感}}\wedge\underbrace{\forall\,\text{鏡}:\text{名場面}}_{\text{每一格都是經典橋段、記得住}}；\;\text{Epic}\neq\text{歷史／古代題材}（\text{古典能流傳是因為達到這個標準，不是因為古}）$$

- **終點**：觀眾得到的是感受直接帶來的震撼與衝擊，不是「這樣拍比較好看」的欣賞；最強的那一格會勾出觀眾平時不說、埋很深的那段經歷，一看到就淚崩、刻骨銘心；看完還想認識創作者。
- **主角看得懂**：觀眾三秒內知道主角是誰（人、獸、城、器物皆可）、他要什麼；看不懂的抽象物撐不起能量鏈。
- 五元素順序與故事欄 SSOT＝`styles-contract/references/five-elements.formula.md`；本 skill 只放大片專屬深化條文。條文出處、正反例片與標竿片登記在 `resources/ledgers/cases.ndjson`。

### Scope

| 項 | 值 |
|---|---|
| 頻道 | 不限；故事頻道經 `story-style` 預設帶入 |
| 片種 | 主風格：`procedural`（零素材程式大片，DefaultBind）、預告／形象片；base：`cinematic`、`picturebook`（經 story-style）；參考：`explainer`、`lecture`（只借 Lend） |
| 教學載入 | 心靈科學教學片、故事＋教學混合片由 `teach-style` 經 `styles-contract/scripts/style_bind.py` 加載 Craft 子集（motion、cold-open、key-ai-clip）；名場面閘不適用 |
| 媒介 | video（講稿、幕表、鏡頭卡、轉場）＋ image（海報級構圖、光源、尺度） |

## 規則：法則

$$R_1\;\text{EnergyLaw}:\text{能量}\to\text{情節}\to\text{感受}\to\text{思想（主旨）}；\;\text{能量充滿每個角色、每段劇情、每一鏡}，\text{強到自然帶出情節、感受與思想}；\;\text{先問有沒有能量，再問怎麼拍}；\;∵\;\text{倒過來從拍法出發＝炫技}；\;\text{執行者}=\text{epic-director（能量表）}$$

- 能量本體＝想傳達的主旨、理念、信念；角色被能量推著自己決定劇本怎麼走，周遭人事物、社會、世界因同頻相吸或反頻相撞長出來（`agent-role-attraction-law`）。能量寫不出來的角色刪掉或併掉；沒有能量在推的空鏡剪掉。
- **CreatorEnergy**：創作者本人也是能量源；私人經歷可當燃料，揭露與否只看 `creator-profile.md`，本 skill 不寫任何人的私事。

$$R_2\;\text{ContrastLaw}:\forall\,\ell\in\{\text{劇情},\text{角色},\text{鏡頭},\text{轉場}\}:\;\exists\;\text{能量對比}\in\{\underbrace{\text{對撞}}_{\text{兩股強能量正面相撞}},\;\underbrace{\text{靜爆}}_{\text{先極靜再極烈}}\}；\;|\Delta|\uparrow；\;\text{順水推舟}\Rightarrow\text{重寫}；\;∵\;\text{有能量必有對撞，一路順著演就平淡}；\;\text{執行者}=\text{epic-director＋epic\_lint}$$

- **對撞**：兩股都很強、都站得住的能量放進同一人、同一抉擇或同一格——大義滅親（親情×大義）、守護世界卻與毀滅者綁在一起、一盞燈×萬支火把。只有一方有力量的不算對撞。
- **靜爆**（暴風雨前的寧靜）：高潮前刻意抽空到全片最小最靜；**ClimaxFlip**：高潮鏡與前一鏡在明暗、主體周圍、聲音三軸同時反轉，只翻一軸讀起來像普通換鏡。
- 四層落點：劇情＝衝突與反轉；角色＝內在兩股能量或兩人理念相撞；鏡頭＝明暗／冷暖／大小／動靜；轉場＝寂靜硬切爆裂、match cut 讓兩個世界撞上。
- **MirrorTest**：對比逼觀眾想「我的現實是不是也這樣」，平常沒察覺的事攤到檯面、放大衝突。

$$R_3\;\text{EpicGate}:\forall\,x\in\{\text{幕},\text{鏡},\text{轉場},\text{特效},\text{場面},\text{世界觀}\}:\;\text{名場面}(x)\vee\text{重調}(x)；\;\text{名場面}\equiv\text{截一格就能單獨流傳、讓人想模仿或重看}；\;\text{陳腔濫調}\vee\text{螢幕保護程式感}\Rightarrow\text{重寫}；\;∵\;\text{大片＝整支都是經典橋段}；\;\text{執行者}=\text{自審（Step 0.8 後）}$$

- **HeroLaw**：每個主角都是他人生裡的英雄；平凡人也寫成史詩——他就是平凡，但平凡得像英雄。
- **ArchetypeFirst**：先找會一直被留下的母題（犧牲、守護、傳承、背叛與和解、歸鄉、逆天改命……）；現代、科幻、日常、職場、親情題材同樣成立，時代與題材不設限。
- **EnduranceTest**：拿掉時代與科技細節，骨架還能讓人熱血或淚崩才算；只剩「技術很厲害」就是不過。
- **MemoryAnchor**：每片至少一格能單獨流傳的畫面或一句話，且是全格最深或最亮、最大的東西。
- **WorldLaw**：世界觀也要有尺度與能量（城、天、海、軍勢、時間）；主角獨自在空景裡移動、周圍什麼都沒有＝沒有世界。

$$R_4\;\text{CraftLaw}:\text{技法}（\text{著色器、公式、運鏡數、拍點對齊、解析度、片長}）\subset\text{載具}；\;\forall\,\text{技法}\;t:\;\text{能說出 }t\text{ 送了哪股能量或哪組對比}\vee\text{刪}(t)；\;\text{鏡頭}=\text{動機}，\;\text{轉場}=\text{敘事}；\;∵\;\text{技法當主角＝炫技，失去能量}；\;\text{執行者}=\text{epic-director}$$

- 每個鏡頭說得出為什麼是這個景別、為什麼這樣動；運鏡幅度跟情節能量走（CamEnergyLaw，`video-create`）。每個轉場標型別與動機：硬切＝驚醒、交叉淡化＝延續、match cut＝兩個世界接上、聲音先行（J／L cut）＝能量先到；細則照 `video-create/references/compose-guide.md`。
- **畫面要動**：全片靜態圖或 HTML 字卡不成大片；關鍵處（冷開場、轉折、高潮）用 AI 影片或程式即時算圖（`procedural`），填滿方式照 `video-shot-template` LoopHoldLaw；故事片機械閘在 `story-style`。
- **NaturalScoreLaw**：配樂主體是真實樂器（管弦、合唱、太鼓定音鼓），磅礡來自編制大小對比——高潮前抽到一兩件樂器，高潮全編制落下；合成音只當低頻與質感層（`video-soundtrack` NaturalSourceLaw，`--fit epic`）。
- 零素材也能拍大片：走 `procedural` 片種，人物用逆光剪影＋輪廓光（`video-create/references/types/procedural.md`）；那份翻車表只修技法，能量、對比、名場面仍由本 skill 審。

$$R_5\;\text{InfuseLaw}:\text{主旨}\notin\{\text{片名},\text{字幕},\text{台詞}\}\wedge\forall\,\text{幕}:\text{在講主旨}；\;\text{強度}=\text{非傳達不可}；\;\text{SenseRedundancy}:\text{靜音只看}\vee\text{只聽}\Rightarrow\text{仍感得到}；\;∵\;\text{說破就失去力量，不夠強就傳不到骨子裡}；\;\text{執行者}=\text{epic-director（\#\# 傳達）}$$

- **從頭到尾都在講**：始終不提主旨那個字、角色也不說，但刪掉任何一幕主旨都會變弱；和主旨無關的幕是雜訊。
- **TransmitForce**：強度像親人已故、照理無法再傳話，卻一定要讓你知道；像人就在身邊卻無法傳達。所以非傳達不可，傳到觀眾骨子裡、心裡。寫不出「為什麼非傳達不可」的題材，換題材。
- 哪怕耳聾眼瞎也要看得到內心：畫面與聲音各自都要能把能量送到。

$$R_6\;\text{IterateLaw}:\text{迭代}\vee\text{超越前作}\vee\text{突破}\Rightarrow\text{突破軸}\subseteq\{\text{能量強度},\text{對比衝突幅度},\text{名場面密度},\text{主旨穿透},\text{勾出深埋情節}\}；\;\text{技法軸}\to\text{只當手段}；\;\text{新片}\succeq\text{標竿片（逐列 E1–E14）}\vee\text{不交}；\;∵\;\text{把迭代目標設成技法＝做出更爛的炫技片}；\;\text{執行者}=\text{epic\_lint（\#\# 迭代）＋style-audit}$$

- 標竿片＝使用者評最好的那支（登記於 `cases.ndjson` `law: Benchmark`）；新片先寫「標竿片強在哪一列、這支要在哪一列超過它」，再談技法。
- 題材排序、strategy-tree、驗收條件的評分軸也照此：能量×對比×名場面在前；「練到一個沒練過的技法」「一個公式貫穿」「拍點 0 格誤差」「運鏡種類數」只能寫在手段欄，不進評分、不進驗收。
- 外部複審（子代理、他模型）的提示詞要附 E1–E14 問大片感，不只問著色器參數與畫面瑕疵。

$$R_7\;\text{GateLaw}:\texttt{design/script.md}\;\text{寫完}\to\texttt{epic\_lint.py}\;\text{exit 0}\to\text{才進鏡頭卡、程式或渲染}；\;\forall\,\text{片種}\ni\text{epic-style（主或 base）}；\;∵\;\text{跳過講稿直接寫程式＝能量表、主旨、對比全部缺席}；\;\text{執行者}=\texttt{scripts/epic\_lint.py}$$

### PreGates

無使用者閘（故事類暫不設 first user gate）。R_7 是 AI 機械閘：video-create Step 0.8 寫完幕表後自跑，不停等使用者。

### Script

$$\texttt{agent-role-epic-director}\to\texttt{design/script.md}\;\{\texttt{\#\# 主旨},\;\texttt{\#\# 傳達},\;\texttt{\#\# 母題},\;\texttt{\#\# 能量表},\;\texttt{\#\# 幕表}|\texttt{\#\# 鏡頭表},\;[\texttt{\#\# 迭代}]\}\to\texttt{epic\_lint}\to\texttt{video-shot}\;\text{鏡頭卡}$$

| 段 | 必含（`epic_lint.py` 檢） |
|---|---|
| `## 主旨` | 一句（只給製作端）；`關鍵字：a、b` 一行，台詞與 `script.tts.md` 出現即不過 |
| `## 傳達` | 為什麼非傳達不可（R5）；最可能勾出觀眾深埋情節的那一格與秒數 |
| `## 母題` | 母題與出處（不限古代） |
| `## 能量表` | 表頭含「能量／情節／感受／思想」；每列＝角色（含世界、環境、創作者）、推他做什麼、碰到誰的反頻 |
| 幕表／鏡頭表 | 表頭含「對比」「名場面」「轉場」；對比欄寫 `層·型`（層＝劇情／角色／鏡頭／轉場，型＝對撞／靜爆），四層都出現，至少一處對撞、一處靜爆；程式算圖的片加「光與縱深」欄 |
| `## 迭代`（迭代、續作、超越前作時） | `標竿：{片}`、`突破軸：{R6 大片軸}`、`手段：{技法}`；`first-gate.md` 或 brief 含迭代／超越／突破時自動要求 |

- 「名場面」欄寫不出 → 該幕走 R_3 重調，不進鏡頭卡。
- 講稿變體由組合方決定：經 `story-style` 用 `--variant story`；單獨當主風格（procedural、預告、形象片）用最接近的變體並在 `first-gate.md` 註明。

### Look

- 每幕能當海報：一個光源動機＋一個尺度提示（城、天、海、人群）；明暗、冷暖對比承載能量對比。
- **DepthLightLaw**（程式算圖的片）：大片感＝空間裡的光，不是輪廓細節；鏡頭表每鏡寫「光與縱深」列出中了哪幾項。

$$\text{DepthLight}(\text{鏡})=\big|\{\underbrace{\text{前中遠景異速滑動}}_{\text{三維}},\;\underbrace{\text{光源到鏡頭間被照亮的霧塵雪雲（真空場景用塵、冰晶、穿孔光柱）}}_{\text{體積光}},\;\underbrace{\text{一個亮十倍以上的主光＋溢光拉絲}}_{\text{主光}},\;\underbrace{\text{淺景深、約 0.2 度晃動、暗角、顆粒、ACES}}_{\text{鏡頭痕跡}},\;\underbrace{\text{濕地、水、金屬、冰的反射}}_{\text{表面}}\}\big|\ge 4；\;\text{去輪廓線只留明暗仍讀得出遠近與光向}\Rightarrow\text{過}$$

- 英雄鏡（主角的史詩時刻）給最強素材；生圖 look 照 `styles-contract/references/style-templates.md`（組合方選 S1／S2）。
- 光與縱深是載具（R_4）：DepthLight 過了但 E1–E6 沒過，仍是炫技片。

## 架構

scripts：`epic_lint.py`（R_7 機械閘；`tests/`）；resources：`ledgers/cases.ndjson`（條文出處、正反例、標竿片）；連線：styles-contract、five-elements、story-style（base）、video-create `procedural`（G-Epic）、style-audit。

### Lend（被參考時只借這幾項，不帶閘）

| 借出 | 對應列 | 例：教學片怎麼借 |
|---|---|---|
| 能量鏈（含 CreatorEnergy） | E1、E11 | 主持人的求真能量、野望；題目背後的能量 |
| 對比＋靜爆 | E3、E4 | 「大家以為……其實……」、碰壁前後；高潮前留靜 |
| MirrorTest | E5 | 觀眾回看自己的工作或生活 |
| 主旨不說出口 | E9 | 野望不明說，讓人感受到 |

> 名場面閘（E6、E13）、HeroLaw／ArchetypeFirst（E7）、MemoryAnchor（E10）、傳達強度（E12）、迭代閘（E14）不借出：教學片終點是豁然開朗。

## 流程

$$\text{brief}\to[\text{迭代？}\to\texttt{\#\# 迭代}（\text{標竿·大片突破軸}）]\to\text{能量表}\to\text{對比四層}\to\text{主旨＋傳達}\to\text{幕表（名場面欄）}\to\texttt{epic\_lint}\xrightarrow{0}\text{鏡頭卡／程式}\to\text{成片}\to\text{Review E1–E14}\to\text{對標竿}\begin{cases}\succeq&\text{交}\\\prec&\text{回能量表重寫（不是加特效）}\end{cases}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/epic_lint.py <製作目錄> [--iterate] [--json]   # 缺 script.md、缺段、對比四層不齊、迭代軸只有技法 → exit 2
```

### Review（`style-audit` 逐列判；QG7 加看）

| # | 問 | 過 |
|---|---|---|
| E1 | 能量表每列寫出能量→情節→感受→思想，角色（含世界、創作者）寫的是能量而非設定？ | 是 |
| E2 | 每幕、每鏡都標得出是誰的能量在推，沒有只為好看的空鏡；周遭人事物標了同頻或反頻？ | 是 |
| E3 | 劇情、角色、鏡頭、轉場四層各有 ≥ 1 組對比（對撞或靜爆），且至少一組是兩股強能量正面對撞？ | 是 |
| E4 | 高潮前有刻意寧靜，高潮鏡三軸翻轉（ClimaxFlip）？ | 是 |
| E5 | 寫得出「觀眾會回看自己現實的什麼」，以及哪一格會勾出觀眾深埋的情節（秒數）？ | 是 |
| E6 | 每幕、每鏡、每轉場、每特效、每場面與世界觀都有名場面理由，寫不出的已重調或刪？ | 是 |
| E7 | 主角三秒內看得懂是誰、要什麼，有英雄弧，`## 母題` 寫了出處？ | 是 |
| E8 | 每個技法說得出送了哪股能量；轉場標型別＋動機；運鏡跟能量走；關鍵處是動態畫面；配樂主體是真實樂器？ | 是 |
| E9 | 主旨關鍵字不在片名、字幕、台詞，刪任何一幕主旨都會變弱，且靜音看或只聽至少一項能說出主旨？ | 是 |
| E10 | 有 ≥ 1 格能單獨流傳的畫面或一句話（MemoryAnchor）？ | 是 |
| E11 | 片中透出創作者本人的能量，且沒有揭露 creator-profile 未允許的私事？ | 是 |
| E12 | `## 傳達` 寫得出為什麼非傳達不可，強度到「無法開口也一定要讓你知道」？ | 是 |
| E13 | 盲看像院線大片預告或名場面合輯（震撼、磅礡、熱血），而不是技術展示、螢幕保護程式或單一奇觀繞圈？ | 是 |
| E14 | 迭代／續作：突破軸落在大片軸、技法只在手段欄，且逐列對標竿片不低於它？（非迭代片記 N/A） | 是 |

### 反例（不過的樣子；片名與細節見 cases）

| 樣子 | 違反 | 改法方向 |
|---|---|---|
| 突破點定成「一個公式貫穿全片」「拍點 0 格誤差」「8 種運鏡」，驗收也只量這些 | R_4、R_6、E14 | 突破軸改寫成能量／對比／名場面，技法降到手段欄 |
| 一個主體在空景裡繞圈，周圍都是海或星空，沒有對手 | R_2、WorldLaw、E3 | 讓兩股力量同框對撞，搭出有尺度的世界 |
| 前半段看不懂主角是什麼，揭曉後只剩幾何體旋轉 | E7、E13 | 主角先讓人看懂，再談尺度跳躍 |
| 外部複審只問著色器參數與瑕疵 | R_6 | 複審提示附 E1–E14 |
| 寧靜段與高潮只差音量，畫面沒翻 | E4 | ClimaxFlip 三軸同翻 |

---

$$\delta(\text{epic-style})=\text{好萊塢級}\wedge\text{名場面}\;(\neq\text{古})\;\Leftarrow\;\text{能量}\to\text{情節}\to\text{感受}\to\text{思想}\;\oplus\;\text{對撞}\vee\text{靜爆}^{\{\text{劇情·角色·鏡頭·轉場}\}}\;\oplus\;\text{技法}\subset\text{載具}\;\oplus\;\text{主旨}(\neg\text{說破},\text{非傳達不可})\;\xrightarrow{\text{epic\_lint}}\;E1\text{–}E14\;\wedge\;\text{迭代}\succeq\text{標竿}$$
