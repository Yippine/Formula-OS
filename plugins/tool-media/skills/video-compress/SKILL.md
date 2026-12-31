---
persona: fos
name: video-compress
description: "影片壓縮（單檔／批次／Eagle 庫）：SVT-AV1 寫 staging 驗證→finalize 原檔入 trash 換檔→可 rollback；NVENC＝--fast 選配。"
argument-hint: "<apply|finalize|rollback|purge-trash|refresh-thumbnails|status> <檔案或目錄> --staging DIR [--trash DIR] [--crf N] [--fast] [--sample N]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [../image-compress/references/compress-design.formula.md]
related: [image-compress, disk-audit]
type: tool
context-cost: medium
destructive: true
scope: tool
status: approved
---

# Video Compress
## 定義
> **狀態：設計已批准、實作可用**。共用腳本 `../image-compress/scripts/media_compress.py`（同包 tool-media）；設計 SSOT＝`../image-compress/references/compress-design.formula.md`。

$$\text{VideoCompress}(src) = \text{Scan}(\texttt{ffprobe}) \to \text{DryRun} \to \textbf{Gate}_1 \to \text{Apply}(\to\texttt{staging 庫外}) \to \text{Verify} \to \textbf{Gate}_2 \to \text{Finalize}(\text{核對}\to\text{原檔入 trash}\to\text{rename})\;[\to\text{Rollback}]$$
## 規則
### FORBIDDEN
- ❌ 裸 `ffmpeg` 編碼不經 `resgate run`（腳本內建經 resgate，找不到即拒絕；h32 亦擋）
- ❌ 在圖庫內寫壓縮檔；未核對 sha256 就換檔；直接刪原檔（先搬 `--trash`）；Eagle 執行中 finalize／rollback；壓縮 `~/.ai-core/videos` 下已公開成片；重載閘判非 heavy 仍跑正式批次（`--sample N` 樣片例外；`--load-gate off` 僅測試）

$$\delta(\text{video-compress}) = \text{ffprobe Scan} \to \text{Apply(SVT-AV1｜--fast NVENC，經 resgate low)} \to \text{驗片長／串流／全片解碼／3 點 SSIM} \to \text{Gate}_2 \to \text{Finalize(trash＋換檔＋Eagle json)}\;[\to\text{Rollback}]$$
## 架構
scripts：共用 `../image-compress/scripts/media_compress.py`｜tests：`../image-compress/tests/`｜references：`../image-compress/references/compress-design.formula.md`｜跨包：`self-management-contract`（resgate）、`videos-contract`（重載閘 video_render.py），皆走 XpkgLocateLaw
## Steps
$$\text{Scan}: \forall f \to \{codec,\,w{\times}h,\,bitrate,\,dur\}；\;\text{略過}：\text{已是 AV1}\;\vee\;\text{碼率}<1.5\,\text{Mbps}{\cdot}\frac{px}{1920{\times}1080}\;\vee\;\text{多視訊流／封面圖流／資料流（時間碼、遙測）}$$

$$\text{DryRun}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/../image-compress/scripts/media\_estimate.py" \{src\} --vn N --secs 20 ...}（\text{經 }\texttt{resgate run --prio low}）$$

$$\text{Codec} = \begin{cases}\text{預設} & \texttt{libsvtav1 -preset 5 -crf 32 -pix\_fmt yuv420p10le}（\texttt{--crf}\text{／}\texttt{--preset}\text{ 可調；螢幕錄影 crf 可到 36}） \\ \texttt{--fast} & \texttt{av1\_nvenc -preset p6 -cq 32 -b:v 0}（\text{快數倍、檔案約大 20–40\%}）\end{cases}；\;\text{音訊}\;\texttt{-c:a copy}（\text{容器不收的 codec 轉 AAC 160k／webm 轉 Opus}）；\;\text{副檔名／容器不變}，\texttt{-map\_metadata 0}，\text{mp4／mov 加 faststart}$$

$$\text{Apply}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/../image-compress/scripts/media\_compress.py" apply \{src\} --staging DIR}；\;\text{ffmpeg 一律 }\texttt{resgate run --class ffmpeg --mem 4G --cpu 8 --prio low}$$
- 重載閘：開工前 `video_render.py profile`，非 heavy → exit 4（`--sample N` 例外）；統一排程卡落地後只換 `load_gate_ok()` 內呼叫目標。
- 驗證（任一不過 → 判 fail 刪新檔）：ffprobe 片長差 ≤0.5 s、視訊／音訊／字幕流數相等、輸出為 AV1、視覺解析度相等（含旋轉）、`ffmpeg -xerror` 全片解碼零錯誤、15%／50%／85% 三點各 1 s 的 SSIM 取最小 ≥0.95（`--ssim-min`）。
- 新檔 ≥ 原檔 0.9 → 丟棄記 `not_smaller`；紀錄 `compress-log.ndjson`（同 image-compress）。

$$\text{Gate}_2 / \text{Finalize} / \text{Rollback} / \text{Purge}: \equiv\;\text{image-compress}；\;\text{Eagle 影片 item：更新 size、duration（新片長）、lastModified＋mtime.json；}\texttt{resolutionWidth/Height}\text{ 與縮圖不動}；\;\text{AV1 播放相容性須在 Eagle 實機抽樣確認（官方稱支援，舊版縮圖行為未驗證）}$$
