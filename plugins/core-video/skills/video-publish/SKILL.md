---
name: video-publish
description: "YouTube 上架：帳本＋publish/ 自動組 yt.json（中英兩語、字幕、封面、排程）→上傳→回寫帳本"
argument-hint: "build SLUG [--publish-at ISO] | autochain SLUG | yt-ok SLUG --src S --quote Q | thumb SLUG | schedule [--apply] | upload SLUG [--privacy unlisted] [--dry-run] | shorts MANIFEST [--dry-run] | shorts-thumb MANIFEST | shorts-update MANIFEST [--dry-run] | manifest MANIFEST | manifest-thumb MANIFEST | set-cover ID IMG --channel C | playlists [--channel C] [--apply] | verify SLUG | update SLUG [--dry-run] | release SLUG --public|--publish-at ISO | record SLUG --video-id ID --publish-at ISO | auth --channel C"
persona: fos
layer: 5
user-invocable: true
blocked-by: [videos-contract]
blocks: []
references: [videos-contract, video-slate-ledger]
related: [video-package, video-slate-ledger, drive-upload, video-audit]
type: tool
context-cost: light
scope: core
---

# Video Publish（YouTube 上架）

## 定義

$$D:\;\text{Publish}=\text{Prefs}\oplus\text{Ledger}\oplus\texttt{publish/}\to\text{Build}\to\text{Thumb?}\to\text{I18n?}\to\text{Schedule}\to\text{Upload}\to\text{Record}\to\text{DriveSync}\to\text{OffloadKick}$$

## 規則

$$R_1:\;\text{偏好只存一處＝使用者層 }\texttt{youtube-publish.yaml}（\text{語言池、字幕語言、分類、AI 標示、署名、頻道、播放清單、上片時刻、翻譯指令}）；\;\text{本 skill 只定讀法與預設（}\texttt{yt\_build.py DEFAULTS}\text{）}；\;\neg\text{個人值進 FOS 包}\wedge\neg\text{印出或寫入 token／client JSON}\wedge\text{只有 }missing[]\neq\varnothing\text{ 才問，且一次問完}；\;\because\text{零重複＋SecretHygiene}；\;\text{自律}$$

$$R_2:\;dl=\text{主要人聲語言}（\texttt{yt\_build.voice\_language}：\text{帳本 }audio\_language\succ\text{既有 yt.json}\succ\text{頻道}\succ\text{prefs；}zh\text{-}Hant\to zh\text{-}TW）；\;\texttt{defaultLanguage}=\texttt{defaultAudioLanguage}=dl；\;\texttt{localizations}=\texttt{prefs.languages}\setminus\{dl\}（\text{預設池 }[en,zh\text{-}TW]，\text{池外語言 build 一律剔除；擴充只改使用者層 yaml}）；\;\text{預設封面}=\texttt{thumb.final.\{dl\}.v\{N\}.jpg}\;\text{API 上傳，另一語封面只產檔不上傳（API 不支援）}；\;\text{包裝}\le\text{內容所能交付的語言}（\text{階段一＝中英}）；\;\neg\text{舊名封面／字幕（遷移走 }\texttt{migrate\_naming.py}）；\;\because\text{標題封面不得承諾超出字幕音軌}；\;\text{yt\_build.py}$$

