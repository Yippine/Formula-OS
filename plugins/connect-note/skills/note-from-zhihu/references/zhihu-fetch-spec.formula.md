# note-from-zhihu 規格附錄（SKILL 以 MUST 強引用）

## 1. 狀態表（本 skill 情境表；碼值語意 SSOT＝`notes-contract/references/fetch-laws.formula.md` §1 FetchExitLaw）

| 狀態 | exit |
|---|---|
| 網址不是回答／專欄文章／想法 | 2 |
| 收集箱（`.ai-core/notes/_inbox/zhihu/`）或 --path 無法建立 | 2 |
| 缺 bs4／opencc／playwright、無 DISPLAY、`--via ext` 但橋未啟動 | 2 |
| 重複（無 --force；比對範圍＝目的目錄＋整個 notes，含已歸檔） | 0 |
| 成功存檔（ext 或 pw） | 0 |
| 被擋（unhuman／缺 js-initialData／40362、40353），無 --verify | 4（不寫檔，印 `--via pw --verify` 指令） |
| 被擋，有 --verify，視窗內仍未過 | 4（不寫檔，不再印 --verify 指令） |
| pw 開頁逾時／瀏覽器連線中斷（暫時性） | 3（可稍後重跑） |
| 頁面正常但無目標實體（刪除、僅登入可見） | 5（不寫檔） |
| `author --dry-run` 完成 | 0 |
| `author` creations feed 被擋 | 4 |
| `author` 執行中途被擋 | 4（已停，進度寫回清單） |
| `author` 執行中途開頁逾時 | 3（已停，進度寫回清單，可續跑） |
| `ingest` 有檔讀不了或非知乎擷取檔 | 2（其餘照收） |

## 2. 門檻依據（以常青 changqing9393 實測）

$$\texttt{--min-chars}=1500：\;\text{該作者 39 篇專欄文章全文字數 min }1479\text{、中位 }5166 \Rightarrow \text{回答／想法「至少與作者最短的文章一樣長」才算長文}；\;\text{想法 58 則最長 }531\text{ 字（43 則}<100\text{）} \Rightarrow \text{預設不收任何想法，符合「只收長文」}$$

$$\texttt{--dup-threshold}=0.5（\text{全文}）：\;\text{文章兩兩全文 3-gram Jaccard 最高僅 }0.134\text{（盤點以開頭 220 字判為同稿的 5 組，全文其實都不同：作者慣用同一套開場白）}；\;\text{同稿貼到不同問題} \approx 0.9{+} \Rightarrow 0.5\text{ 居中，誤判兩側皆遠}$$

$$\text{摘要層}=0.8：\;\text{回答無免登入全文 API，dry-run 只能比 feed 開頭}；\;\text{盤點 ≥0.8 叢集可信度高} \Rightarrow \text{dry-run 得 11 篇 dup（8 組回答叢集 10 篇＋1 篇回答與文章同稿），正式批次以全文重判}$$

## 3. 實測與設計 Provenance

$$\text{可行性實測}=`.ai-core/tasks/note-from-zhihu-skill/references/fetch-test-report.md`\text{（headless／curl／API 皆擋；headed 匿名可完整取得 js-initialData）}$$
$$\text{主頁盤點}=`.ai-core/tasks/note-from-zhihu-skill/references/changqing-inventory.md`\text{（creations feed 免登入可翻頁）}$$
$$\text{建置時新發現}：`/api/v4/columns/{id}/articles`\text{ 免登入可翻頁且 }`content`\text{ 與文章頁全文相同（實測 p/557480930 皆 22643 字元 HTML）}\Rightarrow\text{專欄分類與文章去重可在 dry-run 用全文}；\;`/api/v4/columns/{id}`\text{ 給專欄名與標示篇數}；\;`column-contributions`\text{、}`members/{tok}`\text{ 需登入（40353）}$$
$$\text{feed 連翻約 15 頁偶發 }`code 10003`\text{，數秒後恢復}\Rightarrow\text{api() 退避重試}；\;\text{建置驗收產物}=`.ai-core/tasks/note-from-zhihu-skill/references/build-test-*/`\text{（單篇回答、專欄文章、}`batch-plan.md`\text{）}$$

## 4. KnownIssue

$$\text{圖片內文字預設不擷取（D2.2）；可選 Step 14 ImgText：simple}=\text{本機 OCR 零 token（實測 11 張 17 秒）},\;deep=\text{AI 看圖，先 plan 報價（常青 818 張：haiku 約 556 萬 token／US\$0.89，sonnet US\$17.8）}$$
$$\text{轉換級別}=s2tw\text{ 字形級（D2.1 定案：保留作者用詞，视频→視頻；不用 s2twp 詞組級改台灣用語）}；\;\text{OpenCC 仍有少數一對多誤轉（實例：「并为」→「併為」）；使用者裁定直接轉、不設錯字 Gate，}`title_original`\text{ 保留原文供對照}$$
$$\text{擴充功能 ext 路線尚未在使用者 Edge 實測（需重新載入擴充功能後才生效）；頁內擷取器已以 Playwright 在真實知乎頁面執行並經 ingest 驗證}$$
$$\text{舊版本機橋（未重啟）會把知乎結果落在 Google 收件匣 }`~/.cache/aimode-grab/inbox`\text{；run.py ext 路線兩處都掃（只取 site=zhihu），重啟橋後即分流到 }`~/.cache/zhihu-grab/inbox`$$
