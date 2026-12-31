---
name: docx-checkpoint-create
description: "查核點→功能驗收型查核文件：主檔md→交件版md（預設）→docx→QA閘。Trigger: 查核文件, 查核點"
argument-hint: "[查核點代碼 如A1-1] [--plan 計畫書.md] [--format-ref 參考docx/md目錄] [--material 設計/實測素材目錄] [--task 任務目錄]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
iteration: eternal
references: [skills-contract]
related: [note-to-docx, docx-revise, docx-finalize, image-create, images-contract, deck-create, sheet-create]
scope: tool
entry: note-to-note
---

# Docx Checkpoint Create
## 定義
$$\text{DocxCheckpointCreate} = \text{Parse} \to \text{DefExtract} \to \text{SkeletonSelect} \to \text{Draft}_{md} \to \text{FigureLaw} \to \underbrace{\text{Submit}_{md}}_{\text{預設}} \to \underbrace{\text{note-to-docx}_{checkpoint}}_{v_1} \to \text{QA}_{G1..G15} \to \text{Deliver} \to \underbrace{\text{docx-revise}_{rebase}}_{v_{n+1}}$$

$$\text{通用律}: \text{格式} \leftarrow \text{格式參考}；\text{內容} \leftarrow \text{本計畫自身}；\text{兩者不得互相滲入}；\;\text{docx 族主體在前}：\texttt{docx-\{checkpoint-create,revise,finalize\}}$$

## 規則
### 模式律（ModeLaw）
$$\text{Mode} = \begin{cases}\textbf{交件版（預設基底）} & \to \text{主檔 md（含紫底／Prompt／待補清單）}\xrightarrow{\texttt{submit\_md.py}}\{stem\}（交件版）.md \to \text{docx}；\;\text{改內容只改主檔，交件版恆重產} \\ \text{完整版} & \to \text{未建立，需要時再加}\end{cases}$$

$$\text{SubmitWriteLaw（交件版寫作原則）}: \text{功能導向}\wedge\text{對齊計畫書查核要點}\wedge\text{60–80 分即可}\wedge\text{日期最細到月上／中／下旬}\wedge\text{數字用概數}\wedge\neg\text{「待補／後續補入」}\to\text{「預計／規劃」句}\wedge\text{專有名詞先一句白話}\wedge\text{表格只列關鍵 3–6 列}\wedge\neg\text{無佐證之已完成宣稱}$$

$$\text{去 AI 味}=\text{段落敘述為主}\wedge\neg\text{口號式條列}\wedge\neg\text{分號堆疊多個子句}；\;\text{通用願景律 VisionLaw（主檔撰寫與 Step 7 回饋改稿皆 MUST 先讀寫作律 §二）：日期寫範圍／上中下旬、數量寫量級或定性（查核指標實測值除外）、只寫現行做法不寫演變、驗收佐證止於功能達成＋效益、佐證索引不寫更新時點（QA W4 警示確切日期與 }\ge3\text{ 位數精確計數）}$$

### 取向律（OrientationLaw）
$$\text{查核文件} = \text{功能驗收查核型}：\text{讀者}=\text{科專／數發部委員}；\;\text{內容}=\{\text{建了什麼功能},\text{怎麼開發（概述層）},\text{怎麼驗收},\text{佐證（截圖／測試結果／日誌）}\}$$

$$\neg\{\text{資料表欄位清單},\text{DDL},\text{程式碼區塊},\text{API 內部},\text{演算法推導}\}\;\text{除非 KPI／查驗方式明文要求，且僅概念層（實體清單＋關聯圖，不列欄位型別）}$$

規模：3,500–6,000 字、6–10 張圖，圖表重於文字。密度（S/T/L/V＝低；D＝中）與取捨 → `references/checkpoint-doc-skeletons.formula.md` §一。

### 禁區（FORBIDDEN，取向律之排除項同列）
$$\neg\begin{cases}
\text{格式參考的內容（數據、結論、專案名）寫進本計畫文件}\mid\text{預填量化實測數字}\mid\text{假截圖／假數據}\\
\text{含文字／數字／流程／架構／畫面示意的圖交給生圖模型或寫生圖 Prompt}\mid\text{實測結果／實際畫面用生成圖}\mid\text{手刻圖不留 }\texttt{img/src/}\text{ 原始檔}\\
\text{代碼、名稱、預定時間與計畫書不一致}\mid\text{改寫計畫書指標文字}\\
\text{以黃底標示待補或生圖 Prompt}\mid\text{待補未用紫底}\mid\text{英文生圖 Prompt}\mid\text{Prompt 集中附錄}\\
\text{資料表欄位清單、DDL、程式碼區塊進一般查核文件（取向律）}\\
\text{md／txt 放 resources，或 docx／圖放 references}\mid\text{保留第二套渲染器}\\
\text{直接改交件版 md（衍生檔）}\mid\text{交件版 residual 未清（exit 3）即轉 docx}\mid\text{交件版寫具體日期、精確數字、無佐證之已完成事項}\\
\text{QA 閘未過（exit}\neq0\text{）即交付}\mid\text{就地覆寫已定稿版本}\mid\text{金鑰／個資未遮罩}
\end{cases}$$

