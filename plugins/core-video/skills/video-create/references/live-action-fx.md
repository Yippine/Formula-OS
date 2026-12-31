---
note_type: formula
tags: [video-create, livefx, 實拍強化, 時間重映射, LAG, 傳承]
source: livefx 實拍強化 v1→v3（qa/final-review-*.md 六輪；來源路徑見 cases LiveFxSource）
---

# livefx：實拍短片強化（去平台片尾＋動態／炸裂特效）

$$\text{LiveFx} = \text{Probe}(\texttt{livefx\_probe.py}) \to \text{Trim} \to \text{Matte}(\text{u2net\_human\_seg}\cup\text{birefnet@炸裂段}) \to \text{Beats}(\text{原片音軌}) \to \text{Compose}(\texttt{work/fx\_render.py}，\text{範例 }\texttt{livefx-example-v3.py}) \circlearrowleft(\text{stills 自審}) \to \text{Render} \to \text{QG5}+\text{QG5-J}(\texttt{livefx\_jank.py}) \to \text{QG7} \to \text{QG8}$$

> 觸發：使用者給**實拍影片**（平台下載的成片、手機錄影）要「去片尾／加特效／更動態」。HTML comp／HyperFrames 不適用（逐幀實拍合成），改以 Python＋OpenCV 逐幀合成，`render.manifest.json` 的 `engine.name="livefx"`（disclosure 不標降級）、`audio="原片音軌 …"`。

## 1. 流程與檔案

| 步 | 做法 | 產物 |
|---|---|---|
| Probe | `scripts/livefx_probe.py <vd>`：亮度驟降＝平台片尾起點；四角亮元素＝浮水印版位與換位幀 | `work/probe.json`、`work/wm_med.npy` |
| Trim | 取 `keep_frames` 幀；音訊另用 volumedetect 確認片尾後是靜音＋平台音效（13.5s 起 0.9s 靜音再接音效） | — |
| Matte | rembg venv `u2net_human_seg` 全片（405 幀約 45s）；炸裂段另跑 `birefnet-portrait` 取聯集（44 幀約 4.7min） | `work/masks/`、`work/masks_bn/` |
| Beats | `video-soundtrack/scripts/beats.py`（fos-audio venv）分析原片音軌 | `work/beats.json` |
| Compose | 複製範例到 `<vd>/work/fx_render.py`，改逐片常數（SHOTS／AMP／EX／RINGS／浮水印 WL） | `qa/stills-*.jpg` |
| Render | `--jobs 14` 多程序；405 幀 1080×1920 約 50s | `out/<slug>-vN.mp4`（母版 CRF16） |
| QG5 | `qa.py`（無 page.meta 時讀 manifest.spec）＋`livefx_jank.py`（dips≤3 ∧ spikes=0） | `qa/qa-report.json`、`qa/jank.json` |
| 交付 | 母版留實體目錄；給使用者的檔另壓 CRF20＋`-c:a copy`（13.5s：100MB→27MB） | 交付檔 |

## 2. 設計律

$$\text{TimeLaw}: \text{拍錨}(TM[b]=b,\;\forall b\in beats) \wedge \text{速度連續}(\text{punch }1{+}a\to1{-}a \;\|\; \text{ramp }1{-}a\to1{+}a\;\text{交替}) \wedge v\in[0.35,1.65] \wedge \neg\text{倒退} \wedge \neg\text{定格}$$

$$\text{InterpLaw}: \text{分數幀} = \text{單側光流推幀}(\text{取最近原幀沿 DIS 光流移 }\alpha) \;\succ\; \text{雙幀混合}(\Rightarrow\text{半透明第三條腿}) \;\succ\; \text{最近幀}(\Rightarrow\text{重複幀＝LAG})$$

$$\text{CameraLaw}: \text{震動頻率}\le1\,\text{rad/幀} \wedge \text{每拍推鏡}\le2\%\,(\text{2 幀緩入}) \wedge \text{切點回彈}\le4\% \wedge \text{甩鏡}=\text{原位方向模糊 4 幀衰減}(\neg\text{平移出界})$$

