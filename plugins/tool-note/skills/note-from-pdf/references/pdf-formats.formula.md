# PDF Formats Formula

$$\text{PDFStrategy} = \text{PageType}(\text{每頁}) \to \text{ExtractionLayer}；\;\text{設計與實測}=\texttt{tasks/260101-demo-36e3eb/references/i01\_r01\_research-report.formula.md}$$

## 逐頁判型與策略（hybrid，OCR venv 存在時）

$$\text{Visible}(span) = \neg\exists\,img_j:\; j > i_{span} \wedge \frac{|bbox(img_j)\cap bbox(span)|}{|bbox(span)|} \geq 0.6\quad（\text{bboxlog 繪製序；alpha}=0\;\text{亦不可見}）$$

$$\text{判型與路由}=\text{SKILL.md Step 2（PageType／HybridRoute）}；\;\text{img\_cov 只計} \geq 0.3\%\;\text{頁面之圖（低解析遮罩聯集）}；\;\text{每頁整頁圖}\;\texttt{p\{N\}.jpg}$$

| 層 | 引擎 | 範圍 | 規則 |
|---|---|---|---|
| L0 | PyMuPDF ≥ 1.27 | 全頁 | 可見 span 一字不動；被遮蔽 span 不輸出、只入 sidecar（`occluded`）；壞文字層（U+FFFD > 3%、或 ≥ 4 字過半私用區碼）＋`garbled` 並開放 OCR；右下角頁碼 ⇒ `頁碼：N`（疊印去重） |
| L1 | RapidOCR PP-OCRv5 server（ONNX，CPU） | image／hybrid 頁之圖片區 | 渲染「剔除可見文字」的頁面（216 DPI）；只收落在圖片框內、與可見文字重疊 < 30% 的行；Big5 門檻 s2t 逐字記錄；跨頁重複頁角標誌上的字 ⇒ `skipped: logo_glyph`；B 頁 L1 只作 VisionPageGate 對照 |
| L2 | VLM（olmOCR-2-7B-FP8 預設｜Qwen3-VL-8B-FP8） | 只 Route A 的 image 頁（`--vision off`） | 按需 `vllm serve`、轉完關閉；失敗 ⇒ 降級 L0＋L1 |
| VisionPass | Sonnet [sub] 看整頁圖（`references/vision-pass.prompt.md`） | Route B 頁 | main 派工 → 片段 → `twin_splice.py` 換入；VisionPageGate 驗收 |
| xcheck | L1 vs L2 | image 頁 | OCR 行局部對齊 VLM（CJK＋英數）：對齊率 < 0.75 且 conf ≥ 0.85 ⇒ 插回（`inserted-by=xcheck`）；差異／VLM-only／低信心 ⇒ `ocr_review` |

## 版面保真

| 元素 | 文字層 | OCR／VLM |
|---|---|---|
| 閱讀順序 | 遞迴 XY-cut（每層取最大空白帶；欄距 > 列距先切欄） | 同左；VLM 自排序，漏讀行依水平重疊錨點整列／整塊插回 |
| 標題 | 字級 ≥ 1.6×／1.25× 頁中位、公文序號、頁標題帶 ⇒ 頁內相對層級，渲染時映到 `###` 起（`##` 只給「第 N 頁」） | 同左；VLM／VisionPass 自帶 `#` 一併正規化 |
| 表格 | `find_tables()`＋`extract()`；無合併格 ⇒ GFM；合併格 ⇒ HTML（cell bbox 推 colspan／rowspan，不成棋盤退回 None 佈局）；字元交錯格、span 尾字溢出格界（SpanIntegrity）改以 span 重組；格內「詞＋編號：」條列硬換行 | VLM 合併格用 HTML |
| 圖片 | 每頁頁首嵌整頁圖（`<img>`，ImageLinkLaw）；只有可標圖片（≥ 1%、非底圖／卡片族、非整頁圖頁）上的 OCR 字 ⇒ 正上方裁圖＋「圖片一：」；圖示／徽章字併入正文；低可讀圖（mean conf < 0.85 或中位字高 < 6pt）只記 sidecar | B 頁 VisionPass 只准用 `--list` 可標圖片清單內的「圖片N：」，清單外由 twin_splice 去標籤 |

