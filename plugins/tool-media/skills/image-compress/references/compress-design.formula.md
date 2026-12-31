---
persona: fos
title: "圖片／影片壓縮設計（image-compress＋video-compress 共用）"
status: approved
created: 2026-11-28
---

# 壓縮設計（已批准；實作＝scripts/media_compress.py）

## 一、選型結論（開源、壓得最多且品質保留最好）

$$\text{FormatLaw}: \text{放回圖庫的檔}\Rightarrow\text{副檔名不變}（\text{後綴去掉就變回原檔名，Eagle／Excire 免重新匯入}）；\;\text{換格式（JXL／AVIF）}\Rightarrow\text{只用於「庫外封存」}$$

| 類型 | 採用（預設） | 為什麼 | 不選的與原因 |
|---|---|---|---|
| JPEG 照片 | **jpegli**（Google libjxl 附帶的 JPEG 編碼器）q≈85–90，保 EXIF／ICC | 同畫質比傳統 libjpeg 小約 25–35%，輸出仍是標準 JPEG，任何軟體都能開 | JPEG XL：無損轉碼可再省約 20% 且可逆，但 Excire 未見支援、Eagle 要外掛 → 只適合封存；AVIF：同上且不可逆 |
| PNG 截圖／教材 | **oxipng** 無損（先）→ 可選 **pngquant** 有損 256 色 | 無損零風險；截圖類 pngquant 常再省 50–70% 且肉眼難辨 | 轉 JPEG／WebP：副檔名會變 |
| 影片（螢幕錄影、教程） | **SVT-AV1**（ffmpeg libsvtav1）preset 5、CRF 30–36、10-bit | 開源編碼器中壓縮效率最好、速度可接受；Eagle（Chromium 核心）與 Windows 都能播 AV1；容器 .mp4／.mkv 不變 | x265：相容性備案，同畫質約大 20–30%；AV1 NVENC（RTX 5080）：快很多但約大 20–40%，當 `--fast` |
| 超高像素照片（如小米 1.08 億像素） | **縮到長邊 6016（約 2700 萬像素）＋jpegli q90** | 實測：同解析度重壓只省 20%，縮到 6016 省 69%（SSIM 0.98–0.99）；該感光元件真實細節約 2500–2700 萬像素 | 縮到 4000（1200 萬）：省 85% 但會損細節 |
| 高碼率螢幕錄影（≥3 Mbps） | **AV1 NVENC**（RTX 5080）cq 32 | 實測與 SVT-AV1 一樣壓到原本 5% 以下，快約 4 倍 | 低碼率片用 NVENC 反而只省 30–50%，那些仍走 SVT-AV1 |

> 品質判準：抽樣算 SSIM（1＝完全相同；≥0.98 一般肉眼看不出），並在 dry-run 輸出前後對照圖給你看，不只看數字。

## 二、流程與兩道使用者閘

$$\text{dry-run（只估算，原檔不動）}\to\textbf{閘 1：批參數}\to\text{apply：壓縮檔寫庫外 staging＋驗證}\to\textbf{閘 2：抽查}\to\text{finalize：核對原檔→原檔入 trash→新檔 rename 回原路徑（保留原 mtime）}\to\text{purge-trash}$$
$$\text{Safety}=\begin{cases}\text{原檔被改} & \to \text{finalize 比對 size／mtime／sha256，變了略過} \\ \text{沒變小} & \to \text{圖 }{\ge}0.95\text{、影片 }{\ge}0.9\text{ 丟棄不換} \\ \text{工具壞掉} & \to \text{原檔先進 }\texttt{--trash}\text{，}\texttt{rollback}\text{ 逐 byte 還原} \\ \text{中斷} & \to \text{冪等，依檔案系統現況續跑}\end{cases}$$
$$\text{Verify}=\begin{cases}\text{圖} & \text{解碼、尺寸、EXIF／XMP／ICC 區段逐 byte 相等、方向與拍攝日期、luma SSIM}{\ge}0.97；\;\text{PNG 無損者像素逐點相等} \\ \text{影片} & \text{ffprobe 片長}\pm0.5\,s\text{、串流數、AV1、色彩四欄（range／primaries／transfer／matrix）原樣、全片解碼零錯誤、3 點 SSIM}{\ge}0.95\text{（容}\pm3\text{幀）、playwright chromium 可播（不可用或播不了即 Fail）；HDR 與 .mov／.mkv 僅 }\texttt{--sample-only-ok}\text{ 出樣片}\end{cases}；\;\text{MPF／尾端附加資料（Ultra HDR）、CMYK、APNG、含資料流影片略過}$$
$$\text{紀錄}=`{staging}/compress-log.ndjson`\text{，每事件一行（src、原 size／mtime\_ns／sha256、新檔路徑、size、sha1、ssim、params、library）}；\;\text{資源}=\text{影片 ffmpeg 經 resgate（}`--class ffmpeg --mem 4G --cpu 8 --prio low`\text{）}\oplus\text{圖片單執行緒序列處理}$$
$$\text{LoadGate}: \text{apply 開工前 }\texttt{video\_render.py profile}\to RW\_MODE{\ne}heavy\Rightarrow\text{exit 4 拒絕批次}；\;\texttt{--sample N}\text{ 例外}；\;\text{統一排程卡落地後只換 }\texttt{load\_gate\_ok()}\text{ 的呼叫目標}$$

