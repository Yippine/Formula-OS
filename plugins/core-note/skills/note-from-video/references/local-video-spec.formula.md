---
title: "note-from-video LocalVideo 規格（本機影片 → videos md 主檔）"
skill: note-from-video
created: 2026-11-05
iteration: eternal
---

# LocalVideo 規格

$$\text{LocalVideo} = D_0\,\text{SubTrack} \to D_2\,\text{OcrProbe} \xrightarrow{burned} D_2\,\text{OcrSubs} \to D_1\,\text{Asr} \to D_2\,\text{Keyframes} \to D_2\,\text{FrameOcr} \to \text{Refine} \to [D_3\,\text{Vision}]_{\texttt{--vision}} \to \text{Render} \to [\text{Place}]_{\text{Gate}}$$

## 1. 逐字軌來源（TranscriptSourceLaw）

| 情況 | 主軸 | 輔助 | `transcript_source` |
|---|---|---|---|
| 同名外掛字幕 `.srt/.vtt` 或內嵌字幕軌 | 字幕原樣（相鄰重複行折疊，禁全篇去重） | 無（`--asr` 指定才跑） | `subtitle`／`subtitle+asr` |
| 畫面**燒錄字幕**（OcrProbe 判定） | 畫面字幕 OCR（作者原文） | ASR：借句末標點、標〔?語音〕〔僅語音〕 | `ocr+asr` |
| 無字幕 | ASR | — | `asr` |
| 無音軌無字幕 | — | 只有關鍵幀＋〔畫面〕 | `none` |

$$\text{FuseLaw（決定性、零 LLM）}: \forall\,\text{字幕段 } s: \text{ASR 時間窗}[s_0-4,s_1+4]\text{ 內 SequenceMatcher 對齊} \to \begin{cases}\text{後接 ASR 標點} & \to \text{補在字幕段尾（標點來源＝語音辨識，非 AI 生成）} \\ \text{相似度} < 0.6 & \to \text{段尾附〔?語音：ASR 原文〕} \\ \text{1–2 字替換} \wedge \text{OCR 行信心} < 0.98 & \to \text{該字後附〔?語音：X〕（TypoGate：只標不改）}\end{cases}；\;\text{ASR 未被任何字幕對到的連續} \geq 12\text{ 字} \to \text{〔僅語音〕行}$$

$$\text{段落字形}：\text{段落}\to\text{關鍵幀時間點、字幕間隔 > 2 秒、或累積 > 100 字處斷段；每段 `[mm:ss]`（≥ 1 小時 `[hh:mm:ss]`）}；\text{字形}\to\text{全部經 OpenCC `s2tw`（只轉字形，不轉用語）；主檔正文再過 `cjk_typo.py --code`（L7）}$$

## 2. AsrLaw（引擎表；免費開源授權，預設擇優）

| `--asr` | 模型 | i02 實測 CER（冥想／知識體系） | 14 分鐘片耗時（RTX 5080） | 授權 | 何時選 |
|---|---|---|---|---|---|
| `auto`＝`sensevoice`（預設） | FunASR SenseVoiceSmall＋fsmn-vad（≤ 15 秒分段） | **2.6%／2.1%** | **約 11–25 秒** | 程式 MIT；權重 FunASR Model License | 中文、粵語、中英混用（預設） |
| `paraformer` | Paraformer-zh＋ct-punc | 3.6%／2.9% | 33 秒 | 同上 | SenseVoice 斷句不理想時 |
| `whisper` | faster-whisper large-v3（**關 VAD、關前文條件**） | 3.2%／2.0% | 198 秒 | MIT | 非中文為主、多語 |
| `breeze` | faster-whisper Breeze-ASR-25 | 未測 | 約同 whisper | Apache-2.0 | 台灣華語口音、中英夾雜 |
| `off` | — | — | — | — | 只要畫面／已有字幕 |

$$\text{EngineLaw}：\text{字幕優先 → 本機 ASR 後備，引擎由旗標選、不靜默切換；中文預設 SenseVoiceSmall（實測錯字率最低、最快）}；\text{旗標而非 def 內建}\because\text{引擎選擇屬「依片種臨時調整」的使用者面參數（語言、口音），放旗標；門檻與參數（VAD 15 秒、whisper 關 VAD）屬實作細節，寫死在 `vf_asr.py`}；\text{已知限制：SenseVoice 以 15 秒硬切長段，切點偶有斷詞（「冥想」→「…冥」「想…」）；字幕片不受影響（ASR 只當輔助）}$$

## 3. OCR（D2）

$$\text{OcrProbe}: \text{全片均勻取 } K=\min(40, \text{秒數}) \text{ 幀（分層取樣，非只取開頭）} \to \begin{cases}\text{浮水印} & \text{同位置同文字（含片段）} \geq 50\%\text{ 樣本} \to \text{排除（不寫死頻道名）} \\ \text{燒錄字幕} & \text{置中、畫面下 80\%、由最下行往上串接（行距 < 0.04）的區塊}\;\text{出現} \geq 30\%\text{ 且文字會變} \\ \text{字幕行高} & \text{區塊行高中位數 } line\_h（\text{之後只收 } 0.55\text{–}1.8\,line\_h\text{ 的行：排除網頁截圖小字}）\end{cases}$$

