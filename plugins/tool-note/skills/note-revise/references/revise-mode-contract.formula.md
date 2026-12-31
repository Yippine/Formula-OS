---
title: "*-revise 共用模式契約（迭代式／累積式＋色彩語意＋圖片規則）"
scope: "docx-revise（tool-office）× note-revise（tool-note）共用 SSOT；兩方 SKILL.md 以路徑引用，不複製"
created: 2026-11-05
origin: "task 260101-demo-db1bb9 i02（使用者 261028 原話＋writer 003 Q1／Q2 裁決）"
---

# *-revise 共用模式契約

$$\text{ReviseFamily}=\{\texttt{docx-revise},\;\texttt{note-revise}\}；\;\text{同兩模式}\wedge\text{同旗標}\wedge\text{同語意名}；\;\text{細節依載體}（\text{docx 底色}\mid\text{md 字色}）\text{可不同}$$

## §1 模式定義

$$\text{Iterative}（\text{迭代式，預設}）: \text{Base}=\text{Accept}(v_n)；\;v_{n+1}=\text{Mark}(\text{Base}\to\text{新版})；\;\text{標記}\in\{\text{Deleted},\text{New}\}；\;\text{前版標記一律不延續}$$

$$\text{Cumulative}（\text{累積式}）: \text{Base}=\text{Accept}(v_b)\;（b\;\text{須先選定，}1\le b\le n）；\;\text{三方}：\begin{cases}\text{新版}\setminus\text{Base}\wedge\in\text{Accept}(v_n) & \to\text{Prev（過去差異）}\\ \text{新版}\setminus\text{Base}\wedge\notin\text{Accept}(v_n) & \to\text{New（本輪差異）}\\ \text{Base}\setminus\text{新版} & \to\text{Deleted（不分輪次，單一紅（字色）／黃底（待審））}\\ \text{改了又改回 Base} & \to\text{不標}\end{cases}$$

$$\text{Attention}（\text{兩模式共用，非修訂標記}）: \text{需注意／詢問 PM、主管或他人確認覆核的內容}；\;\text{由作者寫在來源}；\;\text{對 Accept／Reject 文字相等中性}；\;\textbf{紫優先}：\text{與任一修訂狀態重疊}\to\text{顯示紫，狀態由 class／樣式 ID 辨識，Deleted 仍保留刪除線}$$

$$\text{格式差異（粗體、字型、欄寬、版面）不標，只標文字}；\;\text{純空白差異不標}；\;\text{比對粒度}=\text{CJK 逐字、ASCII 逐詞},\;{\le}2\text{ 字夾縫併入（GranularLaw）}$$

## §2 旗標與判定順序

| 旗標 | 值 | 語意 |
|---|---|---|
| `--mode` | `iterative`｜`cumulative` | 本輪模式；之後由文件記錄自判，不必每輪帶 |
| `--baseline` | `vN` 或 `N` | 累積式基底版號；單給 `--baseline` 隱含 `--mode cumulative` |

$$\text{ModeResolve}: \text{旗標}\succ\text{基底版（}v_n\text{）記錄}\succ\text{預設 iterative}；\;\text{與記錄不同}\to\text{本輪切換，異動清單首行印「模式切換 A→B」}$$

| 情境 | 行為 | exit |
|---|---|---|
| `--mode cumulative`（或記錄為 cumulative）但無 `--baseline` 且記錄無基底 | 中止，列出可選版號，請先選定基底 | 3 |
| `--mode iterative` ＋ `--baseline` | 互斥 | 2 |
| `--baseline` 指向不存在的版本、或 `b>n` | 中止 | 2 |
| 記錄 cumulative、`--baseline` 與記錄不同 | 本輪重定基底，首行提示 | 0 |

**記錄位置**

