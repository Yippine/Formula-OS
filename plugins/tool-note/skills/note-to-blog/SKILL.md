---
name: note-to-blog
description: "概念卡／筆記→開發者讀得下去的技術部落格文：楔子＋招呼開場、一卡一拍串成故事、硬核在附口徑的數字、每節配圖、Spec／Skills 用詞；check 過才算完。"
argument-hint: "<主題 | cards/ | note.md> [--series DIR] [--overview] [--check ARTICLE] [--lang zh|en]"
user-invocable: true
layer: 5
blocked-by: [notes-contract]
blocks: []
references: [notes-contract, references/blog-article.formula.md, note-concept-card, videos-contract/references/source-law.formula.md]
related: [image-create, drive-upload, note-concept-card, note-complete, note-to-pdf, note-to-markdown, video-create, teach-style, motion-explainer-style, dialogue-explainer-style]
type: conversion
context-cost: low
iteration: converge
scope: core
ledger_type: [blog-article]
---

# Note To Blog

## 定義
$$\text{NoteToBlog}=\text{Cards}(\texttt{note-concept-card})\to\text{Series}(\text{清單殼})\to\text{Prologue}(\text{楔子})\to\text{Hook}(\text{招呼}\oplus\text{痛點}\vee\text{亮點})\to\underbrace{\text{Beat}^{*}(\text{問題}\to\text{嘗試}\to\text{為何不夠}\to\text{下一步})}_{\text{一卡一拍}}\oplus\text{Figure}\to\text{Proof}\to\text{Now}\oplus\text{Limits}\to\text{Nav}\to\texttt{blog\_check}$$

## 規則
> 律文 SSOT＝`references/blog-article.formula.md`；一句話：**寫給滑手機的開發者，不寫給審稿人；硬核在證據，不在用語。**

$$R_1:\;\text{影片}\to\text{楔子}(\text{發想年月}\oplus\text{今天的模型做到哪}\oplus\text{為何仍重要，1–3 句})\to\text{招呼自介}\to\text{痛點}\vee\text{亮點}\oplus\text{一個數字}\oplus\text{一個承諾}；\;\text{前 3 段}\neg\text{定義產品}；\;\because\text{沒人想先上課、讀者要記得人}；\;\text{執 blog\_check H1／H7}$$

$$R_2:\;\forall\,card\in\text{Cards}:\;\text{出現}\ge1\text{ 拍}；\;\text{拍與拍以「下一步」銜接}；\;\text{主文}\neg\text{逐卡連結，卡片集另區（INDEX 全收、出處只放公開來源）}；\;\because\text{complete＝不漏概念；卡片細碎、內部出處讀者連不到}；\;\text{執 blog\_check H2}$$

$$R_3:\;\text{數字}\ge3\text{ 且口徑在同段}；\;\text{月份帶年}；\;\text{限制段}\ne\emptyset\wedge\text{願景}\ne\text{現況（曾經／終極型態／整理中）}；\;\text{機率}\neg\text{寫成必然}；\;\because\text{硬核＝可驗證、過度篤定推翻自己}；\;\text{執 blog\_check H3／H9}$$

$$R_4:\;\text{術語}=\text{不用}\vee\text{首見白話}；\;\text{新術語}\le3/\text{篇}；\;\text{用詞表（Spec／Skills／契約／規則閘門，references §6）}；\;\text{英文術語全文首字大寫（npm 等工具原名例外，執 H9）}；\;\text{主詞寫對}；\;\text{公式}=\text{LaTeX}\;\$\$；\;\neg\{\text{摘要},\text{相關研究},\text{形式化},\text{貢獻}\}\text{ 論文段}；\;\text{小標}=\text{完整句（只掃小標也懂）}；\;\text{自律}$$

$$R_5:\;\text{系列}=\text{清單先於內文}：\text{每篇空殼＋相對連結先建}；\;\neg\text{寫死總篇數}；\;\text{每篇首尾導覽（上一篇／總覽／下一篇）}；\;\text{總覽文尾附全清單}；\;\text{標題正本＝總覽文清單，四處同步（執 blog\_check titles）}；\;\text{細講／延伸閱讀}\ge2\text{ 篇}\Rightarrow\text{每篇一行清單、禁頓號擠一行}；\;\text{執 blog\_check H4／H5／H10}$$

