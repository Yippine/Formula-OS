---
name: image-character-template
description: "角色造型卡模板：身形、穿搭、形象、髮型、表情、姿勢＋可替換頭像／全身／簽名照路徑；跨片同一角色長相一致。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, image-create, character-refine.md]
related: [cast-look-ledger, text-to-template, video-shot-template, video-assets, video-create]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# image-character-template（角色造型卡）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 製作目錄 `design/cast.md`（一支片一份），或任何 `*.cast.md`（頻道級角色表） |
| 讀者 | `image-create`（生圖、T4 修圖）、`video-assets`（素材路由）、`video-create`（合成時取頭像與姿勢）；使用者審造型 |
| 定位 | 角色長相的單一來源：prompt 骨架＋素材路徑都寫在這裡；換造型只改這張卡 |
| 目標 | 同一個角色跨每一支片長得一樣；新造型（例：AI 搭檔金屬機器人）審過後只改一行路徑就全換 |
## 規則
$$R_1: \text{同角色跨片長相一致}：\text{素材路徑只讀 cast.md 的「頭像」「全身」欄，換造型}=\text{改卡不改程式}；\;\because\;\text{合成程式寫死路徑會逐片改}；\;\text{自律＋video-create}$$
$$R_2: \text{審美優先序}=\text{角色審美帳}\succ\texttt{creator-profile.md}\;cast\;\text{表}\succ\text{範例值；真人外型細節只進人格帳本，}\neg\text{進本模板}；\;\because\;\text{本模板隨 FOS 套件發布，範例值會過時}；\;\texttt{cast-look-ledger}$$
$$R_3: \text{本人臉不從 prompt 生}（\text{T4 修圖，FaceBaseLaw}）\wedge\text{新造型須使用者審定才寫入 cast 表}；\;\because\;\text{臉會被生成漂移，造型未審不可進成片}；\;\text{自律}$$
$$R_4: \text{同一造型／部位被否決}\ge3\text{ 次}\Rightarrow\text{回讀審美帳找共同點，改本模板骨架、提示詞或做法，}\neg\text{在單片 prompt 硬改}；\;\because\;\text{DriftLaw}；\;\text{自律}$$
### 角色審美帳（CastFileLaw）
真人角色（尤其使用者本人當主持人）的審美會越修越細：髮型、臉、身材、穿搭、鞋襪、配件，每一項都有「要」與「不要」，還有一串被否決過的版本。這些**是資料，不是做法**，所以：

| 放哪 | 放什麼 |
|---|---|
| 該角色拍片人格目錄的帳本 `personas/{人格}/ledgers/cast-look.yaml`＋`cast-look-rules.yaml`＋`cast-look-cases.ndjson`（一個角色一組；讀寫走 `cast-look-ledger`，`show {人格}` 渲染成表） | 定稿圖路徑（每個角度）、各部位審美（要／不要／依據哪一版或哪句原話）、已否決清單、量測基準（例：本人自拍頭身比）、仍在修的項目 |
| `personas/ray/ledgers/creator-profile.md` `cast` 表 | 每個角色一行摘要＋指向上面那本帳 |
| 人格檔本體（`personas/{人格}.formula.md`） | 個性、語氣、心情、台詞；**不放外型** |
| 本模板（FOS 包） | 骨架、寫法規則、通用反例；**不寫任何真人的長相細節**（套件會發布出去） |
| `image-create/references/character-refine.md` | 多輪精修的做法（保留認可區、局部重繪、量化驗收） |

- **審美帳寫法**：每個情境一條規則「要｜不要」、依據與原話進案例（`cast-look-ledger look --rule R#｜--when 情境`），依據寫版本檔名或 turn；使用者否決一次就記一筆（附原話出處），不只改 prompt。
- **定稿要分角度**：先定一個角度（例：站・前側面），其他角度拿定稿當參考生成；每個角度的定稿圖各自登記路徑與狀態（定案／重做中）。
### 封面素材圖庫兩類結構（GalleryLaw）
每個角色兩類生圖，檔名 `{host|uu}-{pose|actexp}-b{批次}`，成圖登記到角色審美帳 gallery 段（`cast-look-ledger gallery`）。

| 角色 | 姿勢圖 pose | 動作表情圖 actexp |
|---|---|---|
| 主持人 | 6 格＝3 站＋3 坐 | 10 格＝左區 4 動作（半身、臉保持平靜）＋右區 6 表情（臉部特寫、**不准有手**） |
| UU | 6 格＝2 站＋2 坐＋2 趴（一個肚貼沙發、一個肚朝上仰躺） | 10 格＝4 動作（上半身）＋6 表情（臉） |