$$\text{ExplosiveLaw}: \text{炸裂段}\approx10\text{–}20\%\wedge \text{其餘}=\text{剪輯動態}(\text{多機位＋變速}) \wedge \text{各段手法不同}(\text{懸停＋體積光｜分身｜徑向爆衝｜衝擊幀})$$

$$\text{MatteLaw}: \text{背景壓暗}\Rightarrow\text{人物保護區}(\text{dilate 31＋blur})；\;\text{炸裂段遮罩}=\text{u2net}\cup\text{birefnet}；\;\text{去背破洞}+\text{壓暗}=\text{斷肢}$$

$$\text{WatermarkLaw}: \text{原位 inpaint}(\text{TELEA},\text{形狀遮罩}) \to \text{輸出端固定位置重蓋完整浮水印}(\text{不隨推鏡縮放})；\;\text{未處理}+\text{推鏡}\Rightarrow\text{半截「小」字}$$

## 3. 迭代史（問題 → 修法；下次直接從修法起步）

| 輪 | 問題（來源） | 根因 | 修法 |
|---|---|---|---|
| v1 r1 | 跳躍殘影一團灰綠、蓋到臉（QG7） | 多幀殘影染色疊加，邊緣糊 | 整段移除殘影；要保留須分離姿態、α≤.25、不疊臉 |
| v1 r1 | 推鏡把浮水印切成半截（QG7） | 浮水印烙在原片隨裁切移動 | WatermarkLaw |
| v1 交付 | 回饋：單調 | 只有單機位＋勻速時間，光效只是疊加 | 動態來自**時間與鏡頭**（變速、多機位、半拍連切），不是更多光效 |
| v2 自審 | 甩鏡三重影、反射鏡像萬花筒 | 3 子取樣平均；平移出界 BORDER_REFLECT | 方向卷積模糊；甩鏡不平移出界 |
| v2 自審 | 衝擊幀主角過曝成白、體積光像綠火焰柱 | 雙色調蓋到主角＋曝光脈衝＋bloom 疊加 | 衝擊幀只動背景；體積光強度 ×0.45 |
| v2 r1 | 慢動作第三條腿、手臂斷肢半透明（QG7） | 雙幀光流混合＋壓暗背景 | 先改炸裂段不補幀（→ 引出 LAG），終解為 InterpLaw＋MatteLaw |
| v2 交付 | 回饋：整體性 LAG（抖動停頓） | stutter 倒帶 4 次、定格 17 幀、最快跳 3 幀；震動 2.3rad/幀；每拍瞬推 3.5% | TimeLaw＋CameraLaw；jank dips 7→2、spikes 8→0 |
| v3 | 使用者驗收 PASS | — | 本文件範例即 v3 |

## 4. 其他實務

- **響度**：原聲約 -11 LUFS／TP -0.4（A2 fail）時（下列參數依此調出，實得 -14.0 LUFS／TP -2.6），`loudnorm linear` 在 AAC 重編後 TP 反升 → 改**從原片音軌**取 `volume=-3dB,alimiter=limit=0.70:level=false` ＋尾端 60ms 淡出，並 `-t` 截齊（∵ AAC padding 會讓片長變長）。
- **畫質**：SeedVR2 全片 20–40 分鐘，依既有裁決（得不償失）略過；裁切倍率 ≤1.45 ＋ z>1.18 時 unsharp。
- **F1 臉部**：甩鏡首 1–2 幀必報 warn（模糊），舉拳過臉屬編舞；QG7 逐一判真偽即可，不改編排。
$$\text{VdResolve}: \text{腳本傳入 vd 一律 }`.resolve()`；\because\text{相對路徑 }`..`\text{ 傳 vd 時 }`VD.name`\text{ 變 }`..`\text{，輸出成 }`...mp4`$$
- **QG7 循環有效**：獨立終檢抓得到撰寫者自審漏看的（殘影、浮水印、斷肢）；但「單調」「LAG」這兩個整體觀感只有使用者看片才抓到 → 交付時明確請使用者看動態觀感，不只看單格。
