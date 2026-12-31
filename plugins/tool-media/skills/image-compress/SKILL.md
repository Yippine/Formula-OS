---
persona: fos
name: image-compress
description: "圖片壓縮（單檔／批次／Eagle／Excire 庫）：staging 驗證→finalize 原檔入 trash 換檔→可 rollback；保 EXIF／XMP／ICC。"
argument-hint: "<apply|finalize|rollback|purge-trash|refresh-thumbnails|status> <檔案或目錄> --staging DIR [--trash DIR] [--max-edge PX] [--quality N] [--sample N]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [references/compress-design.formula.md]
related: [video-compress, disk-audit]
type: tool
context-cost: medium
destructive: true
scope: tool
status: approved
---

# Image Compress

## 定義
設計 SSOT＝`references/compress-design.formula.md`（與 video-compress 共用 `scripts/media_compress.py`）。

$$\text{ImageCompress}(src) = \text{Scan} \to \text{DryRun} \to \textbf{Gate}_1 \to \text{Apply}(\to\texttt{staging 庫外}) \to \text{Verify} \to \textbf{Gate}_2 \to \text{Finalize}(\text{核對}\to\text{原檔入 trash}\to\text{rename 回原路徑})\;[\to\text{Rollback}]$$

## 規則
原檔與圖庫索引壞了難救，故禁（`media_compress.py` 閘擋不到者自律）：`.library/images/*.info/`／Excire 庫內寫壓縮檔（寫 `--staging`，腳本拒庫內）；碰 `backend.db`／`*.exfoto`／`_thumbnail.png`；改副檔名或轉 JXL／AVIF／WebP；未核對原檔 size／mtime／sha256 就換檔；直接刪原檔（先搬 `--trash`，確認後才 `purge-trash --yes`）；Eagle 執行中 finalize／rollback（偵測不到須本人確認後加 `--eagle-closed`）；重載閘非 heavy 跑正式批次（`--load-gate off` 僅測試或使用者明示）。
$$\delta(\text{image-compress}) = \text{Apply(staging＋驗證＋不划算丟棄)} \to \text{Finalize(核對→trash→換檔→Eagle json 同步)} \to \text{Rollback｜Purge}；\;\text{全程可中斷續跑、冪等}$$
## 架構
scripts：`media_compress.py`（apply／finalize／rollback／purge-trash／refresh-thumbnails／status；影片同支）、`media_estimate.py`（dry-run 抽樣估算）｜tests：`tests/test_media_compress.py`、`tests/test_media_compress_color.py`（色彩標記／HDR／mkv／mov 政策／Chromium 驗收）｜references：`compress-design.formula.md`｜連線：video-compress（共用腳本）、disk-audit、`self-management-contract`（resgate，XpkgLocateLaw 跨包找）、`videos-contract`（video_render.py 重載閘）
## Steps
$$\text{Scan}: \text{單檔}\vee\text{目錄遞迴}；\;\text{略過}\;\texttt{\_thumbnail.png}\text{／}\texttt{.cmp.}\text{／已記錄}；\;\text{庫偵測}：\texttt{*.library/images/\{ID\}.info/}\to\text{Eagle}，\text{上層有 backend.db}\to\text{Excire}$$

$$\text{DryRun}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/media\_estimate.py" \{src\} --work \{job tmp\} --out \{json\}}（\text{原檔唯讀}）\to\text{Gate}_1：\text{使用者批參數}$$

$$\text{Codec}（\text{同格式，副檔名不變}）= \begin{cases}\text{JPEG} & \text{jpegli}（\texttt{cjpegli}）\to\text{mozjpeg}\to\text{PIL libjpeg}；\;q{=}88；\text{保 EXIF／XMP／ICC／APP13／COM（區段原樣搬回）} \\ \text{PNG} & \text{oxipng 無損}\to\text{PIL optimize（無損）}；\;\texttt{--lossy-png}\to\text{pngquant（選配；手機遊戲截圖庫預設，D4）} \\ \text{超大圖} & \texttt{--max-edge PX}（\text{Excire Life 用 }6016）；\;\text{EXIF 方向旗標保留、像素不旋轉}\end{cases}；\;\text{MPF／尾端附加資料（Ultra HDR、動態照片）、CMYK、APNG}\to\text{略過}$$

$$\text{Apply}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/media\_compress.py" apply \{src\} --staging \{DIR\} [--max-edge N]}$$
- 重載閘：`apply` 開工前呼叫 `video_render.py profile`（XpkgLocateLaw 找 core-video 的 videos-contract），`RW_MODE≠heavy`→exit 4 拒絕批次；`--sample N`（隨機 N 檔樣片）例外。統一排程卡（heavy-task-load-scheduler）落地後只換 `load_gate_ok()` 內呼叫目標，介面不變。
- 驗證：解碼成功、尺寸＝預期、EXIF／XMP／ICC 區段逐 byte 相等、方向與拍攝日期相等、luma SSIM≥0.97（`--ssim-min`）；PNG 無損者像素逐點相等。
- 新檔 ≥ 原檔 0.95 → 丟棄記 `not_smaller`；失敗記 `fail`（下次重試）；不支援記 `unsupported`。紀錄 `{staging}/compress-log.ndjson`（src、size／mtime_ns／sha256、new、size1、sha1、ssim、params、library）。

$$\text{Gate}_2: \text{使用者抽查 staging 新檔}（\texttt{files/\{id\}/\{原檔名\}}）\to\text{回「確認」}$$

$$\text{Finalize}: \texttt{media\_compress.py finalize --staging DIR --trash DIR [--eagle-closed]}：\;\forall e：\text{核對 size／mtime／sha256}（\text{變了}\to\texttt{skipped\_changed}）\to\text{備份 json}\to\text{原檔}\to\texttt{trash/\{id\}/orig/}\to\text{新檔 rename 回原路徑}\to\text{還原原 mtime}\to\text{Eagle json 同步}$$

$$\text{LibraryLaw}（\text{D3 修正}）=\begin{cases}\text{Eagle} & \text{Eagle 必須未執行；staging＋trash 在庫外；更新 item }\texttt{metadata.json}\text{ 的 size／width／height／duration、}\texttt{lastModified}=\text{now}\text{ 並同步根 }\texttt{mtime.json}\text{（原本沒有該 id 不新增）；}\texttt{mtime／tags／folders／annotation／palettes／原 \_thumbnail.png}\text{ 不動；寫 json 前原檔備份入 trash；重開 App 後可選 }\texttt{refresh-thumbnails}\text{（Web API }\texttt{POST /api/item/refreshThumbnail}\text{，從紀錄讀 item id）} \\ \text{Excire} & \text{只換檔（路徑與檔名不變）、不碰 backend.db／exfoto；finalize 後印出資料夾清單，請在 Excire 對這些資料夾 Build Preview(s)（Synchronize 抓不到同名換檔）}\end{cases}$$

$$\text{Rollback}: \texttt{media\_compress.py rollback --staging DIR --trash DIR}\to\text{壓縮檔退回 staging、原檔與 Eagle json 逐 byte 還原（含 mtime）}；\;\text{Purge}: \texttt{purge-trash --yes}\text{ 才永久刪原檔（不可逆）}$$

$$\text{Resume}: \text{apply 殘留 }\texttt{.mc-partial}\text{ 自動清；已 staged／已丟棄／已 finalize 者略過；finalize 依檔案系統現況判斷中斷點接續（原檔已入 trash 但新檔未就位等窗口皆可續）}$$
