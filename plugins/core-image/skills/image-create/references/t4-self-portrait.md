---
title: "T4 本人照直接編輯（修圖、穿搭、臉＋姿勢合成、首尾幀）"
domain: work
tags: [image-create, t4, self-portrait, qwen-image-edit, wan]
status: published
persona: fos
created: 2026-11-14
source: ".ai-core/tasks/260101-demo-245d0a/references/production-bible-v4.md §八 T4 九步；production-bible-v5.md §7.2（G11 收編）"
---

# T4 本人照直接編輯

> 只用使用者本人照片（本人授權本人，consent 記原話）；不裸露；**禁 insightface 系**（授權非商用）。模型：Qwen-Image-Edit-2511 GGUF Q4_K_M＋Lightning 8 步（Apache-2.0）、Wan2.2 I2V A14B Q5 GGUF＋lightx2v 4 步（Apache-2.0）。需要本機 ComfyUI（環境 Gate 見 SKILL.md；`COMFYUI_DIR`）。

## 腳本（`scripts/`）

| 腳本 | 用法 |
|---|---|
| `t4_qedit.py` | `python3 t4_qedit.py jobs.json outdir`；jobs＝`[{name, images:[≤3 張], prompt, neg?, w, h, latent:"encode0"|"empty", seed, steps:8|4}]`；輸出 `{name}.png`＋`timing.json`（耗時、VRAM 峰值）；已存在跳過（`force` 重跑）；露肩／背心 prompt 自動補 BodyGuard |
| `t4_wan_flf.py` | `python3 t4_wan_flf.py A.png B.png outdir "<動作描述, static camera>" [--frames 33 --seed 7]`；33 幀＝2.06 s @16 fps |

## 九步（摘要；細節與實測見製作聖經 v4 §八）

1. **選片**：臉參考＝正臉清楚、無眼鏡近照；身材參考＝全身照；原檔只讀，裁成約 1 MP 到片子私有目錄。選片表在使用者層 `.ai-core/tasks/260101-demo-d80d87/references/i02-selfie-picks.md`。
2. **修圖（a 版）**：`latent:"encode0"`、寬高同輸入；prompt「Keep the man exactly the same person: same face shape, same monolid eyes, … Only: 〈修膚／柔光／換背景〉. Photorealistic, natural skin texture, not plastic.」；保留髮色寫 `same dark brown hair color`。
3. **穿搭（b 版）**：`latent:"empty"`、768×1360、images＝[臉近照]；prompt 開頭固定「The same man from image 1, keep his identity exactly: …」；穿搭拼 `styles-contract/references/style-templates.md` C1；寫 `fully clothed`。
4. **全身**：images＝[臉近照, 全身照]（image1 必為臉近照）；寫 `slender, not muscular`；禁 `smouldering`、`model`、`toned`。臉漂移換 seed，不用同模型「換回本人臉」。
5. **臉＋姿勢合成（v5 §7.2 新增）**：images＝[姿勢照, 正臉照]——image1＝姿勢（保留構圖與手勢）、image2＝臉；prompt「Keep the pose, framing and outfit of image 1. Replace the face with the man from image 2, keep his identity exactly: same face shape, same monolid eyes, same eyebrows, same nose and lips.」；手指方向放 UU（卡通版，不放商品坐墊原貌）。過評估閘後再做步驟 2 修臉；3 次不過退回「只修正臉照」。
6. **關鍵幀 A／B → 首尾幀**：B＝A 當 image1、臉近照當 image2，只改姿勢；兩張 fit 成 480×832 → `t4_wan_flf.py`。手經過臉的 1–2 幀會糊，剪輯避開。
7. **入帳**：`origin=gen`、`gen.model=qwen-image-edit-2511-q4km+lightning8`（影片段 `wan2.2-i2v-a14b-q5+lightx2v4`）、`license_id=apache-2.0`、consent＝本人授權原話、flags `self_authorized,identifiable_person`；一片一張（LG14）。
8. **評估閘**：與臉近照並排，一眼認得是本人；無塑膠臉、手指、牙齒偽影；全身不可明顯比參考照壯；任一不過換 seed，3 次不過退回直用自拍。印樣 `qa/t4-eval.jpg` 交使用者看。

## 用在影片

- 講解片：小圓框（1080p 直徑 180–220 px），左右看畫面哪邊空；UU 頭像在圓框旁或照片裡被手指著（同框）。
- 造型短片：全幅 9:16、臉先入鏡；造型依 C1（工裝、軍裝忍者、運動嘻哈，前刺髮型）。

$$\delta(\text{t4})=\text{本人照}\to\text{qedit}(\text{修圖}\mid\text{穿搭}\mid\text{全身}\mid\text{臉＋姿勢})\to\text{評估閘}_{\leq3}\to[\text{wan\_flf 首尾幀}]\to\text{入帳}(self\_authorized)$$
