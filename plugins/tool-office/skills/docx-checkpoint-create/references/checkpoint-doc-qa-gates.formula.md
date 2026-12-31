# 查核文件 QA 閘（docx-checkpoint-create 參考，v2.0）

> What＝機械可驗閘門與用法；When＝Step 6 產出 md／docx 後、交付前；**MUST** 執行 `scripts/qa_checkpoint.py` 並 exit 0 才可交付（待補不算失敗，但須清單化且為紫底）。

$$\text{QA}=\bigwedge_{i=1}^{15}G_i，\;\text{FAIL 任一}\to\text{退修，禁交付}$$

| 閘 | 檢查 | 判定 |
|---|---|---|
| G1 代碼名稱 | `checkpoint_code`／`checkpoint_name` 與計畫書查核點表一致；內文含代碼 | FAIL |
| G2 預定時間 | `due` 與計畫書同；內文預定時間表述一致 | FAIL |
| G3 章節齊全 | 修訂紀錄／概述／基本資料／對照表(5 欄)／結論／附錄；主體章「（對應驗收項次 N）」覆蓋全部項次 | FAIL |
| G4 指標逐字 | 計畫書每個查核指標出現於對照表驗收標準欄 | FAIL |
| G5 無預填數字 | 表頭含 實測／實際值／結果／達成度 之儲存格不得含「數字＋單位」 | FAIL |
| G6 待補清單 | 彙整全文【待…】；有待補 → 附錄須含「待補清單」 | FAIL |
| G7 docx 可開 | zip／XML 可解析；含 TOC 欄位；標題數 ≥ md 一級章數；docx 內【待】數＝md 數；內嵌圖數 ≥ mermaid 數 | FAIL |
| G8 機敏 | 無疑似金鑰、未遮罩身分證／手機 | FAIL |
| G9 封面律 | `title_org` 各段、`managing_org` 出現於計畫書前 30 行且無【待…】 | FAIL |
| G10 待補皆紫 | 每個【待補】／【待實測】／【圖 X-Y 生圖 Prompt】皆在 `[…]{.attn}` 或 `::: attn` 內（已嵌入之手刻圖／真截圖不需紫底）；修訂紀錄撰寫者欄：未填（空白或【…】佔位）須含 `{.attn}`，已填本名則免紫 | FAIL |
| G11 中文 Prompt 原位 | `::: attn` Prompt 區塊不含英文單字（≥4 字母，除 Prompt）；每個生圖 Prompt 具四欄（用途／畫面／風格／禁止）且「禁止」含「文字」（Prompt 僅限不含文字的純意象插圖，寫作律 §四 FigureRoute）；無「生圖 prompt」附錄標題；無 `--prompts` 殘留 | FAIL |
| G12 目錄有效 | docx 內無「找不到目錄項目」；TOC 條目數 >0；欄位尚未更新（僅佔位）→ WARN | FAIL／WARN |
| G13 取向 | 程式碼區塊（排除 mermaid）＝0（骨架 D ≤2）；表頭含 欄位／型別／資料型態／Type／Column 之表 → FAIL（D 型僅 WARN） | FAIL |
| G14 檔案配置 | md 位於 `references/deliverables/{code}/`、docx 位於 `resources/deliverables/{code}/`、同 stem（`_v{n}`／`_final` 後綴除外）、resources 無 md／txt、references 無 docx／圖 | FAIL |
| G15 檔名空格 | stem 符合 `【單位】{code} {名稱}報告`，CJK 與 ASCII（字母數字）交界皆有半形空格 | FAIL |

$$\text{Usage}=`python3 scripts/qa_checkpoint.py --md X.md --plan 計畫書.md [--docx X_v1.docx] [--todo-out X.todo.md]`；\text{exit}\in\{0=\text{全過},1=\text{FAIL},2=\text{用法錯}\}；\text{路徑名以 }`sample_`\text{ 開頭之 md（範本）略過 G14／G15}$$

$$\text{Warn}(\text{不影響 exit}): W1=\text{內文「見圖／表 X-Y」無題註};\;W2=\text{字數不在 3,500–6,000 或圖數不在 6–10}（\text{圖數}=\text{已渲染圖〔mermaid `caption=`、`![圖 …]`、題註行上方緊鄰 `![](…png)` 之嵌入圖＝手刻／示意畫面／真截圖〕}\cup\text{紫底圖位〔生圖 Prompt、截圖待補之題註行〕，依題註編號去重；警示列出 mermaid／嵌入圖／Prompt／截圖待補分項}）;\;W3=\text{嵌入之 `dia-*`／`mock-*` 手刻 PNG 在 `img/src/` 找不到原始檔（無法重產）};\;W4=\text{通用願景律（寫作律 §二）：正文（含表格）出現確切日期（`M 月 D 日`、`Y/M/D`、`Y-M-D`）或 ≥3 位數精確計數}\to\text{列出命中值}；\text{排除}=\{\text{修訂紀錄節},\text{程式碼區塊},\text{生圖 Prompt 區塊},\text{圖片／連結網址},\text{年份（`N 年`、19xx／20xx）},\text{百分比},\text{圖表編號},\text{法規條號（`第 N 條／項／款`）}\}；\text{專有名詞數字（如 165 專線）與查核指標要求之實測整數屬人審放行}$$

$$\text{人審}(\text{交付前逐條}): \text{內容事實對照計畫書與設計筆記}\wedge\text{配圖分流（含字圖皆手刻、實測／實際畫面皆真截圖、示意畫面圖說標「（示意畫面）」）}\wedge\text{圖文語意}\wedge\text{簡體字}\wedge\text{封面／檔名／修訂紀錄三處版本日期同步}\wedge\text{docx 開檔目視（圖寬、圖字大小、頁碼、紫底）}；\text{執行者}=\text{自律}$$
