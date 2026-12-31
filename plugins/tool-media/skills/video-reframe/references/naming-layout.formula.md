---
note_type: formula
tags: [video-reframe, naming, layout]
---

# 命名律與輸出版面（SSOT）

$$\texttt{-}=\text{一個名稱內連接單字},\qquad \texttt{\_}=\text{並列多個名稱},\qquad \texttt{.}=\text{主名稱加限定詞（分層／衍生）}$$

```
<stem>/                                  ← 原片同名
  <nnn>-<feature-set>.v<K>/              ← nnn 每個特徵集一個，重跑沿用編號；K＝版本，最大號＝最新
    ok.mp4  sr.mp4  ng.<reason>.mp4      ← 分類輸出（燒字標籤）
    review.mp4                           ← 全鏡頭審片（ok+sr+ng，燒字）
    manifest.json                        ← SSOT：features、門檻、逐段分類、覆寫、render 資訊
    final.mp4                            ← video-assemble 產出
    sr.enhanced.mp4                      ← video-upscale 產出
    highlights/  highlights.rejected/  highlights.json  highlights.contact.jpg   ← video-highlights 產出
    _data/plan.npz                       ← 裁切計畫（assemble／highlights 由此重算）
  <nnn>-<feature-set>.v1/ … .v<K-1>/     ← 舊版＝同層兄弟（內容與名稱都不動），無 _vK 子目錄
  .work/<feature-set>/                   ← detect 中介（隱藏）
```

$$`_`\text{前綴}=\text{內部但可見（Windows 仍顯示 }`.`\text{ 開頭）；}`_data/`\text{僅放 `plan.npz`（upscale 另在 }`_data/upscale/`\text{）}$$
$$\text{同集唯一}:\;\text{比對 `manifest.features.canonical`（同層），順序不同不生第二個目錄；}`<nnn>-<fs>.vK`\text{ 同屬一個 nnn}$$
$$\text{ng 檔}=`ng.<reason>.mp4`，reason=\text{閘名 kebab（}`no-silver-pants`、`out-of-frame`、`whip-pan`、`motion-blur`、`out-of-focus`、`low-res`、`too-short`\text{；人工 }`manual`／`crowded`／`other`\text{）；JSON tag 同規則 }`ng:whip-pan`$$
$$\text{版本律}:\;\text{每個輸出目錄皆帶 }`.vK`\text{（無無版號目錄），看最大 K；輸入有變或 `--force`}\to\text{新開 }`.v(K+1)`\text{（舊版不改名不寫入）；輸入沒變}\to\text{跳過；最新版未完成（無 manifest.json、無 mp4）}\to\text{沿用該號；舊式無版號目錄重跑}\to\text{自動改為下一個 }`.vK`$$
$$\text{下游（assemble/highlights/upscale）}\to\text{寫入指定版目錄內，不另開版號（版號只跟 render 走）；預設值不入名（}`highlights/`\text{預設取 ok、不寫 `.ok`；偏離預設才加限定詞如 }`highlights.ok+sr`\text{）}$$
$$\text{檔名／目錄名禁用 }`& | ( ) :`\;\because\;\text{Windows／shell 不相容；JSON tag }`ng:<reason>`\text{、檔名 }`ng.<reason>.mp4`\text{；含括號特徵式}\to\text{請使用者另取短名，完整條件記 manifest}$$
$$\text{父層須保留原片 }`<stem>/`\;\because\;\text{assemble/highlights/upscale 皆從原片重算（刪原片}\Rightarrow\text{下游失效，除非 manifest 絕對路徑仍可達）}$$
