---
note_type: formula
tags: [video-reframe, features-json, schema]
---

# features.json 規格（video-reframe 的 FeatureSpec 輸出）

$$\text{features.json} = \{name,\;expr,\;canonical,\;terms[],\;negatives\{\},\;bootstrap\_negative,\;rescue?\}$$

| 欄位 | 語意 |
|---|---|
| `name` | 特徵集目錄名＝各 term slug 以 `_` 並列（≤ 40 字元） |
| `expr` | 人讀式 `flying-bug AND silver-pants`（v1 僅 AND） |
| `canonical` | term slug 排序後清單；同層比對 manifest.features.canonical 以沿用既有目錄 |
| `terms[]` | `{slug, role: subject\|attribute, prompts[]}`；**恰一個 subject**；slug 英文 kebab-case |
| `terms[subject].prompts` | 正類 CLIP 句（主體與屬性合併描述）；attribute 的 prompts 僅供閘 `no-<slug>` 命名／說明，不計分 |
| `negatives{}` | 每組＝一個 CLIP 負類（`robot` / `woman` / `other`…） |
| `bootstrap_negative` | 以哪一組的高信心裁切當負樣本圖庫（預設第一組） |
| `rescue{positive,negative}` | 可選；省略 → rescue 階段略過 |

$$`reframe_analyze.py`\;\text{只讀 }name\text{ 與 term 的 }`slug`/`role`；\;\text{gap 標籤}=`ng.no-<subject>`\;(\text{屬性失敗}=`ng.no-<attribute>`)$$

## AI 步驟（回顯樣板）

$$\text{描述（例「會飛的蟲，穿銀色褲子的男舞者」）}\to\text{一個主體}+\text{若干屬性}\to\text{英文 kebab slug（}`flying-bug`,`silver-pants`\text{）}\to\begin{cases}\text{主體：2–3 句英文 CLIP prompt（外觀＋屬性）}\\\text{每個易混淆對象（機器人、女性、觀眾…）：一組負類 prompts}\end{cases}$$

$$\text{回顯（使用者語言）：特徵式、slug 中文對照、prompts、負類組，問「確認或修改」}\to\text{確認後才可執行 reframe.py}\;\because\;\text{未確認不得執行}$$

## 完整範例（canonical）

```json
{
  "name": "flying-bug_silver-pants",
  "expr": "flying-bug AND silver-pants",
  "canonical": ["flying-bug", "silver-pants"],
  "terms": [
    {"slug": "flying-bug", "role": "subject",
     "prompts": ["a photo of a young man wearing a loose white t-shirt and shiny silver pants",
                 "a photo of a male dancer in a white t-shirt and metallic silver trousers"]},
    {"slug": "silver-pants", "role": "attribute",
     "prompts": ["shiny silver pants", "metallic silver trousers"]}
  ],
  "negatives": {
    "robot": ["a photo of a silver humanoid robot", "a photo of a metallic robot with a helmet head"],
    "woman": ["a photo of a woman in a sparkly silver dress", "a photo of a woman"],
    "other": ["a photo of a man in a suit", "a photo of a man in a black shirt", "a photo of a person sitting in the audience"]
  },
  "bootstrap_negative": "robot",
  "rescue": {"positive": "a young asian man with black hair behind a robot",
             "negative": "a humanoid robot dancing on stage"}
}
```

## v1 不支援（遇到須明說）

SSOT＝SKILL.md Step 1〈v1 範圍〉。
