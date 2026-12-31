---
name: video-package
description: "成片封裝：頻道包裝拼接 + EN 音軌分級對時替換（rubberband/tpad，拒整段變速）+ YT/抖音雙版輸出。Trigger: 封裝, 合成, package, 對時"
argument-hint: "<roughcut_video> --en-audio <wav> [--slug <slug>] [--intro] [--skip-dub]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [video-rough-cut, video-subtitle, video-update, video-reframe, video-script-template]
type: tool
context-cost: light
scope: tool
---

# Video Package
## 定義
$$\text{Package}:\;\text{roughcut}+\text{EN wav}\to\text{YT／抖音雙版成片}$$
## 規則
- SupersedeLaw（一個影片只放一個最新版；`media_backup.py` 執行）：上傳前列同片種目錄，同主題（`drive_upload.topic_of`）已有更新／更完整版或同名同 md5 → 不傳、`backup:` 指向現有檔；上傳後舊版／變體只 trash，帳本記 trashed_at；`--audit` 唯讀列同片多份、散落頻道根層、未改標題名的檔。
## 架構
腳本＝`scripts/media_backup.py`、`scripts/media_backup_drive.py`、`scripts/publish_block.py`、`scripts/resgate_client.py`
## 流程
## Step 1: Branding?（`--intro` → 頻道包裝拼接）
$$\text{intro/outro 模板} \in \texttt{.ai-core/videos/\_assets/branding/}（\text{實體層共用資產，\_ 前綴非 domain}）：\text{ffprobe 規格比對} \to \sim\!\text{一致} \to \text{一次性轉檔快取} \to \texttt{concat demuxer}(\text{秒級，不重編碼})$$

## Step 2: DubFit（分級對時，w6 裁定；**恆禁整段變速**）
$$\text{輸入}: \text{en.srt}（\text{stable-ts 對齊產物}） \times \text{畫面分鏡段時間軸}（\text{storyboard 段界} \mid \text{zh 導軌 srt 段界}）$$

$$\forall\,\text{段}\,i:\;\delta_i = \frac{\text{EN 段長} - \text{畫面段長}}{\text{畫面段長}} \to \begin{cases}
|\delta_i| \leq 5\% & \text{忽略（段間自然停頓吸收）} \\
5\% < |\delta_i| \leq 10\% & \texttt{rubberband} \text{ 微調（優於 atempo；0.9x–1.1x）} \\
|\delta_i| > 10\% & \text{畫面側補償：末幀 } \texttt{tpad} \text{ 凍結延長} \\
\text{延長} > 4s \vee > 50\%\,\text{段長} & \to \textbf{STOP 提示人工}\{\text{改稿重錄該段} \mid \text{B-roll 填充}\}，\text{不強行自動}
\end{cases}$$

$$\text{源頭律}: \text{DubTiming 已在 video-plan/update 約束 EN 稿長度（120WPM×0.9）} \Rightarrow \text{多數段落應落於} \leq 5\%\;\text{區間}$$

## Step 3: AudioReplace
$$\text{逐段切割 EN 音軌}(\text{ffmpeg -ss/-to}) \to \text{分級處置} \to \text{concat 重拼完整 EN 軌}(\pm 0.3s\,\text{漂移容許，}0.1\text{–}0.3s\,\text{靜音墊片}) \to \text{替換 zh 導軌}$$

## Step 4: EmitVersions
$$\text{Emit} = \begin{cases}
\texttt{\{slug\}.yt.mp4} & \text{EN 語音，無燒錄（CC 三軌另傳：zh/en/bilingual）} \\
\texttt{\{slug\}.douyin.mp4} & \text{EN 語音 + bilingual 雙語燒錄（video-subtitle --burn 產物或此處代燒）}
\end{cases}$$

**檔名序號（SerialLaw）**：`{slug}` 一律指成片 stem＝`video_paths.final_stem(slug)`（有 `slate.serial` 時為 `{yyMMdd}-{NNN}-{其餘}`）；序號唯一來源＝發片帳本（`video_slate.py serial {slug}`），按頻道×片種（每個 Drive 資料夾內）連號，禁自行編號。成片只管放進 `out/`；Drive 路由歸 drive-upload R_4（一律扁平，頻道與片種由 `video_slate.py route` 判定）。**Drive 檔名＝TitleNameLaw**（`videos-contract/references/title-name-law.formula.md`）：上傳名 `video_title.drive_name_for(slug)`＝`{yyMMdd}-{NNN} - {title_zh} | {title_en}.mp4`（無版號、`.av1` 編碼字樣）；缺標題或無序號 → `media_backup.py` 退回工作檔名並 stderr 警告（TitleGate 債），drive-upload 不傳。

## Step 4.5: PublishBlock＋ShortsTrailer（v5 §九、§十）
$$\text{PublishBlock}: \texttt{publish/metadata.md}（\texttt{video-script-template --variant publish}）\oplus\texttt{out/credits.txt} \to \texttt{scripts/publish\_block.py <vd>} \to \texttt{publish/youtube-description.txt}（\text{說明欄＋章節＋配樂 CC BY 署名＋AI 標示一行}）；\;\text{缺 publish/metadata.md}\to\text{exit 2}，\text{缺段}\to\text{exit 3}$$