$$R_3:\;\text{build 缺欄}\Rightarrow\texttt{yt.missing.json}\wedge\texttt{exit 3}（\texttt{autochain}\text{ 先跑 prefs filler 補檔再 build 一次，仍缺即不上傳}）；\;\text{說明欄}=\text{text-to-readable 換行（en* 另套 EnglishBreakLaw：英文 .?!;: 後斷行，縮寫、小數、URL、引號內不斷）}\wedge\text{來源條列「標題一行、網址獨立下一行」}\wedge\text{署名壓縮（}\texttt{yt\_desc.compact()}\text{）}\wedge\text{首行 U+3164（}\texttt{desc\_lead\_blank}\text{）}\wedge\text{全部 URL 實檢 2xx 且在可信網域}\wedge\text{每條網址}\le\texttt{URL\_SHOW\_MAX}=41\text{ 字元且保留 }\texttt{https://}；\;\text{事實段（章節／配樂授權／結尾語）由 }\texttt{yt\_meta.py}\text{ 從最新成片 SSOT 重算，}build\equiv validate；\;\text{製作 tokens／費用}=\texttt{yt\_usage\_cost.py}(\text{製作子代理 jsonl，同 }(\texttt{id},\texttt{requestId})\text{ 只算一次，五類各乘單價，未知模型拒算，主窗另列})；\;\neg\text{無 URL 的數據、未實檢連結、來源署名長句、第三方短網址}；\;\because\text{未驗證頻道外部連結不可點且顯示被截斷}；\;\texttt{yt\_desc.py}／\texttt{yt\_meta.py}／\text{upload 前硬檢}$$

$$R_{3.1}\;\text{ShortsSameLaw}:\;\text{直版 Shorts 另寫的說明產生腳本也走同一套：說明欄套 }\texttt{yt\_desc.readable(desc, lang)}\text{ 換行，標題與說明分語欄位（主欄英文、}\texttt{localizations}\text{ 放 zh-TW／zh-CN 各自單語）；英中並列只用在影片畫面內}；\;\because\text{同頻道說明排版一致}$$

$$R_4:\;\text{封面正本}=\begin{cases}\texttt{video-thumbnail}\;(\texttt{thumb\_gate()}=\texttt{thumb.py check}) & \text{橫版}\\ \texttt{video-shorts-frame-template}\;(\texttt{native\_cover.py check}：1080{\times}1920,\le2MB,\text{meta},\text{推薦關鍵幀；公式短片只收 }\texttt{formula\_cover.py}\text{ 一張雙語}) & \text{直版（}h>w\text{）}\end{cases}\;\text{exit 0 才上傳}；\;\text{封面完成}\Leftrightarrow\text{讀回 }snippet.thumbnails\ni\begin{cases}\texttt{maxres}\vee\texttt{standard} & \text{橫版}\\ \texttt{shortsAspectRatio} & \text{直版：先等 }processingStatus=succeeded\text{ 再 set}\end{cases}，\texttt{thumbnails.set}\to200\nRightarrow\text{完成，讀不到}\Rightarrow\text{exit 4}；\;\text{唯一實作}=\texttt{yt\_shorts.set\_thumb\_confirmed}；\;\text{無帳本 slug 的原生直版}=\texttt{shorts MANIFEST}／\texttt{shorts-thumb MANIFEST}，\text{無帳本 slug 的橫版}=\texttt{manifest MANIFEST}／\texttt{manifest-thumb MANIFEST}\text{（同 shorts 欄位另加 }captions[\{language,name,file\}]，cover=\text{某目錄的 }\texttt{publish/thumb.final.*}）；\;\text{任何已上傳片}=\texttt{set-cover ID IMG --channel C}；\;\text{封面閘內建於 }\texttt{set\_thumb\_confirmed}\text{（不過＝零 API 呼叫）}；\;\neg\text{一次性腳本直呼 }\texttt{videos.insert}／\texttt{thumbnails.set}\text{（h48 擋）}；\;\texttt{thumb SLUG}\;\text{截圖僅緊急後備，不得作上架封面}；\;\neg\text{覆蓋既有 thumb（}\texttt{--force}\text{ 例外）}\wedge\neg\text{未目視就上傳自動封面}；\;\because\text{腳本只做亮度粗檢；上傳當下立刻 set 直版縮圖不生成；閘若綁 slug＋橫版規格，直版只能繞道而漏規則}；\;\text{thumb\_gate}／\text{native\_cover}／\text{test\_shorts\_thumb}$$

$$R_5:\;slot=\min\{d\ge start\mid\forall o\in occupied:|d-o|\ge interval\}@publish\_time；\;\text{教學片（}\texttt{ai-brain/lesson}\text{）發布日}=\text{錨點日}+(\text{序號}-1)\text{ 個 }lesson\_days，\text{缺號不遞補不前擠，已過或被佔}\to\text{符合預留時間的最近空檔並列 }\texttt{late: true}；\;\text{故事片只排 }story\_days\text{ 且每日至多一部；}rest\_days\text{ 預設空清單，教學日可含週日；其他頻道照 Step 5 手動送審與排程}；\;\texttt{publish\_hold}\Rightarrow\text{排除（解除＝刪欄後手動 release）}；\;\text{已有 }publish\_on\text{ 的片不回溯}；\;\text{ReleaseOrderLaw：長片公開時間須照同 lane }release\_seq\text{，會讓後面的片先公開}\Rightarrow\texttt{schedule --apply}／\texttt{upload}／\texttt{release}／\texttt{autochain}\;\texttt{exit 79}（\text{前面的片暫緩、捨棄、}publish\_hold\text{ 不算}）；\text{使用者明令}=\texttt{--out-of-order 理由 --by \{turn\}}\to\texttt{publish/order-override.ndjson}；\;\because\text{序號日是對觀眾的承諾，前面的片是後面的前備知識}；\;\texttt{yt\_schedule.py plan／slot\_for}$$

$$R_6:\;\text{已公開片}\Rightarrow\texttt{upload}／\texttt{release}／\texttt{autochain}\;\texttt{exit 78}（\text{含 --dry-run；PublishedFreezeLaw，SSOT}=\texttt{videos-contract/references/published-freeze-law.formula.md}）；\;\text{排程片替換須公開前來得及（預估 30 分＋餘裕 30 分）且新 publishAt 不得晚於原排程；使用者明令改時間}=\texttt{release --publish-at ISO --reason user-reschedule --by \{turn\}}；\;\text{新版 }\texttt{verify\_new\_version}\text{ 通過才 }\texttt{videos.delete}\text{ 舊版（片長 ±2.5s），驗證不過一個都不刪，}\texttt{retired［］}\text{ 記錄；補刪}=\texttt{retire SLUG --old ID [--new ID] [--apply]}；\;\text{上傳前後非私人有效連結}\ge2\Rightarrow\text{擋下（}\texttt{active\_ids}\text{）}；\;\text{公開時間一律走 }\texttt{publishAt}；\;\because\text{重傳換片會破壞已公開連結與觀看紀錄}；\;\text{exit 78＋自律}$$

$$R_7:\;\text{帳本只經 }\texttt{video\_slate.py}（\text{stage／publish／accept}）；\;\text{DriveSync 由 core-video }\texttt{h41\_slate\_drive\_sync}\text{，本 skill 不呼叫 drive-upload、不重傳}；\;\texttt{record}\text{ 成功}\wedge\neg\text{dry-run}\Rightarrow\texttt{offload\_kick}\text{ 背景 }\texttt{video\_offload.py --auto}（\text{已公開未核對片製作目錄上雲＋核對，只複製不刪，}\neg\text{排程，}\texttt{VIDEO\_OFFLOAD\_AUTO=0}\text{ 關}）；\;\text{翻譯一次填滿所有語言，時間碼、網址、人名、署名授權行原樣，AI 直接產出不預審}；\;\text{子代理只跑 build／thumb／--dry-run，缺欄回 }missing[]\text{，實跑 upload／schedule --apply／record 由主線}；\;\because\text{帳本是唯一寫手、上傳不可逆}；\;\text{h41＋自律}$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 主腳本 | `scripts/yt_publish.py`（`build`／`autochain`／`thumb`／`schedule`／`upload`／`verify`／`update`／`release`／`record`／`retire`／`auth`） | 唯一入口 |
| 組裝 | `scripts/yt_build.py`、`scripts/yt_desc.py`、`scripts/yt_meta.py` | R_2／R_3 |
| 用量計價 | `scripts/yt_usage_cost.py FILE.jsonl… [--label]`（去重＋分類計價，`--label` 給畫面／說明欄用字） | R_3 |
| 播放清單歸類 | `scripts/yt_playlist.py`（`route` 判類別與清單、`ensure` 先查再加、`backfill` 補既有片） | Step 5 |
| 封面完成／直版 | `scripts/yt_shorts.py`（`set_thumb_confirmed`、`vertical_cover_gate`、manifest 上傳） | R_4 |
| 偏好 | `~/.ai-core/personas/fos/ledgers/youtube-publish.yaml` | R_1 |
| 金鑰 | `~/.ai-core/personas/fos/secrets/youtube-client.local.json`、`youtube-token-{channel}.local.json`（`auth --channel C`） | R_1 |
| 產物 | `publish/yt.json`、`publish/yt.missing.json`、`publish/yt.i18n.todo.json`、`publish/yt.result.json`、`publish/chapters.json` | Step 1–6 |
| 帳本／閘 | `video_slate.py`、`video-thumbnail/scripts/thumb.py`、h41 | R_4／R_7 |

```bash
P=${CLAUDE_SKILL_DIR}/scripts/yt_publish.py
PY=~/.ai-core/venvs/youtube/bin/python   # 專用環境（PEP 668；裝 google-api-python-client google-auth-oauthlib pyyaml）；build／--dry-run 用 python3 亦可
$PY $P build SLUG            # 組 publish/yt.json；exit 3＝有缺欄（印 missing）
$PY $P upload SLUG --dry-run # 上傳前硬檢＋印 API body；無 OAuth 也能跑
```

## Step 0: 語言策略（R_2）

$$\text{語言策略依 R}_2；\;\text{已上傳片收斂：}\texttt{build SLUG --no-thumb}\to\texttt{update SLUG --localizations-only}$$

## Step 1: Build（`build SLUG`；R_3）

$$yt=\texttt{yt.json}_{舊}\succ\texttt{youtube-description.txt}\succ\texttt{metadata.md}\succ\text{帳本}\;title\_en/zh；\;\text{Prefs 恆覆寫}\{categoryId,\texttt{containsSyntheticMedia},\texttt{selfDeclaredMadeForKids}\}；\;\text{字幕}=\texttt{\{slug\}.v\{version\}.\{lang\}.srt}\succ\texttt{\{slug\}.\{lang\}.srt}；\;\text{成片}=\texttt{out/\{final\_stem\}.mp4}$$

## Step 2: Thumb（R_4；後備 `thumb SLUG`）

$$t=\begin{cases}title_{首幕}.t0+1.8s&\text{首幕有 title 元件}\\title_{末幕}.t0+1.8s&\text{否則（結語卡）}\end{cases}\le scene.t1-0.3\to\text{playwright}\to\text{ffmpeg }1280{\times}720\;jpg；\;\text{已上傳換封面：}\texttt{thumb.py yt-set SLUG}$$

## Step 3: I18n?（可插拔翻譯；R_7）

$$targets=\text{languages}\setminus\text{已有}\neq\varnothing\to\texttt{yt.i18n.todo.json}\to\text{prefs.translator｜AI 翻譯}\to\texttt{yt.i18n.json}\to\text{重跑 build 合併}$$

## Step 4: Schedule（`schedule [--lane L] [--apply]`；R_5）

$$interval=\max(1,\operatorname{round}(7/per\_week))；\;\texttt{--apply}\to\texttt{video\_slate.py stage --video V --to scheduled --publish-on D}；\;\texttt{autochain}：\texttt{accept}\to\text{稽核閘（}\texttt{audit-stamp.json}\text{）}\to build\to\text{不公開上傳}\to verify\to\text{CoverFirstLaw}；\;\text{同批多片}=\text{一條程序照 }release\_seq\text{ 逐部做；沒做成}\to\text{等待帳（}\texttt{publish\_queue.py}\text{），}\texttt{video\_slate.py check}\text{ 列出；動手後才中斷者只列出不自動重試；發片序在排程那一步（}\texttt{yt-ok}\text{）才擋，不擋不公開上傳}$$

$$\text{CoverFirstLaw}:\;\text{全片 OK}\to\texttt{autochain}\;\text{不公開上傳}\to\text{通知（影片網址＋封面資料夾網址＋檔名）}\to\text{開發端挑時段}\;\texttt{release SLUG --publish-at ISO}（\neg\text{請使用者回 OK}；\text{封面、標題、說明欄事後可補}）；\;\text{使用者自己回 \texttt{YouTube OK}時仍走}\;\texttt{yt-ok SLUG --src \{acs\}/\{turn\} --quote 原話}；\;\text{已排程片換新版不退回不公開}；\;\texttt{yt\_publish.py}；\;\text{哪些話算這一關的 OK、各關分流 SSOT}=\texttt{videos-contract/references/ok-flow-law.formula.md}$$

$$\text{ShortSlotLaw}:\;\text{預設一天一部、用第一時段，趕節日或使用者要求才加用後面時段（彈性）}；\;\text{長片}=\texttt{long\_publish\_times}\;(16{:}00,\,19{:}00,\,22{:}00)\text{，同系列一天一部，先用}\;\texttt{publish\_time}\;(16{:}00)\text{，已過或被別系列佔走才用後續時段}；\;\text{短片}=\texttt{short\_publish\_times}\;(17{:}00,\,20{:}00,\,23{:}00)\text{，皆台灣時間，兩組不得重疊}；\;\texttt{yt\_publish.py slots}\text{ 列最近的空時段}\to\text{填 manifest }publishAt；\;\text{不在時段上}\to\text{擋（}\texttt{shorts}／\texttt{upload}／\texttt{release}\text{，含 }\texttt{--public}\text{；exit 80）；使用者另指定時刻}\succ\text{預設時段（manifest 填 }slotBy\text{、}\texttt{upload}／\texttt{release}\text{ 用 }\texttt{--slot-by}\text{＝\{acs\}/\{turn\}；}\texttt{user-reschedule --by}\text{ 同效）；同一時刻換新版不擋；短片不進長片自動排程}；\;\because\text{觀眾在台灣、南韓、日本，凌晨太晚（261226）；261225 短片誤排 16:00}；\;\texttt{yt\_schedule.short\_slots}$$

`youtube-publish.yaml` 的 `channels.{頻道}.first_video` 可填帳本的 `video` slug。首部片公開後，同頻道其他長片才可排程或公開。首部片排程中、同批排程，或設定指向查無此片時，排程與上架入口回傳 79。首部片限制也適用於使用 `--out-of-order` 的場合。

## Step 5: Upload（`upload SLUG [--dry-run]`；R_6）

帳本片首次排程或公開時，`release` 也會檢查原話及成片版本。`upload --privacy scheduled` 用於既有排程換版，或同一時間的中斷重跑。`release --reason user-reschedule --by TURN` 可改期，實際送出前會向 YouTube 確認原排程。

帶帳本 slug 的直版片也走 `upload` 與核可流程排程。散片可依下列 manifest 流程上傳。

直版原生 Shorts：`$PY $P shorts MANIFEST.json [--privacy scheduled|private|unlisted] [--dry-run]`；manifest＝`{channel, video, cover, title, description, defaultLanguage, localizations, tags?, categoryId?, publishAt?, slotBy?, slug?, playlistClass?, playlistId?, result?}`（清單自動歸類，通常不用寫）（路徑相對 manifest）；帳本片走橫版 `manifest` → 拒（改 `upload SLUG`）；結果寫 `{manifest}.result.json`（含 `thumb`／`thumb_keys`）。

$$\text{Validate}(title\le100,desc\le5000B,\neg[<>],tags\le500,\text{語言齊},\text{字幕／封面／成片存在},publishAt)\to videos.insert\to captions\to thumbnails_{R_4}\to playlistItems\to\begin{cases}\text{Record}&scheduled\\\texttt{yt.result.json}\;only&\{unlisted,private\}\end{cases}$$

$$\text{人審}：\texttt{upload --privacy unlisted}\to\texttt{verify SLUG}（\text{全 true，寫通知}）\to\texttt{release}（\text{開發端排程}）；\;\text{改說明}：\texttt{build SLUG --no-thumb}\to\texttt{update SLUG [--localizations-only]}$$

$$\text{PlaylistRouteLaw}:\;class=\texttt{playlistClass}（\text{系列短片如公式短片只認明寫 }\texttt{formula-short}）\succ\text{部落格標記}\Rightarrow\texttt{fos-blog}\succ\text{發片帳規劃的片（非實驗）}\Rightarrow\texttt{atom}\succ\text{說明欄含 }\texttt{prefs.blog\_urls}\Rightarrow\texttt{fos-blog}\succ\text{其餘直版短片（不分模型）}\Rightarrow\texttt{quota-short}\succ\varnothing\Rightarrow\text{列缺欄，不猜}；\;\text{不公開／未排程私人片不進清單（清單是公開的），改公開或排程時才補（UnlistedHoldLaw）}；\;\text{清單 id 只在使用者層 }\texttt{channels.\{ch\}.playlists.\{class\}}；\;\text{加入前先查是否已在清單}；\;\text{加入失敗不中斷記帳}\to\texttt{playlists [--apply]}\text{ 補（在別的清單者只回報、不搬）}；\;\because\text{上傳與補歸類同一套判定，不靠人記得}；\;\texttt{yt\_playlist.py}$$

## Step 6: Record（R_7；手動 `record SLUG --video-id ID --publish-at ISO`）

$$\texttt{publish/yt.result.json}\{videoId,url,publishAt,uploadedAt\}\wedge\texttt{video\_slate.py publish SLUG --platform youtube --url https://youtu.be/ID --at publishAt}$$
