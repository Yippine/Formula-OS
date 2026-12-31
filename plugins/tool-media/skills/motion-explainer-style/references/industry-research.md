---
persona: fos
---

# 業界調研：技術講解片的畫面語法（動態圖解風的依據）

> 目的：把頂尖講解片的做法歸納成可判定的規則，寫進 SKILL.md R2–R6 與 `motion-grammar.formula.md`。標「實證」者有實驗或官方文件支持；標「業界慣例」者是創作者經驗值，只當起手門檻，交給 cases 迭代校準。

## 一、標竿拆解

| 標竿 | 核心手法 | 借什麼 | 不借什麼 |
|---|---|---|---|
| 3Blue1Brown／Manim | 「任何東西都能變成任何東西」：同一物件連續變形（Transform、TransformMatchingParts），配對到的部件變形、沒配到的淡入淡出 | MorphLaw：轉場＝物件變形，同概念全片同一物件（R2） | 純黑底數學美學（本片要更有縱深與溫度） |
| Kurzgesagt | 向量扁平插畫＋2D 動畫，必要時混 3D；旁白決定動畫時間軸；圓角、高彩、場景極少空白 | 旁白即時鐘（clock＝speech）、3D 只在需要時用（R3）、物件語彙一致 | 角色擬人化敘事（本片是技術概念） |
| Fireship | 高節奏、梗圖、程式碼片段快速切 | 節拍密度（R4 的 4 s 上限）、程式碼／終端機畫面 | 大量硬切與梗圖（違 MorphLaw，觀眾累） |
| Apple keynote | 產品在空間裡被運鏡展示：拆解、爆炸圖、繞行、推近細節；大數字獨佔全畫面 | 語意運鏡（orbit 展示立體、push 聚焦）、數字獨佔一鏡（R5） | 實拍產品光影 |
| Vox explainers | 文件、截圖、地圖在 2.5D 空間裡被推近、標註、高亮 | 2.5D 縱深＋標註層（R3）、截圖框選證據 | 新聞拼貼質感 |
| Prezi／無限畫布 | 全部內容在一張大畫布上，鏡頭縮放旅行 | WorldMapLaw：全片一張世界（R2）＋收尾拉遠全貌 | 過度旋轉縮放（暈） |
| Motion Canvas／Remotion | 程式驅動動畫：Motion Canvas 以 generator 與 tween 編排、專為講解向量動畫；Remotion 以 React 宣告式、適合資料驅動批量 | 驗證本引擎路線（fos-sp：HTML t→畫面純函數）正確；不換引擎 | 授權（Remotion 公司使用需授權）、換引擎成本 |

## 二、實證原則（Mayer 多媒體學習）

| 原則 | 內容 | 落在哪 |
|---|---|---|
| Coherence（實證） | 刪掉無關素材學得更好（Mayer 回顧 18／19 實驗正向） | R3 一鏡一概念、其餘壓暗；R7 無意義特效列 FORBIDDEN |
| Signaling（實證） | 標出重點學得更好（26／28 正向） | 主角物件、高亮、引線標註 |
| Temporal contiguity（實證） | 字與對應圖同時出現學得更好（8／8 正向） | R4 名詞念出 ±0.3 s 長出 |
| Segmenting | 分段、控制步調 | 世界地圖一段一區；鏡長 3–15 s |
| Redundancy | 旁白＋同字全文上畫面效果較差（8／12 正向，較弱） | 字只留標籤 ≤ 7 詞；字幕另有專區 |

## 三、注意力與節奏（業界慣例，非實證）

- 「每 N 秒一次視覺變化」各家說法不一（5–7 s、10–20 s、30–45 s），沒有對照實驗；YouTube 也沒有官方 pattern-interrupt 指標。最常見的流失點是「長時間畫面沒變化」。
- 本風格目標觀眾是「完全不懂、非常好動」，取最嚴的一端：事件間隔 ≤ 4 s（> 6 s FAIL），但事件要承載概念（點亮、變形、數字跳出、焦點移動），無意義閃動湊數不算——過度剪輯會變噪音。門檻交給 cases 依審片回饋校準。

