---
name: video-shorts-frame-template
description: "直版 Shorts 夜城霓虹招牌樣板：橫版片轉 1080x1920 招牌框、原生直版片尾資訊卡、直版封面（樣板＋推薦關鍵幀），不重生成原片。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, video-create]
related: [video-reframe, video-endcard-template, video-publish, video-thumbnail]
type: template
context-cost: light
iteration: converge
scope: tool
persona: fos
---
# video-shorts-frame-template（直版 Shorts 招牌框）
## 定義
$$\text{ShortsFrame}=\text{cfg.json}\to\begin{cases}\texttt{render\_shorts\_frame.py}\to\{\text{mp4（音軌 copy）},\text{frame.png},\text{frame-safezone.png},\text{contact.png}\} & \text{橫版原片}\\ \texttt{native\_card.py}\to\text{原片}\oplus\text{資訊卡 }4s & \text{原生直版（}1080{\times}1920\text{）}\\ \texttt{native\_cover.py pick}\to\text{人挑}\to\texttt{make}\to\text{cover.jpg}\oplus\texttt{.meta.json} & \text{直版封面}\end{cases}$$
## 規則
$$R_1:\;\text{原片畫面不裁內容、不重生成；}crop\;\text{只准裁實量為黑邊的列}\;(\text{黑邊以逐列像素實量，}\neg\texttt{cropdetect}\text{：暗景會誤判成滿版或多裁})；\;∵\;\text{片尾片名與畫面屬原片}；\;\text{自檢 contact.png}$$
$$R_2:\;\text{全部文字落在}\;x\in[192,888],\,y\in[240,1480]\;(\text{唯 badge 可向右壓出招牌板、斜放至 }x\le1050\text{，頂緣仍}\ge240)；\;∵\;\text{YouTube 介面遮擋}；\;\text{自檢 frame-safezone.png}$$
$$R_3:\;\text{單片資料（標題、模型、耗時、tokens、費用、徽章）只在 cfg，}\neg\text{寫進腳本}；\;∵\;\text{一份樣板套整批}；\;\text{自律}$$
$$R_4:\;\text{badge（一次生成）只掛製作紀錄可核實的片}；\;∵\;\text{公開宣稱}；\;\text{自律}$$
$$R_5\;\text{NativeCardLaw}:\;\text{原生直版}=\text{原片逐格原音}\oplus\text{資訊卡（黑場淡入→停留→淡出，靜音，}card\_dur=4s\text{）}；\;\text{卡上文字}\subset x\in[48,888],y\in[288,1248]\;(\text{數值框＋像素實測})；\;\text{總長}\le180s；\;∵\;\text{滿版直版沒有舞台可放字}；\;\texttt{native\_card.py --check}$$
$$R_6\;\text{ShortsCoverLaw}:\;\text{直版片封面}=\text{本樣板（上招牌板＋下資訊列＋模糊同格背景，文字與片尾卡同源 cfg）}\oplus\text{中間 }1080{\times}760\text{ 清晰片窗}=\text{推薦關鍵幀}；\;\text{推薦}=\texttt{pick}\text{ 前 12（}score=rank(\sigma^2_{Lap})\cdot(1-rank(\Delta))\cdot luma\text{，間隔}\ge3s\text{，頭尾 1s 不取）}；\;\text{人從候選挑「清晰、不晃、最關鍵一幕、無片中字幕、主體在窗內」寫 }cfg.cover\{ts,focus\}；\;ts\text{ 離候選}>0.5s\Rightarrow\texttt{make}\text{ 拒出（除非 }override\text{ 寫理由）}；\;\text{產出 }\le2MB\;jpg\oplus\texttt{.meta.json}；\;\text{出直版片}\Rightarrow\text{同輪出封面（不等提醒）}；\;∵\;\text{與 001–022 同系列、格狀頁一眼認得}；\;\texttt{native\_cover.py check}\text{（video-publish 上傳閘呼叫）}$$
$$R_7\;\text{FormulaCoverLaw}:\;\text{無素材公式短片（}\texttt{micro-formula}\text{ 系列）封面}\neq R_6，\text{改走}\;\texttt{formula\_cover.py}=\text{主題色豐富背景（線稿）}\oplus\text{片中主體去背放大}\oplus\text{公式做成物件（黑板／木牌／便條）}\oplus\text{白字或黃底黑字標題}；\;\neg\{\text{主持人},\text{UU},\text{招牌板}\}；\;\text{只出一張雙語（}\texttt{bi}\text{）：英文在上較大、中文一行在下 84–96px 且小於英文，}\neg\text{三語分張（}\texttt{check\_bi}\text{、}\texttt{native\_cover check}\text{、}\texttt{yt\_shorts.formula\_cover\_errors}\text{ 擋）；黃金標準（使用者定案，新片照此版型）}=\{\text{coffee-cup, seashell, fireworks}\}\text{ 各片 }\texttt{publish/cover-v3/cover.json}\text{（複製最近似者改）：片中場景滿版底圖（}\texttt{bg}=\texttt{cover-v3/bg.png}\text{、}\texttt{sprites}=[]\text{）⊕ 英文大標三行、中間關鍵詞黃底黑字 ⊕ 中文一行 ⊕ 左下黑板公式；舊範例 }\{\text{mouse, sunflower, fern, grass, snowman}\}\text{ 只留作去背放大型參考}；\text{公式須與 }\texttt{shorts.json}\text{ 一致}；\;\text{必目視（含 }\texttt{.build/thumb168.png}\text{ 縮圖）}；\;∵\;\text{使用者定案：比照長片封面、改直版}；\;\text{版位與 sha256 記入 }\texttt{.meta.json}\to\texttt{native\_cover.py check}\text{ 驗}$$
## 用法
`python3 scripts/render_shorts_frame.py --config assets/example-002.json --out-dir {輸出目錄} [--preview --ts 秒]`

