---
name: backup-night-upload
description: "夜間分批備份上傳到 Google Drive：三種設備自動識別、一次一批、只 rclone copy、拔 SSD 前唯讀／下線步驟、休眠指導"
argument-hint: "status|plan|run [--until-done]|add|reset ID|ssd-before-read|ssd-before-unplug|install-tasks"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: false
blocked-by: []
blocks: []
references: [skills-contract]
related: [drive-upload]
scope: tool
---

# Backup Night Upload（夜間分批備份上傳）

## 定義

> 備份資料量大、網路與機器白天要給別的工作：只在夜間、一次一批、只複製不刪，跑不完隔晚續傳。與 `drive-upload`（交付檔）用途不同，互不改動。

$$\text{NightUpload}=\text{Device}(\text{hostname,OS})\to\text{Queue}(\text{batch}_{1..n})\xrightarrow{\text{夜間窗}}\text{rclone copy}(\text{一次一批})\to\text{Log}\oplus\text{Status}(\text{Drive})$$

三種設備（設定檔 `devices` 表比對 hostname＋OS）：

| 設備 | 系統 | 來源 | 備註 |
|---|---|---|---|
| 桌機（desk） | Linux（hostname 由設定填） | 隨身碟、本機資料夾 | crontab 22:05 |
| 筆電（laptop，SSD 離線） | Windows | 筆電自己的資料夾 | 工作排程器 22:05 |
| 筆電（laptop，SSD 在線） | Windows | SSD 外接盒（約 1863GB，以 `Get-Disk` JSON 比大小／卷標） | SSD 必須先鎖唯讀才上線 |

## 規則

$$R_1\;(\text{OnlyCopy}):\;\text{rclone 子指令}\in\{\texttt{copy},\texttt{copyto}\}；\;\{\texttt{move},\texttt{sync},\texttt{delete},\texttt{purge}\}\text{ 程式內寫死拒絕（}\texttt{ForbiddenCommand}\text{，有測試）；}\;\wedge\;\text{零覆蓋：開傳前 }\texttt{precheck}\text{（目的地不存在｜本批傳過→傳；否則唯讀 }\texttt{check}\text{／}\texttt{cryptcheck --one-way}\text{，同名不同內容｜讀不到；Eagle }\texttt{*.library}\text{、Git repo 整包類不完全相同即算）}\to\text{整批改傳 }\texttt{\{名\}@\{設備\}-\{yyMMdd\}}\text{ 記 conflict、不停批；保險：明文 }\texttt{--backup-dir \_舊版留存/覆蓋-\{設備\}-\{yyMMdd\}/\{批\}}\text{、加密 }\texttt{--suffix}\text{ 原處改名；唯讀出口 }\texttt{run\_rclone\_ro}\text{ 只放行 lsf／check／cryptcheck}；\;∵\;\text{來源唯一一份、雲端也可能是唯一副本，夜裡無人裁決；}\;\text{執行者}=\texttt{run\_rclone}／\texttt{precheck}$$

$$R_2\;(\text{NightWindow}):\;\text{只在 }22{:}00\text{–}07{:}00\text{（可設）啟動；離結束}<30\text{ 分不開新批；每批 }\texttt{--max-duration}\text{ 到 06:50、}\texttt{--cutoff-mode soft --bwlimit 40M --transfers 4 --drive-stop-on-upload-limit}；\;∵\;\text{白天不占機器與公司網路；}\;\text{執行者}=\texttt{run}$$

$$R_3\;(\text{OneAtATime}):\;\text{一次只跑一批，一批結束才取下一批；exit }0\text{ 才標 done，否則留 pending 並記錄（連 3 次失敗標 failed，}\texttt{reset ID}\text{ 解）；本晚已試過的批不重試；碰到每日上限（log 含 upload limit｜exit 7）當晚停止全部；單例鎖（}\texttt{O\_EXCL}\text{ 建檔）防重複，被上次中斷留下的 rclone／7z 擋下 → 寫 ATTENTION，重開機前的舊鎖直接接管；}\;∵\;\text{頻寬與每日 750GB 額度；}\;\text{執行者}=\texttt{run}$$

