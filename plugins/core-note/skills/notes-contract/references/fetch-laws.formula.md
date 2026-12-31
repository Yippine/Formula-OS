# Fetch Laws（note-from-*／web-fetch-* 網路抓取共用 SSOT）

> 來源：note-from-fetch 稽核落地（出處見 `resources/ledgers/cases.ndjson` FetchLaws 條）。各 skill 只留一行 StrongRef＋自身碼表，不複製本文。

## §1 FetchExitLaw

$$\text{exit} = \begin{cases} 0 & \text{成功} \vee \text{重複略過（UrlDedupLaw 命中）} \vee \text{已附加過} \\ 1 & \text{內部錯（未預期例外、未知 API 回應碼）} \\ 2 & \text{用法錯} \vee \text{依賴缺（套件／core-note／DISPLAY）} \vee \text{網址不支援} \vee \text{slug 撞名（改參數重跑）} \\ 3 & \text{暫時網路錯（5xx／408／逾時／連線中斷；重試後仍失敗）}\Rightarrow\text{可稍後重跑} \\ 4 & \text{被擋（風控 412／403／429、驗證頁、登入牆、API 風控碼；含 --verify 後仍擋）}\Rightarrow\text{需人或 cookie} \\ 5 & \text{內容不存在（已刪除、分享失效、無字幕 reason=no\_subtitles、無評論區）} \\ 6 & \text{超過大小上限（--max-size-mb）} \end{cases}$$

$$\text{WrapperRule}: 0 \to \text{下一筆}；\;3 \to \text{排回佇列稍後重跑}；\;4 \to \text{停該來源、通知人}；\;5 \to \text{標記失效不重跑}；\;1/2/6 \to \text{停、報錯}$$

各腳本的 reason／mode 細項見該腳本檔頭 Exit 段。

$$\text{MirrorRule}: \texttt{fetch\_common.py}=\text{碼值 SSOT}；\;\text{免依賴 core-note 之泛用腳本}（\texttt{fetch.py}、\texttt{grab\_bridge.py}、\texttt{yt\_fetch\_subs.py}）\text{鏡像常數，測試斷言與 SSOT 相等（防漂移）}$$

## §2 FetchJsonLaw

$$\text{stdout} = \text{恰一個 JSON 物件}\{ok,\,code,\,status,\,\ldots\}；\;status \in \{ok,\,internal\_error,\,usage\_error,\,network\_error,\,blocked,\,not\_found,\,too\_large\}；\;\text{人讀狀態行（✅／⏭️／❌／⏳）與 log}\to\text{stderr}$$

$$\text{常用欄位}: action \in \{saved,\,duplicate,\,appended,\,renamed,\,blocked,\,needs\_verify,\,not\_found,\,dead\_link,\,network\_error,\ldots\}；\;path；\;source\_url；\;commands（\text{需人時的 }\texttt{!}\text{ 指令}）；\;reason；\;next（\text{下一步如 rename}）$$

$$\text{實作}: \texttt{fc.run\_cli(main, argv)}（\text{期間 print 導向 stderr，結束印 JSON}）＋\texttt{fc.result(**欄位)}；\;\text{未預期例外}\to\text{traceback 進 stderr＋exit 1＋JSON}；\;\text{常駐行程（}\texttt{grab\_bridge serve}\text{）只寫 log.ndjson}$$

$$\text{QuarantineCompat}: \text{file 模式不把頁面原文放進 stdout JSON}（\text{只給 path／title／final\_url}）；\;\text{web-fetch-dynamic stdout 模式才含 }content$$

## §3 FetchRetryLaw

$$\text{retry}(fn) = \begin{cases} \text{transient}(e) & \to \text{重試，至多 }N{=}2\text{ 次，等待 }d_i + U(0,\,0.25\,d_i),\;d=(2\,s,\,8\,s) \\ \neg\text{transient}(e) & \to \text{原樣拋出（不重試）} \end{cases}$$

