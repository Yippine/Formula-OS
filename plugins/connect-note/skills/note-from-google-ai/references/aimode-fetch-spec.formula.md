# note-from-google-ai 規格附錄（SKILL 以 MUST 強引用）

## 1. 狀態表（本 skill 情境表；碼值語意 SSOT＝`notes-contract/references/fetch-laws.formula.md` §1 FetchExitLaw）

| 狀態 | exit |
|---|---|
| 網址不對 | 2 |
| 收集箱（`.ai-core/notes/_inbox/google-ai/`）或 --path 無法建立 | 2 |
| 重複（無 --force；比對範圍＝目的目錄＋整個 notes，含已歸檔） | 0 |
| 快取有效 → 成功存檔 | 0 |
| 快取有效但被擋，無 --verify | 4 |
| 快取有效但被擋，有 --verify → headed 成功 | 0 |
| 快取過期／不存在，無 --verify | 4 |
| 快取過期／不存在，有 --verify → headed 成功 | 0 |
| --verify 開視窗仍逾時/被擋 | 4 |
| fetch.py 逾時／連線錯（暫時性） | 3（可稍後重跑） |
| fetch.py 缺 playwright 等依賴 | 2 |
| 讀取抓取結果 JSON 失敗 | 1 |
| CompletenessGuard 失敗 | 0（降級存 raw-text） |
| 分享連結失效（Google 錯誤頁 `Error 4xx`，DeadLinkGuard） | 5（不寫檔） |
| rename 成功 | 0 |
| rename 參數錯／檔不存在／非本 skill 產出／同源撞名 | 2 |

## 1.5 DeadLinkFallback

$$\text{exit 5} \Rightarrow \text{使用者貼上原文（提問＋AI 回覆）} \to \text{main 逐字組 md}（\text{frontmatter：source\_url 照填},\;content\_provenance{=}user\_pasted,\;source\_note{=}\text{「分享連結回 Error 4xx，內容取自使用者貼上原文」},\;format{=}aimode\text{-}turns） \to \text{直接進 note-import／note-to-pdf}；\;\textbf{禁}\;\text{改寫貼上內容}$$

## 2. LinkOnlyTurnLaw（整組刪除）

$$\text{症狀}: \text{Google AI 有時整輪只回網址／搜尋結果（「N 個網站」＋「以下是這個主題的熱門網路搜尋結果」＋站名·網址條目），不給回答}$$

$$\text{判定（零 LLM）}: ai_k\;\text{之「站名·https://…」行} \geq 3 \;\wedge\; (\text{含「熱門網路搜尋結果」} \vee \neg\exists\,\text{≥30 字中文正文行})$$

$$\text{處理}: user_k \cup ai_k \;\text{整組刪除不留}（\text{不論 } user_{k+1}\text{ 是否為「繼續」}）；\;\text{frontmatter turns／turn\_times 同步},\;\texttt{link\_only\_removed: [k]}\;\text{記原輪號}$$

$$\text{SSOT}=\texttt{note-to-pdf/scripts/n2p\_linkonly.py}；\;\text{掛點}=\text{run.py 存檔後（新抓）} \cup \text{note-to-pdf Step 1 前（既有 md）}；$$

$$\text{Note}: \texttt{GOOGLE\_ABUSE\_EXEMPTION}\text{ 效期約 3 小時，到期時間欄未加密，可零網路預檢}$$

## 3. 設計 Provenance

$$\text{Provenance}: \text{設計依據 } \texttt{.ai-core/tasks/260101-demo-475a43/references/i08-r02-flow-design.md}\text{（r03 定案：R1 邏輯搬遷/R2 --verify 旗標/R3 命名/R4 web-fetch-dynamic 不改名）}$$

## 4. 實案備忘

$$\text{「cookie 看似有效但仍被擋」（exit 4）}：\text{同時段連抓多頁後出現}\Rightarrow`--verify`\text{ 人工勾選即恢復}；\;\because\text{屬 Google 風控，非程式錯誤}$$
$$\text{UINoiseLaw／InlineBoxLaw 實案}\to`note-from-google-ai/resources/ledgers/cases.ndjson`；\;\text{InlineBoxLaw 以 computed display 判定（}`SPAN > DIV(inline-block) > DIV > math`\text{ 類包裹）}$$

## 5. TurnClean 判定（SSOT＝`note-to-pdf/scripts/n2p_turnclean.py`）

| 情形 | 判定 | 處理 |
|---|---|---|
| AI 段＝「〔AI 回覆未載入〕」或 ≤200 字且含「我無法協助／抱歉，我無法／I can't help…」 | 拒答 | 見下兩列 |
| 拒答＋提問只是催促（去標點空白後只剩 繼續／請回覆／不要不回覆／請回答…，≤20 字） | 催促輪 | 整輪刪 |
| 拒答＋實質提問 | 保留提問 | 後面第一個催促輪若有回答 ⇒ 提問接該回答；否則 AI 段＝〔Google AI 未回答此輪〕 |
| 未答又改寫重問（相似度 ≥0.8） | 重問 | 只留最新措辭 |
| 提問＋回覆與前面某輪逐字相同 | 重複 | 刪後者（同對話較早分享的版本、多網址重疊） |

$$\text{實案}\to\text{cases.ndjson}$$
