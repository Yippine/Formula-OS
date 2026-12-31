---
name: docx-revise
description: "docx 版本化修訂：--ops 回饋／--rebase-md md 重轉→_v{n+1} 差異標記；--mode 迭代式｜累積式（--baseline）；--template 變體；紫底注意標記保留"
argument-hint: "<md|docx> (--ops <ops.json> | --rebase-md [--md PATH] [--drop-hand-edits]) [--mode iterative|cumulative] [--baseline vN] [--no-pull] [--template default|handout|checkpoint] [--theme soft|vivid] [--mark-image N|all] [--layout-only] [--dry-run] [--no-verify] [--no-update-fields] [--mirror DIR|off]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: [skills-contract]
related: [note-to-docx, note-revise, docx-finalize, note-from-docx, deck-create, sheet-create]
scope: tool
entry: note-to-note
---

# Docx Revise
## 定義
$$\text{DocxRevise} = \text{Resolve} \to \begin{cases} \text{md} \wedge \nexists\,v_n & \to \text{chain}(\texttt{note-to-docx}) \to v_1 \\ \text{docx}\;\vee\;\text{md}\wedge\exists\,v_n & \to \text{Locate}(\max n) \to \begin{cases}\texttt{--ops} & \to \text{FeedbackGate} \to \text{Revise} \\ \texttt{--rebase-md} & \to \text{Render}(\text{新 md},\text{template}) \to \text{Diff}(v_n) \to \text{Mark}\end{cases} \to \text{Verify} \to \text{Deliver} \end{cases}$$

$$\text{生命週期}: v_1（\text{乾淨，無標記}） \to v_{n+1}（\text{cp}\;v_n；\begin{cases}\text{iterative：先接受}\;v_n\;\text{全部標記} \\ \text{cumulative：上版新}\to\text{舊（淡綠）}\end{cases}；\text{本輪新增}=\text{藍}；\text{改／刪原文}=\text{保留}+\text{黃}+\text{刪除線}） \xrightarrow{\texttt{docx-finalize}} \texttt{final}；\;\text{標記在編輯當下產生，不做事後 diff 基準}$$

> **StrongRef**：What＝迭代式／累積式定義、`--mode`／`--baseline` 判定順序、色彩語意（Deleted／New／Prev／Attention）、紫優先、圖片規則／When＝每次執行前與解讀標記時／**MUST** 讀取 `note-revise/references/revise-mode-contract.formula.md`（*-revise 共用 SSOT，屬 tool-note；docx 細節以本檔為準）。

## 規則
### FORBIDDEN
下列皆禁：
- 版號：覆寫既有版號、同版號疊多輪（每輪必產 `_v{n+1}`／`（講義版）_v{n+1}`）；同一 n 並存 `_v{n}` 與 `（講義版）_v{n}`；在 v1 加任何標記（v1 屬 `note-to-docx`）
- 標記：用 `w:highlight`（改用 `w:shd`）；以色碼辨識（改用 `rStyle`）；改變字型（沿用相鄰 run）
- 猜測：錨點 0 或多重命中仍續做（即報錯，回問使用者）；累積式未選定基底就猜版號；未經 FeedbackGate 對照表確認即套用操作
- 完成：跳過 verify_marks、或 rebase 後不看 `[例外]`／verify 就宣稱完成；交付 Reject／Accept 不符的檔
- 越界：修改來源 md；隱式觸發 final／回寫 md（屬 `docx-finalize`）

$$\delta(\text{docx-revise}) = \text{Resolve}(\text{md}\to\text{chain}\;\texttt{note-to-docx}\mid\text{docx};\;\text{Locate}=\max_n\,\text{跨 default／handout}) \to \text{ModeResolve}(\text{旗標}\succ\texttt{diff\_mode}\succ\text{Legacy}\succ\text{iterative}) \to (\text{FeedbackGate}(\text{Ops}\leftrightarrow\text{回饋})\mid\text{Render}(\text{新 md})\to\text{Diff}) \to \text{Apply}(\texttt{rStyle}+\texttt{shd}+\texttt{DocxBox}:\text{theme}(\text{soft}\mid\text{vivid})) \to \text{Verify}(\texttt{verify\_marks}\mid\text{Reject}{=}O\wedge\text{Accept}{=}N) \to \text{Deliver}；\;\text{NoOverwrite}\wedge\text{NoHighlight}\wedge\text{NoGuess}\wedge\text{StyleIdentified}\wedge\text{SingleVersionSpace}$$

