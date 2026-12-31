---
persona: fos
---

# NoBarrierLaw：無知識壁壘＋入口片律

> 原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝NoBarrierLaw）。

> 檢查器：`video-audit/scripts/barrier_gate.py`（B1–B6，唯讀）；總入口 `video-audit/scripts/audit_all.py`。適用：**所有教學片**（AI 大腦、心靈科學；故事片情節不適用，但片中用到的術語同樣要觀眾聽得懂）。

$$\text{NoBarrier}=\forall\,c\in\text{講稿用到的概念}:\;c\in\underbrace{\text{觀眾基準}}_{\text{本來就懂}}\;\vee\;\underbrace{\text{已發片}}_{\text{序號}<\text{本片}}\;\vee\;\underbrace{\text{本片講解}}_{\text{先講再用}}\;\vee\;\underbrace{\text{入口預告}}_{\text{入口片＋節點已入帳}}$$

## 1. 四種合法處理

| 處理 | 意思 | 依據欄 | 條件 |
|---|---|---|---|
| 觀眾基準 | 觀眾本來就懂（note-prereq P2 Baseline） | 一句理由 | 「只聽過名詞」不算懂 |
| 已發片 | 前面的片講過 | `T-x` | 帳本該主題 slate 序號 < 本片（或 published） |
| 本片講解 | 本片先用一兩句講清楚再用 | 講稿行號 | 行在第一次用到之前；**佔 > 3 行（`BRIEF_MAX`）＝前備需額外講解 → B3 不過，先拍該前備原子片**（note-prereq 拆出 → `video_slate.py add` 排在本片前，表改「已發片 T-x」） |
| 入口預告 | 本片是入口片，只點名、說「之後會講」 | `T-x` | 該節點已用 `video_slate.py add` 登記成原子主題；講稿有預告句；語氣是「我開始要介紹」不是「前面都講過」 |

### 1.1 兩種壁壘（KnowledgeVsExperience）

| 類型 | 意思 | 典型處理 | 機械檢 |
|---|---|---|---|
| 知識 | 沒學過的概念、名詞、機制 | 已發片（前備原子片先拍）≻ 本片講解（≤ 3 行）≻ 入口預告 | B2／B3／B5（B2 不過訊息指名缺哪部前備片 T-x〈主題〉） |
| 經驗 | 觀眾沒做過、沒碰過的情境（沒用過代理、沒寫過程式、沒排過八字） | 本片講解用情境示範或生活類比；或觀眾基準附理由 | 表加選填欄「類型」標「經驗」；全表無經驗列且 frontmatter 無 `experience_barrier: none（理由）`＝警告 |

$$\text{系列帳（video-slate）}=\text{只管「知識」前備（topics.prereqs）}；\;\text{經驗壁壘}\not\to\text{入帳，由講稿表盤點}$$

## 2. 入口片（EntryLaw）

> **MapIsSystem**：入口片的「完整架構圖」＝被介紹系統本身的架構或流程（例：代理的泳道圖），後續課程主題以 `## 架構節點` 掛在系統節點上當預告標記；**禁**另畫以主題為中心的星狀課程圖。teach-style Review T19。

$$\text{入口片}=\text{完整架構圖（全部節點）}\oplus\text{每節點一句是什麼}\oplus\text{「之後各集細講」預告}\oplus\forall\,\text{節點}\in\text{帳本原子主題}$$

$$\text{入口片講稿}\ni\text{`## 架構節點` 表（| 節點 | 主題 | 講稿行 |）}\wedge\text{frontmatter `entry: true`}；\;\neg\{\text{用「我們前面講過」帶過其實沒拍的節點},\text{只講部分節點讓觀眾以為架構就這些},\text{用到節點內部機制卻不說是什麼、怎麼建（例：「建立迴圈」）}\}$$

## 3. 拆到根（RootFirstLaw）

$$\text{前備}\xrightarrow{\text{`note-prereq`}}\text{拆到觀眾基準為止}\wedge\text{根原子先拍}；\;\text{跳太快}（\text{例：009 片 1:14「主管不就最安全嗎」前面沒鋪「錯誤會累積→要由主管校正」}）=\text{缺一個原子}\vee\text{缺一句本片講解}$$

$$\text{判準}:\;\text{把這句話單獨念給沒看過前面任何一集的觀眾聽，他會不會卡住？}\;\text{卡}\to\text{查表四處理}；\;\text{四種都不是}\to\text{補}；\;\text{原子仍約 3 分鐘}：\text{前備太多擠不進}\to\text{拆出新原子排在前面（`video_slate.py add` ＋ `prereq --add` ＋ `seq --after`），}\neg\text{加速硬塞}$$

## 4. 講稿格式

~~~markdown
## 前備鋪陳
| 概念 | 處理 | 依據 |
|---|---|---|
| 工具呼叫 | 已發片 | T-D7 |
| 觸發（被叫醒的三種方式） | 入口預告 | T-trigger-kinds |
| 錯誤會累積 | 本片講解 | 行 6-7 |
~~~

$$\forall\,p\in\text{帳本本片主題的 `prereqs`}:\;p\in\text{表}\;(B5)$$

## 5. 閘（BarrierGate）

| # | 項 | 過 |
|---|---|---|
| B1 | 有表 | 講稿有 `## 前備鋪陳`，處理 ∈ 四值 |
| B2 | 已發片 | T-x 在帳本、序號早於本片 |
| B3 | 本片講解 | 行號存在 |
| B4 | 入口預告 | T-x 已入帳；講稿有預告句 |
| B5 | 帳本前備 | 本片主題 prereqs 全進表 |
| B6 | 入口片 | `## 架構節點` 每節點都有已入帳 T-x |

## 6. 排查法（所有已上傳片）

$$\text{`video-audit` skill 的 `scripts/audit_all.py {製作目錄…} --only Barrier`}\xrightarrow{\neg\text{過}}\text{`note-prereq` 補樹}\to\text{帳本 `add／prereq／seq`}\to\text{講稿補表（重做走 video-update RemakeGate）}$$