| cfg 欄位 | 內容 |
|---|---|
| `src`／`out_name` | 來源 mp4（可用 `~`）／輸出檔名主體 |
| `crop` | `"W:H:X:Y"`；黑邊片 `1920:806:0:138`（中間 1080×453），滿版片 `null`（1080×608，版面自動改排） |
| `kicker`／`hero`／`hero_zh`／`top_spec` | 上方招牌：小字、兩行英文大標、中文、規格列 |
| `bottom_rows` | `[[英, 中], …]` 下方資訊列 |
| `badge` | `null` 或 `{"en":"ONE SHOT","zh":"一次生成"}` |
| `still_ts`／`contact_ts` | 靜態圖與總覽取格秒數 |

原生直版（R5／R6，cfg 同上，另加 `bg_ts`、`card_dur`、`card_still_at`、`cover{ts,focus,override?}`）：

```bash
S=${CLAUDE_SKILL_DIR}/scripts
python3 $S/native_card.py --config cfg.json --check                     # 安全區
python3 $S/native_card.py --config cfg.json --still card.png --safezone card-safe.png
python3 $S/native_card.py --config cfg.json --out OUT.mp4               # 原片＋資訊卡
python3 $S/native_cover.py pick --config cfg.json                       # 候選秒數＋聯絡表 → 目視挑格寫 cfg.cover
python3 $S/native_cover.py make --config cfg.json [--out X.cover.jpg]   # 封面＋.meta.json；必目視
python3 $S/formula_cover.py PUB/cover-v3/cover.json                     # 公式短片雙語封面（R7；經 resgate --class browser --mem 2G）
python3 $S/native_cover.py check X.cover.jpg                            # 封面閘（exit 2＝FAIL）
```

上架：`video-publish` 的 `shorts MANIFEST`（R_4），封面完成以讀回 `shortsAspectRatio` 為準。

依賴：Python 3、Pillow、ffmpeg、系統 Noto Sans CJK；英文字型在 `assets/fonts/`（OFL）。
## 架構
`scripts/render_shorts_frame.py`（CLI 入口）＋同目錄模組 `shorts_{common,layout,config,media}.py`（常數／版面／設定／音訊）、`shorts_{draw,assets,badge,lights,frame}.py`（繪圖／素材預建／徽章／燈效／逐格合成）、`shorts_{safezone,export}.py`（安全區圖／匯出）、`native_card.py`（原生直版資訊卡，重用上列繪圖模組）、`native_cover.py`（關鍵幀評分＋封面＋閘）、`formula_cover.py`（公式短片雙語封面，R7）、`scripts/tests/`、`assets/example-00{1,2}.json`（001 無徽章、002 有徽章）、`assets/fonts/`。