$$R_4\;(\text{Crypt}):\;\text{crypt 批密碼只讀環境變數 }\texttt{RCLONE\_CRYPT\_PASSWORD}\text{（已 obscure 的值）；缺就跳過並標 needs-password；密碼不寫任何檔、不貼對話；有密碼}\Rightarrow\text{加密批排在一般批前，且用 }\texttt{run --until-done}\text{（時段外睡到下一時段續傳，週六日可用 }\texttt{weekend\_window}\text{，無可跑批才結束；連 }\texttt{max\_idle\_rounds}\text{ 輪無進度 exit 6）}\to\text{使用者只輸入一次；PassGuard：加密批開傳前（含續傳）用目前密碼列目的地，雲端有檔卻一個名稱都解不開}\Rightarrow\text{密碼不符，該批不傳、note=wrong-password、立即寫 ATTENTION；}\;∵\;\text{有密碼的行程稀缺，每晚重輸＝把機器的工作轉嫁給人；打錯密碼不可默默用新密碼多傳一整份；}\;\text{執行者}=\texttt{run}$$

$$R_5\;(\text{SsdLock}):\;\text{SSD 以離線插上}\to\texttt{ssd-before-read}\text{ 鎖唯讀}\to\text{驗到「Read-only : Yes／唯讀：是」才上線；沒驗到就停；拔前}\to\texttt{ssd-before-unplug}\text{：確認沒有 rclone 在跑才給 offline 腳本；不要 clear readonly；腳本只產指令，不自動提權；任何改來源掛載（卸載／重掛／改唯讀）前先驗本程序能掛回（}\texttt{sudo -n true}\text{ 或 udisksctl 實測），驗不到就不動、改給使用者一次性指令；}\;\text{執行者}=\text{使用者以系統管理員執行}$$

$$R_6\;(\text{Report}):\;\text{每批結束追加一行 JSON 到本機 log；設定 }\texttt{status\_upload}\text{ 則以 copyto 傳 }\texttt{status-\{device\}.json}\text{ 到 Drive }\texttt{2 - Work/\_Inbox/上傳紀錄/}\text{，桌機 可看 筆電 進度；解包批另寫 }\texttt{stage/\{id\}.unreadable.txt}\text{（讀不出的檔）與 }\texttt{stage/\{id\}.symlinks.txt}\text{（捷徑：rclone 略過、不進雲端，不算已備份；打包批的捷徑在 tar 內，無此清單）；}\;\text{停滯}\{\text{只剩 needs-password},\,\text{任一批連 2 時段無進度},\,\text{failed},\,\text{來源離線}\}\to\text{寫 }\texttt{attention\_path}\text{ 並置頂於 }\texttt{status}\text{，AI 見到當輪醒目推播使用者、不只寫進長報告；}\;\text{執行者}=\texttt{run}$$

$$R_7\;(\text{TarPack}):\;\text{小檔多的來源先合成 tar 再傳：}\texttt{add-archive --pack-tar}\text{（來源是目錄時恆開）、既有解包批用 }\texttt{pack-tar --id-prefix X}\text{；tar 只建在記憶體碟，來源只讀、不寫不刪；傳前重讀 tar 逐項核對，旁附 }\texttt{\{id\}.files.tsv}\text{（查單一檔在哪一包）；明文批帶 }\texttt{--secrets skip}\text{，金鑰類檔另排 }\texttt{--secrets only --crypt}\text{；明文 }\texttt{add}／\texttt{add-archive}\text{ 來源含金鑰類檔即拒收（改 }\texttt{--crypt}\text{、排除，或確認後 }\texttt{--allow-secrets}\text{）；判定表改過，舊的 skip／only 批停止並要求重排}；\;∵\;\text{雲端瓶頸是檔數不是容量；}\;\text{執行者}=\texttt{pack\_tar.py}$$

$$R_8\;(\text{QueueMerge}):\;\text{存佇列前鎖內重讀磁碟，只覆寫這次改到的批}\to\text{上傳中也可 }\texttt{add}／\texttt{add-archive}／\texttt{reset}\text{，當晚就會輪到；}\;∵\;\text{整份覆寫會蓋掉別人新加的批；}\;\text{執行者}=\texttt{queue\_store.py}$$

