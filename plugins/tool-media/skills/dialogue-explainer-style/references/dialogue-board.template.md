---
persona: fos
---

# 對談圖解風鏡頭表模板（`design/motion-board.md`）

> 底稿＝`../../motion-explainer-style/references/motion-board.template.md`（圖解鏡的欄位與語彙全部照它）；本檔只列多出來的。
> 檢查：`motion-explainer-style` 的 `scripts/motion_board_check.py design/motion-board.md`。frontmatter 沒寫 `style` 就會用動態圖解風的規則檢查，客廳開場會被擋。

## 多的欄位

| 位置 | 欄 | 必填 | 值 |
|---|---|---|---|
| frontmatter | `style` | ✓ | `dialogue-explainer-style` |
| frontmatter | `ambience` | 有客廳時 ✓ | 客廳環境音：`none`（預設）或實錄素材 id |
| Shots | `scene` | 客廳鏡 ✓ | `room`＝客廳；空白或 `board`＝圖解 |
| Shots | `who` | 客廳鏡 ✓ | 誰的鏡頭：`host`｜`uu`｜`both`（兩人同框） |
| Shots | `face` | 客廳鏡 ✓ | `host:苦笑,uu:發問臉`；`both` 時兩人都要寫，聽的人也要有反應 |
| Shots | `react` | 客廳鏡 ✓ | 他正在對什麼反應，一句話 |
| Lines | `#`、`t0`、`t1`、`who`、`use` | ✓ | 每句對白的配音實測時間；`who`＝`host`／`uu`；`use` 只有 UU 要填（SKILL R6 語彙） |

- 客廳鏡的 `concept`、`act`、`hero`、`cam`、`region`、`sfx` 免填；`text_en`、`text_zh`、`number`、`specimen`、`wow` 留空（填了＝FAIL）。
- 客廳鏡 `in` 都是 `cut`（第 1 鏡 `open`），免寫 `why`；離開客廳的那個圖解鏡也是 `cut`。
- 客廳一次停留常比一鏡長，要拆成多鏡：換人、換遠近、換表情都算一鏡（1.5–15 秒）；鏡內換表情寫在 `beats`。
- 只有全貌地圖或只有客廳的段（開場、片尾）免記憶錨與重點鏡；其餘每段照舊各一個。
- 靜默的拍子標 `pace=breath`。

## 可過閘的小範例

```markdown
---
title: "Dialogue sample"
script: .ai-core/tasks/{task}/references/{對白稿}.md
style: dialogue-explainer-style
dur: 41
bgm: auto（explainer bed）
ambience: none
---

## World
| region | seg | adj | label |
|---|---|---|---|
| pile | 1 | boxes | Describe |
| boxes | 2 | pile | Labels |

## Anchors
| seg | anchor |
|---|---|
| 1 | 衝出畫面的紙堆 |
| 2 | 五個格子 |

## Shots
| # | t0 | t1 | seg | scene | who | face | react | region | concept | act | hero | cam | in | why | beats | wow | pace | number | text_en | text_zh | specimen | sfx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 4 | 0 | room | uu | uu:發問臉 | 上一支突然結束 |  |  |  |  |  | open |  | 0.6,2.5 |  |  |  |  |  |  |  |
| 2 | 4 | 8 | 0 | room | both | host:苦笑,uu:往前靠 | 被問到痛處 |  |  |  |  |  | cut |  | 5.5 |  |  |  |  |  |  |  |
| 3 | 8 | 14 | 0 |  |  |  |  | all | The whole route | map：全貌地圖一筆畫出，各區標名依序亮起 | 世界地圖 | pull | cut |  | 8.6,11 |  |  |  | The route | 今天的路線 |  | whoosh,pop |
| 4 | 14 | 22 | 1 |  |  |  |  | pile | Twice the cases, twice the pages | stack：卡牆一面變兩面，紙堆衝出畫面 | 紙堆 | dive | zoom-through |  | 15,18,20.5 | y |  | 400@cases | 200 → 400 cases | 兩百變四百 |  | whoosh,tick,impact |
| 5 | 22 | 29 | 1 | room | both | host:得意,uu:攤手 | 主持人的宣言太中二 |  |  |  |  |  | cut |  | 23.5,26.5 |  |  |  |  |  |  |  |
| 6 | 29 | 36 | 2 |  |  |  |  | boxes | Everything fits five boxes | sort：退款拆成五塊，念到哪塊就掉進格子 | 五個格子 | follow | cut |  | 30,32.5,34.5 | y |  |  | Five labels | 五個標籤 |  | whoosh,impact |
| 7 | 36 | 41 | 2 |  |  |  |  | all | The whole map | spread：走過的區亮起 | 世界地圖 | rise | travel |  | 37,39.5 |  |  |  | From sorting to math | 從分類到數學 |  | whoosh,chime |

## Lines
| # | t0 | t1 | who | use |
|---|---|---|---|---|
| 1 | 0.2 | 3.8 | uu | 提問 |
| 2 | 4.1 | 7.7 | host |  |
| 3 | 7.9 | 13.5 | host |  |
| 4 | 14.2 | 17.5 | uu | 誤解 |
| 5 | 17.8 | 21.6 | host |  |
| 6 | 21.9 | 24.5 | uu | 吐槽 |
| 7 | 24.8 | 28.6 | host |  |
| 8 | 28.9 | 35.5 | uu | 動手試 |
```
