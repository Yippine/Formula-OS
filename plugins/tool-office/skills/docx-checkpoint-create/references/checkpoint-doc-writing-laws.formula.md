# 查核文件寫作律（docx-checkpoint-create 參考，v2.0）

> What＝封面律＋取向／紫底／配圖分流（手刻→本機生圖→Prompt）／圖／命名／配置寫作律；When＝Step 1 讀封面、Step 3 撰寫 md；**MUST** 讀取。僅含通用、非專案特定者。

## 一、封面律

$$\text{封面抬頭}=\text{計畫書封面原文}（\text{主管機關},\text{平台計畫名},【\text{補助計畫名}】,\text{計畫名稱},\text{公司名稱},\text{計畫管理單位}）；\neg【待補】$$

$$\text{CoverRules}: \text{段}_i=\text{逐字抽取}(\text{計畫書 md 開頭約前 20 行，去 }`**`\text{ 與異常斷字})，\{\text{自擬},\text{改簡稱}\}=\bot；\;\text{序}=\langle\text{主管機關},\text{平台計畫名},【\text{補助計畫名}】,\text{查核文件},\text{計畫名稱},\text{查核點編號與版本},\text{計畫分項},\{\text{查核點名稱}\}\text{報告},\text{公司名稱},\text{計畫管理單位},\text{中華民國 }\{Y\}\text{ 年 }\{M\}\text{ 月}\rangle,\;\forall i:\text{獨立段落}（`custom-style="Cover"`）$$

$$\text{CoverMeta}: \text{front matter}\{`title_org`=\text{以「／」分隔},\;`managing_org`=\text{計畫管理單位}\}；\;\text{QA **G9**}:\forall i:\text{段}_i\in\text{計畫書前 30 行}\wedge\text{段}_i\not\ni【\text{待…}】；\;\text{官方範本存否}\to\text{todo 人審項}\;(\notin\text{封面})$$

## 二、取向律（功能驗收查核型）

$$\text{Orientation}: \text{讀者}=\text{科專／數發部委員}\Rightarrow\text{答}\{\text{建了什麼},\text{怎麼開發（概述）},\text{怎麼驗收},\text{證據在哪}\}；\;\text{章}=\text{功能說明}\to\text{開發方式（概述）}\to\text{驗收方式與佐證}；\;\text{規模}=3{,}500–6{,}000\text{ 字},\;6–10\text{ 圖}；\;\because\;\text{實證 9 份真實委辦廠商報告}\cap\{\text{欄位表},\text{DDL},\text{程式碼}\}=\varnothing,\;\text{技術上限}=\text{選型理由＋原理＋效益}$$

$$\text{TechDepth}=\begin{cases}\text{概念層＝實體清單＋關聯圖（不列欄位型別）} & \text{KPI／查驗方式明文要求（D 規格型／Schema 文件）}\\ \{\text{資料表欄位清單},\text{DDL},\text{程式碼區塊},\text{API 內部},\text{演算法推導}\}=\bot & \text{其餘}\end{cases}$$

$$\text{陳述律}: \text{句}=\text{做了什麼}+\text{怎麼做到}（\text{正向句}）；\;\text{整段「不／禁止／僅」否定句堆疊成規則清單}\to\text{改寫為正向陳述}；\;\text{例}:\text{「僅抓公開頁面、不繞過驗證、不偽裝瀏覽器…」}\mapsto\text{「採友善爬取：擷取公開頁面、依 robots.txt 設定範圍、User-Agent 標示計畫名稱與聯絡信箱」}；\;\text{通用願景律（原話見 cases.ndjson）}:$$

$$\text{VisionLaw}=\text{日期}\to\text{範圍}\vee\text{上／中／下旬}\vee\text{月底}\;\wedge\;\text{數量}\to\text{量級}\vee\text{定性}\;\wedge\;\text{只寫現行做法}\;\wedge\;\text{驗收佐證}\leq\text{功能達成}+\text{效益}\;\wedge\;\neg\text{佐證索引更新時點}；\;\text{QA W4 警示}$$

$$\text{VisionLaw 細則}=\begin{cases}
\text{日期} & \text{寫範圍或上／中／下旬、月底，不寫確切日}\;(10\text{ 月 }21\text{ 日至 }11\text{ 月 }3\text{ 日}\mapsto10\text{ 月下旬至 }11\text{ 月上旬})\\
\text{數量} & \text{寫量級或定性（數十、數百、逾千、多次、穩定成功），不寫精確次數、成功率分子分母、資料集編號；例外}=\text{查核指標本身要求的數值（如「通過案例數 }\ge2\text{」之實測值）可留整數}\\
\text{演變} & \text{只寫現在採用的做法，不寫「原本採 X、後來改 Y」與改動理由}\\
\text{讀者} & \text{委員看功能規劃與成果；驗收佐證段寫到「功能達成＋效益」即止，不放秒數、參數、重試次數等技術調校數據}\\
\text{佐證索引} & \text{不寫「截至何時／何時更新」}
\end{cases}$$