$$R_9\;(\text{ShareOwner}):\;\text{上傳工作目錄（}\texttt{\textasciitilde/.night-upload}\text{）多卡共用}\Rightarrow\text{寫任何檔前先 }\texttt{share\_guard.py owner PATH --by 卡}\text{：exit 3＝他人主責，不覆蓋、先通知主責；exit 4＝已存在未登記，先看內容再 }\texttt{--claim}\text{；新檔寫好即登記到 }\texttt{OWNERS.json}\text{；}\;∵\;\text{同名腳本互蓋會默默弄丟別卡的排程；}\;\text{執行者}=\texttt{share\_guard.py}$$

$$R_{10}\;(\text{FailVisible}):\;\text{交給使用者跑的腳本（ps1／sh）交付前 }\texttt{share\_guard.py lint}\text{ 必須 exit 0：出錯即停}\wedge\text{印「失敗＋原因＋下一步」}\wedge\text{外部程式查結束碼}\wedge\text{Windows 視窗停住等 Enter}\wedge\text{ps1 帶 BOM；印「完成」前必先驗證結果；}\;∵\;\text{視窗一關或假報完成，使用者會以為做好了；}\;\text{執行者}=\texttt{share\_guard.py}$$


## 架構

| 角色 | 成員 |
|---|---|
| 腳本 | `scripts/night_upload.py`（標準庫；`python3 ${CLAUDE_SKILL_DIR}/scripts/night_upload.py --config PATH 子指令`）；子模組 `archive_stage.py`（切包、解包）、`pack_tar.py`（打包）、`queue_store.py`（佇列合併存檔）、`share_guard.py`（共用目錄主責檢查、使用者腳本檢查） |
| 設定 | `config.json`（預設 `~/.night-upload/config.json` 或 `NIGHT_UPLOAD_CONFIG`）：`devices`、`queue_path`、`log_path`、`window`、`remote`（預設 `gdo`）、`status_upload`、`weekend_window`、`max_idle_rounds`、`attention_path` |
| 佇列 | `queue.json`（每台一份）：`batches[]` = `{id, src, dest_folder_id, dest_path, crypt, excludes[], status, last_run, bytes, needs_ssd?}`；`needs_ssd` 由 `add`／`add-archive` 寫入：設備有 `ssd` 的 Windows 機，來源代號＝`ssd.drive`（沒設＝系統碟以外），SSD 不在線就跳過該批 |
| 測試 | `python3 -m unittest discover -s ${CLAUDE_SKILL_DIR}/scripts/tests`（假 rclone，不碰網路） |

雲端目的地：每批的 `dest_folder_id`（Drive 資料夾 ID）寫在佇列；用有足夠容量的帳號授權 rclone 遠端（分享資料夾不分享容量，上傳檔算上傳者的空間）。

## 流程

### Step 1: 排佇列與預覽

`add --id B1-notes --src … --dest-folder-id … --dest-path _Inbox/… [--crypt] [--exclude 'x/**']`，再 `plan`（dry-run，印本晚會跑哪幾批與跳過原因）、`status`。

### Step 2: 排程（腳本不自動裝）

`install-tasks` 印出 Linux crontab 一行（22:05，自行 `crontab -e` 貼上）並產生 Windows 工作排程器 XML（22:05 觸發 `run`；再以系統管理員跑 `schtasks /Create /TN NightUpload /XML …`）。

### Step 3: 筆電的 SSD 外接盒

插上前確保離線 → `ssd-before-read` 印步驟並產 diskpart 腳本 → 鎖唯讀後 `ssd-before-read --check 輸出檔` 印 OK 才上線。早上出門前：`ssd-before-unplug` → 執行 offline 腳本 → 看到「已順利將選取的磁碟設為離線」才拔。

### Step 4: 早上休眠

確認 rclone 已停（`Get-Process rclone` 無輸出）、SSD 已下線，再 `shutdown /h`（休眠，完全斷電）。不用睡眠：包包裡可能被喚醒發熱。傳到一半的單一大檔隔晚會從頭傳，> 10GB 的大檔排在時間充裕的晚上。

白話：晚上 10 點後一批一批傳，早上 7 點前自己停；只複製不刪；密碼只放在當下視窗的環境變數；拔 SSD 前要先確認傳輸停了、磁碟下線；然後休眠再帶走。