## 三、圖庫內檔案怎麼動（LibraryLaw，D3 依調研修正）

$$\text{調研結論（}`eagle-review/report.md`\text{）}：\text{Eagle }`metadata.json`\text{ 的 size／width／height／duration／palettes／mtime 與縮圖綁檔案內容}；\;\text{tags／folders／annotation 綁 item id，換檔不斷鏈}；\;\text{根 }`mtime.json`=`{itemId: lastModified}`；\;\text{官方最安全換檔法}=\text{plugin API }`item.replaceFile()`\text{（App 開著）}；\;\text{Excire 不自動偵測同名換檔，}`backend.db`\text{ 用完整路徑，關鍵字可能寫在 JPEG XMP}$$
$$\text{LibraryLaw} = \begin{cases}\text{Eagle（}\texttt{*.library/images/\{ID\}.info/}\text{）} & \to \text{Eagle 未執行（偵測不到時 }\texttt{--eagle-closed}\text{）；staging、trash 皆在庫外；就地換主檔；同步該 item }\texttt{metadata.json}\text{ 的 size／width／height／duration 與 }\texttt{lastModified}\text{，並同步根 }\texttt{mtime.json}\text{；mtime 不動（原 mtime 已保留）；原 }\texttt{\_thumbnail.png}\text{ 保留（畫面視覺相同）；改 json 前原檔備份入 trash；重開 App 後可 }\texttt{refresh-thumbnails} \\ \text{Excire Foto} & \to \text{只換檔，}\texttt{backend.db}\text{／}\texttt{previews.exfoto}\text{／}\texttt{thumbnails.exfoto}\text{ 原封不動；finalize 後列出受影響資料夾，請在 Excire 對照片 Build Preview(s)（保留關鍵字；Synchronize 抓不到同名換檔）；Life 庫 }\texttt{--max-edge 6016}\end{cases}$$
$$\neg\text{「匯出}\to\text{壓縮}\to\text{再匯入」}：\text{再匯入產生新 item ID，標籤、資料夾、註解、評分靠匯出包帶回易漏，且多一份完整副本空間}；\;\text{就地換檔 id 不變，分類資料不動}$$
$$\neg`replaceFile()`：\text{需寫 plugin 且 App 開著逐筆呼叫}；\;\text{本流程以 App 關閉}+\text{同步 json}+\text{可 rollback 達同等結果，並提供 }`refresh-thumbnails`\text{（Web API }`POST /api/item/refreshThumbnail`\text{）讓 Eagle 重開後重算縮圖與色彩分析}；\;`replaceFile()`\text{ 路線留作備案}$$
$$\text{未驗證}=\{\text{Excire 縮到 6016 後臉部與 AI 描述子仍是舊影像算的（官方未寫是否重算）},\;\text{Eagle 上 AV1 播放與影片縮圖待實機抽樣}\}；\;\text{正式批次前先在複製的測試庫跑 10 圖}+5\text{ 影片}$$

## 四、已批准決議

$$\text{D1}：\text{圖片同格式重壓（JPEG}\to\text{jpegli，缺則 mozjpeg；PNG}\to\text{oxipng 無損，pngquant 選配）；影片}\to\text{SVT-AV1，副檔名與容器不變，NVENC 為 }\texttt{--fast}\text{ 選配}；\;\text{D2}：\text{Excire Life 用 }\texttt{--max-edge 6016}；\;\text{D3}：\text{staging}+\text{trash}+\text{Eagle json 同步}+\text{refreshThumbnail}+\text{Excire Build Preview}；\;\text{D4（261130 樣片審）}：\text{Excire Life 預設 A（縮 6016）}，\text{同解析度重壓 B 僅少數勝出、不當預設}；\text{手機遊戲截圖（Clash Royale 庫）}\to\texttt{--lossy-png}\text{ 最小版}；\text{Eagle JPG 預設參數通過}；\text{影片保色彩範圍＋HDR 標記通過，HDR／.mov／.mkv 正式批次待審}$$
$$\text{外部工具 jpegli／oxipng／pngquant}=\text{選配（}`cjpegli`\text{ 等放 PATH、}`~/.local/bin`\text{ 或 }`MEDIA_COMPRESS_BIN_DIR`\text{）}；\;\text{缺工具}\Rightarrow\text{退到 PIL libjpeg／PIL optimize，流程與驗證相同（壓縮率較差，沒變小者自動丟棄）}$$
$$\text{實測}：\text{本機目前無 jpegli，已壓過的 JPEG 以 libjpeg q88 重壓反而變大而被丟棄}\Rightarrow\text{需 jpegli 或 }`--max-edge`\text{ 才有實質節省}$$