## 架構
scripts：apply_ops.py、docx_revise.py、ntd_locate.py、rebase_lib.py、revise_lib.py、tests｜references：docx-revise-tables.md（關係見流程）。

## Step 1: Resolve（單一入口，使用者不手動 cp）
```
python3 ${CLAUDE_SKILL_DIR}/scripts/docx_revise.py <md|docx> (--ops ops.json | --rebase-md [--md PATH] [--mark-image N[,N…]|all] [--layout-only]) [--mode iterative|cumulative] [--baseline vN] [--template default|handout|checkpoint] [--theme soft|vivid] [--dry-run] [--no-verify]
```

$$\text{Locate} = \max_n\,\{\texttt{\{stem\}\_v\{n\}.docx}\cup\texttt{\{stem\}（講義版）\_v\{n\}.docx}\}（\text{跨變體取最大}\,n；\text{md 輸入：同目錄；}\texttt{references/}\to\texttt{resources/}\;\text{推斷，同}\;\texttt{note-to-docx}\;\text{OutPath}）；\;\text{docx 輸入}=\text{解析}\;\texttt{\_v\{n\}}\mid\texttt{（講義版）\_v\{n\}}\;\text{為基底}$$

$$\text{輸出}=\texttt{\{stem\}[（講義版）]\_v\{n+1\}.docx}；\;\texttt{--template}\;\text{省略}=\text{沿用基底變體}；\;\text{指定與基底不同}=\text{變體切換}（\text{default}\to\text{handout 產}\;\texttt{（講義版）\_v\{n+1\}}；\text{handout}\to\text{default 亦允許，印提示}）；\;\text{同}\;n\;\text{兩變體並存}\to\text{exit 2}$$

檔名律 SSOT＝`notes-contract` OutputNameLaw（stem 無 CJK 時標籤為 ` (handout)`）；舊檔 `_pro_v{n}`／`_pro_final` 仍可讀取（解析為 handout，不再產生）。

`note-to-docx` 屬 tool-note 套件，由 `scripts/ntd_locate.py` 跨 plugin 解析（env `NOTE_TO_DOCX_DIR` > 同層兄弟 > plugin cache `tool-note/<最高版>/skills/note-to-docx` > FOS 開發佈局 > `$KC_ROOT`；`--print scripts|skill|md_to_docx` 可查）。預設字型標楷體為可設定的地區預設（env `DOCX_DEFAULT_FONT` 覆寫），非硬性假設。

命名規則 SSOT＝`note-to-docx/scripts/docx_style.py`（`parse_version_name`／`parse_final_name`／`version_name`／`final_name`／`list_versions`／`version_conflicts`），三個 skill 不各自寫 regex；`revise_lib` 轉出。`--template` 在 `--ops` 模式只改檔名與 `template` 屬性（**不重繪版面**，會提示）；要換外觀用 `--rebase-md`。

$$\text{MirrorPullLaw（∵ 每版由前版 cp，手改才留得住）}: \text{Locate 後}\;\exists\,\text{鏡像目錄同名}\;v_n\wedge\text{內容}\neq\wedge\text{較新}\to\text{備份來源至}\;\texttt{archived/pre-pull/}\to\text{以手改版為基底}（\texttt{--no-pull}\;\text{關}）；\;\texttt{--rebase-md}\wedge\text{手改未併回 md}\to\textbf{exit 7}\;\text{列出}（\texttt{--drop-hand-edits}\;\text{才放行}）；\;\text{鏡像刪舊副本前：與來源同名檔不同}\to\text{視為手改，保留不刪}$$

> **StrongRef**：What＝輸入情境（md／`_v{n}`／`_final`／變體並存／互斥旗標）→ 行為與 exit 碼 0／2／3／4／5／7／When＝Resolve 判定基底與解讀失敗碼時／**MUST** 讀取 `references/docx-revise-tables.md` §Resolve 套用。

## Step 1b: Mode（`--mode iterative|cumulative`、`--baseline vN`；契約 §1–§2）
$$\text{ModeResolve}=\text{旗標}\succ v_n\;\text{custom property}\;\texttt{diff\_mode}／\texttt{diff\_baseline}\succ\text{LegacyInfer}\succ\text{iterative}；\;\text{單給}\;\texttt{--baseline}\Rightarrow\text{cumulative}；\;\text{cumulative 無基底可用}\to\textbf{exit 3}\;\text{列可選版號}；\;\texttt{--mode iterative}+\texttt{--baseline}\to\text{exit 2}$$

