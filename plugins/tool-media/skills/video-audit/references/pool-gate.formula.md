---
persona: fos
---

# PoolGate：原子主題＋從池子完整帶出（AtomLaw／PoolFirstLaw）

> 執行：`video-audit/scripts/pool_gate.py`（講稿閘，唯讀）＋ `videos-contract/scripts/video_slate_atom.py`（帳本主題原子性，唯讀）。
> 定位：發片系列帳只管主題是否原子、能否 complete＋接近 truth 帶出池內容；標題、檔名歸其他 skill。

$$\text{AtomLaw}:\;topic\ \text{原子}\iff\text{池內容可在}\approx3\,\text{min 完整講完}；\;\text{口播}\approx780\text{ 字}（650\text{–}950\text{，@ }260\text{ 字/分}）；\;P_{pool}\in[4,12]\;\text{要點}$$

$$\text{PoolFirstLaw}:\;\text{講稿}=\text{編排}\circ\text{口語化}(\text{Pool}(topic))；\;\forall\,\text{要點}\in\text{Pool}:\text{映射到講稿行}\vee\text{未引用：理由}；\;\neg\exists\,\text{事實行}\notin\text{Pool}\cup\text{sources.md}$$

$$\text{PoolGate}=P1_{\text{來源池}}\wedge P2_{\text{complete}}\wedge P3_{\text{truth}}\wedge P4_{\text{口播量}}；\;\neg\text{PASS}\Rightarrow\text{回池（/note-complete 補池｜拆併題）}\neq\text{模型補寫}$$

## 1. 尺（AtomLaw）

| 量 | 值 | 理由 |
|---|---|---|
| 口播字數 | 目標 780；650–950 合格；< 500 或 > 1100 FAIL | 中文含停頓語速 245–270 字/分（PaceLaw）取 260；650＝2:30、950＝3:40，對齊 AtomLengthLaw（目標 180 s、> 225 s FAIL）且留片頭／收尾卡秒數 |
| 池要點 P | 4–12 合格；12–16 或 3–4 邊界；> 16 過大（拆）；< 3 且池字 < 600 過小（併） | 一個要點講透約 65–195 字（一個機制＋一個例子）；780 ÷ 195 ≈ 4、780 ÷ 65 ≈ 12；超過 16 點即使最省也講不完＝必拆或明列未引用 |
| P 的算法 | 主題 notes 的 ##–#### 小節（無小節取條列）÷ 該 note 被幾個主題共用 | 零 LLM、可重跑；共用 note 均分是粗估，過大名單＝「要拆題或在映射段交代」候選，非自動裁決 |

$$\text{入帳點}:\;\text{`note-prereq` Step 3.5 入帳後、`video-plan` 選題前跑 `video_slate_atom.py`}；\;\text{過大 → `video_slate.py split`（teach-style SplitLaw）}；\;\text{過小 → `chapter --absorb` 併章（ChapterMergeLaw）}；\;\text{只列不刪，裁決照 ConceptMergeLaw 等使用者}$$

## 2. 寫稿（PoolFirstLaw）

$$\text{寫稿1}:\;\text{先檢索後寫：讀 slate topic＋covers 的全部 `notes`（`note-read`／`entity-recall` 補其他 md 池，命中者補進 topic `notes`）}；\;\text{池不足 → `/note-complete` 補池，不在講稿補寫}$$
$$\text{寫稿2}:\;\text{映射段：講稿表頭必填 `## 來源映射`，一要點一行：`- {note 檔名}#{小節}｜行：n,m` 或 `- {note 檔名}#{小節}｜未引用：{理由}`}；\;\text{草稿用 `pool_gate.py {vd} --draft-map` 生成再人工補理由}$$
$$\text{寫稿3}:\;\text{只編排與口語化：順序、比喻、問答、轉場、真理段模板可加}；\;\text{事實（數字、年份、研究、書名、人名產品名）只能來自池或 `publish/sources.md`（SourceGate 查證，外部補強須回寫池）}$$

## 3. 閘（pool_gate.py）

| # | 項 | 量法 | 過 |
|---|---|---|---|
| P1 | 來源池 | 講稿 fm `notes` ≻ slate topic＋covers 的 notes | 至少 1 篇存在；無池片（故事片等）fm 標 `pool_exempt: true` |
| P2 | complete | 有映射段：每要點皆有「行」或「未引用：理由」；無映射段：自動覆蓋率＝講稿行逐行歸屬重疊最高的要點（≥ .30），被歸到的要點占比 | 有映射段＝0 未交代；`--require-map`（新稿）無映射段＝FAIL；自動覆蓋 < .60 警告 |
| P3 | truth | 口播行（中文二字詞＋英文詞）對池重疊：≥ .30 池｜≥ .30 外部｜.15–.30 改寫｜< .15 未溯源；< 8 字與簽名行不計 | 未溯源且帶事實記號（數字／研究／書名／專名）≤ 1 行；未溯源占比 > 15% 警告 |
| P4 | 口播量 | 口播中文字數 | 650–950（警告界）；500–1100（硬界） |

$$\text{位置}:\;\text{`video-script-template` 落稿後（與 CompleteGate 同輪，TTS 前）}；\;\text{`video-audit` CommonGate 再跑一次}$$
$$\text{閘界}:\;\text{本閘只驗「有來源、有交代、無憑空事實」}；\;\text{改寫是否忠實原意仍由審片抽查（寫進 audit-report）}$$
