---
persona: fos
---

# SourceLaw：影片文獻來源分級＋說明欄文獻檔

> 原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝SourceLaw）。
> 檢查器：`video-audit/scripts/source_gate.py`（唯讀）。消費方：`teach-style`（寫稿時填事實查證表）、`video-audit` CommonGate SourceGate、`video-package`（說明欄貼複製區）。

$$\text{SourceLaw}=\underbrace{\text{GradeLaw}}_{L1\succ L2\succ L3\succ L4\succ L5}\oplus\underbrace{\text{BestAvailable}}_{\forall\,\text{事實}:\,\text{主來源}=\min L}\oplus\underbrace{\text{SourcesFile}}_{\texttt{publish/sources.md}}\oplus\underbrace{\text{FixNow}}_{\text{查出說錯}\Rightarrow\text{當輪改講稿＋標行}}$$

## 1. 來源分級（GradeLaw）

| 級 | 類型 | 例 | 可當主來源？ |
|---|---|---|---|
| L1 | 官方文件、同儕審查論文、論文預印本（arXiv 原文）、標準／政府文件 | code.claude.com/docs、platform.claude.com/docs、arXiv、RFC、NIST | ✅ |
| L2 | 官方部落格／新聞稿、研究機構技術報告、政府機構部落格 | anthropic.com/news、anthropic.com/engineering、openai.com/index、trychroma.com/research、ncsc.gov.uk/blog-post、OWASP | ✅ |
| L3 | 權威媒體（有編輯查核） | Reuters、AP、The Verge、Ars Technica、Nature News | ⚠ 只在 L1／L2 確實不存在時，表上寫「最高可得：{理由}」 |
| L4 | 社群論壇、問答 | Reddit、Hacker News、Stack Overflow、GitHub issue 留言 | ❌ 只能當輔助 |
| L5 | 個人部落格、自媒體、AI 生成摘要 | 個人 blog、Medium、YouTube 影片 | ❌ 只能當輔助（例外：命名史實＝當事人自己的原文，如「prompt injection」一詞由 Simon Willison 2022-09-12 提出，主來源仍要另附 L1–L2 定義） |

$$\begin{aligned}&\text{BestAvailable}：\text{每條事實的主來源}=\text{能找到的最高等級}；\text{低等級只放「輔助」欄}；\text{同一主張有 L1}\Rightarrow\neg\text{ 用 L2 當主來源}\\&\text{非事實類不需外部來源，但表上標類型}：`機制推論`(\text{由已引來源推得})｜`本人經驗`(\text{主持人第一人稱})｜`隱喻`｜`示意`(\text{舉例情境})；\text{標錯類型}(\text{把統計主張標成推論})\Rightarrow\text{審片退件}\\&\text{查不到原文}(403、\text{付費牆})：\text{判定寫「原文未取得」，等級照來源類型標，複製區照列；發布前人工開瀏覽器補驗}(\text{SourceGate 會警告})\\&\text{時效}：\text{產品功能}(\text{指令名、門檻、預設值})\text{每條寫查日；發布前距查日}>30\text{ 天重查}\end{aligned}$$

## 1.5 可信耐久＋個人沉澱豁免（CredDurableLaw＋PersonalExempt）

> ∵ 連結會被人搜尋考察，須經得起考驗且耐久。

$$\text{CredDurable}=\forall\,url\in\text{複製區}:\;\underbrace{\text{權威}}_{L1\vee L2\vee(L3\wedge\text{最高可得})}\wedge\underbrace{\text{耐久}}_{\text{永久連結}}\wedge\neg\underbrace{\text{泛泛}}_{\text{百科／部落格／社群／影片}}；\;\text{PersonalExempt}=\text{本人沉澱}\Rightarrow\text{不附外部來源，但相關外部事實照附}$$

| 類 | 判 | 例 | 怎麼改 |
|---|---|---|---|
| 永久連結 | ✅ 首選 | arXiv `abs/`、DOI、ACL Anthology、官方文件固定頁、官方公告原文 | — |
| 百科（二手彙整） | ❌ 不進複製區 | Wikipedia、百度百科、Wikiwand | 追到百科引用的原始出處（論文、古籍原典、政府機構頁）再附；百科只當輔助 |
| 個人部落格、自媒體、社群、影片 | ❌ 不進複製區 | Medium、Substack、CSDN、知乎、Reddit、YouTube、X | 找官方或論文；確定只有它 → 改寫成「機制推論」或刪主張 |
| 新聞 | ⚠ 限 L3＋最高可得 | TechCrunch、Fortune、The Verge、Reuters | 先找官方公告（如 openai.com/index）；找不到才用，查證表等級寫 L3 並註「最高可得：{理由}」 |
| 知名個人部落格 | ⚠ 限命名史實／最高可得 | simonwillison.net、karpathy.github.io、lilianweng.github.io | 查證表註「命名史實」或「最高可得」，另附 L1–L2 定義 |
| 不耐久連結 | ❌ | 短網址、聊天分享頁、搜尋結果頁、Google 快取、`utm_`／`fbclid` 追蹤參數 | 換原始固定網址、去參數 |