$$\text{圖檔}: \texttt{resources/\{stem\}/p\{N\}.jpg}（L6，JPEG q88，144 DPI，每頁一張）；\;\text{局部裁圖}\;\texttt{p\{N\}-\{x\}-\{y\}.jpg}\;\text{只替可標圖片產出，舊檔保留不刪}；\;\text{連結}=\text{relpath}(\text{資產目錄},\;\text{孿生所在目錄})$$

## Fallback（無 OCR venv）

$$\text{pdfplumber} > \text{pypdf}；\;\text{頁文字照舊，只加 PageBlock（「\#\# 第 N 頁」＋整頁圖〔pypdfium2〕＋右下角頁碼移出改「頁碼：N」）}；\;\text{逐頁 type 只依圖片框面積（不偵測遮蔽）}；\;\text{stderr 一行「PDF 判型：…；OCR 未啟用」}$$

## 驗收閘（`verify_twin.py`）

| 閘 | 判準 |
|---|---|
| AnchorGate | `<!-- Page N … -->` 數＝頁數且依序；「## 第 N 頁」同序 |
| TextLayerGate | 每頁可見文字層（CJK＋英數，疊印頁碼去重）多重集保留率 = 1.000；每個可見 span 在孿生中連續出現 ≥ 0.98 |
| OcrCoverageGate | Route A 頁 L1 行（conf ≥ 0.85，標誌雜訊除外）字元涵蓋率 ≥ 0.98；全信心涵蓋率另列 |
| StructureGate | Route A 的 text／hybrid 頁表格（列, 欄）＝sidecar 記錄之來源／渲染尺寸 |
| VisionPageGate | Route B 頁 L1 詞元召回率 ≥ 0.95、無非原文註解；pending 頁列出 |
| BlockSpacingGate | 清單後緊接非清單行（lazy continuation）、標籤段前後缺空行 ⇒ fail |
| ImageGate | 圖檔存在；`![](…)` 路徑含空格／非 ASCII ⇒ fail（MPE 雙重編碼破圖） |
| FigLabelGate | 「圖片N：」正上方須是 alt="圖片N" 的 `<img>`；整頁圖頁不得有 |
| OcrReview | `ocr_review` 筆數 → note-import OcrReviewGate |

$$\text{Regression}: \texttt{verify\_twin.py --regression}（\text{sample6＋人工 GT：p1／p4 recall} \geq 0.99、\text{文字層頁} = 1.000、\text{simp} = 0）$$

## 做不到（明示）
$$\text{Limits}: \begin{cases}
\text{資訊圖表的視覺關係（箭頭、圖示語意、色塊分組、字級對比）無法以 md 完整表達} \Rightarrow \text{一律嵌原圖} \\
\text{OCR／VLM 非 100%：圖頁殘餘約 1–5% 字錯／漏} \Rightarrow \text{須經 OcrReviewGate；原圖本身歧義（「45,5%」）無法判定作者本意} \\
\text{VLM 會加結構（表頭、冒號、編號、LaTeX）} \Rightarrow \text{xcheck 只能偵測字差，}\textbf{標點、編號、數字分隔符差異抓不到} \\
\text{向量填色蓋住的文字層（非圖片遮蔽）} \Rightarrow \text{不判為 occluded；頁尾滲入表格末列者（跨頁重複且在上／下緣帶）移回文字行，其餘情形仍可能留在格內} \\
\text{繪製線條干擾的表格（標註紅框）} \Rightarrow \text{可能出現假列／假欄} \\
\text{掃描歪斜、手寫、直排} \Rightarrow \text{未驗證}\end{cases}$$

## 輸出結構範例（hybrid）

```markdown
<!-- Page 13 type=hybrid src=A -->

## 第 13 頁

<img src="../resources/{stem}/p13.jpg" alt="第 13 頁">

### (四)營造友善職場環境

### 兩性平權與友善環境

**現任第一事業部部門王小明主管經理**

服務39.8年

示範管理署 Demo Agency for Public Samples, demo

頁碼：13
```
