# image-create ComfyUI template 庫（P3 產出，SSOT）

| template | 用途 | 狀態 | 檢核 |
|---|---|---|---|
| avatar.api.json | 動漫角色/頭像（tag 系） | ✅ validated | 2026-07-07 實跑（i8_r05_p2-first-image.png） |
| zimage.api.json | 手繪／故事／人物／一般插畫預設（Z-Image Turbo，自然語言） | ✅ validated | 2026-11-02 實跑 3 類×3 seed |
| card.api.json | 一般插畫/卡片（tag 系，Illustrious 代打） | ✅ validated | 2026-07-07 實跑 seed 42 |
| deck.api.json | 簡報配圖 v0（固定 style prompt，無文字 Gate） | ✅ validated | 2026-07-07 實跑 seed 42 |
| figure.api.json | 架構圖本機降級（qwen-image） | ⏸ deferred | 模型未下載（~20GB）；figure 主線=Gemini NB Pro，本機降級待需求出現再建 |

- 佔位符 `{POSITIVE_TAGS}/{NEGATIVE_TAGS}/{STYLE_TAGS}/{CONTENT_TAGS}` 由 `scripts/comfyui_generate.py` 代換。
- `_meta` 為文件層說明，POST 時只送 `prompt` 節。
- 拖回 UI 檢視：`workflow.api.json`（每次生成輸出目錄都有一份）拖入 ComfyUI 分頁即還原節點圖（r03 實測 CONFIRMED）。
- deck v1 升級路徑：裝 ComfyUI-IPAdapter-Plus 自訂節點 → IPAdapter Style&Composition 兩路 + Civitai style LoRA 打底（i8_r04 三層疊加設計）。