$$\begin{aligned}&\text{泛泛而談}(\text{無作者／無日期／無一手資料、內容農場、SEO 彙整文、AI 生成摘要})\Rightarrow\text{一律視同 L5}\\&\text{PersonalExempt}：\text{主張來自本人經驗、本人與 AI 對話沉澱、故事片情節}\to\text{查證表類型標 }`本人經驗`／`示意`／`隱喻`；\text{整片都屬此類}\Rightarrow`sources.md`\text{ frontmatter 寫 }`exempt: personal`\text{，複製區只寫一行「本片為個人沉澱與知識加工，無外部引用」＋配樂授權}；\text{檔仍要有}(S1)\because\text{排查時分得出「豁免」與「漏做」}\\&\text{適用範圍}=\text{所有影片}(\text{教學片、故事片、圖片池、造型短片})\text{一律產 }`publish/sources.md`；\text{故事片多半走 PersonalExempt，但片中講到真實事實}(\text{年份、研究、產品})\text{照附來源}\\&\text{排查法}：\text{對 }`.ai-core/videos/ai-brain/resources/*/`\text{ 逐片跑 }\text{video-audit skill 的 }`scripts/source_gate.py {製作目錄}`\text{，看 S1}(\text{缺檔／缺段})\text{與 S7}(\text{不合規網域})\end{aligned}$$

## 2. 文獻檔（SourcesFile）

$$\text{位置}=\texttt{\{Work\}/\{vN\}/publish/sources.md}（\text{發布版本目錄；無版本目錄}=\texttt{\{Work\}/publish/sources.md}）；\;\text{與}\;\texttt{publish/metadata.md}\;\text{同層}$$

~~~markdown
---
video: {slug}
version: {vN}
checked: {YYYY-MM-DD}
---
# 文獻來源：{片名}

## 說明欄複製區
（下面整段直接貼到 YouTube 說明欄；只列主來源，依講稿出現順序，一行一筆）
```text
參考資料｜Sources
- {作者／機構} {年}〈{標題}〉{URL}
```

## 查證表
| 行 | 主張 | 類型 | 主來源 | 等級 | 輔助 | 判定 | 查日 |
|---|---|---|---|---|---|---|---|
| 5 | GPT-3 context 2048 token | 事實 | Brown 等 2020 https://arxiv.org/abs/2005.14165 | L1 | — | 正確 | 2026-11-20 |

## 改正紀錄
| 行 | 原說法 | 錯在哪 | 正確說法 | 依據 |
~~~

$$\begin{aligned}&`判定`\in\{\text{正確, 已改正, 原文未取得, 待查, 錯誤}\}；`待查`／`錯誤`\Rightarrow\text{不准發布}；`類型`\in\{\text{事實, 機制推論, 本人經驗, 隱喻, 示意}\}\\&`publish/metadata.md`\text{ 的「出處」段}=\text{複製區同一份內容}(\text{可直接貼複製區})；\text{兩處不一致以 sources.md 為準}\\&\text{講稿 }`design/script.md`\text{ 的 }`## 事實查證`\text{ 表是寫稿時的草稿；發布前收斂進 sources.md}(\text{加等級、查日、判定})\end{aligned}$$

## 3. 改正律（FixNow）

$$\text{查出說錯}\Rightarrow\text{當輪改}\;\texttt{design/script.md}＋\texttt{script.tts.md}（\text{標「i122 改：原句→新句」於事實查證表}）\to\text{sources.md 改正紀錄}\to\text{成片重渲另派（video-update）}$$

$$\neg\text{ 只改說明欄不改片}\wedge\neg\text{ 把錯的主張換成更模糊的說法逃避查證}(\text{須改成來源支持的說法})；\text{執行者}=\text{自律}\wedge\text{SourceGate}$$

## 4. 閘（SourceGate，`video-audit/scripts/source_gate.py {製作目錄|vN}`）

| # | 項 | 過 |
|---|---|---|
| S1 | 檔在 | `publish/sources.md` 存在，有「說明欄複製區」code block 與「查證表」 |
| S2 | 分級 | `事實` 列：等級 L1／L2 過；L3 須註「最高可得」；L4／L5 當主來源＝FAIL |
| S3 | 覆蓋 | 講稿含年份、數字＋研究／產品主張的行（引擎抽）都被某列 `行` 涵蓋（非事實類也要列） |
| S4 | 判定 | 無 `待查`／`錯誤`；`原文未取得` 警告 |
| S5 | 複製區 | 每個 `事實` 列主來源 URL 都出現在複製區；複製區不得出現只在輔助欄的 L4／L5 URL；URL 比對遇空白、`)`、`｜`、`,` 或任何全形／CJK 標點（如「（」「。」「、」）即截斷，不把全形標點吃進網址 |
| S6 | 查日 | `事實` 列都有查日；> 30 天警告 |
| S7 | 可信耐久 | 複製區無百科／個人部落格／社群／影片／短網址／分享頁／追蹤參數；新聞須 L3＋最高可得；知名個人部落格須註命名史實或最高可得（警告）；無事實列又沒寫 `exempt: personal`＝警告 |
