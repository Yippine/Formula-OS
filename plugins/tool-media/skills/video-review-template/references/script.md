---
persona: fos
---

# script.md 骨架（審閱包②：逐字稿＋逐幕 UI 規格）

> 樣本見 `video-review-template` 定位列。講稿行格式、表演標記、人格口吻、UuArcLaw、TruthTemplate、RecallLaw、PoolFirstLaw 照 `video-script-template`（本骨架只加審閱包專屬段）。

```skeleton
---
title: "講稿 v{n} 草稿：{片名}"
video: {slug}
channel: {ai-brain｜mind-science｜…}
topic: T-{id}
variant: {explainer｜mind｜story…}
approved: false   # 審稿勾勾（ApprovalTickLaw）：只有使用者說「審過」才由 `review_pack_gate.py approve` 改 true（記 approved_at／approved_hash；本文再改自動失效）；false＝未審，渲染鏈與排渲入口一律擋
status: draft   # 使用者審過本檔＋圖稿後才進 TTS
entry: {true｜false}   # 入口片（EntryLaw）才 true
formula_def: review-{yyMMdd}/formula-def.md
diagrams: review-{yyMMdd}/diagrams/manifest.yaml   # 圖稿 pending：未經使用者審核不得放進影片
concept_card: {.ai-core/notes/learning/references/card-….md｜無}
sources: {publish/sources.md 路徑}
created: {YYYY-MM-DD}
revised: {YYYY-MM-DD}
---

## 主旨（只給製作端）
{一句；口白只點名、畫面放 complete 完整圖。formula 正名 vs 口白比喻的對應寫在這裡}

## 回顧（RecallLaw；無則寫「無」）
- 無

## 主題卡
- 行：{n}

## 真理判準
- 句：…｜行：{n}
- 顛覆：常識＝…；本片＝…｜行：{n}
- 轉人：…｜行：{n}
- 夢想：{身體｜內在}（…）｜行：{n}

## TruthDensityGate
- 原來如此：①… ②… ③… ④…

## 前備鋪陳
| 概念 | 處理 | 依據 |
|---|---|---|
| {已發片概念} | 已發片 | T-… |
| {本片講解} | 本片講解 | 行 {n} |
| {未併入主題} | 入口預告（只點名） | T-… |
| {歸別的原子系列} | 不講（歸 {系列} 原子系列） | T-… |

## 架構節點（入口片必填：每個後續主題掛在總圖某節點，不另畫星狀課程圖）
| 節點（總圖位置） | 主題 | 講稿行 |
|---|---|---|

## 概念演化鏈（教學片必填，LineageLaw）
- 前身：…｜時間：…｜出處：…｜行：{n}
- 邊界：…｜行：{n}
- 接手：…｜行：{n}

## 來源映射（有來源池的新稿必填，PoolFirstLaw）
- {note 檔名}#{小節}｜行：{n,m}
- {note 檔名}#{小節}｜未引用：{理由}

## 講稿（行首【AI】＝大 UU）
1. {English} ‖ {中文}
…
（逐句寫在這裡，使用者只看這一檔；講稿正本已在 `design/script.tts.md` 時跑 `video-audit/scripts/script_md_tidy.py {本檔} --apply` 併入，禁只寫「見某檔」。）

## 畫面 UI 規格（complete 等級；口白只點名，骨頭全在畫面）

**全片語意律**（意思同 formula-def `## UI 語意律`，寫成符號＋白話，不抄反斜線語法）：`→` 實線＝時間先後；並排匯入同一節點＝OR（三者同一欄、同一 x、無編號，旁標「任一 ANY ONE」）；`↺`＝迴圈；框中框＝包含；虛線無箭頭＝資料往來；顏色＝哪個零件。禁止用 `flow`（橫排編號箭頭）畫並列選項。

| 幕 | 行 | 元件／背景 | 節點與連線（語意） | 點亮時機（講稿片語） |
|---|---|---|---|---|
| A1 鉤子 | | | | |
| A? 架構圖 | | graph（框中框） | | |
| A? 流程泳道圖 | | graph 泳道 | | |
| A? 規則標註 | | 同一泳道圖＋annot | | |
| A? 定義對位 | | table＋總圖縮圖 | | |

## 圖稿（complete 等級；待使用者審，未核准不得放進影片）
| 圖 | 面 | 幕 | 狀態 |
|---|---|---|---|
| diagrams/d1-architecture.png | 架構 | A? | pending |
| diagrams/d2-flow-swimlane.png | 流程 | A? | pending |
| diagrams/d3-rules.png | 規則 | A? | pending |
| diagrams/d4-definition.png | 定義 | A? | pending |

## 片長估算
- 英文 {N} 詞 ÷ 167 WPM＋【靜】≈ {s} s（目標 ≤ 225 s；> 195 s 列 LongTriage B1 可砍句）
```

- 幕名必含「架構」「流程／泳道」「規則」「定義」四面各至少一幕（S1）；非系統類題目在 formula-def 寫「不適用」者，對應幕可省。
- 元件欄寫 `flow` 的幕，其講稿行不得含並列語（或／任一／any／either／or）（E1）。
- 語型必圖解（I1–I6，teach-ui-catalog §13）：可畫過程寫動態圖解、具體小物件寫 prop 並在後文幕寫「重現」、拆解整體開頭放結構圖結尾「拼回＋亮起」、列舉每項圖示、表格標「示意」或依據欄、易混分類寫分界線；刻意不畫寫 `免圖解：理由`。
