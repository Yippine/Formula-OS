---
type: lyric-mv
status: incubating
source: task 260101-demo-854b90 i19（調研）＋i22（吸收＋黃金樣片 r1–r2）
reference_work: "mexicat《I'm Upping My P(doom)》，GitHub mexicat/pdoom-video（程式 MIT；歌曲非 MIT，僅本機研究比對）"
golden: ".ai-core/videos/ai-brain/references/260101-demo-c9a70f.md（前 60 秒重作；三閘 PASS，待 QG8 才轉 active；見黃金樣片節）"
---

# lyric-mv（歌詞 MV）結構範本

> 孵化中：`new.py --genre lyric-mv --experimental`。op＝illustrate：**歌是主時間軸**，畫面追字級歌詞；切點吸附 downbeat。
> 標竿作原理（吸收對象）：t→畫面純函數、字級歌詞對齊、分軌拍點驅動、一片一 bible、一幕一檔、DOM 字＋WebGL 深度背景、後製（bloom／halation／顆粒）、子幀動態模糊。**只吸收原理與管線，不照抄場景**（每幕概念、配色、承載方式自己設計）。

## 流程

$$\text{Song} \to \texttt{stems.py} \to \texttt{lyrics\_align.py}\circlearrowleft(\texttt{lyrics\_zoom.py}\to\texttt{fixes.json}) \,\|\, \texttt{beats.py --stems --audio-json} \to \texttt{TREATMENT.md} \to \texttt{lyric.py export} \to \text{一幕一檔 Compose}\circlearrowleft_{\le3} \to \texttt{render.py full --samples 4 --post film} \to \texttt{lyric.py gates} \to \text{QG5–QG8}$$

| 步 | 指令（腳本在 `video-soundtrack/scripts/` 除另註） | 交付物 |
|---|---|---|
| 1 歌曲入帳 | video-soundtrack 授權帳 | 他人歌曲＝本機研究；Suno 免費方案非商用 |
| 2 分軌 | `$VOICE_EXTRACT_PYTHON stems.py song.wav --out audio/stems`（Demucs htdemucs_ft，MIT，GPU 約 20 s／分鐘） | `audio/stems/{vocals,drums,bass,other}.wav` |
| 3 歌詞對齊 | `$VOICE_EXTRACT_PYTHON lyrics_align.py audio/stems/vocals.wav lyrics.txt --out audio/lyrics.json`（CTC 三模型融合 → refine v2 → Whisper 交叉；CTC 機率快取 `.emis.npz`） | `audio/lyrics.json`（字級） |
| 3b 人工校驗 | `lyrics_zoom.py vocals.wav audio/lyrics.json --out qa/zoom --audio audio/audio.json` → Opus 讀圖 → `audio/lyrics.fixes.json`（每筆 `why` 必填）→ 步 3 加 `--fix` 重跑 | 校驗圖＋留證校正 |
| 4 音訊分析 | `beats.py song.wav --fps 30 --stems audio/stems --audio-json audio/audio.json` | beats、downbeats、sections、kick／snare／hat／vocal onsets、包絡 |
| 5 Treatment | 手寫 `TREATMENT.md`：tone、palette（單一訊號色）、typography（可變字型軸）、karaoke、motifs、逐幕 carrier＋背景層、revision | 一片一 bible |
| 6 資料匯出 | `video-create/scripts/lyric.py export <vd>` | `comp/data/{lyrics,audio}.js` |
| 7 Compose | `comp/scenes/NN-id.js` 各呼叫 `M.defScene`；`index.html` 共用 helper＋WebGL 背景＋`M.renderScenes(pre, post)`；`render.py stills <vd> auto --only id`／`full --only id` 隔離單幕 | 一幕一檔 |
| 8 Render | `render.py full <vd> --samples 4 --shutter 0.5 --post film --workers 8 --audio audio/mix/mix.wav`（子幀＞1 自動走 Playwright；1080p60s 約 10 分鐘） | 成片 |
| 9 閘 | `lyric.py gates <vd> [--truth …]`＋既有 QG2–QG8 | `qa/lyric-gates.json` |

## fos-motion.js 1.1 歌詞／音訊 API

- `L = M.lyrics(window.LYRICS)`：`L.get(text, nth)` 以內容找行（重複副歌用 nth）、`L.wordProgress(w,t)`、`L.lineCharProgress(line,t)`、`L.at(t)`、`L.on(w,t)`、`L.mark(scene,line,carrier)`（登記承載方式＋高亮起點，閘用）。
- `A = M.audio(window.AUDIO)`：`A.hit(kind,t,half)` 衰減脈衝（kick／snare／hat／vocal／beat／downbeat）、`A.env(name,t)`、`A.section(t)`、`A.beatPhase(t)`、`A.downbeat(t)`。
- 一幕一檔：`M.defScene(id,t0,t1,{layout,intent,pad},draw)`；draw 在幕外收到 `local=null`（只負責隱藏）。

## 規則

$$\text{HighlightLaw}: \text{高亮不得超前人聲；預顯 }\leq0.4\text{ s（低不透明度）；只有「正在唱的字」用訊號色並發光，其餘字不發光}；\because\text{lyric-sync-2f 閘量超前人聲 0}$$
- 每幕歌詞承載方式不重複（逐字彈出、沿路徑、翻牌、透鏡、計數器……），登記 `L.mark`。
- 切點落 downbeat；sections 能量決定場面強度；高潮前 0.3–0.5 s 靜止（M.hold）。
- 深度：至少 1/3 幕要有真透視（WebGL 透視地面／透鏡／光線步進，或 DOM `put(…,{rx,ry,z})`）；純平面網格只能當過場。
$$\text{DomText}: \text{字一律 DOM；WebGL 只畫背景層，後製用 }`--post film`\text{ 套整幀}；\because\text{HF 對比檢查、lint V7 才有效}$$
$$\text{ManualFix}: \text{人工歌詞校正只在 zoom 圖有證據時做，候選字取自 }`qa.low_conf_words`\text{，禁止拿答案檔挑字}；\because\text{校正須留證（}`fixes.json`\text{ 每筆 }`why`\text{ 必填）}$$

## 閘

| 閘 | 判準 |
|---|---|
| lyric-sync-2f | 每字高亮起點 vs 答案（無答案＝vs 本片 lyrics.json）：中位數 ≤2 幀、P95 ≤4 幀、超前人聲 0 |
| cut-on-strong-beat-90 | 幕起點＋轉場落 downbeat（≤3 幀）≥90% |
| carrier-unique | 每幕承載方式不重複且有歌詞的幕都登記 |
| style-bible | `TREATMENT.md` 存在且逐幕對應 |

## 黃金樣片（轉 active 前的驗收實驗）

pdoom 前 60 秒；我方只拿「歌曲＋歌詞文字」，答案時間戳只做比對。QG7 盲評見 `qa/final-review.md`。轉 active 需使用者看並排片（`out/side-by-side.r2.mp4`）後 QG8。