## 三、紫底律（需人動作 → 紫；黃禁用）

$$\text{AttentionLaw}：\forall\,\text{需使用者或他人動作之內容}\to\texttt{[文字]\{.attn\}}\vee\texttt{::: attn}\ldots\texttt{:::}；\;\text{黃}\in\texttt{docx-revise}\;(\text{原文刪改})$$

紫底樣式定義在 note-to-docx `docx_style.py`（字元樣式 DocxAttention／段落樣式 DocxAttentionPara），docx-revise 識別並保留；本 skill 只在產生時套用。必紫項：

| 項 | 寫法 |
|---|---|
| 每個【待補…】／【待實測】 | `[【待補：…】]{.attn}`（表格儲存格內亦同） |
| 修訂紀錄撰寫者欄 | `[【請填撰寫者本名】]{.attn}` |
| 截圖佔位 | `[【待補：…截圖】]{.attn}`，緊接題註 |
| 生圖 Prompt（第三順位） | 見 §四 |

## 四、配圖分流律

$$\text{FigureRoute}＝\texttt{images-contract}\;\S十\;\text{FigureRouteLaw（全域 SSOT，含字→手刻｜實況→真截圖｜無字意象→手刻}\succ\text{本機生圖}\succ\text{生圖 Prompt）}；\;\text{本節只寫查核文件落地}$$

$$\text{FigureDrop}: \text{路徑}=f(\text{圖類型})=\begin{cases}\text{手刻（預設）：Opus 寫 HTML／SVG／Python 產生器}\to\text{截成 PNG} & \text{含字圖}（\because\text{生圖模型會畫錯字、編數據}）\vee\text{一般版面}（\text{品質}\succ\text{Mermaid}）\\ \text{Mermaid（同屬程式產生）} & \text{節點少的簡單流程}\vee\text{草稿}\end{cases}；\;\text{原始檔}\in`{task}/resources/deliverables/{code}/img/src/`（\text{可重產：改圖}=\text{改原始檔}\to\text{重截}）,\;\text{PNG}\in`img/`；\;\text{命名}=\{\text{示意圖}\mapsto`dia-{章}-{序}`,\;\text{示意畫面}\mapsto`mock-{章}-{序}`,\;\text{Mermaid 渲染}\mapsto`fig-{章}-{序}`\}$$

$$\text{MockScreen}: \neg\text{真畫面}\Rightarrow\text{手刻後台外殼呈現規劃中介面}\wedge\text{圖說}+「（\text{示意畫面}）」\wedge\text{角標「示意畫面」}\wedge\text{數值}\in\{\text{計畫書目標值},「—」\}（\neg\text{假實測數字}）；\;\text{真畫面就緒}\Rightarrow\text{換真截圖}$$

### 手刻工具（預設）

工具、配色與截圖 CLI＝`images-contract` §十一 FigureKit（`fig_handdraw.py`／`fig_mock.css`，以 SKILL.md Step 4 的 `$FK` 定位）；本節只寫查核落地：

- `fig(…, preset='report')`（1000px 畫布，主框字約 25px、說明約 20px，貼入 docx 15.5cm 寬約 11–12pt）；原始檔寫 `img/src/dia-*.html`，`python3 "$FK" render img/src/*.html` 截到 `img/`。
- 示意畫面：`fig_mock.css`（與 `$FK` 同目錄）複製到 `img/src/mock/`，`mock-{圖號}.html` 引用之。
- 不寫專案名、無佐證數字進圖。

### 生圖 Prompt（第三順位，僅純意象插圖）

$$\text{PromptBase}: \text{語言}=\text{中文}；\;\text{位置}=\text{該圖出現處}（\neg\text{另設附錄},\;\neg\text{英文版；}`--prompts`\text{ 已移除}）；\;\text{格式}=`::: attn`\text{ 區塊}+\text{其下題註}:$$

```
::: attn
【圖 2-3 生圖 Prompt】用途：讓委員一眼看懂「…」。

畫面（由左至右）：①…；②…；③…（逐一列出元素、位置、圖示、元素間箭頭關係）。

風格：等角視角科技插畫，商業報告質感，非卡通；配色：…（含色碼）；比例：16:9，輸出至少 1920×1080。

禁止：任何文字、數字或字母；品牌商標；人物臉部特寫；仿真系統畫面；虛構數據圖表。（生圖後替換本段）
:::

圖 2-3 說明文字
```