$$\text{LegacyInfer（舊檔無}\;\texttt{diff\_mode}）: \texttt{mode=ops}\wedge v\ge2\to\text{cumulative}（\texttt{diff\_baseline=""}，\text{沿用既有標記}）；\;\texttt{mode=rebase-md}\to\text{iterative}；\;\text{無}\;\texttt{mode}\to\text{iterative}；\;\text{推定印一行提示}$$

| 路徑 × 模式 | Base | 做法 |
|---|---|---|
| `--ops` × iterative | `Accept(v_n)` | cp 後先接受全部標記（刪 Deleted run／`DocxBoxDeleted` 圖段、清 New／Prev 與外框；注意標記保留）→ 套 ops，只產黃刪＋藍 |
| `--ops` × cumulative（延續同基底） | 記錄的 `v_b` | 現行做法：藍轉綠（`rotate_marks`）→ 套 ops |
| `--ops` × cumulative（新選基底 `b`） | `v_b` | `b=n`：先接受全部標記再套 ops；`b=n-1` 且 `v_n` 以 iterative 由 `v_{n-1}` 產出：直接藍轉綠；其他 `b` → exit 2（改用 `--rebase-md`） |
| `--rebase-md` × iterative | `Accept(v_n)` | 現行做法 |
| `--rebase-md` × cumulative | `Accept(v_b)` | 新 md 對 `Accept(v_b)` 比對；新增／修改處若 `Accept(v_n)` 已有 → 綠（Prev），否則藍（New）；Verify (a) 改為 `Reject=Accept(v_b)` |

兩種模式都寫自訂屬性 `diff_mode`、`diff_baseline`（iterative 為空字串）；`mode` 只記 `ops`｜`rebase-md`，不記迭代式／累積式。模式與記錄不同時，異動清單首行印「模式切換 A→B」。

## Step 2: Theme（旗標 `--theme soft|vivid`，省略＝soft）
| 標記 | 字元樣式（辨識依據） | soft（預設） | vivid |
|---|---|---|---|
| 被改／刪原文 | `DocxRevDeleted` ＋刪除線 | `FFFF00` | `FFFF00` |
| 既有異動（上版新增） | `DocxRevPrev` | `B6F2B6` | `00FF00` |
| 本版新異動 | `DocxRevNew` | `66CCFF` | `00FFFF` |

色樣權威：`assets/color-swatch-by-user.docx`（使用者定案；舊 `assets/color-swatch.docx` 僅留存，Archive≠Delete，不再採用）。

$$\text{辨識}\perp\text{色碼}：\text{每個標記 run 帶字元樣式}\;\texttt{rStyle}\in\{\texttt{DocxRevDeleted},\texttt{DocxRevPrev},\texttt{DocxRevNew}\}\;(\text{寫入}\;\texttt{styles.xml})；\;\text{藍轉綠、verify、final 去標記全靠樣式，換主題後仍認得舊標記}$$

$$\text{換主題}=\text{既有標記依新主題重新上色（樣式定義}+\text{run 直接}\;\texttt{w:shd}）；\;\texttt{w:shd}=（val=clear, fill=色碼）；\;\text{run 原有字元樣式（Hyperlink／VerbatimChar）→ 衍生樣式}\;\texttt{DocxRevX\_\_S}\;\text{保留}$$

## Step 2b: Attention（紫底注意標記；**非修訂標記**，語意見 note-to-docx「注意標記」）
$$\texttt{DocxAttention}\,(\text{run})\mid\texttt{DocxAttentionPara}\,(\text{段落})\;\xrightarrow{\text{revise}}\;\text{保留且紫底優先}：\;\text{run 被標 New／Prev／Deleted}\to\texttt{DocxRevX\_\_DocxAttention}\,(\text{狀態由樣式 ID 辨識；直接}\,\texttt{shd}\,\text{與樣式皆紫})；\;\text{新增注意段落}\to\texttt{DocxBoxNew\_\_DocxAttentionPara}\,(\text{藍框}+\text{紫底，段內 run 亦紫底})；\;\text{New}\to\text{Prev}\,\text{轉換仍紫}$$

$$\text{FillAttentionLaw}: \texttt{replace}\wedge\text{錨點整段}\subseteq\text{紫底注意 run（待填【　】）}\to\text{視為已填寫，新文字}=\texttt{DocxRevNew}（\text{藍，不繼承紫}）；\;\text{仍待確認才加}\;\texttt{"keep\_attention": true}（\text{保留紫}）；\;\text{不適用格}\to\texttt{cell\_slash}（\text{斜線框線，非文字不標記}）$$

