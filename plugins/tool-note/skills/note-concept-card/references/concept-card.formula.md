---
persona: fos
---

# ConceptCardLaw：概念卡欄位、上下限定義與 AutoChain

> 出處與 v2 欄位演進原話見 `note-concept-card/resources/ledgers/cases.ndjson`。概念卡＝小卡片、確切欄位，不是長篇論文；完整介紹用 `/note-link` 連長 note。上限＝往上做不到什麼，下限＝怎麼觸及和學會。

$$\text{ConceptCard}=\underbrace{\text{誕生時間}\oplus\text{前身}\oplus\text{定義者}\oplus\text{鼎盛時間}\oplus\text{下線}}_{\text{時間}}\oplus\underbrace{\text{功能}\oplus\text{用途}\oplus\text{場景}\oplus\text{上限}\oplus\text{下限}\to\text{邊界}\to\text{優缺點}}_{\text{空間}}\oplus\underbrace{\text{待解問題}\to\text{下一演化／突破點}}_{\text{前進}}$$

## 1. 命名（業界最佳實踐）

| 業界作法 | 是什麼 | 借什麼 |
|---|---|---|
| Model Cards（Mitchell 等 2019，FAT* '19，https://arxiv.org/abs/1810.03993） | 機器學習模型的一頁固定欄位說明：用途、不適用範圍、限制 | 「{對象} Card」命名、固定欄位、限制與不適用範圍必填 |
| Datasheets for Datasets（Gebru 等 2018／CACM 2021，https://arxiv.org/abs/1803.09010） | 資料集固定問答表 | 欄位缺就是缺，不准用長文掩蓋 |
| Wikipedia Infobox | 條目右側固定欄位摘要，正文另寫 | 卡片＝摘要，正文用連結連出 |

→ 定名 **概念卡（Concept Card）**，skill＝`note-concept-card`，檔名 `card-{slug}.md`，放 `.ai-core/notes/learning/references/`（或來源 note 同層 `references/`），`tags: [concept-card]`。

## 2. 上限、下限定義（研究結論）

出處：「低地板、高天花板」（low floor, high ceiling）源自 Seymour Papert 對 Logo 的設計原則，Mitchel Resnick 與 Brian Silverman 2005 補上「寬牆」（wide walls）——Resnick, M. & Silverman, B. (2005). *Some Reflections on Designing Construction Kits for Kids*. IDC '05, https://doi.org/10.1145/1109540.1109556。

| 欄 | 定義 | 不是 | 問法 |
|---|---|---|---|
| 誕生時間 | 首次出現的年份＋當時主流 | — | 哪一年、誰的時代？ |
| 鼎盛時間 | 最盛行的時段＋為何盛 | 尚未鼎盛寫「上升中（至 YYYY）」 | 何時大家都在用？ |
| 下線 | 退場時間＋被誰取代 | ❌ 不是下限；仍在用寫「仍在用（YYYY）＋退場訊號」 | 何時、因為什麼不再用？ |
| 功能 | 它能做到什麼（正向能力） | — | 用它可以完成哪些事？ |
| 用途 | 拿來解決誰的什麼問題（目的） | 不是能力清單（那是功能） | 為什麼有人要用它？ |
| 場景 | 一兩個具體使用情境 | 不是抽象領域名 | 現實裡在哪裡看得到它？ |
| 上限（ceiling） | **往上做不到什麼**：資源加滿、用到最好也突破不了的失效點 | ❌ 不是「最多能做到哪些」（那是功能） | 再大、再多、再久，哪裡會壞？ |
| 下限（floor＋walls） | **怎麼觸及、怎麼學會**：①入門門檻（先要懂什麼、成本多少、幾分鐘能上手）②觸及廣度（真實場景多常碰到、適用多少種情境） | ❌ 不是「最差表現」 | 一般人要跨過什麼才能用？日常多常遇到？ |
| 邊界 | 上限與下限圍出的適用區：適用 ∖ 不適用 | — | 在哪些情境該用、哪些不該用？ |
| 優點 | 由下限（低門檻、廣觸及）與功能推得 | 不准憑空列 | 每條回指功能或下限 |
| 缺點 | 由上限推得 | 不准憑空列 | 每條回指上限 |
| 待解問題 | 邊界外最痛的那一件 | — | 現在卡在哪？ |
| 下一演化／突破點 | 誰、何時打破這個邊界（新的誕生點） | — | 下一代怎麼接手？ |

> 教學片以本表為準（上下限不得寫成「做得到／做不到」，下限須講門檻與觸及廣度）。

## 3. 欄位（cc_card.py FIELDS）

