---
persona: fos
---

# TitleNameLaw＋TitleGate＋PublishSyncLaw（videos-contract SSOT）

$$\text{TitleNameLaw}:\;name_{drive}=\texttt{\{yyMMdd\}-\{NNN\} - \{title\_zh\} | \{title\_en\}.mp4}；\;name_{local}=name_{drive}\,[\text{中英間 }|\to\text{｜}]；\;yyMMdd=slug[0{:}6]；\;NNN=\%03d\;\text{發片序號}；\;\text{日期與序號以連字號 }-\text{ 相接（Windows 不能用 }|\text{），「 - 」「 | 」左右各一空格}；\;title_{en}=\text{Title Case}\wedge\text{單字以空格分隔}\wedge\neg\text{連字號}；\;\neg(\text{編碼字樣 .av1／.post}\vee\text{版號 v}N)；\;\text{所有影片一律同格式、一律帶序號（含 0 - 實驗測試、3 - 個人頻道，無序號例外）}$$

- **名字＝上片標題**：`title_en`＝YouTube 預設標題（`yt.json` `title`，`default_language: en`），`title_zh`＝中文翻譯（`localizations.zh-TW`）；與 `video-publish` `yt_build` 實作一致（文件對齊程式；Drive／本機檔名仍中文在前、英文在後，與 YouTube 預設語言無關）。語系：台灣、中國地區顯示中文翻譯，其他地區顯示英文預設。
- **SSOT**：影片主檔 frontmatter `title_zh`／`title_en`；發片帳本 `slate.title_zh`／`title_en` 只是鏡像（對應用，帳本不審標題、只管原子主題）。主檔缺（只有製作目錄的舊片）→ 帳本暫代。
- **本機 vs Drive（LocalSafeLaw）**：Windows／本機成品名（落地 `/mnt/c`、給人看的成品）＝Drive 名只把中英之間的 `|` 換成全形「｜」（`video_title.local_name_for`／`video_title.py local SLUG`；`local_safe` 其餘非法字轉全形）；`out/` 內的工作檔名（slug＋版號）是腳本穩定鍵，維持不動，成品名在落地／交付時才產。
- **一片一檔**：Drive 只留最新版（SupersedeLaw）；改標題＝改 Drive 檔名（rename，不重傳）。寫手＝`videos-contract/scripts/video_title.py`（`name`／`lint`／`local_safe` 純函式）；上傳端（`video-package` media_backup、`drive-upload`）一律經 `video_title.drive_name_for(slug)` 命名。

## TitleGate（video-create 產片必跑；`video_title.py lint` 機械項＋AI 自審軟項）

| # | 項 | 判準 |
|---|---|---|
| T1 | 長度 | 中文 8–28 字（手機首屏不截斷）；英文 ≤ 70 字元；整個 Drive 名 ≤ 120 字元 |
| T2 | 資訊量 | 看標題就知道「講什麼／得到什麼」；禁空泛（「分享一下」「聊聊」） |
| T3 | 勾子 | 至少一個：反差、具體數字、疑問、利害（與我何干）；故事片給情境畫面 |
| T4 | 與內容一致 | 標題的承諾片中一定兌現；以 fdef 真理列／講稿主旨為準 |
| T5 | 不誇大 | 禁「震驚」「史上最」「100% 有效」等誘餌詞；命理類不宣稱科學證實 |
| T6 | 中英各自自然 | 英文是母語者會點的標題，不逐字直譯；中文用台灣用語、繁體 |
| T7 | 格式（機械） | 英文 Title Case、無連字號、無 `|` `/`、無版號／編碼字樣；中文含漢字、無半形 `|` |

$$\text{TitleGate}:\;\texttt{video\_title.py lint}\;exit\,0\;(\text{T1 長度＋T7})\wedge\text{AI 自審 T2–T6 一行理由}\to\text{寫主檔}\to\texttt{video\_slate.py title}\;(\text{鏡像帳本})；\;\text{失敗}\to\text{改標題重跑，禁降級}$$

## PublishSyncLaw（正式發片＝一個指令改兩邊）

$$\texttt{video\_slate.py publish SLUG --platform P --url U [--at ISO8601]}\Rightarrow\begin{cases}\text{帳本}&stage\to published，published=\{at,date,url,platform,links[\{platform,at,url\}]\}，title\_\{zh,en\}\leftarrow\text{主檔}\\\text{主檔}&published:[\{platform,date,url\}]\;append（each \{platform,at,url\}），publish\_urls\;append，status\to published\end{cases}；\;\text{缺標題或 lint 不過}\to exit\,4$$

