# note-from-pdf 頁面輸出律（PageBlock／ImageLink／FigureLabel／BlockSpacing／Label／Noise／StructuredRender）

> SKILL.md Step 2 `PageLayoutRef` StrongRef 指向本檔。
> 實作：`convert.py`（頁首）、`md_struct.py`（render／fix_spacing／relabel_figs／img_tag）、`hybrid_extract.py`（pictures）、`twin_splice.py`（B 頁）、`verify_twin.py`（閘）。

## 1. PageBlockLaw（每頁固定骨架）

```
<!-- Page N type=T src=A|B -->      ← 機器錨點（verify／splice 用，渲染器看不到）

## 第 N 頁                          ← 人看得見的頁界（## 只給它）

<img src="../resources/{stem}/pN.jpg" alt="第 N 頁">   ← 整頁圖，144 DPI，文字頁也嵌

（取字正文：### 起的頁內標題、段落、清單、GFM 表格）

頁碼：N
```

N＝PDF 實體頁序；印出的頁碼另以 `頁碼：` 標示（疊印去重；看不到就不標）。

## 2. ImageLinkLaw（圖一律 `<img>`）

| 寫法 | MPE（crossnote，使用者實際渲染器） | markdown-it 通用引擎（VS Code 內建預覽同引擎；VS Code 本體與 GitHub 未直接實測） | Obsidian 1.12.7（實測：閱讀＋即時預覽） |
|---|---|---|---|
| `![x](<../resources/中文 目錄/p1.jpg>)` | ❌ 破圖 | ✅ | ✅ |
| `![x](../resources/%E4%B8%AD…/p1.jpg)`（百分號編碼） | ❌ 破圖 | ✅ | 未測 |
| `<img src="../resources/中文 目錄/p1.jpg">`（**定案**） | ✅ | ✅ | ✅（主檔 24/24 張） |
| `<img src="resources/…">`（vault 根相對）／`![[p1.jpg]]` wikilink | ❌（非檔案相對） | ❌ | ✅ |
| ASCII 無空格路徑（任一寫法） | ✅ | ✅ | ✅ |

Obsidian 會把 HTML `<img>` 的相對 src 依「md 檔所在資料夾」解析成 `app://…/絕對路徑`，所以定案寫法三種引擎都相容；**不需**另加 wikilink（wikilink 只有 Obsidian 認得，MPE／GitHub 會顯示成純文字）。

- 根因：markdown-it 把 md 圖片網址正規化成 `%XX`；MPE／crossnote 的 `resolveFilePath` 把它當檔案路徑再 `pathToFileURL` 一次 ⇒ `%25XX` 雙重編碼，檔案找不到。`<img>` 屬原始 HTML，不經正規化，只編碼一次。
- 定案：`<img src="原樣相對路徑" alt="…">`（`html.escape` 只跳脫 `& " < >`，**不做**百分號編碼）；資產目錄 `resources/{stem}/` 不改名（L6 同主幹）。
- 閘：`ImageGate`＝每個 `<img src>`／`![](…)` 相對孿生解析後檔案存在，且 `![](…)` 路徑不得含空格或非 ASCII。

## 3. FigureLabelLaw（`圖片N：` 必配裁圖）

`圖片N：` 只用於「頁面上確有可裁出的嵌入圖片」，且 md 在標籤正上方嵌那張裁圖：

```
<img src="../resources/{stem}/p{N}-{x0}-{y0}.jpg" alt="圖片一">

圖片一：{圖上文字}
```

判定（`hybrid_extract.pictures()`，資料取自 PyMuPDF `get_bboxlog()` 的 fill-image 物件與 bbox）：

| 條件 | 結果 |
|---|---|
| 頁 type=image，或任一可見非標誌圖 ≥ 50% 頁面 | 整頁圖頁：全頁不裁、不標，圖上文字直接當正文結構轉錄 |
| 被後繪圖蓋住（hidden）、跨頁頁角標誌 | 不算 |
| 面積 < 1% 頁面（圖示、徽章） | 不裁、不標，OCR 字併入正文（且不升標題） |
| 其上有可見文字層 span（頁首尾重複行除外）＝底圖 | 不裁、不標 |
| 與某底圖同尺寸（±2pt）＝卡片族 | 不裁、不標 |
| 其餘＝可標圖片；有圖上 OCR 字 | 裁圖＋`圖片N：`（依閱讀序編號） |
| 可標圖片但無可讀圖上字（如證書縮圖） | 不裁、不標（整頁圖已顯示） |

