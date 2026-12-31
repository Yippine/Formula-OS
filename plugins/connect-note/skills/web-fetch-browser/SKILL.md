---
name: web-fetch-browser
description: 用使用者已登入的 Edge／Firefox 抓頁：Formula OS Web Fetch 擴充＋本機橋（背景開分頁、抓完自動關）；各來源擷取器留在各 note-from-*。
layer: 3
blocked-by: []
blocks: []
references: [note-from-google-ai, note-from-zhihu]
related: [web-fetch-dynamic, use-layer-select]
type: tool
context-cost: light
user-invocable: false
scope: tool
---

# web-fetch-browser
## 定義
$$\text{WebFetchBrowser} = \text{Bridge}(\texttt{scripts/grab\_bridge.py}) \oplus \text{Extension}(\texttt{extension/}) \oplus \text{Extractors}(\text{各 note-from-\{來源\}/scripts/*.js，SSOT 不搬})$$
## 規則
> 擴充與橋是共用基礎設施，不寄居某一來源 skill。分工：`web-fetch-browser`＝**使用者自己的瀏覽器**（已登入、免驗證）；`web-fetch-dynamic`＝**自動化 Playwright 瀏覽器**（可能遇人工驗證）。

### ManualOnlyLaw（1.5.0）
$$\text{抓取對象} = \{\text{橋 open 指令開的分頁}\} \cup \{\text{橋 grab 指定的 tab\_ids}\}；\;\text{使用者自己點開的分享連結／知乎頁}\to\text{不抓、不關}（\text{可正常閱讀}）；\;\neg\text{webRequest 權限}$$

### ExtFirstLaw（呼叫端共用）
$$\neg\texttt{--no-ext} \wedge \text{ext\_online}（\text{橋不在→背景自起}\;\texttt{serve}；\;40\text{s 內}\;\texttt{last\_poll}\;\text{有更新}） \Rightarrow \texttt{send open [url]} \to \text{使用者瀏覽器背景分頁載完自動抓、成功才關} \to \text{等 inbox 同 source\_url JSON} \to \text{呼叫端 ingest}；\;\text{逾時}\vee\text{未在線} \to \text{呼叫端退回自己的舊路線}（\text{如 web-fetch-dynamic}）$$

### CaptchaPauseLaw（1.6.1）
$$\text{分頁網址}\ni\texttt{google.com/sorry/}\to\text{擴充不擷取、分頁置前聚焦，POST /captcha}\to\text{橋記}\;\texttt{captcha.json}（\text{一次發生只記一筆 log}）\to\text{離開 /sorry/ 自動續抓並清旗標}；\;\texttt{status}\text{ 輸出 captcha／last\_grab}；\;\neg\text{AI 解或繞過驗證}；\;\because\text{新設定檔沒有 Google 紀錄才會跳，暫停等人一次比退 headless（同樣要人工）好}$$

### FirefoxLaunchLaw（Ubuntu Snap Firefox）
$$\text{Firefox 正式版只准暫時載入未簽章擴充（重開即失）}\Rightarrow\texttt{ext\_build.py --firefox}\;\text{產 Firefox manifest}；\;\texttt{scripts/ff\_launch.py}\;[\texttt{launch}\mid\texttt{seed [--dry-run]}\mid\texttt{status}\mid\texttt{stop}]＝\text{獨立設定檔（}\texttt{AICORE\_FF\_PROFILE}\text{，預設 }\texttt{\textasciitilde/ai-core-ff-profile}\text{）＋遠端除錯（}\texttt{AICORE\_FF\_PORT}\text{=6000）載入 }\texttt{AICORE\_EXT\_DEST}\text{＋補網站權限}；\;\text{擴充離線}\to\text{呼叫端重開，每次執行至多 2 次}；\;\text{啟動器}=\texttt{AICORE\_FF\_LAUNCH}\succ\text{部署為 Firefox 版（gecko）時預設 ff\_launch.py}\succ\text{無（Windows／Edge 不變）}；\;\text{stop 只關 AI 設定檔的 Firefox（以 argv 比對，}\neg\texttt{pkill -f}\text{：會連帶殺掉含同字串的 shell）}$$

### FirefoxIdleStopLaw
$$\texttt{serve}\;\text{背景每 60s}：\text{閒置}=\text{now}-\max(\text{serve 起},\text{取走指令},\texttt{last\_grab})\geq\texttt{AICORE\_FF\_IDLE\_STOP}（\text{預設 600s，0＝停用}）\wedge\neg\text{待取指令}\wedge\neg\text{驗證中}\Rightarrow\text{關 AI 設定檔的 Firefox（}\texttt{ff\_launch.ai\_pids}\text{）}；\;\text{下次抓取由呼叫端重開}；\;\because\text{帶登入 cookie＋遠端除錯埠免確認的視窗不常駐}$$

### CookieSeedLaw
$$\text{根因}：\text{Edge 版跑在使用者主設定檔（已登入 Google）}；\text{Firefox 版獨立設定檔沒有 SID／\_\_Secure-1PSID}\to\text{Google 判陌生瀏覽器頻跳 /sorry/}；\;\text{launch}\Rightarrow\text{起窗前把主設定檔（}\texttt{AICORE\_FF\_MAIN\_PROFILE}\text{，預設 Snap／deb profiles.ini 預設檔）白名單網域 cookie（}\texttt{AICORE\_FF\_SEED\_DOMAINS}\text{，預設 google.com,google.com.tw,zhihu.com；"-" 關閉）帶進 AI 設定檔}；\;\text{主檔只讀複本（含 -wal）}\wedge\text{同鍵覆蓋、其餘不動}\wedge\text{過期不帶}\wedge\text{AI 設定檔 0700／cookies 0600}\wedge\text{值不印不落 log}\wedge\text{AI Firefox 在跑則略過（下次起窗才帶）}；\;\text{永久解}=\text{簽章擴充裝進主設定檔（待使用者裁 D018.1）}$$

### SignLaw／PairLaw（Firefox 永久安裝）
$$\texttt{ext\_build.py --sign}\Rightarrow\text{Firefox 版}\wedge\neg\texttt{config.js}\to\texttt{web-ext sign --channel unlisted}（\text{金鑰 }\texttt{WEB\_EXT\_API\_KEY／WEB\_EXT\_API\_SECRET}\text{：環境變數}\succ\texttt{\textasciitilde/.ai-core/config/.env}）\to\texttt{\textasciitilde/ai-core-ext-signed-xpi/*.xpi}；\;\text{同版號不可重簽}\Rightarrow\text{改 background.js 必升版（DeploySafeLaw）}；\;\because\text{簽章包上傳 Mozilla，token}\notin\text{包}$$
$$\text{PairLaw}: \text{擴充無 token}\wedge\texttt{/cmd}\to403\Rightarrow\texttt{GET /pair}\to\text{存 storage.local}；\;\texttt{/pair}\text{ 只在 }\texttt{grab\_bridge.py pair [--secs 120]}\text{ 開的窗內}\wedge\text{Origin 缺或為擴充來源時給一次，給完即關}；\;\text{永久安裝後主設定檔已登入}\Rightarrow\text{不需 ff\_launch／AICORE\_EXT\_DEST}$$

### BridgeLaw
$$\texttt{send}\;\{\texttt{list}（\text{列所有視窗目標分頁含睡眠；"site":"zhihu" 改列知乎}）\mid\texttt{grab tab\_ids close}（\text{睡眠先重載再抓、成功才關}）\mid\texttt{open urls}（\text{僅白名單網址}）\mid\texttt{reload}（\text{擴充從磁碟自重載}）\mid\texttt{diag}\}\to\text{擴充每 30 秒或按工具列鈕取指令}$$

$$\text{Security}: \text{每請求必帶 X-AICore-Token（token 0600，ext\_build 寫入部署端 config.js，不進 repo）} \wedge \text{Origin 有帶須為 chrome-extension://} \wedge \text{OPTIONS 一律 403}；\;\text{指令白名單}$$

$$\text{OfflineLaw}（1.4.0）: \text{橋不在} \to \text{結果暫存擴充 storage.local（角標「等」）} \to \text{橋上線補送}；\;\neg\text{下載權限}（\text{不再落「下載／aimode-grab」}）$$

$$\text{SleepLaw}: \text{Edge 睡眠分頁}=\text{凍結} \Rightarrow 5\text{s 探針無回應即重載}；\;\text{等待在 service worker 端}；\;\text{注入 injectImmediately}$$

$$\text{GrabGCLaw}: \text{呼叫端 ingest 收件後 JSON 移入}\;\texttt{inbox/done/}，\text{逾 7 天自動刪}（\text{md 已落收集箱，JSON 只是中繼}）$$
## 架構
### 元件與路徑
| 元件 | 路徑 | 進 git |
|---|---|---|
| 擴充原始碼 | `extension/{manifest.json,background.js,grab.template.js,icon_build.py}` | ✓ |
| 建置／部署 | `extension/ext_build.py [--dest DIR]` → 預設 `/mnt/c/Users/$USER/.ai-core-ext/web-fetch-browser`（Edge「載入未封裝項目」選此夾；橋狀態目錄維持 `~/.cache/aimode-grab` 不搬） | 產物 ✗ |
| 圖示 | `extension/icons/*.png`（`*.png` 全庫 gitignore，缺則 `icon_build.py` 現生） | ✗ |
| 本機橋 | `scripts/grab_bridge.py serve｜send '<json>'｜status｜ensure｜online [--wait N]`（127.0.0.1:47321）；send／status／ensure／online 的 stdout＝一個 JSON 物件；exit 0 成功｜1 內部錯｜2 用法錯（非 JSON、op 不在白名單）｜4 online：擴充未在線（online＝起橋＋ensure＋有界等待擴充取指令，note-from-google-ai／zhihu 共用）（FetchExitLaw，SSOT＝`notes-contract/references/fetch-laws.formula.md`）；狀態檔皆暫存→os.replace 原子寫入 | ✓ |
| 橋狀態目錄 | `~/.cache/aimode-grab/{token,queue.json,tabs.json,last_poll,log.ndjson,inbox/,inbox/done/}`（0700／0600；可由 `AICORE_GRAB_STATE_DIR` 注入，note-from-google-ai／zhihu 同讀此變數） | ✗ |
| 知乎收件匣 | `~/.cache/zhihu-grab/inbox/`（可由 `AICORE_ZHIHU_INBOX` 注入） | ✗ |
| 商工登記擷取器（1.6.0） | `extension/findbiz_grab.js`→`grab-findbiz.js`（無對應 note-from-* skill，AddSourceLaw 例外放此）；`open` 放行 `findbiz.nat.gov.tw/fts/company/{統編}`；結果落 `inbox/`（site=findbiz，含 `rows` 欄名→值）；遇 Cloudflare 驗證頁只亮「驗」，由使用者在該分頁自過，AI 不代解 | ✓ |
| 擷取器 | `note-from-google-ai/scripts/aimode_turns.js`→`grab.js`；`note-from-zhihu/scripts/zhihu_grab.js`→`grab-zhihu.js` | ✓ |

$$\text{AddSourceLaw}: \text{新來源要用使用者瀏覽器抓} \to \text{該 note-from-\{來源\}/scripts/ 放擷取器} + \texttt{ext\_build.py}\;\text{加一行嵌入} + \texttt{manifest}\;\text{host 加網域} + \texttt{background.js}\;\text{依網址分派}；\;\neg\text{借他來源 skill 的檔}$$
## 流程
## 部署與更新
$$\text{SettleLaw}（1.5.4；\because\text{回覆延遲載入，固定秒數等待會抓到空白}）: \text{hasTurn} \to \text{每秒}\;\texttt{turnState}（\text{逐輪 scrollIntoView；回覆字數扣 EchoHeadLaw 隱藏標題，}<20 \text{ 記空}）\to \text{empty}=0 \wedge \text{全文長度連 3 次不變} \wedge \geq 3\text{s} \Rightarrow \text{注入 grab.js}；\;\text{上限 60s，逾時照抓（下游 UnloadedTurnLaw 留佔位）}$$

$$\text{DeploySafeLaw}（\because\text{語法錯（如行尾註解吞掉後續程式）重載後 service worker 起不來，只能使用者手動重新載入}）: \texttt{node --check background.js} \text{ 通過才 }\texttt{ext\_build}；\;\text{橋指令單一槽位}（\text{後送蓋前送}）\Rightarrow \texttt{reload}\text{ 須見 log }\texttt{cmd\_taken}\text{ 後才送 open}；\;\text{改 background.js 必升 manifest 版號}$$

$$\text{Deploy} = \texttt{ext\_build.py} \to \texttt{send '\{"op":"reload"\}'} \to \text{擴充自重載（免手動）}；\;\text{Firefox 版}\Rightarrow\texttt{ext\_build.py --firefox}\wedge\neg\texttt{reload}（\text{重載後失去網站權限}）\to\texttt{ff\_launch.py stop}+\texttt{launch}\;\text{重開才生效}；\;\text{首次安裝}=\text{使用者在擴充頁開發人員模式「載入未封裝項目」一次}（\text{瀏覽器不允許程式安裝未封裝擴充}）$$

$$\text{PluginUpdateLaw}: \texttt{plugin update}\;\text{只更新原始碼，不改 Windows 端安裝副本} \Rightarrow \text{更新後須跑一次}\;\texttt{ext\_build.py}+\texttt{reload}（\text{呼叫端偵測 manifest 版號≠已裝版號時自動做；Firefox 版只重建不送 reload，須重開}）$$

$$\text{驗證}: \text{AI 不代解任何驗證；驗證頁只亮「驗」角標，由使用者在該分頁自過}$$

$$\delta(\text{web-fetch-browser}) = \text{ext\_online?}(\texttt{last\_poll}) \to \texttt{send open} \to \text{Extension}(\text{擷取器依網址分派}) \to \text{POST 橋}\mid\text{storage.local 暫存} \to \text{inbox JSON} \to \text{呼叫端 ingest} \to \texttt{done/}(7\text{d GC})$$