$$\text{transient} = \text{HTTP }5xx \cup 408 \cup \text{URLError（連線拒絕／DNS／逾時）}\cup\text{TimeoutError}\cup\text{ConnectionError}\cup\text{IncompleteRead}\cup\text{fc.Transient（呼叫端判定，如子程序 exit 3）}；\;\textbf{不重試}=4xx\;\cup\;\text{風控碼}\;\cup\;\text{解析錯}$$

$$\text{設定注入}: \texttt{AI\_CORE\_FETCH\_RETRIES}（\text{次數，0＝關閉}）、\texttt{AI\_CORE\_FETCH\_RETRY\_DELAYS}（\text{逗號分隔秒數}）；\;\text{壞值}\to\text{WARN＋預設}$$

$$\text{已自帶重試者（yt-dlp、zhihu api()）沿用既有機制，不再外包 retry}$$

## §4 UrlNormLaw

$$\text{norm}(u) = \text{scheme／host 小寫} \circ \text{去 fragment} \circ \text{path 去尾斜線} \circ \text{去追蹤參數（其餘參數原序）}；\;\text{非 http(s) 或無主機}\to\text{只 strip＋去尾斜線}$$

$$\text{追蹤參數（保守清單）}= \texttt{utm\_*} \cup \texttt{spm*} \cup \texttt{share\_*} \cup \{\texttt{fbclid},\texttt{gclid},\texttt{msclkid},\texttt{igshid},\texttt{from},\texttt{vd\_source}\}；\;\text{擴充須改}\;\texttt{note\_inbox.TRACKING\_*}\;\text{並補測試}$$

$$\text{範圍}: \text{比對兩側同做（索引建立時正規化既有 frontmatter、查詢時正規化輸入）}\Rightarrow\text{既有資料不搬、不改寫}；\;\text{短網址展開（b23.tv／youtu.be／g.co）仍由各 skill 先做}；\;\text{SSOT}=\texttt{note\_inbox.\_norm\_url}$$

## §5 BlockRuleLaw

$$\text{web-fetch-dynamic 被擋} = \text{內建 Google（sorry／consent／login）} \cup \text{呼叫端注入}\{\texttt{--block-url-regex},\;\texttt{--block-text-regex},\;\texttt{--block-rules FILE},\;\texttt{env WEB\_FETCH\_BLOCK\_RULES}\}；\;\text{命中}\to\text{exit 4＋不寫檔（舊輸出刪除）}$$

$$\text{規則檔}= \text{JSON list}[\{name,\;url\_regex?,\;text\_regex?\}]；\;url\_regex\text{ 比 host＋path＋query}；\;text\_regex\text{ 比 title＋body 前 4000 字}；\;\text{站台專屬規則屬呼叫端（fetch.py 仍零站台邏輯）}$$

## §6 AtomicWriteLaw

$$\text{save}(p,\,x) = \text{mkstemp}(\text{dir}{=}p.\text{parent},\;\texttt{.\{name\}.*.tmp}) \to \text{write} \to \text{fsync} \to \text{chmod（沿用舊檔或 umask）} \to \texttt{os.replace}(tmp,\,p)；\;\text{失敗}\to\text{刪 tmp、舊檔不動}$$

$$\text{SSOT}=\texttt{note\_inbox.atomic\_write}／\texttt{atomic\_write\_bytes}；\;\text{範圍}=\text{抓取腳本的每個落檔點（md、圖片、附加、批次清單、輸出、佇列與收件 JSON（0600））}；\;\text{跨檔案系統}\to\text{先複製成暫存再 replace}$$

## §7 PortabilityLaw（①–⑤，改到的腳本逐支須符合）

$$①\;\text{獨立 CLI 入口} \;\wedge\; ②\;\text{FetchJsonLaw} \;\wedge\; ③\;\text{設定外部注入（參數／環境變數／設定檔；禁寫死路徑或金鑰）} \;\wedge\; ④\;\text{模型判斷點} \perp \text{機械步驟} \;\wedge\; ⑤\;\text{不自帶排程（排程屬呼叫端：容器 croniter／OS timer）}$$

$$④\;\text{範例}: \text{gemini／google-ai 存檔＝機械，語意命名＝模型}\to\texttt{run.py rename}（\text{stdout JSON }next\text{ 欄位給出指令}）；\;\texttt{yt\_fetch\_video --type}\;\text{由 AI 依 TypeLaw 判定後注入，腳本只做保底推斷}$$

