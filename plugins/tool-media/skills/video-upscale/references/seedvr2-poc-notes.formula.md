---
note_type: formula
tags: [video-upscale, SeedVR2, PoC, resource-law]
---

# SeedVR2 PoC 要點

$$\text{結論} = \text{r1「不可行」判定}\;\xrightarrow{\text{r2 翻案}}\;\text{根因 = 輸入已被放大；改餵原解析度裁切 → smoke 與 gate}_1\text{ 三段皆成功}$$

## 環境
$$\text{Env}=\{venv\to\text{獨立（不動 fbcrop）},\;torch\;2.11.0{+}cu128\to\text{RTX 5080 sm\_120 正確辨識},\;sageattention\;1.0.6\to\text{採 sdpa}\}$$
venv `~/.venvs/seedvr2`；Repo ComfyUI-SeedVR2_VideoUpscaler 驗證 commit `4490bd1f`；權重 `seedvr2_ema_3b_fp8_e4m3fn.safetensors` ＋ `ema_vae_fp16.safetensors` 首跑自動下載；license＝apache-2.0。

## 已驗證參數（group E）
`--resolution 1080 --batch_size 5 --chunk_size 5 --temporal_overlap 0 --color_correction lab --blocks_to_swap 0 --dit_offload_device none --vae_offload_device cpu --vae_encode_tiled --vae_encode_tile_size 512 --vae_decode_tiled --vae_decode_tile_size 512 --attention_mode sdpa`

| 指標 | 值 |
|---|---|
| 速度 | 約 3.0–3.5 s／幀（smoke 3.0；60 幀段 200–210 s；本 skill smoke 58 幀 170 s） |
| VRAM | 穩態峰值 9.0–9.4 GB（本 skill smoke 總占用 9.6 GB），未觸 12 GB 上限 |
| RAM 可用最低 | 約 6–7 GB |
| 輸出 | 1080×~1924（短邊對齊 1080；join 縮放回 manifest 尺寸） |

## 失敗教訓（勿重蹈）

$$\text{Input}=\text{mp4（原解析度裁切）}\;\because\;\begin{cases}\text{圖片資料夾}\to\text{CLI 逐張重建 runner，越跑越慢並吃光 RAM}\\\text{已放大成片尺寸再二次放大}\to\text{輸出像素 }3.2\times\text{，DiT 搬運＋VAE 解碼疊加 VRAM 尖峰 13–15 GB 穿透看門狗輪詢窗}\end{cases}$$
`blocks_to_swap`／減 tile 不能補救上述根因。

## PoC 目視初判（AI，非驗收）
最糊 ×3.3 段：Real-ESRGAN 與 SeedVR2 皆比 Lanczos 銳利，SeedVR2 略保守；正臉段：Real-ESRGAN 臉部扭曲，SeedVR2 無扭曲但增益小；跳舞段：SeedVR2 較乾淨。`temporal_overlap 0` → 每 5 幀 chunk 邊界可能跳動，未逐幀檢查。

## 全量估算
該片 20 個 shot、1576 幀 ≈ 80–90 分鐘（舊 blur 門檻 upscale ≥ 2.0 之集合）；需分批＋看門狗。
