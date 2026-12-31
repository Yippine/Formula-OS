---
name: drive-upload
description: "雲端交付目錄登記與分級上傳：drive-folders.json 具名鍵＋watch glob 對應任一 resources 檔；個人目錄每版自動上傳，工作目錄驗收為最終版才提醒、經同意才傳"
argument-hint: "pending|sync [FILE…]|remind [FILE…]|ack|prune|migrate [--key K]|mark-uploaded FILE --folder KEY|mark-trashed PATH --folder KEY --file-id ID|lint [--repo-root P] [--dry-run] [--json]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: []
references: [skills-contract]
related: [docx-finalize, note-to-pdf, deck-create, resources-mirror, video-package]
scope: tool
---

# Drive Upload（原 drive-watch，自 docx-finalize 抽出）

## 定義

> 單一 SSOT：雲端目錄登記、命名、上傳分級與記帳。docx-finalize 與 h29 只是觸發端。

$$\text{DriveUpload} = \text{Registry}(\texttt{drive-folders.json}) \oplus \text{PathMap}(\texttt{watch}) \to \begin{cases}personal & \to \text{AutoUpload（每版一次）} \\ work & \to \text{驗收提醒}\to\text{同意}\to\text{新版本號上傳}\end{cases} \to \text{Ledger}$$

## 規則

$$R_1:\;scope\in\{personal,work\}，\text{缺省}=work；\;personal\to\text{背景 sync 自動上傳（不擋輸入）}，work\to\text{驗收語句}\to\texttt{⟪upload-remind⟫}\to\text{同意才傳，不覆蓋他人檔}；\;\text{未標 scope 不當 personal；同內容不重傳不重提醒；}\;∵\;\text{work 為外部共用，誤傳不可逆}；\;\text{執行者}=\text{h29｜自律}$$