- 入口：`video-update {slug} --link {url} --platform {youtube|douyin|…}` 內部即呼叫此指令（同一動作，不分兩步）。
- 一致性：`video_slate.py check` 警告主檔↔帳本標題不一致、ready 以上缺標題、主檔 published 與帳本 published 不一致。

## Drive 批次改名

標題補齊或改標題後：跑 drive-upload 的 `drive_rename.py titles [--dry-run]`（drive-upload TitleRenameLaw；同一 file id 就地改名，無標題者列待補，可重跑）。上傳時 `layout.namer`（`video_title.py name {stem}`）自動取標題名；Drive 種類子目錄＝`故事 | story`／`教學 | lecture`／`短片 | micro`（drive-upload GenreKeyLaw／NameLaw）。

## UniformDriveName（本檔為 Drive 檔名唯一 SSOT）

> 原話見 cases.ndjson（law＝TitleNameLaw）。

- **格式與目錄**：檔名式見檔首；全頻道（AI 大腦、心靈科學、實驗測試、個人頻道）一律全扁平 `{狀態}/{頻道}/{片種}/{檔}`（`drive_layout.is_flat`），無日期目錄。
- **`NNN` 取值序**：主檔 `serial`（整數或 `"001"` 字串皆可，取名時補零成 3 位）≻ 帳本 `serial` ≻ 帳本 `release_seq`（`video_slate.py seq SLUG --set N`）≻ 主檔 `release_seq`（帳本查無的樣片，實驗頻道×片種各自一條，一次定號不重編）；皆無＝非準發布，`video_title.drive_name_for` 回 None（上傳閘擋下，補號後才傳）。
- **免序號頻道**（使用者層 `video_channels` 標 `serial_name: false`）：不出 `serial`、殘留舊 `serial` 一律忽略（`video_title.NO_SERIAL_CHANNELS`），但有發片序照帶。
- **`face_owner`**（主檔欄，self｜other｜none）＝`other`（他人臉為主，含 AI 虛構人臉）→ `video_slate.py route`／`lifecycle --drive-map` 恆回 `experiment` 頻道，不論處理中／待審核／待修改／可發布，不靠 `layout.overrides`。

## SerialName（取名與舊名相容）

- **連號**＝ReleaseSerialLaw（`release-seq-law.formula.md`）；序號只影響檔名，不影響頻道歸類；**編配歸影片卡**（判定準發布、配號、寫主檔／帳本），取名端只讀不配；TitleGate T1：Drive 名長度以日期名（6 字元，較序號名長）比 120 字元上限。
- **舊名仍可解析**（遷移用）：`video_title.parse_name`／`TITLE_RE`／`slug_of_name` 接受 `yyMMdd|NNN - …`、本機 `｜`、`yyMMdd-NNN - …`（準發布名）、`yyMMdd - …`、`NNN - …`（無日期，`date` 為 None，`slug_of_name` 以標題全等比對全部主檔）；`drive_rename.py titles` 把舊式改成新式；`video_title.py slug NAME` 反查主檔 stem（drive-upload `layout.resolver`）。本機工作檔名序號（`{yyMMdd}-{NNN}-slug`，舊 SerialLaw）在取名前剝除。

## PublishStampLaw（發片時間戳）

- **時間戳**：`publish --at ISO8601`（含時區，至少到分鐘，例 `2026-12-01T20:30+08:00`；缺省＝現在，本機時區到秒）；舊 `--date yyyy-mm-dd` 仍收，補 `T00:00` 本機時區。純函式在 `videos-contract/scripts/video_slate_publish.py`（拆出免撐大 video_slate.py 的 SizeGate）。
- **一片多平台各自一筆**：帳本 `published.links[]`、主檔 `published[]` 皆為 `{platform, at, url}`，鍵＝(platform, url)，依時間排序；帳本 `published.at／date／platform／url` 鏡像最早一筆（舊讀者相容）。　**舊資料相容**：只有 `date` 的舊 link 照讀（`stamp_of` 視為當日 00:00），不改寫；`check` 警告「缺時間戳 at」「at 非 ISO 8601」與主檔↔帳本 (platform,url,at) 不一致。
