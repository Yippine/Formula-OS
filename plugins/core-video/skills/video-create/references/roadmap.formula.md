---
title: "video-create roadmap（skill-update 迭代前先讀）"
domain: work
tags: [video-create, roadmap]
status: published
created: 2026-10-16
---

# video-create Roadmap

$$\text{v1（261016）} = \text{explainer}\{16{:}9\} \oplus \text{hype}\{9{:}16\} \oplus \text{FOS-SP}(\texttt{fos-motion.js}) \oplus \text{HF}@0.8.162(\text{frame-source，無 GSAP}) \oplus \text{QG0/2/3/4/5/6/7/8} \oplus \text{揭露表}$$

## 已驗證事實

| 項 | 結果 |
|---|---|
| 無 GSAP 時鐘 | `data-no-timeline`＋`window.__hyperframes.registerFrameSource({element, ready, render})`；HF runtime 每格呼叫 `render(t)`；`check` lint 0 error |
| 全片含音訊 | FormulaOS 28.5s／855 格＋AAC 48k：HF 16.3s（軟體 GPU、自動 worker）；畫面與原 render.py 一致（PSNR 29–40 dB，差異為顆粒與編碼） |
| 多 worker 決定論 | 自動 worker vs 單 worker：逐格最大差約 6/255（編碼雜訊）；內容一致 |
| 直式＋圖片素材 | 真人直式樣片 9:16 17.5s：HF 20.5s，畫面一致 |
| HF 不做響度正規化 | 成片 I＝來源 wav I（-20.1 LUFS）→ 響度由 video-soundtrack mix 負責 |
| HF check 盲區 | 對比／溢出／遮擋只看 DOM；canvas 文字看不到 → 文字層優先 DOM |
| 已知小差 | HF 輸出幀數＝ceil（17.503s → 526 格，17.533s）；KaTeX MathML 隱藏層造成 layout 誤報（qa.py 已濾） |
| 字型 | Google Fonts 會被 HF 內嵌快取（`~/.cache/hyperframes/fonts`）；CDN 字型相對路徑（KaTeX）會 404 → adapt.py 本機 vendor |

## v1 未做／下一步

| 優先 | 項 | 說明 |
|---|---|---|
| P1 | 本機 TTS 口白（`--voice local`） | CosyVoice3／BreezyVoice 安裝與 WSL CUDA 實測（i11）；VoiceIdentityLaw：本人聲音複製限本人授權本人、只用於本人頻道、勾「變造或合成」，禁他人錄音當參考音；ClockLaw voice 分支、video-subtitle `--from-timeline` |
| ✅ | 逐幀臉部自動檢查（C2 完成） | `faces.py`＝YOLOX-S 人物框（Apache-2.0）× YuNet 臉（MIT），轉場／場景起點 ±0.5s 逐幀＋其餘 4fps；qa.py 帳上有 identifiable_person 自動跑，F1 warn，命中幀交 QG7 判定。實測真人直式樣片 v2：286 幀有人 → 1 幀誤報（淡入低對比側臉）；人工遮臉 33 幀抓到 25（漏的 8 幀為遮臉後幾乎無身體的特寫）。人像分割 u2net_human_seg 會把警示膠帶當人體，不用 |
| P1 | 低解析素材放大 | 真人樣片開場特寫放大 2.4 倍偏糊、片尾去背顆粒粗 → 接 video-upscale 或重做去背 |
| P2 | 拉丁字形回退 | Noto Sans TC 內的英數字形即 Noto Sans（V1 禁用清單）→ 中英混排時另配拉丁字型 |
| P2 | 說明片中段節奏 | FOS v2 13–34s 偏平（QG7 可選）；可補「完成態極慢推近」範本 |
| P1 | StyleSeed＋style-history 防重複 | v1 只寫 seed；跨片 Jaccard 防重複待 ≥5 支片 |
| P1 | 黃金樣片 PSNR 回歸 | HF 升版前跑；樣片＝FOS v2、真人直式樣片 v2 |
| P2 | slideshow-risk 自動指標 | 目前歸 QG7 人審 |
| P2 | V4 版面姿態自動分類 | 目前靠 `M.scene({layout})` 自報＋QG7 |
| P2 | burn 字幕層（SRT→DOM 層） | 口白上線後 |
| P2 | 字型本機 vendoring（LG9 全離線） | 現依賴 Google Fonts 連網 |
| v2 | picturebook（繪本動畫，原 story）片種 | 需本機生圖角色一致（Qwen-Image 等 class B 模型） |
| P1 | cinematic（電影短片）孵化 → active | i20：補 bible／shots 欄位、video-clip 批次＋take；樣片過 G-Read＋QG7 |
| P1 | lyric-mv（歌詞 MV）孵化 → active | i19：字級歌詞對齊、`beats.py` 分軌升級、`fos-motion.js` lyrics API、一幕一檔；黃金樣片重作 pdoom 前 60s |
| P2 | lecture／talk（講述驅動長片） | 依賴本機口白＋burn 字幕層 |
| v2 | ACE-Step 生成配樂 | 裁決＝曲庫優先，之後補 |
| v2 | WebGL／3D 場景 | 需 GPU 權限（GPUEscalate） |