- **文獻前置（SourceLaw）**：打包前 `video-audit/scripts/source_gate.py <vN>` 必 PASS；說明欄「參考資料｜Sources」以 `publish/sources.md` 複製區為準；缺檔／不過 → 不打包，回 `teach-style` 補查證；上傳另由 audit-stamp（audit_all 含 Source）把關。
- **跨片回顧卡（RecallLaw）**：`design/shots.md` 有 `recall_card: {id, at}` → 上傳時該秒掛 YouTube 資訊卡連該片；end screen 放 `video_recall.py pick` 的 `review_cards`（≤ 2 部「相關複習」）；`publish/metadata.md` 說明欄列「前備：…／相關：…」連結；只連已發布片（`published.url`）。
- 上傳時另勾「經過變造或合成的內容」（寫實 AI 人物、本人 T4 修圖、AI 人聲任一即勾）；`disclosure.md` 全文與模型授權不貼（留本機當證據）；要營利避開 CC BY-NC 曲目；被 Content ID 認領用說明欄授權連結申訴。
- ShortsTrailer：每部 16:9 長片用 `video-reframe` 剪 30–60 s 9:16 預告（最強高潮＋問題）當 Shorts，related video 連長片；橫版不算 Shorts，3 分鐘橫版＝長片；不另開 Shorts 頻道。

## Step 5: EntityUpdate?
$$\exists\,\texttt{--slug} \to \text{主檔}[\texttt{video\_paths.py resolve}]: status \to packaged$$

$$\text{OrphanSweep（收官清理，status}\to\text{packaged 時必跑）}: \texttt{video-subtitle/scripts/dub\_map.py orphans --map \{blockmap\}}\;\text{（先 dry-run，確認後 --apply）} \to \text{未被 block map 引用之音檔移}\;\texttt{dub/archived/}\;(\text{Archive}\neq\text{Delete；檔名輪次編碼}\;\texttt{dub-r02.m4a}\;\text{自明，支援 A/B 回聽+指標回退})$$

## Step 6: MediaBackup（自製成品備份，MediaBinaryLaw N3）
$$\text{影音二進位不進 git} \Rightarrow \text{成品唯一副本在本機} \to \texttt{scripts/media\_backup.py}（\text{預設 dry-run}）\to \texttt{--apply}: \text{gws 上傳 Drive} \to \text{主檔 frontmatter}\;\texttt{backup:}\;\text{回寫 Drive 連結}$$

- 指令：`python3 ${CLAUDE_SKILL_DIR}/scripts/media_backup.py [--apply] [--entity video|audio|all] [--only SLUG] [--include-sources]`（`--entity video|audio|all` 預設 all；`--only SLUG`、`--force` 重傳）；授權失效 exit 2 → 使用者 `gws auth login`（Drive 完整讀寫）後重跑。備份處：`~/.ai-core/personas/fos/ledgers/media-backup.json`（`folder_id`、帳號；非機密 config）。
- 挑檔：`content_provenance=self_made` 且 `backup` 空 → frontmatter `final:` ＞ `out/` 最新影片檔；`content_provenance: self_made`（須明寫）且 `backup` 空的 audio 實體一併列入（原檔解析沿用 `audio-contract/scripts/audio_entity.py`）；`--include-sources` 另備 `src/` 影音（外部唯一副本）→ `backup_source:`。
- 目的地：一律上傳（Work／Personal 分流已撤銷，主檔 `share_scope` 舊值忽略、不警告）＝`media-backup.json` `layout_key` 指向的 drive-upload LayoutLaw `{頻道}/{片種}/[{yyMMdd}/]`（帳本查無 → fallback `0 - 實驗測試/短片 | micro`；片種目錄已移垃圾桶則退頻道目錄並 stderr 警告），上傳後跑 `drive_layout.normalize`。
- DeliveredLaw：drive-upload 已交付（使用者層 `personas/fos/ledgers/drive-folders.ledger.json` 有 file_id、未收回）→ 不另傳，`backup:` 直接指向該檔。Drive 一律是壓縮版（drive-upload 上傳前呼叫 `media_backup.py compress` 轉 AV1），原檔留本機；挑檔＝主檔 `{slug}.ext` ≻ 非試聽／無變體標籤者 ≻ 其餘（同一成片 Drive 只留一份）。
- BackupCompress（亦即 drive-upload 的 `compressor`：`media_backup.py compress {src} --out-dir {out} --json`，轉碼走資源閘）：影片先轉 AV1（Drive 名不加 `.av1`；`av1_nvenc` p7 hq 10-bit＋Opus 128k；有 libvmaf 則 q 40→30 階梯取首個 VMAF mean≥95＆p5≥90，否則固定 q 36）到暫存，只傳壓縮版並回寫 `backup_encode:`；無 NVENC 改 `libsvtav1`，兩者皆無傳原檔；省不到 15%／音訊檔傳原檔；`--no-compress` 已廢除（忽略並警告）。BackupExclude：主檔 `backup: false` ＝永不備份（失敗成品，優先於 `--force`）。
- 時機：status→packaged／驗收後跑一次；dry-run 清單＝潛伏債（成品未備份）。

## Confirm
```
✅ Packaged

DubFit:  {N} 段｜忽略:{n} rubberband:{n} tpad:{n} 人工:{n}
Output:  {slug}.yt.mp4 + {slug}.douyin.mp4
Next:    人審預覽 → 發布（YT API private→人審→public；抖音手動）→ video-update --link
```

---
$$\delta(\text{video-package}) = \text{Branding} \to \text{DubFit}(\leq5\%\text{忽略} \mid 5\text{–}10\%\,\texttt{rubberband} \mid >10\%\,\texttt{tpad} \mid >4s\text{ STOP 人工；恆禁整段變速}) \to \text{AudioReplace}(\pm0.3s) \to \text{Emit}(\text{yt}+\text{douyin}) \to \text{PublishBlock}(\texttt{publish\_block.py}) + \text{ShortsTrailer}(\texttt{video-reframe}\;9{:}16\;30\text{–}60s) \to \text{EntityUpdate?} + \text{MediaBackup}(\texttt{media\_backup.py}\to\texttt{backup:}) + \text{OrphanSweep}(\texttt{dub\_map orphans}\to\texttt{dub/archived/})$$