$$R_6:\;\text{置頂影片}\prec\text{正文}（\text{未上架留佔位}）；\;\text{每個 \#\# 節}\ni\text{圖}\vee\text{表}\vee\$\$\vee\text{「本節無圖：原因」}；\;\text{全文圖 3–8、一圖一重點、導讀句＋「圖 N」圖說}；\;\text{圖}=\text{HTML 渲染 PNG（Opus 子代理生成，}\neg\text{Fable；}\texttt{blog\_figure.py render}\text{；Mermaid 只當草稿，H8 擋）}；\;\text{橫直各一版：正文用直版 }\texttt{-v.png}(1080{\times}1920，\text{內容在中央 4:5，重排}\neg\text{縮放，單看就懂})，\text{橫版原檔保留（§8 VerticalPairLaw，H11）}；\;\text{標題}=\text{T1–T5 模板之一}（\text{references §3}）；\;\text{雙語}：\text{同意上線}\equiv\text{中英同上}（\text{英文正文}\oplus\texttt{/img/en/}\text{ 重排圖}\oplus\text{公式譯英}）；\;\text{排版}：\text{中一句一行}\wedge\text{英一句一段}\wedge\text{粗體收尾}\neq\text{標點}\texttt{**}\text{字}；\;\texttt{/cards/}＝\text{全站卡庫（依主題分組、中英成對 }\texttt{/en/cards/}\text{、頂部導覽入口、新卡組隨下一篇上線，§9）}；\;\text{執 blog\_check H6／H8／H11}$$

$$R_7:\;\text{上線}=\text{Step 5：使用者審過就直接上，}\neg\text{再問}；\;\text{文字／圖／影片三條線各自放行}；\;\text{未審稿}\notin\text{公開 repo（含 git 歷史）}，\text{網址先放「撰寫中」占位頁}；\;\text{待審稿給 md 路徑；要上傳雲端只放既有目錄（}\neg\text{自建，drive-upload }R_4\text{），回報目錄網址＋檔名＋已審／待審}；\;\text{階段變動同輪記文章帳本（影片狀態只引用影片帳本 id）}；\;\because\text{公開不可逆}；\;\text{執 blog\_publish P1–P10（§11b PublishGateLaw）、blog\_ledger check（§11d）}$$

## 架構
| 元件 | 位置 | 關係 |
|---|---|---|
| 律文 | `references/blog-article.formula.md` | 標題模板、開場、拍、證據、反模式、自檢清單 |
| 檢查 | `scripts/blog_check.py` | `check`（H1–H11，exit 1＝未過）、`titles`（標題四處同步） |
| 繪圖 | `scripts/blog_figure.py` | `render IN.html OUT.png [--vertical]`（無頭瀏覽器截圖）、`vcheck`（直版排版檢查） |
| 上線閘 | `scripts/blog_publish.py` | `check SITE --approved SLUG [--figures SLUG]`（P1–P10，唯讀，exit 0 才推）、`textonly IN OUT`（拿掉圖的上線版） |
| 文章帳本 | `scripts/blog_ledger.py` | 實例 `ray:blog-article`：每篇的階段＋影片帳本 id；總表 `view` 給使用者看，`check` 對帳網站與影片帳本（references §11d） |
| 上游 | `note-concept-card` | 卡片＝每一拍的素材與「下一步」 |
| 下游 | `video-create`、`note-to-pdf` | 置頂影片（`/video-create {文章} --genre explainer`，variant `blog` 預設套 `dialogue-explainer-style` 對談圖解風，純旁白就夠時 AI 改用 `motion-explainer-style`）、離線版 |

```bash
BC="python3 ${CLAUDE_SKILL_DIR}/scripts/blog_check.py"
$BC check {article.md} [--cards DIR]   # H1–H11；exit 1＝未過
python3 ${CLAUDE_SKILL_DIR}/scripts/blog_ledger.py stage {slug} 待你審   # 階段一變就記；video {slug} --ref-id V-… 掛影片；check 對帳
$BC titles {總覽文} --index INDEX.md [--apply]   # 標題正本同步
python3 ${CLAUDE_SKILL_DIR}/scripts/blog_figure.py render {fig.html} {fig.png}
python3 ${CLAUDE_SKILL_DIR}/scripts/blog_figure.py render {fig-v.html} {fig-v.png} --vertical   # 直版；未過檢查不出圖
python3 ${CLAUDE_SKILL_DIR}/scripts/blog_publish.py check {部落格 repo} --approved {slug} [--figures {slug}]   # 推之前
python3 ${CLAUDE_SKILL_DIR}/scripts/blog_ledger.py next   # 現在能上的文字／圖／影片
```

## 流程
## Step 1: Cards
主題 → 先備齊概念卡（`note-concept-card`，缺欄照該技能補）；卡片的「上限」＝為什麼走到下一拍，「下一演化」＝下一拍是誰（R2）。

## Step 2: Series
系列文先建清單：每篇空殼＋相對連結＋首尾導覽，總覽文尾列全清單（R5）。

## Step 3: Write
標題選模板（R6）→ 楔子＋招呼開場（R1）→ 一卡一拍＋每節配圖（R2、R6）→ 證據表＋口徑（R3）→ 現況＋還沒做到 → 結論＋導覽；術語照 R4。改既有文章時用 `note-revise` 待審模式（`note_pending.py mark`）標出改動，使用者看過再 `reviewed` 歸零。

## Step 4: Check → 迭代
`$BC check` 未過照 H 編號修；過了交使用者看，意見直接改本技能律文或腳本再套回（iteration: converge）。

## Step 5: Publish
$$\begin{aligned}\text{文章審過}&\to\text{正文複製進公開 repo（圖沒審過先 }\texttt{blog\_publish textonly}\text{）}\to\texttt{check --approved}\to\text{push}\to\text{開網址確認}\to\texttt{stage 已上線}\\\text{圖審過}&\to\texttt{blog\_ledger figures}\to\text{放入直版圖與引用}\to\texttt{check --figures}\to\text{push}\\\text{影片排程或公開}&\to\texttt{video.json}(\text{排程中帶 at})\to\texttt{check}\to\text{push}\end{aligned}$$
現在能上什麼：`blog_ledger.py next`。未審的文章只留占位頁（R7）。