| 載體 | 位置 | 欄位 |
|---|---|---|
| docx | custom property | `diff_mode`＝`iterative`｜`cumulative`；`diff_baseline`＝`v{b}`（iterative 為空字串）。`mode` 已被 `ops`｜`rebase-md` 佔用，**不得**改作他用 |
| md | 標記版 `{stem}_v{n}.md` frontmatter `revise:` | `diff_mode`、`baseline`（`v{b}`｜`null`）、`version`、`revised_from`、`source`、`source_sha256`、`revised_at`、`images`、`image_sha`、`view_sha256`、`stats` |

$$\text{LegacyInfer（docx 舊檔無}\;\texttt{diff\_mode}）: \texttt{mode=ops}\wedge\text{version}\ge2\to\text{cumulative},\;\texttt{diff\_baseline=""}（\text{沿用既有標記繼續轉綠}）；\;\texttt{mode=rebase-md}\to\text{iterative}；\;\text{無 mode（}v_1\text{）}\to\text{預設 iterative}；\;\text{推定結果印一行提示}$$

## §3 色彩語意表（語意名＝辨識依據；色碼只是外觀）

| 語意名 | 意思 | docx（`rStyle`＋`w:shd` 底色；soft／vivid） | md（class＋字色） | md 標記 |
|---|---|---|---|---|
| Deleted | 被刪／被改的原文，保留＋刪除線 | `DocxRevDeleted` `FFFF00`／`FFFF00`＋刪除線 | `rev-del` `#D32F2F`（紅）＋刪除線 | `<del class="rev-del" style="color:#D32F2F">…</del>` |
| New | 本輪差異 | `DocxRevNew` `66CCFF`／`00FFFF` | `rev-new` `#1E88E5` | `<span class="rev-new" style="color:#1E88E5">…</span>` |
| Prev | 過去差異（只在累積式） | `DocxRevPrev` `B6F2B6`／`00FF00` | `rev-prev` `#388E3C` | `<span class="rev-prev" style="color:#388E3C">…</span>` |
| Attention | 需注意／詢問確認（非修訂） | `DocxAttention`／`DocxAttentionPara` `E1C4FF`／`CC99FF` | `attn` `#A855F7` | `<span class="attn" style="color:#A855F7">…</span>` |

$$\text{md 只標字色}（\text{渲染器不保證底色}）；\;\text{docx 只標底色}（\texttt{w:shd}，\text{禁}\;\texttt{w:highlight}）；\;\text{md 不用純黃 FFFF00 當字色（白底對比}\approx1.1\text{）}；\;\text{四字色淺／深主題對比皆}\ge3.7$$

$$\text{紫優先組合}: \text{docx}\;\texttt{DocxRev\{X\}\_\_DocxAttention}；\;\text{md}\;\texttt{<span class="attn rev-new|rev-prev" style="color:\#A855F7">}\mid\texttt{<del class="rev-del attn" style="color:\#A855F7">}$$

$$\text{md 降級保險}: \text{刪除一律}\;\texttt{<del>}（\text{GitHub 剝 style 後仍有刪除線}）；\;\text{行內不加文字前綴}；\;\text{只在圖片、程式碼／mermaid 區塊加}\;〔新〕〔刪〕〔前〕\;\text{標籤行}$$

**色碼 SSOT（程式）**：docx＝`note-to-docx/scripts/docx_style.py` `REV_THEMES`／`ATTN_FILL`（`docx-revise/scripts/revise_lib.py` `THEMES` 轉出）；md＝`note-revise/scripts/md_marks.py` `MD_COLORS`；`note-to-pdf/scripts/style-*.css` 的 `.rev-*`／`.attn` 色碼須與 `MD_COLORS` 相同（測試守）。

## §4 圖片規則