$$\text{必填}(v2)=\{\text{誕生時間（年份＋當時主流）},\text{前身},\text{發明／定義者（出處 L1–L2，或註「本人沉澱」）},\text{鼎盛時間},\text{功能},\text{用途},\text{場景},\text{上限},\text{下限},\text{邊界},\text{優點},\text{缺點},\text{下線},\text{待解問題},\text{下一演化／突破點}\}；\text{歷史型概念（心靈科學八字系列：無極、陰陽、三才、五材、五行、干支、十神、月令等；`cc_card.py new --history` 或 frontmatter `history: true`）}\Rightarrow +\{\text{出現朝代（典籍首見）},\text{取代／沿襲鏈（誰承誰、被誰取代、現在換哪一套；W23 W37）}\}；\text{舊欄名「時期」＝誕生時間、「下一知識點」＝下一演化／突破點（`cc_card.py` 別名照收）}；\text{選填}=\{\text{前備（帳本 topic id／note-prereq 檔）},\text{完整內容（note-link 連出的長 note）}\}；\forall\,\text{欄}:\text{一兩句、}\leq 120\text{ 字（不含 URL）}$$

## 4. AutoChain（缺欄就補，不留空送出）

$$\text{缺欄}\to\begin{cases}\text{功能／用途}&\to\texttt{note-complete}\\\text{誕生時間／場景}&\to\texttt{note-complete}\;(\text{收集箱原文})\to\text{仍缺}\;\texttt{/task-run -w research}\\\text{前身}&\to\texttt{note-prereq}\to\text{仍缺}\;\texttt{/task-run -w research}\\\text{發明／定義者／鼎盛時間／下一演化／突破點／出現朝代}&\to\texttt{/task-run -w research}\;(\text{L1 原文或典籍首見})\\\text{上限／下限／下線／取代／沿襲鏈}&\to\texttt{/task-run -w research -> compare}\\\text{邊界／待解問題}&\to\text{邊界由上下限推，仍缺或缺待解問題}\;\texttt{/task-run --sphere thought}\\\text{優點／缺點}&\to\text{由下限・功能／上限推導}\end{cases}\to\texttt{cc\_card.py check}=\text{PASS}$$

$$\text{SourceLaw}: \text{查不到}\to\text{寫［待查］不准估}；\text{年份與出處照 SourceLaw 分級（`videos-contract/references/source-law.formula.md`）}；\text{長篇內容不塞卡片}\to\text{寫進 note 後 `note-link` 卡片↔長 note 雙向互連}；\text{自律}$$

## 5. 影片串接（VideoChain）

$$\forall\,\text{教學片（非故事片、非展示片；全頻道、不限序號）}\;(\text{含新片與 video-update 重做})\Rightarrow\text{寫稿前}\;\texttt{note-concept-card}\;\text{本片原子概念}\to\texttt{cc\_card.py lineage}\to\text{講稿}\;\texttt{\#\# 概念演化鏈}$$

$$\text{VideoLaw}: \text{心靈科學教學片一律全串（W23 W37）}\to\text{重出也要先有卡；用 `new --history` 建卡，講稿 `## 概念演化鏈` 加朝代／鼎盛／沿襲一行}；\text{影片只取最重要的}=\{\text{前身＋誕生時間一句},\text{上限或下限擇要},\text{下一演化／突破點接下一步卡}\}\wedge\text{其餘留卡片};\;\text{片長仍約 3 分鐘、仍一部一原子}；\text{卡片「前備」欄}\to`note-prereq`;\;\text{「下一演化／突破點」}\to\text{發片帳本後繼主題（`video_slate.py prereq {後繼} --add {本題}`）}；\text{自律}$$

$$\text{CardGate}(\text{`video-audit/scripts/audit_all.py`})=\text{①卡片存在且 `check` PASS}\wedge\text{②`cc_card.py match {卡} {講稿}` PASS}；\text{CardMatch}=\{M1\text{ 講稿有演化鏈},M2\text{ 卡片誕生年份講稿唸出},M3\text{ 演化鏈前身＝卡片前身},M4\text{ 演化鏈接手＝卡片下一演化／突破點}\}$$

$$\delta(\text{ConceptCard})=\text{概念}\to\texttt{cc\_card.py new}\to\text{填欄}(\text{誕生時間·鼎盛時間·下線·前身·定義者·功能·用途·場景·上限·下限·邊界·優缺點·待解問題·下一演化})\to\texttt{check}\to\text{缺欄 AutoChain}(\text{note-complete}\mid\text{research}\mid\text{compare}\mid\text{thought})\to\text{PASS}\to\texttt{note-link}(\text{長 note})\to\texttt{lineage}\to\text{講稿 D8}$$