$$\delta(\text{docx-checkpoint-create}) = \text{Parse} \to \text{DefExtract}(\text{逐字}) \to \text{Skeleton}(S,T,L,V\!:\!\text{低};D\!:\!\text{中}) \to \text{Draft}(\text{功能驗收取向};\text{待補}\to\text{紫}) \to \text{Figure}(\texttt{images-contract}\,\S十\;R1/R2/R3 \oplus \text{查核落地：}\texttt{img/src}\text{、紫底截圖位、中文四欄 prompt 原位}) \to \text{Submit}(\text{預設；residual exit }0) \to \text{note-to-docx}_{checkpoint}(v_1) \to \text{QA}_{G1..G15}(\text{exit }0) \to \text{Deliver} \to \text{docx-revise}_{rebase}(v_{n+1})$$

$$\text{迭代}: \texttt{iteration: eternal}\to\text{每輪實戰回寫寫作律＋QA 閘}$$

## 架構
scripts：qa_checkpoint.py、sample_checkpoint.md、submit_diff.py、submit_md.py｜references：checkpoint-doc-qa-gates.formula.md、checkpoint-doc-skeletons.formula.md、checkpoint-doc-writing-laws.formula.md（關係見流程）。

## Step 1: Parse（輸入）
$$\text{Input} = \text{計畫書 md（查核點 SSOT）} + \text{代碼} + \text{格式參考} + \text{素材}；\;\text{缺代碼或計畫書} \to \text{Ask}；\text{缺格式參考／素材} \to \text{以紫底【待補】進行，不阻塞}$$

> **StrongRef**：What＝封面律＋寫作律（紫底／配圖分流與手刻工具／生圖 prompt／命名／配置）／When＝Step 1 抽封面、Step 3 撰寫 md／**MUST** 讀取 `references/checkpoint-doc-writing-laws.formula.md`。

## Step 2: DefExtract → SkeletonSelect
$$\text{Def}(code) = \{\text{名稱},\text{預定完成時間},\text{工作內容},\text{查核指標}_{量化},\text{查驗方式}\}\leftarrow\text{計畫書逐字}；\;\text{Skeleton}=f(\text{查驗方式})\in\{S,T,L,D,V\}\;(\text{MUST 讀 }\texttt{references/checkpoint-doc-skeletons.formula.md})$$

> **StrongRef**：What＝查驗方式→骨架／密度／圖型對照＋固定骨架／When＝Step 2 選骨架／**MUST** 讀取 `references/checkpoint-doc-skeletons.formula.md`。

## Step 3: Draft（md 草稿）
- 固定骨架：封面 → 修訂紀錄 → 目錄 → 壹 概述（基本資料＋5 欄對照表）→ 主體章（尾標「（對應驗收項次 N）」）→ 結論表 → 附錄（佐證索引＋待補清單）；一級章不增刪；每章三段＝功能說明 → 開發方式（概述）→ 驗收方式與佐證。
- 內容只寫本計畫；素材無據者寫待補（紫底）；實際情形只寫已發生且可佐證之事實，未實測＝【待實測】。
- **紫底律**：凡需使用者或他人動作者一律紫（`[…]{.attn}`／`::: attn`），禁用黃（黃屬 docx-revise 原文刪改標記）。清單 → 寫作律 §六。
- 範本 → `scripts/sample_checkpoint.md`。

## Step 4: FigureLaw（圖表律）

$$\text{Figure} = \text{FigureRoute}_{\texttt{images-contract}\,\S十}（\text{全域 SSOT：R1 含字→手刻｜R2 實況→真截圖｜R3 意象→手刻}\succ\text{本機生圖}\succ\text{生圖 Prompt}；\text{本 skill 不自抄判定表}）\oplus \text{查核落地}$$