| 情境 | docx | md |
|---|---|---|
| 新圖 | 圖段落 `DocxBoxNew`（藍框） | 衍生圖 `{stem}_v{n}.assets/{名}.rev-new.png`（8px 藍框 `#1E88E5`）＋alt 前綴〔新〕＋下一行標籤 `〔新〕圖：圖說` |
| 刪圖 | 舊圖段落 `DocxBoxDeleted`（黃框，final 移除） | 衍生 `.rev-del.png`（8px 紅虛線框＋半透明＋對角線）＋alt〔刪〕＋標籤行 `<del>〔刪〕圖：圖說</del>` |
| 換圖 | 舊圖（刪）緊接新圖（新） | 同左，上下相鄰，不並排表格 |
| 過去新圖（累積式） | `DocxBoxPrev`（綠框） | 衍生 `.rev-prev.png`（綠框 `#388E3C`）＋標籤〔前〕 |
| 判同 | 內容雜湊或縮圖相似 | 同：sha256 相同或縮圖相似（24×24 灰階平均差 ≤8、長寬比差 ≤3%，且 64×64 平均差 ≤3、單點差 ≤48——同版面不同截圖不判同）；同路徑被覆蓋以 `image_sha` 記錄偵測 |

$$\text{原圖不動}；\;\text{衍生圖只放版本 assets}；\;\text{無法加框（SVG／遠端圖）}\to\text{只加標籤行並警告}$$

## §5 版本生命週期

| 載體 | 使用者編輯的檔 | 每輪產出 | 定稿 |
|---|---|---|---|
| docx | Word 中的 `v{n}`（`--ops` 回饋）或來源 md（`--rebase-md`） | `{stem}[（講義版）]_v{n+1}.docx` | `docx-finalize` → `_final.docx` |
| md | 乾淨的來源 md（唯讀於本 skill） | 標記版 `{stem}_v{n+1}.md`＋`{stem}_v{n+1}.assets/` | 來源 md 本身即乾淨定稿（不另產 final） |

$$\text{共同律}: \text{每輪必產新版號、禁覆寫}；\;\text{標記版自含新舊兩版}（\text{Accept}=\text{新版},\;\text{Reject}=\text{Base}）；\;\text{Verify}=\text{Accept}(v_{n+1})\equiv\text{新版}\wedge\text{Reject}(v_{n+1})\equiv\text{Base}\wedge\text{iterative 無 Prev}$$

## §6 待審模式（md，pending：單檔原地、無版本鏈）

$$\text{Pending}: \text{同一檔原地標記}；\;\text{Base}=\text{同目錄}\;\texttt{.\{檔名\}.reviewed.md}（\text{上次使用者審過的乾淨稿，單份}）；\;\text{Mark}=\text{iterative 語意對 Base}（\text{只有 New／Deleted，無 Prev}）；\;\text{審前每次 mark 都對同一 Base}\Rightarrow\text{標記累加}；\;\text{reviewed}\to\text{Base}\leftarrow\text{乾淨稿}\wedge\text{標記清零}$$

| 語意名 | md 待審樣式（底色主題） |
|---|---|
| New | `<span class="rev-new" style="background-color:#66CCFF;color:#1F1F1F">` |
| Deleted | `<del class="rev-del" style="background-color:#FFFF00;color:#1F1F1F">`（刪除線） |
| Attention 疊加 | 同上底色、字色 `#A855F7` |

$$\text{與 docx-revise 比對}: \text{docx-revise 有底色（}\texttt{w:shd}\text{）＋累積式，但每輪必產新版號}（\S5\text{ 共同律）}；\;\text{單檔原地＋審後歸零只屬 md Pending}；\;\text{Pending 檔的讀取端一律先 Accept（色碼 SSOT＝}\texttt{md\_marks.py MD\_BG}）$$

$$\delta(\text{revise-mode}) = \text{ModeResolve}(\text{旗標}\succ\text{記錄}\succ\text{iterative}) \to \text{Base}(\text{iterative}:\text{Accept}(v_n)\mid\text{cumulative}:\text{Accept}(v_b)) \to \text{Mark}\{\text{Deleted},\text{New},\text{Prev}^{cum}\}\oplus\text{Attention}^{紫優先} \to \text{Verify}(\text{Accept}\wedge\text{Reject}) \to v_{n+1}\;(\text{記錄}\;\text{diff\_mode}/\text{baseline})$$