$$\text{PromptFallback}: \text{寫 Prompt}\iff\neg\text{手刻可行}\wedge\neg\text{本機生圖可行}\wedge\text{圖}\notin\{\text{含字圖},\text{系統截圖},\text{實測圖表}\}；\;\text{Prompt}\supseteq\{\text{用途（一句：委員看完要懂什麼）},\;\text{畫面（逐元素列位置與關係）},\;\text{風格與配色（專業技術插畫、色碼、比例解析度）},\;\text{禁止}\}；\;\text{缺任一欄}\Rightarrow\text{視同未完成}$$

## 五、圖表律

$$\text{ChartRules}: \text{設計圖}\to\text{手刻（§四）}；\;\text{Mermaid}\Rightarrow`flowchart TB`\text{ 優先}\wedge\text{節點}\le12（\text{超過拆多圖}）\wedge\text{標籤}\le8\text{ 字佳}\wedge\text{fence}\not\ni【\text{待…}】,\;\text{渲染}\to`{task}/resources/deliverables/{code}/img/fig-{章}-{序}.png`,\;\text{圖寬}=f(\text{圖中文字約 11–12pt})\le15.5\text{cm，直式}$$

$$\text{CaptionRules}: \text{圖題註「圖 }\{\text{章}\}\text{-}\{\text{序}\}\text{ …」}\to\text{圖下}；\;\text{表題註 }`: 表 3-1 說明`\to\text{表前}；\;\text{結論表／附錄表}\mapsto\text{「表 結-1」「表 附-1」}；\;\text{內文「見圖／表 X-Y」}\Rightarrow\exists\,\text{題註（QA W1）}；\;\text{結果欄表頭}=\text{「實測值」},\;\text{目標值}\in\text{「驗收標準／設計值」欄（G5）}；\;\text{指標未定義分子分母}\Rightarrow\text{「口徑揭露」小節}+\text{待確認項}$$

## 六、偏離、版本、附錄

$$\text{DeviationRules}: \text{計畫書}\neq\text{設計}\Rightarrow\text{偏離表（項目｜計畫書原述｜本設計｜理由｜待確認）}\wedge\text{計畫書文字逐字留於對照表}$$

$$\text{VersionLaw}=\begin{cases}\text{V\{N\}（封面「版本：V\{N\}」＝修訂紀錄）} & \text{**公司正式登報版次**：預設 V1，公司正式重新登報才遞增；修訂紀錄只列此軸}\\ `_v{n}`\text{（檔名）} & \text{本端編輯迭代：與正式版次無關、可任意遞增，不記入修訂紀錄}\end{cases}；\;`doc_date`<\text{預定完成月}\Rightarrow\text{修訂紀錄註「初版骨架」}\wedge\text{實測項}=【\text{待實測}】\xrightarrow{\text{實測後 docx-revise}}`_v{n+1}`（\text{正式版次不變}）$$

$$\text{AppendixLaw}: \text{附錄「待補清單」}=\text{分類摘要}+\text{指向 }`{stem}.todo.md`,\;\neg\text{逐條【待…】}（\because\text{避免遞迴增生}）；\;\text{開放事項}\mapsto`OQ-n`$$

## 七、命名與檔案配置

$$\text{stem}=\texttt{【單位】\{code\} \{名稱\}報告}；\;\text{CJK}\leftrightarrow\text{ASCII 連續字串交界一律補半形空格（使用者偏好，真實報告本無統一，不違格式）}$$

例：`【公司名】A2-1 輕量級 NER 模型邊緣部署測試報告`。

| 階段 | 檔案 |
|---|---|
| 草稿與輔助（references） | `{task}/references/deliverables/{code}/{stem}.md`、`{stem}.todo.md`、`{stem}.qa.txt` |
| 版本檔（resources） | `{task}/resources/deliverables/{code}/{stem}_v{n}.docx`（docx-revise 遞增；定稿 `_final`）、`img/{fig,dia,mock}-{章}-{序}.png`、手刻原始檔 `img/src/` |
| 提交副本 | `【單位】V{N} {code} {名稱}報告.docx`（V{N}＝正式登報版次，非 `_v{n}`）＝`_v{n}` 或 `_final` 之 copy；去標記版由 docx-finalize 產（使用者指定 final 時） |

同 stem、同子目錄名（`deliverables/{code}`）對應；resources 不放 md／txt，references 不放 docx／圖。

## 八、docx 交付

目錄由渲染器經 Word 更新欄位；交付前仍以 G12 驗證無「找不到目錄項目」。
