---
name: fate-style
description: "八字命運能量法則（風格）：接近 truth＝分類穩固→命盤上下限→知命再造命→四象限反推；八字／命理題材自動加載。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract, teach-style/references/mind-stance.formula.md, note-concept-card]
related: [epic-style, teach-style, story-style, style-audit, fate-analysis, note-concept-card, note-prereq, agent-role-attraction-law, agent-role-energy-law, video-create]
type: style
media: [video, image]
context-cost: light
iteration: eternal
scope: tool
persona: fos
---

# fate-style（八字命運能量法則）
## 定義
$$\text{FateStyle}=\underbrace{\text{TruthApproach}}_{①\text{分類穩固}}\to\underbrace{\text{LimitsLaw}}_{②\text{上下限}}\to\underbrace{\text{BreakLaw}}_{③\text{知命再造命}}\to\underbrace{\text{QuadrantLaw}}_{④\text{四象限反推}}\;\text{貫穿}\;\underbrace{\text{FeelLaw}}_{\text{讓觀眾有感}}\;\Rightarrow\;\text{八字＝接近 truth 的分類學，不是宿命，是方向}$$

### Scope

| 項 | 值 |
|---|---|
| 題材 | 八字、五行、干支、十神、月令、大運流年、紫微等命理主題；心靈科學頻道的命運／能量法則片 |
| 載入 | `styles-contract/scripts/style_bind.py` 偵測 tags 含 `八字`／`bazi`／`命理`／`fate`／`命運` 時，在教學（`teach-style`）、故事（`story-style`）、blog（`dialogue-explainer-style`）的預設主風格之外加入本 skill（refs），不套 EpicGate |
| 與 epic-style | 故事片的命運題材由 `story-style` 帶 `epic-style` 為基底，再以本 skill 補八字法則；教學片只借本 skill 法則，不改鏡頭語言 |
| 個資 | 任何人的生辰、命盤、處境一律讀 `creator-profile.md`／使用者授權檔，本 skill 不寫任何人的私事 |

## 規則：法則

$$\text{TruthApproach①}:\text{八字的價值}\ne\text{算得準}，\;=\text{接近 truth 的學問}；\;\text{分類穩固性}\to\text{能否算準}\;(\text{萬事萬物是否都能分門別類}：\text{一類}=\text{無極},\;\text{二類}=\text{陰陽},\;\text{三類}=\text{三才},\;\text{五類}=\text{五行}\dots)$$

- 每個分類層（陰陽、五行、十天干、十二地支、十神、月令）先交代「分成幾類、為什麼這樣分、哪裡有歧義或對錯」，再講規則；歧義處明講（例：八字的五行區隔與中醫的五行區隔是否衝突，還是領域範圍不同）。
- 五行是分類學：把萬事萬物分成五類，想怎麼分就怎麼分；它被中華文化發揚光大，所以有一整套可借用的對照。

$$\text{LimitsLaw②}:\text{同一張命盤}\to\text{上限}\;\wedge\;\text{下限}\;\wedge\;\text{邊界}；\;\text{目的}=\text{活出上限}\;(\neg\text{躲下限})$$

- 每個八字概念都講上限（往上做不到什麼）、下限（入門門檻＋觸及廣度）、邊界；概念卡規格照 `note-concept-card --history`（出現朝代、鼎盛時間、取代／沿襲鏈）。
- 001 干支、002 五行重出時，以八字月份（003）的上下限講法為正例。

$$\text{BreakLaw③}:\text{知命再造命}=\text{知命}\;(\text{看見盤的方向})\to\text{造命}\;(\text{能量法則}\oplus\text{吸引力法則}\oplus\text{修行}\oplus\text{讀書}\oplus\text{改風水：環境·朋友·家庭})；\;\text{不是宿命，是方向}$$

- 突破命盤枷鎖的方法直接接心靈科學主線（能量法則、吸引力法則、`agent-role-attraction-law`、`agent-role-energy-law`），八字片不自己另發明一套。
- 系列順序：心靈科學前備（能量法則、吸引力法則，相關還有零極限、對鏡打坐）先於八字五行；八字片頭尾接回主線。

$$\text{QuadrantLaw④}:\forall\,A,B:\;\{A\!\to\!B\text{ 好},\;B\!\to\!A\text{ 好},\;A\!\to\!B\text{ 壞},\;B\!\to\!A\text{ 壞}\}\;\Rightarrow\;\text{相生相剋模型「怎麼講怎麼中」}$$

- 講「為什麼生剋不能當預測」用四象限反推：任何兩個對象都同時有好與壞的成分，生剋只是挑出其中一面；因此模型的價值在分類與語言，不在單點預測。這是講清楚，不是替片子加免責句（見 MindStance）。

$$\text{FeelLaw}:\text{效益先於規則}；\;\text{理解五行}\to\text{能在生活裡讓觀眾有感}（\text{五行動作、慣性、基本性質}\to\text{快速判斷}）$$

- **QuickJudge**：最快掌握五行＝從動作、慣性、基本性質（能量論）判斷；顏色、方位、動物、長相、五臟六腑、事件都可分五行或混合。
- 每片至少一個「觀眾今天就能對照自己生活」的例子；只有名詞堆疊的片重寫。

## 架構：與既有規則

- **分工**：與 `epic-style`、`teach-style` 同為 `-style` 後綴；本 skill 只放八字命運專屬深化條文，不複製五元素順序（SSOT＝`styles-contract/references/five-elements.formula.md`）與心靈科學立場禁語（SSOT＝`teach-style/references/mind-stance.formula.md`）。出處＝`resources/ledgers/cases.ndjson`。
- **MindStance／PrivacySafety**：直接引用 `teach-style/references/mind-stance.formula.md`；禁「未經科學驗證／不是科學定律／僅供參考」等否定總結句，限制只用固定句。
- **NoBarrier／概念卡**：每個八字原子先過 `video-audit/scripts/audit_all.py` CardGate；前備樹 `note-prereq`。
- **命盤個案**：用 `fate-analysis` 出報告，本 skill 只管片子的講法；個案資料依授權檔，不入片也不入 skill。

## 流程：檢核（自審）

| # | 問 | 期望 |
|---|---|---|
| F1 | 每個分類層交代了分幾類、為何這樣分、歧義在哪？ | 是 |
| F2 | 每個概念有上限、下限、邊界（概念卡 PASS）？ | 是 |
| F3 | 講到命盤時有「活出上限、知命再造命」，且接回能量法則或吸引力法則？ | 是 |
| F4 | 沒有出現禁語（MindStance），也沒有宿命論或保證式預測？ | 是 |
| F5 | 至少一個觀眾可立刻對照生活的例子？ | 是 |
| F6 | 沒有任何人的生辰、命盤或私事洩漏（只經 creator-profile／授權檔）？ | 是 |

$$\delta(\text{fate-style})=\text{接近 truth}(\text{分類穩固})\to\text{上限·下限·邊界}\to\text{知命再造命}(\text{能量}\oplus\text{吸引力})\to\text{四象限反推}\;\wedge\;\text{有感}\;\wedge\;\text{禁語}(\text{MindStance})\;\wedge\;\text{個資}\xrightarrow{\text{只讀}}\text{creator-profile}$$