- **表情用物理特徵描述**：眉（高低、內外角）、瞳孔（大小、方向）、嘴角（上揚、下壓、張合、露齒）；不只寫情緒詞；每格不同，不可整排同一個微笑。
- **不重複由寫 prompt 的人判斷**：先把既有圖每個姿勢／動作／表情逐項列清單（附圖檔名，查圖庫 `gallery-find`），再從清單外挑；prompt 只寫新項目，不寫「不要重複某圖」。姿勢多元自然、不古怪。
- **錨點圖規則**：主持人兩類都傳 2 張（姿勢全身錨＋動作表情錨），錨點用裁好的單張或兩個主體合圖，**不傳整張六格／十格母圖**；動作表情錨＝左 1 動作＋右 1 表情。UU 傳前後合圖。
- **主持人外型不用文字描述**，寫「與參考圖 100% 一致」（現行外型以參考圖為準，文字描述會寫錯）。
- 每種圖開新對話，一個對話只做一種；prompt 英文純文字；存 `references/prompts-cover-pool/{角色}-{類別}-b{批次}.prompt.md`（frontmatter：status、batch、mode、refs[order／role／full path]、result）。
### 身形設定（BodyLaw，範例值；現行值以角色審美帳為準）
| 項 | 值 | prompt |
|---|---|---|
| 身高體重 | {身高}／{體重} | `{height} and {weight}, {build}` |
| 體型 | {體型描述} | `{build}` |
| 臉 | 依角色設定；**像本人勝過帥**（∵ 修太帥＝AI 感、不像） | `ordinary everyday look, not a model, not more handsome, natural skin, no beauty filter`（臉以本人照為底，見規則 3） |
| 反差 | 長相與穿搭的對比＝角色張力 | 用構圖表現：低角度、背影、姿態，不靠拉高身材 |

負面固定加 `tall, bodybuilder, broad shoulders, big face, long face, handsome model, idol, airbrushed, sleeveless, tank top, boots`（∵ 生圖模型容易把人物修得過高過壯）。

**鞋褲預設**：黑色球鞋（工裝球鞋或帆布鞋）＋黑襪、工裝束口褲；背心類一律內搭 T 恤，不露整條手臂。
### 穿搭選單（C1；依使用者偏好排序；範例值，現行定稿以角色審美帳為準）
| 優先 | 穿搭 | prompt |
|---|---|---|
| 主軸 | 機能工裝（只參考風格，不放任何品牌 logo） | `black crew-neck t-shirt under a black utility vest with zip pockets and tactical straps, black cargo jogger pants with cuffed ankles, black socks, plain black low-top sneakers, no boots, no logos` |
| 主軸 | 傘兵忍者 | `long-sleeve black hooded shell jacket with asymmetric zip, cross-body strap, face mask pulled down, black cargo joggers cinched at ankle, black socks, black sneakers, no logos` |
| 次選 | 運動風／帽 T 球帽 | `oversized black hoodie, plain black baseball cap, track joggers, plain sneakers with no logo` |
| 備用 | 軍人 | `military field jacket, combat boots, tactical belt` |
| 備用 | 運動員 | `basketball jersey` ／ `football kit` ／ `baseball uniform`（不放隊名、號碼可） |
| 備用 | 美式嘻哈垮褲 | `oversized hoodie, baggy pants, baseball cap`（鞋子必加 `no logo`，∵ 曾生出勾勾） |