$$R_2:\;\text{key}=\texttt{\{domain\}-\{project\}-\{purpose\}}；\;\text{PathMap 只認 watch glob（不以檔內註記取代）且一律通配，如}\;\texttt{.ai-core/videos/*/resources/*/out/*.mp4}，\text{不以日期字首逐日列舉；}\;\text{觸發端一律呼叫本 skill 腳本、不自帶邏輯；}\;∵\;\text{新日期片 }\texttt{sync FILE}\text{ 會「不符 watch」卡住，不符時 WARN 並印}\;\texttt{suggest\_glob}；\;\text{執行者}=\texttt{drive\_upload.py lint}$$

$$R_3\;(\text{Supersede}):\;\text{Topic}=(\text{目錄},\text{副檔名},\text{stem 去 }\texttt{.av1/.post/.only-*}\text{ 變體標籤、去 }\texttt{-v\{n\}/\_v\{n\}/\_final}\text{ 與 }\texttt{\{yyMMdd\}-\{NNN\}-}\text{ 序號）}；\;\text{Keep}=\max_{\neg temp}(\text{主檔}\succ\text{變體},\text{版號},\text{mtime})；\;temp\;\text{同目錄同副檔名尚無完整版才傳；}\;personal:\text{被取代者不上傳，舊版／變體／暫時件 trash（可還原）並記帳 }\texttt{trashed\_at/superseded\_by}，work:\text{只列不動}（\texttt{apply\_prune}\text{ 只動 personal）；}\;\text{絕不永久刪除；}\;\text{trash}(f)\Leftarrow\exists g\neq f\in\text{雲端}:md5(g)=md5(f)\;\vee\;(f\in\text{影片舊版}\wedge\text{同片新版已讀回})\text{（}\texttt{drive\_guard.py check|trash}\text{，h46 執行）；}\;∵\;\text{同一原子主題雲端只留一份；}\;\text{執行者}=\texttt{prune｜sync}$$

$$R_4\;(\text{Layout}):\;\text{登記 }\texttt{layout.status\_dirs}\text{ 存在}\Rightarrow\text{路徑}=\texttt{\{狀態\}/\{頻道\}/\{片種\}/\{檔\}}\text{ 全扁平；狀態}=\text{發片帳本 Lifecycle（}\texttt{video\_slate.py lifecycle｜mark}\text{）：}\texttt{0 - 待定稿}\mid\texttt{1 - 處理中}\mid\texttt{2 - 待審核}\mid\texttt{3 - 待修改}\mid\texttt{4 - 可發布}\mid\texttt{5 - 暫緩中}\text{（}\texttt{status\_dirs.on\_hold}\text{）；已發布／已捨棄移垃圾桶；新上傳進 }\texttt{status\_upload}\text{（預設待審核）；}\;\text{無 status\_dirs}\Rightarrow\texttt{\{頻道\}/\{片種\}/\{檔\}}\text{（一律扁平；只有登記 }\texttt{channel.flat: false}\text{ 的頻道同日}\geq2\text{ 檔才開 }\texttt{\{yyMMdd\}/}\text{）；}\;\text{種類}\in\{\texttt{故事 | story},\texttt{教學 | lecture},\texttt{短片 | micro}\}\text{（鍵固定，舊詞由 }\texttt{drive\_layout.GENRE\_ALIAS}\text{ 收斂）；頻道}=\texttt{0 - 實驗測試}\mid\texttt{1 - AI 大腦}\mid\texttt{2 - 心靈科學}\mid\texttt{3 - 個人頻道}\text{（皆在 }\texttt{2 - Animation}\text{ 下）；}\;\text{頻道由 }\texttt{overrides}\succ\text{帳本 classifier，}\texttt{face\_owner: other}\to\text{恆 experiment；實驗片驗收}\to\texttt{5 - 暫緩中}；\;\text{空目錄不預建（LazyFolderLaw，}\texttt{prune-empty [--dry-run]}\text{ 收回）；}\;\text{新目錄}\Leftarrow\text{登記}\vee\text{使用者原話要求；其餘放既有目錄並問，}\neg\text{自建；}\;\text{只用「移動」改 parent，不重傳不永久刪；}\;\text{DraftOnlyScriptChartLaw：}\texttt{0 - 待定稿}\ni\{\texttt{\{T\}.逐字稿.md},\texttt{\{T\}.圖表-\{圖名\}[.en].png}\}\wedge\neg\text{影片，}T=\texttt{\{yyMMdd\}-\{NNN\} - \{中\} | \{En\}}\text{（無標題}=\texttt{…（未定標題）}\text{；DraftNameLaw，}\texttt{draft\_name\_ok}\text{）；逐字稿}=\text{帳本狀態}+\text{最新審稿包本機路徑}+\text{script.md 全文，圖表}=\texttt{diagrams/*.png}\text{（送審自查不過不放圖），md5 變換新；帳本 backlog／plan\_review／queued 的成片（含退回審稿）}\to\text{Drive mp4 移垃圾桶（記 trashed\_at）、本機最新 v\{n\} 保留＝目前階段最新版，任何清理不得刪（清理判準 SSOT＝}\texttt{disk-clean}\text{）；}\texttt{3 - 待修改}\text{＝審片階段，成片照留；}\;∵\;\text{Drive 位置是帳本的投影（level-triggered reconcile）}；\;\text{執行者}=\texttt{drive\_layout.py normalize｜reconcile｜relocate}$$

$$R_5\;(\text{Name}):\;\text{Drive 名}=\texttt{layout.namer}\;(\texttt{video\_title.py name \{stem\}})\text{ 回的 TitleName：}\texttt{\{yyMMdd\}-\{NNN\} - \{中文\} | \{英文\}.mp4}\text{（無序號}=\texttt{\{yyMMdd\} - …}\text{），不帶版號與 }\texttt{.av1}\text{，缺標題不傳；}\;\text{版號以帳本 }\texttt{slate.version}\text{ 為準，本機 }\texttt{-v\{n\}}\text{ 不符拒傳（出路：}\texttt{video\_slate.py version \{slug\} --set N}\text{）；}\;\text{序號}=\text{主檔 }\texttt{serial}\succ\text{帳本 }\texttt{serial}\succ\text{帳本 }\texttt{release\_seq}\succ\text{主檔 }\texttt{release\_seq}\text{，編配歸影片卡；}\;\text{同名（SameName）}\to\text{更新同一 file id，舊項記 }\texttt{trashed\_by=same-name-update}\text{；改名}=\texttt{drive\_rename.py OLD NEW}\mid\texttt{drive\_rename.py titles [--key K] [--dry-run] [--json]}\text{（就地改名，不重傳）；}\;\text{合輯（片種目錄下的子資料夾）}=\texttt{\{yyMMdd\}-\{NNN\} - 中 | 英}\text{，內檔同式加副檔名（NNN 不重複），必登記 }\texttt{layout.keep\_folders}\text{（}\texttt{drive\_album.py name｜register｜check}\text{）}；\;\text{Drive 名}\ne\text{本機名}\Rightarrow\text{本機名不動，雲端檔 }\texttt{appProperties.source\_name／source\_dir}\wedge\texttt{layout.name\_map}\text{ 以 drive\_id upsert（sync／titles 自動，補記 }\texttt{drive\_album.py map}\text{）}；\;∵\;\text{Drive 名只有一種格式}；\;\text{執行者}=\texttt{drive\_verify.py｜drive\_rename.py｜drive\_album.py}$$

$$R_6\;(\text{Gate}):\;\text{上傳}\Leftarrow\text{formal}\wedge\text{title}\wedge\text{classified}\wedge\text{audit}\text{：製作中片（}\texttt{vN/out}\text{ 且 }\texttt{vN/design/}\text{ 存在）須有 }\texttt{vN/work/audit-stamp.json}\text{ 且 }\texttt{pass=true}\text{、戳記晚於成品 mp4，否則 }\texttt{no-audit｜audit-fail｜audit-stale｜audit-error}\text{ 一律不傳並列 held；}\;\text{長片封面須過 CoverSubmitGate（三語齊、規格、目視清單；}\texttt{thumb.py submit SLUG}\text{ 看原因），否則 }\texttt{cover-fail}\text{；半成品 }\texttt{--wip}\text{ 不判；}\;\text{暫時件}=\text{檔名含 sample／voice-sample／test／draft／preview／trial／tmp／試聽／測試／草稿／樣本；}\;\text{上傳後逐檔核對 }\texttt{drive\_verify.py verify [FILE…] [--key K] [--no-record]}\text{（檔名、md5／大小、未在垃圾桶、目錄）}\text{；只比大小不比 md5／目錄不得宣稱「Drive 一致」；}\;∵\;\text{出錯}=\text{失敗，不當通過}；\;\text{執行者}=\texttt{drive\_gate.py｜drive\_verify.py（exit 4）}$$

$$R_7\;(\text{Compress}):\;\text{Upload}(f)=\begin{cases}\text{compressor}(f)\to\text{AV1 壓縮版}&layout.compressor\wedge f\in\text{影片}\\f&\text{其餘}\end{cases}；\;\text{Drive 名}\not\ni\texttt{.av1}；\;\text{帳本}=\{sha256(f),\,remote\_md5,\,remote\_size,\,encode,\,compressed\}；\;\text{壓縮失敗或省不到 15\%}\to\text{傳原檔、}\texttt{compressed:false}\text{ 並記 }\texttt{encode}；\;\text{既有檔}\to\texttt{migrate [--key K] [--dry-run] [--json]}\text{（先 dry-run；跨頻道歸位只走 migrate，不塞進自動 normalize）}；\;∵\;\text{Drive 空間有限、原檔只留 KC videos}；\;\text{執行者}=\texttt{layout.compressor｜drive\_migrate.py}$$

## 架構

DraftFolderLaw（只動「0 - 待定稿」）：只有逐字稿 → 平放 `{T}.逐字稿.md`；逐字稿＋圖表（≥2 檔）→ 子目錄 `{T}/`，內 `逐字稿.md`、`圖表-{圖名}[.en].png`（去 `{T}.` 前綴）；圖表刪光或該片已有專屬資料夾 → 逐字稿留在原夾（FilmFolderLaw）；專屬資料夾裡 `逐字稿.md`、`圖表-{英數、_、-}[.en].png` 是系統保留檔名（離開待定稿會收掉），自己放的檔請用別的名字；先建新再刪舊。離開待定稿 → 整夾跟片走、夾內審稿物件收掉（歸屬在讀樹當下判一次，搬移後不重判）。實作 `scripts/drive_draft.py`（`row_key`／`sync_stubs`）。

WriterGuardLaw（只有登記的機器能整理雲端）：狀態模式歸位前比對雲端根資料夾 properties（`fosWriter` 機器名、`fosLedgerRev` 帳本版次）；非登記機器、本機帳本版次較舊、或讀不到登記 → 一個檔都不搬。換機＝先把帳本更新到最新，再在新機跑 `drive_layout.py takeover`。

FilmFolderLaw（一部片一個固定資料夾，連結一直有效；取代 ReviewFolderLaw）：待審核中影片＋封面（本機 `publish/thumb.final.{lang}.v{N}`，zh-TW／zh-CN／en 各取最高版）→ 專屬資料夾 `{T}/`，內 `影片.mp4`＋三語封面（英文 `封面-英文（主）.*`、繁中 `封面-繁中.*`、簡中 `封面-簡中.*`）；之後換狀態、排程、公開、退回、改名、換版都搬移／改名同一個資料夾，不丟垃圾桶重建；已在垃圾桶 → 還原同一個；永久刪除才建新並列「舊連結作廢」；換下的舊封面、舊影片搬「6 - 已封存」；只有影片且沒建過夾 → 平放 `{T}.mp4`；登記＝上傳帳本 `film_folders`（規則全文 `scripts/drive_film.py`）。

CoverLatestLaw（封存夾只留最新封面）：`6 - 已封存/封面圖 | Covers/` 每部片（檔名序號）每個語言只留最後上傳的一張，舊版搬到隔壁 `封面圖舊版 | Old Covers/`，不改名、不刪；認不出序號、語言或上傳時間的不動。reconcile 每輪自動收斂。實作 `scripts/drive_covers.py`（`sync_covers`）。

SampleReviewLaw（審片用樣片，`work/*.sample.mp4`；與實驗頻道的展示片無關）：等使用者審 → 自動上傳到 `2 - 待審核/{頻道}/{片種}/{T}（樣片）.mp4`；核可、免樣片、否決、正片已出、暫緩／捨棄／已公開 → 搬進 `6 - 已封存/樣片 | Samples/`，重出樣片＝先上新檔再搬舊檔，一律不刪。裁定看 `design/sample-verdict.json`，頻道與片種看發片帳本；帳本沒登記就不上傳。不加 watch、不手動 `sync`，由 reconcile 每輪收斂。實作 `scripts/drive_sample.py`（`sync_samples`）；紀錄在上傳帳本 `samples`。

GenreFillLaw：某頻道沒登記某片種、但其他頻道登記過 → 沿用同一個目錄名（例 `短片 | micro`），不退到「0 - 實驗測試」（`drive_schema.fill_genres`，不寫登記表）。

封存目錄現名 `6 - 已封存`；雲端仍是 `6 - 舊版留存` 或更早的 `舊版留存 | Old Versions` 時沿用同一個、不另建，三個名字都不清（`drive_guard.OLD_ROOT_ALIASES`／`KEEP_RE`）；名為 `Archived`（含編號前綴）的資料夾是另一個封存處，同樣不清，但換下的檔不搬進去。

| 角色 | 成員 | 連線 |
|---|---|---|
| 登記 | `drive-folders.json`（`folders.{key}`、`layout`）、帳本 `drive-folders.ledger.json` | `lint` 驗；`sync`／`remind`／`ack` 讀寫 |
| 腳本 | `scripts/drive_upload.py`、`drive_layout.py`、`drive_verify.py`、`drive_rename.py`、`drive_migrate.py`、`drive_gate.py`、`drive_album.py`、`drive_guard.py`、`drive_sample.py`、`drive_schema.py`、`drive_genre.py` | h29 背景呼叫；`deliver_files(...)` 供產出端 |
| 觸發 | h29 UserPromptSubmit、h40／h41（reconcile）、`video_slate.py`（mark／feedback／accept／hold／experiment／stage／publish／version） | 全走同一支腳本 |
| 規格 | `references/drive-upload.formula.md`（登記表 schema、命名律、分級、觸發與記帳） | 新增或修改 `drive-folders.json`、新增觸發端、使用者驗收時 **MUST** 讀 |
| 外部 | `gws`（授權失效 → `gws auth login`）、發片帳本 `slate.drive` | 測試：`python3 -m pytest ${CLAUDE_SKILL_DIR}/scripts/tests` |

> **StrongRef**：What＝登記表 schema、命名律、分級、觸發與記帳／When＝新增或修改 `drive-folders.json`、新增觸發端、使用者驗收時／**MUST** 讀取 `references/drive-upload.formula.md`。

## 流程

### Step 1: Registry（登記雲端目錄）

$$\text{Registry}：R_2\wedge R_1；\;\text{改登記表後}\;\texttt{drive\_upload.py lint}\;\text{必綠}$$

新登記 personal 目錄前先 `sync --dry-run` 看會傳多少舊檔，必要時 `mark-uploaded` 記帳略過積壓。

### Step 2: Trigger（皆走同一支腳本）

| 入口 | 時機 | 行為 |
|---|---|---|
| 產出最終檔的 skill（現：docx-finalize） | 產出 `_final` 後 | `deliver_files(...)`：personal 上傳＋work 提醒（同包相對路徑 import，缺本 skill 則略過） |
| h29 UserPromptSubmit | 每輪 | 本 repo 有 personal 登記 → 背景 `sync`（不擋輸入） |
| h29 UserPromptSubmit | 語句含驗收通過／定稿／最終版／可以交件 | work 候選注入 `⟪upload-remind⟫` |
| sync 上傳成功後 | 檔在 `.ai-core/videos/{channel}/resources/{work}/` 下 | 主檔 `references/{work}.md` 不存在 → stderr 警告並印建立指令（`report["master_missing"]`；只警告不擋） |
| 狀態寫帳後 | `video_slate.py` 寫帳、h40 活鏈、h41／h40 保底（距上次 ≥10 分鐘） | 去抖 20s 背景 `drive_layout.py reconcile [--key K] [--dry-run]`（`--no-drive` 或 `VIDEO_SLATE_NO_DRIVE=1` 關；log＝`~/.cache/fos-media/drive-reconcile.log`）→ R_4 |
| 手動 | 任意時機 | `python3 ${CLAUDE_SKILL_DIR}/scripts/drive_upload.py sync|remind [FILE…]`；半成品 `sync FILE --wip`（進 `1 - 處理中`） |

### Step 3: work 的 Remind → Consent → Ledger

$$\texttt{⟪upload-remind⟫}\;\text{出現}\to\text{AI 於回覆末尾一行問是否上傳（不開待裁）}；\;\text{同意且上傳完成（新版本號）}\to\texttt{mark-uploaded FILE --folder KEY}\;(R_1)$$

### Step 4: 收斂與核對

$$\text{sync｜prune 後}\to\texttt{drive\_layout.py normalize}\;(R_4)\to\texttt{drive\_verify.py verify}\;(R_6)；\;\text{雲端已手動收回}\to\texttt{mark-trashed}；\;\text{手動收斂}=\texttt{prune [--dry-run]}\;(R_3)$$

CLI：`python3 ${CLAUDE_SKILL_DIR}/scripts/drive_upload.py pending|sync|remind|ack|prune|migrate|mark-uploaded|mark-trashed|lint`（核對另為 `drive_verify.py verify`）（exit 0 正常｜2 參數錯｜3 查無登記或 lint 錯，或 `sync FILE…` 全數不符任何 watch（逐檔 WARN）｜4 sync／prune 有失敗）。

$$\text{SymlinkLaw}:\;\text{指定檔比對}=\text{實體路徑所屬 repo}\vee\text{repo\_root 下字面路徑（不展開 symlink，KC}\;\texttt{.ai-core}\to\texttt{\textasciitilde/.ai-core}\text{）}\vee\text{watch glob 展開結果（兩側 resolve）}；\;\text{全不中}\Rightarrow\text{WARN＋exit 3，禁靜默 0 筆}$$

$$\delta(\text{drive-upload}) = \text{Registry}(\text{key 命名律}+scope+\text{lint}) \oplus \text{PathMap}(\text{watch glob，不限副檔名}) \to \begin{cases}personal \to \text{AutoUpload}(\text{sha256 一次；同檔新 revision}) \\ work \to \text{Remind}(\text{驗收語句}\mid\text{定稿}) \to \text{Consent} \to \text{Upload}(\text{新版本號})\end{cases} \to \text{Ledger} \to \text{Supersede}(personal\;\text{trash 舊版／變體／暫時件}\mid work\;\text{只列}) \oplus \text{Compress}(\text{Drive 只放壓縮版}) \oplus \text{Migrate}$$