$$\text{Verify／Rebase}：\text{注意標記}=\text{中性格式}（\text{不影響 Accept／Reject 文字相等；只改注意標記而文字不變}\ne\text{文字差異，不標}）；\;\text{注意段落不套「外框種類}={\text{內容標記種類}}\text{」檢查}（\text{段內可有後續輪次 New／Deleted}）$$

**checkpoint 變體**：檔名無標籤；變體以 custom property `template` 判定（`file_variant`），同 n 的 default 與 checkpoint 不並存（同檔名）。產出後以 Word 更新 TOC／SEQ／PAGE（`--no-update-fields` 關閉；Word 不可用→`updateFields` 旗標）。目錄欄位涵蓋的段落（`TOC`／圖表目錄）自錨點搜尋、rebase 比對、verify 排除（內容隨標題與頁碼變動）。md 在 `{task}/references/**` 時版本檔搜尋先找 `{task}/resources/**`（鏡像）再找同目錄。**Word 存檔注意**：Word 會由樣式「名稱」重推 styleId（「Doc Rev New」→`DocRevNew`、衍生 ID 的 `__` 被去掉），故新建修訂樣式**名稱＝ID**，且 `parse_style_id`／`parse_box_id` 對 `DocxRevNewDocxAttention` 這類去 `__` 後的 ID 以前綴還原；舊檔（名稱有空格者）若被 Word 存檔，標記辨識會失效。

## Step 3: Revise（cp → 依模式「接受標記」或「藍轉綠」→ 套 ops）

$$\texttt{cp}\;v_n \to v_{n+1}；\;\text{前版標記依 Step 1b 表處理}（\text{接受}=\texttt{revise\_lib.accept\_marks}，\texttt{docx-finalize}\;\text{同源；藍轉綠時黃底刪除內容保留至 final}）；\;\text{custom properties}：\texttt{version}{=}n{+}1,\;\texttt{revised\_from}{=}v_n,\;\texttt{diff\_mode},\;\texttt{diff\_baseline},\;\texttt{theme},\;\texttt{revised\_at}$$

$$\text{FeedbackGate}: \text{回饋（NL）} \to \text{Ops}[\{\text{op},\,\text{anchor},\,\text{text}\}] \to \text{對照表（回饋項} \leftrightarrow \text{操作；ops 的 note 欄）} \xrightarrow{\text{user 確認}} \text{Apply}；\;\text{未確認不套用；可先}\;\texttt{--dry-run}\;\text{驗錨點}$$

> **StrongRef**：What＝op 種類／必填欄位／效果與共用欄位（occurrence、note、錨點搜尋範圍）／When＝FeedbackGate 把回饋轉 Ops、或解讀 exit 4 時／**MUST** 讀取 `references/docx-revise-tables.md` §Ops 套用。

$$\text{新插入文字沿用相鄰 run 的}\;\texttt{rPr}（\text{字型字級不變；預設字型由}\;\texttt{note-to-docx}\;\text{決定，標楷體}）；\;\text{run 被 Word 拆碎}\to\text{跨 run 切割}（\text{含}\;\texttt{lastRenderedPageBreak}\;\text{的 run 照切}）$$

## Step 3b: Rebase（`--rebase-md`：md 已改好或要換版型，免寫 ops）

$$\text{Rebase}: \text{新 md}\xrightarrow{\texttt{note-to-docx.convert}(\text{template})}\text{新文件 }N；\;\text{基底 }O=\text{Accept}(v_n)（\text{cumulative}=\text{Accept}(v_b)，\text{藍綠判定見 Step 1b 表}）；\;\text{Blocks}(\text{段落｜表格列｜圖片段落})\xrightarrow{\texttt{difflib}}\{\text{equal},\text{new},\text{del},\text{replace}\}$$

$$\text{產出物}=N\;\text{的版面與內容}+\text{標記}；\;\textbf{格式差異（字型／字級／欄寬／版面）不標}，\text{只標文字}；\;\text{正規化}=\text{去 emoji}\circ\text{合併空白}\circ\text{去頭尾空白}（\text{handout 去 emoji 不致假差異}）$$

> **StrongRef**：What＝比對結果（equal／新增／刪除／replace 相似與不相似／圖片／表頭列）→ 標記與插回方式、圖片外框樣式 `DocxBox*`／When＝解讀 rebase 標記或排查標記位置時／**MUST** 讀取 `references/docx-revise-tables.md` §Rebase 套用。