## 四、可讀性與動態底線

| 項 | 依據 | 落在哪 |
|---|---|---|
| 字幕每行 ≤ 42 字元、最多 2 行、偏好 1 行 | Netflix Timed Text Style Guide（拉丁語系） | 既有 BilingualLayoutLaw SingleLineLaw 已更嚴（實測像素） |
| 閱讀速度：成人約 17 字元／秒（Netflix 各語系指南） | 標籤停留 ≥ 詞數／3 + 0.5 s | R6 |
| 緩動：進場減速、離場加速、不對稱更自然；長時長＋強調緩動＝風格化 | Material Design motion | 引擎 compose-guide §3 已規範；本風格另把 bounce／elastic 列入 FORBIDDEN |
| 閃爍 ≤ 3 Hz、文字對比 ≥ 4.5 : 1 | WCAG 2.x（2.3.1、1.4.3） | R6、M16 |

## 五、策略樹（怎麼讓好動觀眾一看就入神又記得住）

```
目標：一看安靜、入神、隨便看都記得
├─ A 加特效密度（滿片粒子、閃光、快剪）
│   └─ ✗ 短期抓眼、長期噪音；違 coherence；記不住在講什麼
├─ B 投影片＋動畫轉場（每頁一圖，頁間花式轉場）
│   └─ ✗ 現行多數講解片做法；每頁獨立，瞄一眼無法定位
├─ C 連續變形（3B1B 式物件恆存）
│   └─ ✓ 觀眾追同一物件，不迷路；但缺「全片在哪」的定位
├─ D 無限畫布世界地圖（空間＝結構）
│   └─ ✓ 位置記憶（記憶宮殿），隨機瞄也能定位；但單用易流於運鏡炫技
└─ ★ 採用：C × D ＋ 節拍閘 ＋ 每段一 WOW
    ├─ 空間連續（世界地圖）× 物件連續（變形接力）＝雙重定位
    ├─ 4 秒節拍＋名詞同步＝好動者的注意力不掉
    ├─ WOW 稀有化（每段一次＋靜拍）＝震撼且不疲乏
    └─ 收尾拉遠全圖亮錨＝免旁白的回顧，「完全記得起來」
```

突破點：一般講解片只解「這一鏡好不好懂」，本風格多解一層「全片在觀眾腦中長什麼樣」——世界地圖本身就是知識結構圖，看完腦中留下的是一張地圖，而不是一串投影片。

## 出處

- 3Blue1Brown, How I animate 3Blue1Brown（Manim demo with Ben Sparks）：https://www.3blue1brown.com/lessons/manim-demo/
- ManimCommunity/manim（README，transformations 為原始動機）：https://github.com/ManimCommunity/manim
- Kurzgesagt, Our video process：https://kurzgesagt.org/youtube/
- Mayer, Research-based principles for designing multimedia instruction（UNH 存檔 PDF）：https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf
- Cambridge Handbook of Multimedia Learning, Principles for reducing extraneous processing：https://cambridge.org/core/books/cambridge-handbook-of-multimedia-learning/principles-for-reducing-extraneous-processing-in-multimedia-learning/F29A19FCD34C542806F736E0661C05F5
- Netflix Timed Text Style Guide: General Requirements：https://backlothelp.netflix.com/hc/en-us/articles/215758617
- Netflix Timed Text Style Guide: Subtitle Timing Guidelines：https://backlothelp.netflix.com/hc/en-us/articles/360051554394-Timed-Text-Style-Guide-Subtitle-Timing-Guidelines
- Material Design, Duration & easing：https://m1.material.io/motion/duration-easing.html
- Remotion, Comparison with Motion Canvas：https://www.remotion.dev/docs/compare/motion-canvas
- AIR Media-Tech, What is retention editing：https://air.io/en/youtube-glossary/what-is-retention-editing
