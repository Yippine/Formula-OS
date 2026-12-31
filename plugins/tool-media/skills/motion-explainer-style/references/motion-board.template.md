---
persona: fos
---

# motion-board 模板（`design/motion-board.md`；`motion_board_check.py` 照此解析）

> 一個檔＝一支片的全部畫面決策。frontmatter 四欄必填（title、script、dur、bgm）；四個 `##` 區塊的表頭欄名照抄（順序可換、欄名照抄）；時間單位秒、取旁白實測時間軸（未錄先以 177 wpm 估，錄完重填再跑閘）。

```markdown
---
title: "Formula OS overview"
script: .ai-core/tasks/{task}/references/{稿}.md   # 已鎖定的旁白稿
dur: 310            # 全片秒數（含片尾卡）
bgm: auto（explainer bed：低調 pad＋鋼琴、無人聲、ducking）   # SoundLaw：必填，off＝FAIL
---

## World
| region | seg | adj | label | look |
|---|---|---|---|---|
| compress | 1 | brain | Compression | 左上：厚稿紙堆與公式卡 |
| brain | 2 | compress,grammar | AI Brain | 中上：神經元網 → 技能格 |

## Anchors
| seg | anchor |
|---|---|
| 1 | 漏斗（字進去、公式出來） |
| 2 | 發光的大腦格點 |

## Figures
| fig | shot |
|---|---|
| img/00-overview-fig1.png | 2 |

## Shots
| # | t0 | t1 | seg | region | concept | act | hero | cam | in | why | beats | wow | pace | number | text_en | text_zh | specimen | sfx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 4 | 1 | all | The whole map first | map：全貌地圖一筆畫出，各區標名依序亮起 | 世界地圖 | pull | open |  | 0.4,1.4,2.4,3.4 |  |  |  | Formula OS: the map | 全貌地圖 |  | whoosh,pop |
| 2 | 4 | 10 | 1 | compress | Meeting notes become a formula | pour：三行會議紀錄像沙倒進漏斗，下方只滴出一行公式 | 漏斗 | dive | zoom-through |  | 4.6,6.5,8.5 | y |  | 0.16×@ratio | 3 lines → 1 formula | 三行→一行公式 | 代表性虛構：會議紀錄「決議：改檔前先跑測試」「測試沒過不准合併」「只改文件可略過」 → 公式 R: Δ檔 ⇒ test 先行 ∧ ¬pass ⇒ ¬merge | whoosh,tick,impact |
```

## 欄位

| 欄 | 必填 | 值 |
|---|---|---|
| `label`（World） | ✓ | 地圖上看得到的區名（英 ≤ 3 詞為宜），地圖定場鏡要全部亮出（B8） |
| `bgm`（frontmatter） | ✓ | `auto（選曲原則）`｜曲庫 id｜路徑；`off`／缺＝FAIL（B14，MG §9） |
| `region` | ✓ | `## World` 的 region 或 `all`（全貌）；第 1 鏡必為 `all`＋act `map`（B8 OpeningMapLaw） |
| `concept` | ✓ | 這一鏡觀眾要記住的一件事（英 ≤ 8 詞或中 ≤ 16 字） |
| `act` | ✓ | 這個概念怎麼**動起來演**，寫成「動詞：具體動態」（例：講到高樓→`rise：大樓從地面拔地而起`）；動詞語彙 SSOT＝`motion_board_check.py` 的 `ACTS`（B12） |
| `hero` | ✓ | 主角物件（同概念全片同名） |
| `cam` | ✓ | `push｜pull｜pan｜truck｜dive｜rise｜orbit｜follow｜hold`（MG §2） |
| `in` | ✓ | `open`（僅第 1 鏡）｜`morph｜match｜travel｜zoom-through｜wipe-obj｜cut｜fade`（MG §3） |
| `why` | cut 時 ✓ | 硬切動機 |
| `beats` | ✓ | 本鏡內視覺事件的絕對秒數（逗號分隔；鏡頭起點自動算一個事件，不必寫）；`~` 開頭＝低調事件（定義見 SKILL R4 PaceLaw） |
| `pace` | — | 留白鏡標記（旁白空話段或 WOW 後留白），語意與門檻見 SKILL R4 PaceLaw（B2） |
| `wow` | — | `y`＝本段的 WOW 鏡（每段恰一個） |
| `number` | 有數字時 | `真值@口徑`（表格內不能用直線），例 `513@skills`、`-15%@text the AI reads` |
| `text_en`／`text_zh` | — | 上畫面的主標籤；有中文就要有英文（B7） |
| `specimen` | 提到產物時 ✓ | `來源：摘錄要點`；來源＝repo 相對路徑或「代表性虛構」；轉換類寫 `before 實物 → after 實物`；表格內不能用直線（B13，MG §8） |
| `sfx` | cam≠hold／WOW／number 時 ✓ | 逗號分隔音效詞，可加 `@秒`；WOW 含衝擊類、number 含 tick／click（B14，MG §9） |

## 閘（`python3 scripts/motion_board_check.py design/motion-board.md [--json]`）

| 碼 | 查 | 對應 |
|---|---|---|
| B1 | 鏡頭首尾相接、0 起 dur 止、鏡長 3–15 s | MG §4 |
| B2 | 全片視覺事件間隔 ≤ 4 s（4–6 WARN、> 6 FAIL）、首事件 ≤ 1 s；pace 鏡放寬 6／8 s、合計 ≤ 15% | R4 |
| B3 | 轉場在語彙內、連續率 ≥ 70%、cut ≤ 上限且附 why、fade ≤ 1 且在最後 2 鏡 | R2 |
| B4／B12 | concept／hero 必填、concept 長度；act 動詞在語彙內（drift／breathe 屬 pace 鏡） | R3 |
| B5 | 運鏡在語彙內、單一運鏡 ≤ 50%、hold ≤ 20% | R4 |
| B6 | 每段恰 1 WOW、WOW 前 0.5 s 無事件、WOW 鏡末 0.8 s 無事件 | R5 |
| B7 | text_en ≤ 7 詞、text_zh ≤ 12 字、有中無英＝FAIL | R6 |
| B8 | region 已定義、區域數 ≥ 段數、World 每區有 label、第 1 鏡＝地圖定場（all＋map、≤ 8 s）、第 2 鏡 dive／push 以 zoom-through／travel 進第 1 段區域、最後 3 鏡有 all；跨段區域 WARN | R2 |
| B9 | number 格式 `真值@口徑` | R5 |
| B10 | Figures 每張圖對到存在的鏡 | R6 |
| B11 | 每段有記憶錨且互不重複 | R2 |
| B13 | 提到產物（中英名詞清單 `ARTIFACTS`）的鏡 specimen 必填、來源合格、轉換類兩端實物；疑似金鑰 FAIL | R3 |
| B14 | bgm 必填非 off；cam≠hold／WOW／number 鏡 sfx 必填、在語彙內；WOW 含衝擊類、number 含計數類 | R5 |

exit 0＝PASS（可含 WARN）、1＝FAIL、2＝檔案或格式錯。