自訂屬性：`version=n+1`、`revised_from=基底檔名`、`mode=rebase-md`、`diff_mode`、`diff_baseline`、`template`、`theme`、`source_md_sha256`（新 md）、`revised_at`。cumulative 時基底 `O=Accept(v_b)`，另以 `Accept(v_n)` 判定新增／修改屬本輪（藍）或過去（綠）。

$$\text{VerifyRebase}: (a)\;\text{Reject}(v_{n+1})=O；\;(b)\;\text{Accept}(v_{n+1})=N；\;(c)\;\text{本輪 New}\neq\varnothing；\;(d)\;\text{外框種類}=\text{其內容 run 標記種類}；\;\text{失敗}\to\text{exit 5 並列差異}$$

(a)(b) 以扁平序列（段落／列「A｜B」／`[IMG]`）比對；表格結構改變而以段落插回造成的**順序差異**允許（多重集合相等＋序列相似度 ≥0.9），並逐項列為 `[例外]`。

`--layout-only`：本輪只修版面、文字無差異（如 note-to-docx 修圖片／表格分頁／頁尾），略過「本輪新增非空」檢查，不標任何文字記號。`--mark-image N[,N…]|all`：強制把內文層第 N 張圖（文件順序，1 起算）標為本輪新增（藍框＋藍 run，其後圖說一併）——用於版面修正使「原本在 Word 看不到／被裁掉」的圖首次可見（rebase 以縮圖判相同，不會自動標）；verify 的 Reject 視圖會還原該圖。DocxBox* 衍生樣式 basedOn 原樣式，會繼承 1.25 倍行距而讓含圖段落在 Word 被推出頁面，故 `box_paragraph` 對含圖段落另寫**段落層單行距**；舊圖插回另限高≤直向可用高×0.9。驗收一律 Word 實機（`note-to-docx/scripts/word_render.py --check`）。

**已知限制**：①iterative（預設）以 `Accept(v_n)` 為準，**前版綠／藍標記不延續**；要延續請用 `--mode cumulative --baseline vB`；②清單編號／項目符號變動、圖說、超連結目標、格式差異不偵測；③欄數不同的表格不做逐格配對（舊列整批黃刪、新表整批藍）；④圖片以縮圖相似判同，同圖微調會被視為相同；⑤跨 section 的舊圖插回位置由「上一個區塊」決定，版面需目視；⑥同一輪 md 只改版型而文字未變 → New 為空 → exit 5（檔仍產出，可棄用）。

## Step 4: Verify（`--ops`：`scripts/verify_marks.py <v{n}> <v{n+1}>`，docx_revise 產出後自動跑；`--rebase-md` 見 Step 3b）

$$\text{Verify}: \text{全文}(v_{n+1}\setminus\text{本輪}\,\texttt{New})\;=\;\text{全文}(v_n)\;\text{逐段}（\text{圖片序列同理}）；\;\text{逐字標記遷移}：\varnothing\to\{\varnothing,D\},\;\{\text{New},\text{Prev}\}\to\{\text{Prev},D\},\;D\to D；\;\text{本輪}\,\texttt{New}\,\text{不得為空}$$

$$\text{iterative}：\text{舊側改用}\;\text{Accept}(v_n)（\text{記憶體內接受標記，}\texttt{verify(old, new, accept\_old=True)}）\Rightarrow\text{遷移只剩}\;\varnothing\to\{\varnothing,D\}；\;v_{n+1}\;\text{出現 Prev}\to\text{失敗}$$

$$\text{等價}：\text{Accept}(v_n)\;\text{vs}\;\text{Accept}(v_{n+1})\text{ 的差異}\subseteq\text{本輪藍底}\cup\text{本輪新增黃刪}；\;\text{未標記差異（使用者在 Word 手改）→ 列出並 exit 1，不靜默吞掉}$$

限制：Word 內在標記 run 中打字會沿用標記樣式而「看似已標記」；v{n} 內既有的手改屬基線不可見。

## Step 5: Deliver

**Mirror**（verify 通過後）：複製到最新版鏡像目錄、刪同文件舊副本；設定（`resources_mirror:`／`resources_mirror_routes:`／env `RESOURCES_MIRROR_DIR`）與防呆 SSOT＝`resources-mirror`（`--mirror DIR|off`；verify 失敗不鏡像；鏡像失敗只警告）。腳本印出：`{stem}[（講義版）]_v{n+1}.docx` 路徑＋本版異動清單（markdown 表：操作／位置／原文／新文／對照回饋）＋verify 結果。使用者明說 final 才走 `/docx-finalize`。

---