$$\text{FilterCli（tool-note 轉換器＋vtt2md）}: \text{預設 stdin／檔}\to\text{stdout 資料流不變（ni\_dispatch 管線相容）}；\;\texttt{-o/--out}\to\text{原子落檔}；\;\texttt{--json}\to\text{stdout 單行結果（需 --out，否則 2）}；\;\text{碼}=0｜1\,\text{未預期}｜2\,\text{用法／缺套件／輸入格式錯}｜5\,\text{輸入不存在}；\;\text{實作}=\text{同目錄 }\texttt{cli\_common.py}（\text{§8 VendorRule}）$$

## §8 SharedLiftLaw＋LocateStubLaw＋VendorRule（skills-contract G5.SharedLiftLaw 之 SSOT）

$$\text{SharedLift}: \text{同族}\geq 2\text{ 支共用的碼} \to \texttt{notes-contract/scripts/}；\;\textbf{禁}\;\texttt{importlib.spec\_from\_file\_location}／\texttt{sys.path.insert}\text{ 指向兄弟 skill}；\;\text{同 skill 內拆模組（如 }\texttt{note-from-zhihu/scripts/zhihu\_dedup.py}\text{）不受限}；\;\text{同包兄弟只准子程序 CLI 呼叫（JSON 介面，如 }\texttt{grab\_bridge.py online}\text{、}\texttt{yt\_fetch\_subs.py}\text{）}$$

$$\text{LocateStub}(skill{=}\texttt{notes-contract},\,probe): \text{候選序}=\texttt{\_xpkg\_dirs}(skill,\,\text{包根})\;（\text{XpkgLocateLaw}）=\text{同根（KC／同包）}\to\text{FOS 工作樹 }\texttt{plugins/*}\;（\text{包根在 plugins/<包> 時}）\to\text{自身所在快取同 marketplace 各包，語意化版號降冪}\;（\text{包根在版本層時}）；\;\text{首個含 probe 者勝}；\;\text{不掃全域快取（非執行來源，字典序會取到最舊版）}$$

$$\text{缺 probe}: \exists\;\text{目錄}\wedge\neg probe \Rightarrow \text{「版本過舊，請 plugin update core-note」}；\;\neg\text{目錄} \Rightarrow \text{「core-note 未安裝」}；\;\text{兩者皆 stdout 單一 JSON}\{status{=}usage\_error,\;error{=}missing\_dependency,\;reason\}＋\text{exit 2}$$

$$\text{stub 是唯一准許逐支內嵌的片段}（\text{bootstrap：找到 contract 前無從 import}）；\;\text{候選序片段＝}\texttt{\# >>> XpkgStub v1}\text{ 區塊，正本 }\texttt{ai-core-contract/scripts/xpkg.py}\text{，逐字內嵌、}\texttt{xpkg.py --check}\text{／fos\_lint X4 擋不一致}；\;\texttt{\_locate\_contract}\text{ 外殼（probe 探測＋缺件 exit 2）以 }\texttt{note-from-google-ai/scripts/run.py}\text{ 為範本，四支同改（google-ai／gemini／zhihu／bilibili）}；\;\text{非 notes-contract 的跨包依賴（如 google-ai → note-to-pdf）同律，找不到即 exit 2 報缺包，禁略過步驟}$$

$$\text{VendorRule}: \text{免依賴 core-note 的泛用腳本（檔案轉換器、yt\_fetch\_subs／grab\_bridge 碼表）}\to\text{同目錄複本或常數鏡像}；\;\text{SSOT 在 notes-contract}；\;\text{測試斷言位元組相同／碼值相同（}\texttt{tests/test\_fetch\_note\_and\_cli.py}\text{、各支 mirror 測試）}$$

$$\text{發佈序}: \text{core-note（含 fetch\_note／cli\_common）}\prec\text{connect-note}\cup\text{connect-video}\cup\text{tool-note}；\;\text{反序時 connect-note 三支 exit 2「版本過舊」（不靜默壞）}$$
