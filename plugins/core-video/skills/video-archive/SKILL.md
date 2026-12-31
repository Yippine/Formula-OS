---
name: video-archive
description: "封存影片成對至 archived/；已公開片製作目錄上雲核對、點頭才清本機留小卡、可抓回。User-only。"
argument-hint: "[slug | md path | keyword] | --offload SLUG | --all-published [--dry-run] | --confirm-delete SLUG… | --restore SLUG | --status"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract]
related: [video-read, video-update]
type: crud
context-cost: light
destructive: true
scope: tool
---
# Video Archive
## 定義
$$\text{VideoArchive} = \text{TargetResolve} \to \text{BackupCheck} \to \text{UserConfirm} \to \text{PairMove} \to \text{StatusPatch} \to \text{LinkRewrite} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{archive}\neq\text{delete}：\text{主檔與製作目錄成對搬至}\;\texttt{videos/archived/\{yyMMdd\}/\{channel\}/}；\;∵\;\text{主檔與製作目錄分家則 related 斷鏈}；\;\texttt{video\_paths.py}$$
$$R_2:\;\text{UserConfirm 前不動檔（destructive、User-only）}；\;∵\;\text{封存牽動多路徑與連結}；\;\text{自律}$$
$$R_3:\;self\_made\wedge\text{有成品}\wedge backup=\varnothing\to\text{WARN 不阻斷}；\;∵\;\text{唯一副本只在本機}；\;\texttt{media\_backup.py}$$
$$R_4:\;\text{LinkRewrite 後}\;\texttt{video\_paths.py resolve}\to layout=archived\;\text{才算完成}；\;∵\;\text{related 不斷鏈}；\;\text{自律}$$
$$R_5:\;\text{本 skill 只管整片退場（成對搬、不刪）}；\;\text{同片舊版 }v_k\text{ 媒體清理}=\text{delete，照 }\texttt{videos-contract/references/version-law.formula.md}\text{ RetentionLaw：本機最新 }v_n\text{ 永遠保留（含退回審稿、未上 Drive）}\wedge\text{經驗已繼承進 skill}\wedge\text{帳本版號對齊}\wedge\texttt{publish\_freeze.py check}；\;∵\;archive\neq delete，\text{最新版是唯一副本}；\;\text{自律＋dry-run 給本人看}$$
$$R_6\;\text{VideoOffloadLaw}:\;\text{只收 YouTube 已公開片（}\texttt{publish\_freeze.check}=frozen\text{，排程中／未公開／人審一律 exit 78）}；\;\text{整個製作目錄原樣 }\texttt{rclone copy}\to\texttt{rclone check --one-way}\;0\text{ 缺 }0\text{ 不同 }0\text{ 讀不出才進可刪清單}；\;\text{刪本機}\Leftarrow\text{使用者點頭清單}\to\texttt{--confirm-delete}（\text{當下重查公開＋md5 清單未變＋雲端再核對}）；\;\text{刪後原位留 }\texttt{OFFLOADED.json}\wedge\texttt{publish/yt.result.json}；\;\text{雲端只 copy 不刪}；\;\text{目的地}=\text{使用者層 }\texttt{drive-folders.json}\text{ 鍵 }\texttt{personal-ai-animation-workfiles}（\texttt{rclone\_remote}+\texttt{folder\_id}+\texttt{dest\_path}）\texttt{/\{頻道\}/\{本機目錄名\}/}，\neg\text{ID 進 skill}；\;\text{自動}=\texttt{video-publish}\text{ 發片成功後背景 }\texttt{--auto}（\text{只傳＋核對}），\neg\text{排程}；\;\text{R7 BlogFilmLaw：製作目錄在 }\texttt{tasks/\{卡\}/references/\{片\}/}\text{ 的部落格影片（有 }\texttt{publish/yt.result.json}\text{ 且已公開）同收，雲端名}=\text{結果檔 }\texttt{"slug"}（\texttt{\{yyMMdd\}-long-\{代號\}}）\text{、頻道}=\texttt{"channel"}（\text{預設 ai-brain}），\text{缺／格式錯列拒絕}\neg\text{用目錄名上雲}；\;\text{R8 NoExceptionLaw：可刪判準只有公開＋核對＋點頭，不分長片／Shorts／頻道／系列（「長片不可動」只管 YouTube 端下架修改，}\neg\text{本機刪檔規則）；未公開不上雲；清單每列必附片名}；\;∵\;\text{刪前兩關（核對 0 差異＋本人點頭）且抓得回}；\;\texttt{video\_offload.py}$$
## 架構
`scripts/video_offload.py`（R_6；帳本 `~/.ai-core/videos/offload.ledger.json`、md5 清單 `~/.ai-core/videos/offload-manifests/{slug}.md5`；測試 `scripts/tests/test_video_offload.py`）、`videos-contract/scripts/video_paths.py resolve`（定位／驗收）、`video-package/scripts/media_backup.py`（備份檢查）、`video-read`（關鍵字解析）；寫入 `~/.ai-core/videos/archived/`。
## Step 1: TargetResolve
$$\text{Target} = \texttt{video\_paths.py resolve}(\text{args})（\texttt{\$\{CLAUDE\_SKILL\_DIR\}/../videos-contract/scripts}；layout{=}archived \to \text{已封存，停}）\mid \text{video-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: BackupCheck
依 $R_3$ 判；WARN 時建議先跑 `video-package/scripts/media_backup.py --only {slug}`（dry-run 給使用者看）。
## Step 3: UserConfirm
```
⚠️  即將封存（archive ≠ delete，製作目錄整個一併搬）：
  .ai-core/videos/{channel}/references/{slug}.md
  .ai-core/videos/{channel}/resources/{slug}/   （{N} 檔，{size}）
  backup: {有|無 ⚠}
確認？(y/N)
```
## Step 4: PairMove
先讀 `ai-core-contract/references/entity-write.formula.md`，核對整組目的地未撞名，為主檔建立快照。先在草稿套用第 5 步的狀態和日期。部分搬移失敗即停止，列出兩側實際路徑。
```bash
D=~/.ai-core/videos/archived/$(date +%y%m%d)/{channel}
mkdir -p "$D/references" "$D/resources" || exit 1
python3 "$E" move "$HOME/.ai-core/videos/{channel}/references/{slug}.md" --to "$D/references/{slug}.md" --base "$base" --input "$draft" --apply || exit 1
if [ -d ~/.ai-core/videos/{channel}/resources/{slug} ]; then mv ~/.ai-core/videos/{channel}/resources/{slug} "$D/resources/" || exit 1; fi
```
> 製作目錄用 `mv` 整包搬（影音二進位不在 git，已追蹤的文字檔 git 會視為 rename）；`resource_status` 不變。
## Step 5: StatusPatch（回讀第 4 步結果）
$$\text{主檔}: status \to archived（self\_made）；\;modified \to \text{today}$$
## Step 6: LinkRewrite
`grep -rl "videos/{channel}/references/{slug}\|videos/{channel}/resources/{slug}" ~/.ai-core/{notes,videos,images,audio,tasks,projects,calendar}` → 以 `replace` 逐檔改為封存後路徑；最後 `video_paths.py resolve {slug}` 應回 `layout=archived`（$R_4$）。
## Step 7: Confirm
```
✅ Video archived
From: .ai-core/videos/{channel}/references/{slug}.md（＋resources/{slug}/）
To:   .ai-core/videos/archived/{yyMMdd}/{channel}/
Links rewritten: {N}
```
## Offload／Restore（R_6）
```bash
O=${CLAUDE_SKILL_DIR}/scripts/video_offload.py
python3 $O --all-published --dry-run        # 只列：已公開片、檔數、大小、合計
python3 $O --offload SLUG | --all-published  # 上傳＋逐檔核對（只複製不刪）→ 印可刪清單
python3 $O --confirm-delete SLUG…            # 本人點頭後才跑：重查→刪本機→留 OFFLOADED.json
python3 $O --restore SLUG                    # 依小卡抓回原位→核對→重建捷徑→刪小卡
python3 $O --status                          # 帳本：uploaded｜verified｜deleted｜restored｜failed
```
回報可刪清單時一行一片（中文片名、檔數、大小、核對結果；腳本已帶片名，顯示「缺片名」者先補再回報，不只報代號）；全部已公開片都要列，不自行排除任何長片或系列，等本人點頭；不開排程、不自動刪。

---
$$\delta(\text{video-archive}) = \text{TargetResolve}(\texttt{video\_paths.py resolve}) \to \text{BackupCheck}(\neg backup \to WARN) \to \text{UserConfirm}(\text{user-only}) \to \text{PairMove}(md+\texttt{resources/\{slug\}/} \to \texttt{videos/archived/\{yyMMdd\}/\{domain\}/}) \to \text{StatusPatch}(archived) \to \text{LinkRewrite} \to \text{Confirm}\;\|\;\text{Offload}(\text{public}\to copy\to check\to\text{點頭}\to\text{清本機留小卡})\;\|\;\text{Restore}$$