查核落地（本 skill 專屬）：R1 手刻＝`images-contract` §十一 FigureKit（`preset='report'`；core-image 包），定位：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; FK=$(xpkg images-contract scripts/fig_handdraw.py) || exit 3`（XpkgSh v1；`fig_mock.css` 同目錄），原始檔 `img/src/` 可重產，示意畫面圖說標「（示意畫面）」；R2 未就緒＝圖位＋題註＋紫底【待補：…截圖】；R3 第三順位＝原位 `::: attn` 中文四欄生圖 Prompt（使用者外部生成後嵌入），僅中文、無附錄彙整。配色與命名 → 寫作律 §四。題註「圖 {章}-{序} …」；量化目標值只在驗收標準欄，實測欄恆為【待實測】。

## Step 4b: Submit（交件版 md，預設 MUST）

$$\texttt{python3 scripts/submit\_md.py \{stem\}.md [\{stem\}（交件版）.md] [--rules r.json]}\to\text{ResidualGate exit }0$$

轉換：紫底待補→預計／規劃句（依標籤關鍵字；`--rules` 可加本案對照）、生圖 Prompt→預計提供句、刪待補清單節與原始碼位置列、表格【待實測】依欄名（達成度類→判定，其餘→取得）、一般紫底去標記留字、圖片改相對交件版 md 路徑。residual＞0 → exit 3，回主檔修後重產。示意畫面圖放 `img/mock-{圖號}.png`、圖說加「（示意畫面）」。

迭代審閱：`python3 scripts/submit_diff.py {舊交件版}.md {新交件版}.md [out] [--force-img a.png]`→`.diff.md`（黃刪除線＝刪、藍＝新增／修改、藍【圖片更新】＝換圖）；只供人審，不轉 docx。

## Step 5: ToDocx（v1）與檔案配置

$$\texttt{python3 \$(python3 \$\{CLAUDE_SKILL_DIR\}/../docx-revise/scripts/ntd\_locate.py --print md\_to\_docx) \{stem\}（交件版）.md --template checkpoint}\to\texttt{\{task\}/resources/deliverables/\{code\}/\{stem\}（交件版）\_v1.docx}$$

交件版與主檔分屬兩條版本鏈（note-to-docx 依含標籤之完整 stem 計號），互不擋。

> 跨 plugin 相依：`note-to-docx` 屬 tool-note 套件，以 `docx-revise/scripts/ntd_locate.py` 解析（env `NOTE_TO_DOCX_DIR` > 同層兄弟 > plugin cache `tool-note/<最高版>` > FOS 開發佈局 > `$KC_ROOT`），找不到即中止並提示安裝 tool-note。

$$\text{配置律}：\texttt{\{task\}/references/deliverables/\{code\}/}\{stem\}[（交件版）].md,\ .diff.md,\ .todo.md,\ .qa.txt\;(\text{僅 md／txt})\;\perp\;\texttt{\{task\}/resources/deliverables/\{code\}/}\{stem\}\_v\{n\}.docx,\ \texttt{img/}\;(\text{非 md／txt})；\text{同 stem、同子目錄名}$$

版面（A4、標楷體／TNR 12pt、行距 1.25、段後 8pt、置中裸頁碼且封面／目錄不編、H1 換頁、TOC 欄位經 Word 更新、圖寬 ≤15.5cm 直式、圖文字約 11–12pt）由 `note-to-docx` 的 checkpoint 模板實作，本 skill 不重複實作；`md2docx.py` 已退役（僅存 `archived/checkpoint-doc-create/`）。

## Step 6: QA 閘（交付前 MUST）

$$\texttt{python3 scripts/qa\_checkpoint.py --md X.md --plan 計畫書.md [--docx X\_v1.docx] [--todo-out X.todo.md]}\to\text{exit }0$$

`--md` 恆用主檔（G10／G11 判紫底與 Prompt）；交件版另由 Step 4b ResidualGate 把關。

$$G_{1..9}\;(\text{內容／結構／docx 可開／機敏／封面})\wedge G_{10}\,\text{待補皆紫}\wedge G_{11}\,\text{中文 prompt 原位}\wedge G_{12}\,\text{目錄有效}\wedge G_{13}\,\text{取向}\wedge G_{14}\,\text{檔案配置}\wedge G_{15}\,\text{檔名空格}\;(\text{細則 MUST 讀 }\texttt{references/checkpoint-doc-qa-gates.formula.md})$$

> **StrongRef**：What＝G1–G15 判定表與用法／When＝Step 6 跑 QA 與解讀失敗時／**MUST** 讀取 `references/checkpoint-doc-qa-gates.formula.md`。

## Step 7: Deliver + Iterate

$$\text{Deliver}=\{\text{docx 全路徑},\text{md 路徑},\text{QA 輸出},\text{待補清單},\text{人審項}\}；\;\text{回饋}\to\text{改主檔 md}\to\texttt{submit\_md.py}\to\texttt{docx-revise \{stem\}（交件版）.md --rebase-md --template checkpoint}\to\{stem\}\_v\{n+1\}\;(\text{黃原文刪改／綠既有異動／藍本輪異動})\to\text{QA}$$

$$\text{Mirror}：\text{每版（}v_{n}\text{／final）產出後自動複製到最新版鏡像資料夾、只留最新版}；\;\text{設定}=\texttt{TASK.md}\;\texttt{resources\_mirror: \{desktop\}/子資料夾}\;(\text{SSOT}=\texttt{resources-mirror})$$

$$\text{提交檔}：\texttt{【單位】V\{N\} \{code\} \{名稱\}報告.docx}\;(V_N=\text{正式登報版次，預設 V1；}\neq\_v\{n\}\text{ 編輯迭代})=\text{copy}(\{stem\}\_v\{n\}\text{ 或 }\_final)；\;\text{去標記版}\leftarrow\texttt{docx-finalize}\;(\text{使用者指定 final 時})；\;\text{版本律}：V_n\text{ 不就地覆寫}$$

