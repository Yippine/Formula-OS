---
title: "影片生圖風格模板（S1／S2 場景 × C1 角色）"
domain: work
tags: [image-create, style-template, video, prompt]
status: published
persona: fos
created: 2026-11-14
source: ".ai-core/tasks/260101-demo-245d0a/references/production-bible-v5.md §7.3（使用者 261114 原話：賽博龐克、日系暖木；軍人、忍者、工裝、運動、嘻哈）"
---

# 影片生圖風格模板（3 份；先定方向，慢慢迭代）

> 用在：自媒體影片的場景、人物、隱喻圖（取代幾何圖形人物，R8）。引擎：本機 ComfyUI `zimage.api.json`（t2i）／Qwen-Image-Edit-2511（多圖參考）。選擇規則：故事片先選場景模板、再選角色模板；**一片只用一組，系列內固定**（同系列 seed 系列也固定）。

| 模板 | 用在 | prompt 骨架（英文，接在主體描述之後） | 負面補充 |
|---|---|---|---|
| **S1 場景：賽博龐克** | AI 大腦故事、教學片隱喻圖 | `neon city at night, rain-wet streets, holographic UI, cyan and magenta rim light, volumetric fog, cinematic wide shot, high contrast, anamorphic lens flare, 35mm film still` | `daytime, flat lighting, cartoon, text, watermark` |
| **S2 場景：日系暖木** | 心靈片、生活記事（夜間版：`warm lantern light at night, wet stone courtyard`） | `warm wood interior, soft morning light, film grain, calm, shallow depth of field, muted earth tones, quiet atmosphere` | `neon, harsh light, clutter, text, watermark` |
| **C1 角色穿搭**（v6 起 SSOT 移到 `image-character-template`；本列只留摘要） | 本人 T4、故事片主角 | 依片選一：`utility vest, cargo pants, tactical straps`（工裝／軍裝）｜`ninja-inspired techwear, dark layered fabric`（忍者）｜`basketball jersey`／`football kit`／`baseball uniform`（運動）｜`oversized hoodie, baggy pants, baseball cap`（美式嘻哈）；髮型一律 `textured fringe, spiky front`（前刺） | `long hair, buzz cut, shorts with long white socks, tank top` |

## 寫法規則

1. **主體在前、模板在後**：`{誰／什麼} {在做什麼}, {構圖}` ＋ 模板骨架；字不靠生圖（字卡交 FOS-SP）。
2. **能量感與沉浸感**（v5 片 16）：每張加一個光源動機（招牌、燈籠、螢幕光）與一個尺度提示（整座城、遠方塔、群眾剪影）；人物用可量測特徵＋否定句固定（cinematic.md「角色一致性」）。
3. **英雄鏡**：每片最多 1 個用 WAN 2.2 i2v 動起來（≤ 3 秒）；其餘 2.5D 視差（`video-create/scripts/depth_layers.py`）。
4. **本人臉**不從這裡生：走 `image-create/references/t4-self-portrait.md`（T4 修圖），C1 只當穿搭描述拼進 T4 prompt。
5. 迭代：同一模板被使用者否決 ≥ 3 次 → 改本檔骨架（DriftLaw），不在單片 prompt 裡硬改。

$$\delta(\text{style-templates})=\text{場景}\in\{S1,S2\}\times\text{角色}\;C1\to\text{一片一組、系列固定}\to\text{主體}\oplus\text{骨架}\oplus\text{光源動機}\oplus\text{尺度}$$
