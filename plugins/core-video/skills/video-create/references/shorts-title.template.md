---
persona: fos
---

# Shorts 片尾大標模板（shorts title template）

> 範圍：procedural／cinematic 短片的片尾雙語片名。新片走骨架 `scripts/new.py` 內建片名（`TITLE_EN`＋`TITLE_TINT`）；已出片要改大標走 `scripts/title_v3.py <片目錄> '<cfg json>'`（攔截頁面畫片名的 2D 畫布＋改著色器上色段）。每部片一筆設定，設定檔放影片庫（例 `videos/experiment/titles/title_v3_cfg.json`），不放 `tmp/`（7 天 GC）。

$$\text{ShortsTitleLaw}: \text{片名}=\underbrace{\text{英文主標}}_{\text{上・大}}\oplus\underbrace{\text{中文}}_{\text{下・約一半}}\;\wedge\;\text{兩行同一水平中心（量實寬含字距、不含尾端字距）}\;\wedge\;\text{字色}\in\text{收尾鏡主光色族}\;\wedge\;\neg\text{純白平塗}\;\wedge\;\neg\text{HDR 過曝光暈}$$

## 版面

| 欄 | 規則 |
|---|---|
| 行序 | 英文在上（主）、中文在下（約英文字高 0.4–0.5）；可在兩行間加細線 `rule`（與英文同寬） |
| 置中 | 每行各自量寬後以畫布中心為中心；縮放上限只改字級，不改中心 |
| 位置 | 區塊中心 `cx/cy` 避開主體與亮點；遮幅片以遮幅後可視框算 |
| 字體 | 每部片各自挑（襯線＝史詩／古典、細無襯線＝科幻／太空、手寫斜體＝浪漫／祭典）；中文配同氣質的宋／黑／楷 |

## 上色（融入場景，避免「新手隨便貼字」）

| 手法 | 做法 | 參數 |
|---|---|---|
| 主光色 | 字色取收尾鏡主光（夕陽＝琥珀、海底＝青綠、月夜＝冰藍、亮底＝深墨色 ink 模式） | `tint`、`mode light｜ink` |
| 受光漸層 | 字面上亮下暗，像被場景光照到 | `grad`（預設 .32） |
| 上緣受光 | 取字形往上 2% 的差當邊緣亮線 | `edge`（預設 .35） |
| 字後柔壓暗 | 只壓字周圍的模糊範圍，不做整塊黑底 | `dark`（預設 .4＝壓到四成） |
| 光暈 | 字在 HDR 合成時加成會被 bloom 沖白：亮度乘 `gk`（預設 .78）、光暈 `glow` 預設 .1；夜景想要發光感最多 .2 | `gain`、`gk`、`glow` |
| 糊字 | 字形取樣用 `textureLod(...,1.5)` 的頁面中文會糊成團 → `sub` 換成 `texture(...)` | `sub` |

## 驗收

$$\text{TitleQA}: \text{抽片名全亮格（片尾前 1.2 秒）並排}\Rightarrow\text{中英同中心}\wedge\text{色調與畫面同族}\wedge\text{字邊不糊}\wedge\text{亮底可讀}；\;\Delta(\text{重渲})\subseteq\text{片名段}，\text{音量突跳另由 }\texttt{scripts/jump\_tame.py}\text{ 處理}$$