門檻校準（某企業簡介 C 版 24 頁）：圖示／徽章 0.0–0.5%、頁角標誌 1.2%（跨頁重複另判）、證書縮圖 1.9%、卡片底圖 2.8–4.6%、版面底板 31–34%、主體圖 67%（p12）、整頁圖 85–100%。1% 落在 0.5% 與 1.9% 之間；50% 與路線 B 的 img_cov ≥ 0.5 對稱——p12 的 67% 主體圖若裁出，等於重複一次頁圖。
路線 B 頁：`twin_splice.py --list` 第三欄給「可標圖片清單」（圖片N＝裁圖路徑＠bbox，或「無」）；片段中清單外的 `圖片N：` 由 `md_struct.relabel_figs` 去標籤轉正文，清單內者上插 `<img>`。

## 4. BlockSpacingLaw（防 lazy continuation）

- 標籤段（`頁碼：`／`圖片N：`／`備註：`）前後必空行；清單與非清單段之間必空行。
- 反例（p18）：`- 導入緩慢` 下一行直接 `圖片五：` ⇒ CommonMark 視為上一清單項的延續行，渲染成縮排在清單裡。
- 去掉標籤後兩組清單相鄰 ⇒ 後者換清單符號（`-` ↔ `*`）並空行，保持兩個緊湊清單。
- `md_struct.fix_spacing`：A 頁在 `convert.render_blocks`、B 頁在 `twin_splice` 套用；`verify_twin` 的 `BlockSpacingGate` 以 `spacing_violations` 機械檢查。

## 5. LabelLaw（只三種，不贅字）

| 標籤 | 用於 |
|---|---|
| `頁碼：N` | 右下角純數字（文字層或 OCR，中心 x ≥ 0.85 頁寬、y ≥ 0.94 頁高），疊印去重，置頁尾；印出頁碼＝頁序也照標 |
| `圖片一：`… | 只限 §3 可標圖片（單行同列，多行成清單） |
| `備註：` | 小字附註（≤ 0.8×內文且在頁面下 1/4，頁尾重複行除外）；原文已帶「註：」「※」不再加 |

## 6. 路線門檻校準（HybridRoute）

樣本某企業簡介 C 版 24 頁：p12 img_cov 0.70／vis 65 ⇒ B；p13 0.70／375、p15 0.12／395、p11 0.07／672 ⇒ A。vis_chars 含頁尾與頁碼（約 55 字），150 留約 2.3 倍餘裕。

## 7. Noise／StructuredRender

$$\text{NoiseLaw（資料驅動，不寫死字串）}: \text{可辨識}\to\text{改標正確意義（頁碼）}；\;\text{跨頁同位置重複、面積}<5\%\text{、位於上／下 20\% 帶且未被蓋住的頁角小圖上之 OCR 字}\to\text{正文跳過，sidecar}\;\texttt{skipped: logo\_glyph}＋\text{理由}；\;\text{頁角 1–3 拉丁字母低信心}\to\texttt{noise\_short\_latin}；\;\text{頁尾滲入表格末列}\to\text{移回文字行}$$

$$\text{StructuredRender（md\_struct.py）}: \text{標題}\Leftarrow\text{字級／公文序號（壹＞一、＞(一) 單調）／頁標題帶}；\text{換行續接成段}；\text{清單}；\text{卡片「標籤 數字」粗體}；\text{GFM 表格：多列表頭併列、跨欄表頭無子頭只留首欄、rowspan 重複、colspan 置首格、假欄（表頭空＋表身空）與假列（只剩延續中的 rowspan 值）刪除}；\;\text{VLM 自帶 md 原樣保留}$$

$$\text{ColumnEdge：段落續接的欄寬右界不納入頁首尾（furn）行}（\text{p13 頁尾比卡片欄寬 25pt，「…或專案／獎勵金…」被誤斷兩段}）；\;\text{SpanIntegrity：一個 span 的字只歸一格（中心所在格），格文字字數}\neq\text{中心在格內 span 字數}\Rightarrow\text{以 span 重組}（\text{p16「（委託驗證）」的「）」溢出格界被切進右格}）；\;\text{CellList：格內}\geq2\text{ 行以同一「詞＋編號：」起頭}\Rightarrow\text{這些行前}\;\texttt{<br>}（\text{編號6：／編號11：／編號12：}）$$