$$\text{OcrSubs}：\text{每秒 1 幀（> 1 小時 0.5 幀）整幀 OCR}\to\text{只取字幕區塊}\to\text{相鄰相似 ≥ 0.85 合併成 `[start,end]` 段}；\text{不裁固定帶}\because\text{同片字幕位置會變動（大字卡與底部字幕混用）}；\text{引擎}=\text{RapidOCR（PP-OCRv5 mobile，CPU）；OCR venv 沿用 note-from-pdf `ocr_setup.sh`}$$

## 4. 關鍵幀（KeyframeLaw）

$$\text{Candidates} = \text{ffmpeg select}(\text{首幀} \cup scene > 0.30 \cup \text{每 10 秒保底}) + \text{showinfo pts} \to \text{Dedup} \to \text{Cap}(\lfloor\text{秒數}/8\rfloor，[10,150]，\text{均勻縮減}) \to \text{FrameOcr} \to \text{Refine}$$

| 站 | 規則 |
|---|---|
| Dedup | 全域 16×16（變動格 > 8%）∪ 局部 192×108 灰階（變動像素 > 2%）；比對**全部**已保留幀；遮字幕帶（帶高 ≤ 0.3 時） |
| 黑／白轉場 | 局部灰階標準差 < 6 → 丟 |
| Refine①字卡 | 去掉字框後非文字像素 < 1% ＝畫面只有旁白字 → 刪（字已在逐字軌） |
| Refine②只差字幕 | 遮掉兩幀字幕框後差異 < 1.5% → 刪後者 |
| 檔名 | `t{mmss}.jpg`（≥ 1 小時 `t{hhmmss}`），1280 寬 JPEG |

## 5. VisionTierLaw（D3 看圖分級；i10 實測）

$$\text{Candidates} = \{f \mid \text{畫面文字行} \geq 3 \vee \text{文字面積} \geq 4\% \vee \text{低信心行} \geq 2\}（\text{圖表／截圖／投影片；純照片與字卡不看}）$$

$$\text{Model} = \begin{cases}\texttt{--vision}\;\text{未給} & \text{off，只報價} \\ \texttt{auto} & |C| \leq 30 \to sonnet；\;|C| > 30 \to haiku \\ \texttt{haiku}\mid\texttt{sonnet} & \text{照指定}\end{cases}；\;\text{報價}=|C|\times 6800\,\text{token}\times\text{單價（Haiku 5.5 \$0.10/\$0.50、Sonnet 5.5 \$2/\$10 每百萬）}$$

$$\text{VisionEvidence}：\text{門檻 30}\because\text{30 張 sonnet ≈ 20 萬 token，Pro 方案單次可承受；超過改 haiku 控制外部安裝者（非 max 方案）的額度消耗}；\text{主檔只收「畫面文字」欄（mirror）；「描述」屬 transform，留在 `S/vision/*.md`}$$

## 6. BundleLaw（版面）

$$\text{Bundle}(DIR, S) = DIR/S.md + DIR/S/\{src/, frames/, subs.json, asr.json, frames\text{-}ocr.json, probe.json, transcript.srt, run.json, vision/\}；\;\text{Place} \to \texttt{videos/\{d\}/references/\{slug\}.md} + \texttt{resources/\{slug\}/}$$

$$\text{BundlePlacement}：\text{收集箱}=\text{`videos/_inbox/{來源}/`（gitignored；本機檔 `local`、知乎 `zhihu` 與文章 `notes/_inbox/zhihu/` 同名）}；\text{原片}\to\text{bundle `src/` 以 hardlink（同檔案系統）或複製取得，原檔不搬不改（C3）}$$

## 7. CacheLaw

| 物件 | 保存處 | 清理 |
|---|---|---|
| 原片 | `videos/{d}/resources/{slug}/src/`（本機，不進 git） | 永久保存；他機依 `source_url` 重抓 |
| md 主檔＋關鍵幀＋JSON | videos 實體（進 git）；收集箱／task 草稿階段不進 git | 永久 |
| 暫存 wav | bundle 內 | run 結束即刪（`--keep-wav` 保留） |
| `~/.cache/ai-core/video-fetch/`（i02 期下載快取） | — | `yt_fetch_video --inbox` 遇到同 id 直接搬入 bundle；`place` 刪同 video_id；`vf_run.py cache-clean [--ttl-days 14] [--apply]` 清已入庫或逾期者（預設乾跑） |
| ASR／OCR 模型權重 | `~/.cache/modelscope`、`~/.cache/huggingface`、`…/ocr/models` | 不自動清（重下載成本高） |

$$\delta(\text{local-video-spec}) = \text{Transcript}(\text{字幕軌}\succ\text{燒錄字幕 OCR}\succ\text{ASR}) + \text{Fuse}(\text{ASR 借標點、〔?語音〕、〔僅語音〕，零 LLM}) + \text{Asr}(\text{SenseVoiceSmall 預設，旗標備選}) + \text{Keyframes}(\text{scene}\cup\text{保底}\to\text{遮字幕去重}\to\text{字卡剔除}) + \text{Vision}(\text{旗標＋報價，auto}\le30\to sonnet) + \text{Bundle}(\text{同主幹}) + \text{Cache}(\text{入庫即清、TTL 14 天})$$