- 姿態鏡頭：不一定露臉——背影、側身、回頭、低角度剪影都算數（`three-quarter back view, looking over shoulder`）。
- 髮型一律前刺 `textured fringe, spiky front`；負面固定 `long hair, buzz cut, shorts with long white socks, tank top`。
### 寫法規則
1. **素材路徑可替換**：合成程式只讀 `cast.md` 的「頭像」「全身」欄，不把路徑寫死在 `comp/index.html`；換造型＝改卡，不改程式。
2. **一片一套穿搭**：同一支片同一角色只用一套；系列內可固定（系列 seed 也固定）。
3. **本人臉不從 prompt 生**：主持人的臉走 `image-create/references/t4-self-portrait.md`（T4 修圖），穿搭只當描述拼進 T4 prompt。**FaceBaseLaw**：以本人為基底調整、不是變成另一張臉、臉不修大；只做輕修（膚色、髮型整齊），臉的寬度與占頭部比例不變、五官不換；參考圖至少一張是本人全身照（身形比例），一張是臉部清楚照。
4. **介紹卡在頭上**：字卡文字寫在卡上，位置一律該角色頭頂上方（video-shot-template NameCardLaw）。
5. **造型定稿要使用者審**：新造型（例：AI 搭檔機器人）先出 3 張候選給使用者挑，選定後才寫進 `creator-profile.md` `cast`，卡上「狀態」改「定案」。**OriginalLaw**：以實體商品為原型的角色（例：UU 原型是市售坐墊娃娃），最具辨識度的商品特徵（例：叉叉嘴、坐墊扶手粗手臂、原色）要改掉，換成自己的特徵（金屬色澤、配件如護目鏡、小手手），避免被說抄襲。
### 反例
- ✗ `comp/index.html` 寫死 `img/uu-av-happy.png`，換新造型要逐片改程式
- ✗ AI 搭檔字卡寫物種（例：「AI 倉鼠」；明眼人一看就知道）
- ✗ 同一支片主持人前半穿工裝、後半穿嘻哈，沒有劇情理由
- ✗ 主持人被生成高大壯漢、臉修大修帥到不像本人
- ✗ 片尾簽名用頭貼大頭照（應用「簽名照」欄的生活照）
- ✗ 介紹卡 `AI 寵物 UU · UU · AI`（名字重複）
## 架構
`template.yaml`；讀者＝`image-create`（生圖、T4 修圖）、`video-assets`（素材路由）、`video-create`（合成取頭像與姿勢）；帳本＝`personas/{人格}/ledgers/cast-look*.yaml`（`cast-look-ledger`）與 `creator-profile.md` `cast` 表；事故與原話＝`resources/ledgers/cases.ndjson`。
### 預設值從哪來
使用者層 `personas/ray/ledgers/creator-profile.md` 的 `cast` 表（主持人、AI 搭檔的預設穿搭與素材路徑）。每支片的 `design/cast.md` 先整段複製預設，只改這支片換掉的欄位，並在「本片差異」寫一句理由。
### 骨架
```skeleton
---
title / video / cast_source: config/creator-profile.md#cast / created
---
## 角色

### 主持人（host）
| 欄 | 值 |
|---|---|
| 介紹卡 | {主持人中文名} {英文名}（貼頭頂上方） |
| 身形 | {身高}／{體重}／{體型}（讀使用者層 creator-profile 的 cast 表） |
| 穿搭 | 主軸 機能工裝／傘兵忍者｜次選 運動風、帽 T＋球帽｜備用 軍人、美式嘻哈垮褲（本片選一） |
| 形象 | 賽博龐克配件：霓虹細線、全息臂環（本片選 0–2 件） |
| 髮型 | 前刺（textured fringe, spiky front） |
| 表情組 | talk／smile／wow／serious |
| 姿勢組 | stand／sofa-sit／point／walk |
| 頭像 | assets/user/me-avatar.png（路徑可替換；取景含髮型，臉高約圓框直徑 40–50%） |
| 全身 | assets/user/me-full-{pose}.png（含背影／側身姿態，不一定露臉） |
| 坐姿 | assets/user/me-sit.png＋me-sit-talk.png（嘴部局部差分）＋me-sit-glance.png（轉頭看搭檔） |
| 簽名照 | 片尾用的本人照片（例：旅遊手指鳥那張的修圖版；不用頭像頭貼） |
| 狀態 | 審稿中｜定案（定案前沙發幕不進要發布的成片，video-shot-template SofaGateLaw） |
| 聲音 | 本人錄音｜本人 AI 聲｜kokoro:am_michael -10% |

### AI 搭檔（pet）
| 欄 | 值 |
|---|---|
| 介紹卡 | 「角色 · 名字」，例 `AI 寵物 · UU`／`AI Pet · UU`（貼頭頂上方；名字只出現一次、不寫物種） |
| 形象 | 賽博龐克金屬機器人寵物（依原型改造；審過的定稿圖路徑） |
| 頭像 | assets/user/uu-av-{happy,wow,smug,oops}.png（路徑可替換） |
...

## 本片差異
- （這支片換了什麼、為什麼）

## prompt 骨架（給 image-create）
{角色可量測特徵} wearing {穿搭}, {形象配件}, {髮型}, {表情}, {姿勢}, cyberpunk rim light ＋場景模板 S1／S2
負面：long hair, buzz cut, shorts with long white socks, tank top, tall, muscular, broad shoulders, big face, logo
```
## 流程
### 自檢
把 `cast.md` 交給另一個 AI，只看這張卡能不能生出同一個人、同一隻 AI 搭檔？能＝卡寫夠了。真人角色另加一題：只看角色審美帳，能不能說出使用者上次否決了什麼、為什麼？能＝審美帳寫夠了。
$$\delta(\text{image-character-template})=\text{角色}\to\{\text{介紹卡}(\text{角色 · 名字}),\text{身形},\text{穿搭},\text{形象},\text{髮型},\text{表情組},\text{姿勢組},\text{頭像路徑},\text{全身路徑},\text{簽名照},\text{狀態},\text{聲音}\}\;(\text{預設}=creator\text{-}profile\#cast)\to\text{本片差異}\to\text{prompt 骨架}；\;\text{真人角色}\to\text{角色審美帳}(\text{personas/\{人格\}/ledgers/cast-look}\succ\text{cast 表}\succ\text{範例值})$$
