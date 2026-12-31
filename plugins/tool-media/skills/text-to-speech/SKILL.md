---
name: text-to-speech
description: "文字轉語音：分段口白生成 TTS/文字轉語音。Trigger: 文字轉語音, TTS, 口白生成."
argument-hint: "<input.json|md> [--voice-map host=…,ai=…|+20%|+3Hz｜host=preset:{名}] [--voice-presets DIR] [--voice V] [--rate=+0%] [--pitch=+0Hz] [--volume=+0%] [--out <dir>] [--gap 0.5] [--no-trim] [--resume] [--align auto|off] [--lead S] [--lexicon A=B] [--reading auto|off] [--reading-lexicon F] [--reading-profile tw|base]"
user-invocable: true
layer: 5
type: tool
context-cost: light
blocked-by: []
blocks: []
references: [references/voice-quality.formula.md]
related: [video-subtitle, video-package, voice-transcribe]
scope: tool
---

# text-to-speech

$$\text{TextToSpeech} = \text{ValidateInput} \to \text{VoiceSelect} \to \text{SegmentSynth} \to \text{Trim} \to \text{TimelineEmit} \to \text{Merge}$$

## 定義

分段文字（影片講稿、工作 Demo 口白）→ `edge-tts`（微軟免費雲端 TTS）、`kokoro`（本機 Kokoro-82M，Apache-2.0）或 `preset:`（VoicePresetLaw：使用者層聲音配方驅動的整條本人聲音鏈——GPT-SoVITS／CosyVoice3／Chatterbox 合成 → Seed-VC 換音色 → 變調 → 後期鏈 → 響度）逐段合成（送 TTS 前經 ReadingLaw 換字修多音字）（每段可換聲線／語速／音高／音量）→ 修頭尾靜音 → 實測時長 → 累積時間軸＋語速統計 → 合併音檔（含角色分軌），供 `video-subtitle`／`video-soundtrack`／`video-package` 對時使用。

## 規則

$$R_1:\;\text{調用本 skill}\equiv\text{同意用 AI 配音，恆放行}；\;\text{本人聲音複製}\Leftarrow\text{本人授權本人}\wedge\text{只用於本人頻道}\wedge\text{上傳勾「變造或合成」}；\;\neg\text{他人錄音當參考音（含家人朋友、私下試聽）}；\;\because\text{同意由調用表達、複製聲只限本人}；\;\text{自律（ConsentLaw／VoiceIdentityLaw）}$$

$$R_2:\;say=\text{換字}(text)\ne text_{字幕}；\;\text{替換字}=\text{同音}\wedge\text{單一讀音}\wedge\text{同底層聲調}，\text{只准漢字，注音／拼音一律 }\texttt{zh\_reading}\text{ 報錯}；\;\text{watch 字未鎖}\Rightarrow\texttt{POLY\_UNPINNED}\;\text{配音前硬閘}；\;\text{專名讀音只改使用者層 }\texttt{name-pronunciation.json}\text{ 一處，}\neg\text{各片寫死}；\;\because\text{ASR 抓不到純聲調錯}；\;\texttt{zh\_reading.py scan}／\texttt{reading\_check.py}／video-audit NameReadingGate$$

$$R_3:\;rate_{role}（\text{音節／秒}）\notin range(lang,role)\Rightarrow\text{pace\_fit atempo 後製（保音高，倍率 0.80–1.35）}，\neg\text{反覆重生}；\;range=\texttt{complete\_gate.PACE}\times CALIBER；\;\text{標記減速合計}\ge-8\text{ 個百分點}；\;\text{停頓占比}\le12\%；\;\because\text{AI 人聲速度抓不準}；\;\texttt{pace\_fit.py}（\texttt{pace-applied.json}\text{ BackupGuard）}$$

$$R_4:\;\text{AsrBackreadGate}=ASR\_OK\wedge\neg STRAY\wedge\neg SHOUT\wedge\neg ERHUA\text{ 才進混音}；\;\text{怪音（句首尾多出講稿沒有的音）}\neg allow\text{，只能裁或重生}；\;\text{逐句響度}\to\text{同基準}\pm1\,dB，level\_db\in[-5,+1.5]，\neg\text{氣音}；\;\because\text{忽大忽小像喇叭壞掉}；\;\texttt{asr\_check.py}／\text{VoiceSteadyLaw}$$

$$R_5:\;\text{本人 preset 配方只在使用者層 }\texttt{config/voices/\{名\}.json}，\text{skill 只放機制與 schema，}\neg\text{本人參數／檔名／真名}；\;\text{不變調（}\texttt{pitch\_semitones}\text{ 只寫 0 或配方處），混響字尾殘響}\le0.10\,s；\;\text{中文人聲後期必經 WordReverbFixLaw（只換 RSI 突出字段）}；\;\because\text{變調咬字糊、換字救不了嘎裂聲}；\;\texttt{voice\_preset.py validate}$$

$$R_6:\;\text{詞級時間取合成實測}，\neg\text{寬度／字數佔比估算}；\;cum\_start\text{ 樣本精確}；\;\text{完成段數}\ne\text{輸入段數}\Rightarrow\texttt{exit 2}\wedge\texttt{TTS\_INCOMPLETE}；\;\texttt{--resume}\text{ 依內容鍵命中，舊段須證明文字沒變，否則重生}；\;\because\text{下游字幕畫面靠時間軸}；\;\texttt{tts\_segments.py}$$

$$R_7:\;\texttt{\{\{註\}\}}：text_{字幕}\text{ 含註、}spoken=\text{去註；}\texttt{asr\_check}\text{／speech-stats 以 }spoken\text{ 為準}；\;\text{講稿標記（}\texttt{【重】【升】【落】【輕】【情 X】【靜 Ns】【慢】／}\text{）依 PerformanceMarkLaw 表，舞台註記不寫進講稿}；\;\because\text{顯示與念法分離}；\;\texttt{tts\_marks.py}$$

## 架構

| 元件 | 位置 | 關係 |
|---|---|---|
| 合成主腳本 | `scripts/tts_segments.py`（`--resume`／`--voice-map`／`--lexicon`／`--reading`／`--align`）、`scripts/tts_marks.py`、`scripts/name_lexicon.py` | R_2／R_6／R_7 |
| 讀音 | `references/zh-reading-lexicon.json`、`references/name-pronunciation.json`、`scripts/zh_reading.py`、`scripts/reading_check.py` | R_2 |
| 後製／回聽 | `scripts/pace_fit.py`、`scripts/asr_check.py`、`scripts/align_en.py`、`scripts/word_reverb/`、`references/voice-quality.formula.md` | R_3／R_4 |
| 配方 | `scripts/voice_preset.py`、`scripts/voice_post.py`、`scripts/voice_engine_server.py`、`scripts/gsv_server.py` | R_5 |
| 輸出 | `segments-timeline.json`、`word-timeline.json`、`speech-stats.json`、`combined.wav` | R_6，供 video-subtitle／video-soundtrack／video-package |

## ConsentLaw／VoiceIdentityLaw

$$\text{規則同 }R_1（\neg channel\text{ 分級}）；\;\text{影片人聲}=\text{現成 AI 語音（初期）}\to\text{本人 AI 聲或真聲錄音}$$

> ∵ AI 配音先出、真人版有空再補是常態工作流（如 repo README 影片），是否用 AI 配音由調用動作本身表達，不由頻道屬性推定；教學頻道人聲親錄仍是使用者自己的內容決策，非本 skill 的守門責任。

## PerformanceMarkLaw

| 標記 | 作用 | 實作（edge／kokoro 近似；情緒引擎接入後改用 `emotion` 欄） |
|---|---|---|
| `／`、`／／` | 0.3 s／0.8 s 停頓 | 切段＋gap |
| `【重】` | 關鍵句放慢加重 | rate 相對 −8%、volume +10% |
| `【升】`、`【落】` | 句尾上揚（疑問、驚訝）／下沉（定論） | 升：rate +3、edge pitch +8Hz；落：rate −6、edge pitch −6Hz（kokoro 不支援 pitch，只套 rate） |
| `【情 X】` | 興奮／哽咽／堅定／玩笑 | rate 近似（+6、−10、−4、+4）；響度偏移 +1／−1.5／+0.5／0 dB（VoiceSteadyLaw 封頂 −5～+1.5）；段落寫 `emotion` 欄 |
| `【靜 Ns】` | 純畫面 N 秒 | 靜音段 |
| `【慢】` | 故意講慢（真理句、夢想句、哽咽句） | 不改合成；只讓 `pace_fit` 逐句判定放寬下限到 lo×0.85（VoiceQualityGate SlowIntent） |

> 行首標記可疊用（`【AI】【升】真的嗎？`）；段落欄位覆寫 ≻ 標記近似；實作 `scripts/tts_marks.py`。高潮後一定要靜下來。

$$\text{MarkRateFloor}: \text{標記減速合計}\geq-8\text{ 個百分點（含【重】的 }-8\text{；【重】【落】疊用同樣封在此下限）}$$

$$\text{PaceLaw（單位＝音節／秒）}: \text{英文含停頓 3.10–3.55}；\;\text{中文含停頓 4.08–4.50、有聲 4.67–5.00}；\;\text{停頓占比}\leq12\%；\;\text{未達}\to\texttt{speech-stats.json}\;pace\_warn\;+\;\texttt{WARN PACE}$$


$$\text{PaceFitLaw（PaceLaw 的後製執行端）}: rate_{role}=\frac{\text{講稿音節數}}{\text{有聲秒數（扣}\geq0.25\,s\text{ 停頓）}}\;（\text{音節／秒}） \notin range(lang,role) \Rightarrow \text{atempo（保音高）調到中心}；\;range=\text{PaceSingleSourceLaw}：\texttt{complete\_gate.PACE}\times CALIBER(zh\,1.14,\,en\,1.0)\;\{\text{中文主持人 4.75–5.51},\;\text{UU 中文 4.85–5.70},\;\text{英文主持人 3.66–4.21},\;\text{UU 英文 3.33–4.21}\}；\;\text{倍率夾在 0.80–1.35，且調完}\leq\text{閘逐句上限（en 6.0、zh 6.3）}$$

$$\text{SyllableUnitLaw}: \text{語速一律量音節，}\neg\text{量詞數}（\because\text{多音節、少單字的句子在詞數口徑下被判「太慢」而拉快到念超快}）；\;\text{中文一字一音節，夾雜英文／數字照英文法展開}；\;\text{計數唯一實作}=\texttt{video-audit/scripts/syllable\_pace.py}（\texttt{pace\_fit}／\texttt{speech-stats}／C4 共用）；\;\text{舊詞數值換算}=\text{WPM}\times1.33\div60（1.33=\text{認可錨點稿的實測音節／詞}）；\;\texttt{--range}\;\text{給舊單位值直接報錯}$$

$$\text{BilingualDensityLaw}（\texttt{scripts/bilingual\_density.py}）: \forall\,seg\text{ 同句有中英兩版配音}:\;\rho=\dfrac{t_{zh}}{t_{en}}，\;\text{目標}=\dfrac{1}{1.07}（\text{同語義中文略快}），\;\text{帶}=\text{目標}\pm10\%（0.84\text{–}1.03）；\;\min(t)<1.5\,s\to\text{不判}；\;\text{出界}\to\text{中文段 atempo（仍受 zh 範圍}\pm6\%\text{ 限制，追不上印 }\texttt{WARN DENSITY\_CLAMPED}\to\text{改稿增減字）}；\;\text{順序}=\texttt{pace\_fit}\to\texttt{bilingual\_density}$$

> **有聲語速偏慢**：speech-stats 的有聲秒數＝修頭尾後段長合計（含句內逗號停頓 0.2–0.3 s），比 pace_fit 預設量法（扣 ≥0.25 s 靜音）慢約 15–20%；C4 不過先 `pace_fit.py --apply --squeeze-pauses 0.10`（句內停頓壓成 0.10 s、量速改用壓後段長＝C4 口徑），並用 voice-map `|+18%`（cosyvoice／gsv 吃生成端 speed）降低事後 atempo 倍率；砍字不改語速（字數與秒數同比例減）。
> **短句救不回**：因子上限 1.35 救不回的短句（chatterbox 忽略 preset rate，5 字疑問句常僅 84–107 WPM）→ `pace_fit.py --dir audio/voice --apply --short-atempo 1.6`（音節數 < SEG_MIN 的短句個別判定、上限放寬到 1.6；仍備份 `pace-raw/`＋manifest 留痕，不必手改原檔）；仍截住者印 `WARN PACE_CLAMPED`＝改加字。C4 兩條互牽：ai 有聲達下限調快後含停頓可能超上限 → 先 pace_fit 讓有聲達標、再加長講稿【靜】壓含停頓（`complete_gate` 報 `need_pause_sec`）。`asr_check.py` 重生同字會同誤聽（Chatterbox 同字同誤）→ 須改字／換寫法重生；驗證加 `--no-allow`，輸出 `ALLOW_SWALLOWED n` 表示舊 asr-allow 吞掉的差異數。

$$\text{VoiceQualityGate}（\text{SSOT}=\texttt{references/voice-quality.formula.md}）: \underbrace{\text{PerSegPaceLaw}}_{\text{每句各自量、各自調（}\geq zh\,10/en\,8\text{ 音節），容差 6\%}}\wedge\underbrace{\text{SlowIntent}}_{\texttt{【慢】}\vee\texttt{【重】【落】【情 哽咽|堅定】}\to lo\times0.85，\leq15\%}\wedge\underbrace{\text{StrayEdgeGate}}_{\text{句首尾多出講稿沒有的音}=\text{怪音}，\neg\text{allow}}\wedge\underbrace{\text{ShoutGate}}_{\Delta F0\geq7\text{ 半音}\vee\Delta L\geq6\,dB}$$


$$\text{VoiceSteadyLaw}: \forall\,seg:\;\text{有聲響度}\to\text{基準（host 段中位數）}+level\_db，\;level\_db\in[-5,+1.5]（【輕】-5、【重】+1）；\;\text{句間差}\leq\pm1\,dB；\;\neg\text{氣音}；\;\texttt{speech-stats.json}\;voice\_steady\{ref\_db,seg\_gain\_db,raw\_spread\_db,spread\_db\}；\;\texttt{--no-level-match}\;\text{關閉}$$


## WordAlignLaw（詞級時間補洞）

`preset:` 合成不回詞級時間 → `seg_NNN.words.json=[]` → `word-timeline.json` 空。`tts_segments.py` 結尾自動對「words 為空的英文段」補跑 `align_en.py`（`--align auto|off`，預設 auto）；`--resume` 沿用段的 words 原封不動，只補重生段。手動：`python3 ${CLAUDE_SKILL_DIR}/scripts/align_en.py <voice_dir> [--only 3,5｜--all]`（缺 faster_whisper 時自動改用 wc-tts venv；結果寫回各段 `seg_NNN.words.json` 並重建 `word-timeline.json`）。中文 preset 段不在此補。

## NameReadingLaw（專名預設讀音）

- 品牌專名拼法與讀音不同者，正本＝使用者層 `~/.ai-core/personas/ray/ledgers/name-pronunciation.json`（`{"lexicon": {"{host_name}": "{讀音拼法}"}}`；包內 `references/name-pronunciation.json` 的 `lexicon` 留空、只在 `_example` 放通用範例 `Alex→Al-ex`（不載入），同名鍵以使用者層為準；讀不到＝不換讀音、不報錯；載入＝`scripts/name_lexicon.py`）；`tts_segments.py` 預設載入（`merge_lexicon`，片內 `--lexicon` 同名鍵覆寫），各片鏈腳本不必記得帶旗標；只改送 TTS 的字，字幕與時間軸仍寫原名。
- 新增專名＝只改使用者層該 json 一處（並補 `tests`），不在各片 spec 寫死讀音。
- 名字仍念偏時的修法順序（重抽無效→連寫拼法→名字移句首／換鄰字→同音拼字差交人耳）、白名單判、近音換字表、單字句併句、殘留 wav → `references/voice-quality.formula.md` §八 RedrawVsRewordLaw。

## ReadingLaw（多音字／變調讀音）

$$\text{ReadingLaw}: text_{字幕} \neq say_{送\,TTS}；\;say = \text{換字}(text,\;\text{行內}\{顯示|讀\} \succ \text{片內詞表} \succ \text{預設詞表})；\;\text{替換字}=\text{同音}\wedge\text{單一讀音}\wedge\text{同底層聲調}；\;\text{整詞規則}\succ\text{單字規則}；\;\text{驗收}=\texttt{reading\_check.py}（\text{換字處讀音}=\text{詞表 pinyin}\wedge\text{鄰字不漂移}）$$

- **為何換字而非 SSML phoneme**：edge-tts 免費端點自 5.0 起只收 voice＋prosody，自訂 SSML（含 `<phoneme>`）被擋；Kokoro、GPT-SoVITS 也沒有逐字讀音 API。同音單音字是三個引擎都吃的共同介面；連讀變調（三聲＋三聲、一、不）不手改，交引擎前端（GPT-SoVITS＝g2pW 多音字消歧＋tone_sandhi）照常做，替換字只要底層聲調相同就不會破壞變調。
- **詞表**：預設 `references/zh-reading-lexicon.json`（`還沒→孩梅`、`沒→梅`（沒收等 mò 詞例外）、`寶寶→寶包`（三聲＋高平輕聲，近一聲）、句尾 `耶→也`、`〇→零`、台灣讀音 `星期→星旗`）；片內 `design/reading.json`（同格式，講稿同目錄自動讀；`"enabled": false` 可關預設規則）；行內 `春節還{沒|梅}到`。`--reading off` 全關；`--reading-profile base` 不套台灣讀音。
- **鄰字漂移（實測發現）**：單換「沒→梅」會讓 g2pW 把「還」改判成 huán（「還梅」＝歸還梅子），所以要寫整詞規則（`還沒→孩梅`）把鄰字一起鎖住；`reading_check.py` 會比對原文與換字後全文讀音，非換字處不同即 `READING_MISMATCH`。
- **輸出**：`segments-timeline.json` 換字段多 `say`、`reading` 欄（`text` 仍是字幕原字）；`reading-report.json` 列每處換字；詞級時間戳的 word 換回顯示字。
- **核對**（GPT-SoVITS venv，CPU 數秒）：`$GSV_ROOT/.venv/bin/python ${CLAUDE_SKILL_DIR}/scripts/reading_check.py --out audio/voice`；單句試讀 `--text "是夏天耶"`。edge／kokoro 的前端不同，換字後仍以 ASR 回讀＋人耳抽查。

- **核對站邊界**：`reading_check.py` 只模擬 GPT-SoVITS 的 g2pW 前端；主持人中文配方 CosyVoice3 直接讀字、無 g2p，核對站對它無效 ⇒ 另靠 PolyPinGate（TTS 前）與 ASR 回聽（TTS 後）。
- **詞表增修**：正本只在 `references/zh-reading-lexicon.json`（每條 `why` 記正確念法）；含動詞／名詞分讀（如動詞「數→鼠」，名詞「數年」不動）。
  - **PreTtsWatch（警示）**：詞表 `watch.chars` 列多音／實測易錯字；換字後仍留著的 → `WARN READING_WATCH` 並寫入 `reading-report.json`，寫稿者確認或加行內 `{顯示|讀}`。

  $$\text{PolyPinGate}:\;\forall c\in say\cap\text{watch}\;\wedge\;c\notin(\text{rule}\cup\{顯示|讀\}\cup\text{pinned})\Rightarrow\texttt{POLY\_UNPINNED}\;(\text{配音前硬閘})；\;\text{ErhuaGate}:\;\text{ASR 多聽到講稿沒有的「兒」}\Rightarrow\text{diff}\wedge\neg\text{allow}$$

  - **PolyPinGate（TTS 前，硬閘；PreTtsWatch 只警示不擋）**：`python3 ${CLAUDE_SKILL_DIR}/scripts/zh_reading.py scan design/script.tts.md` → 仍未鎖讀音的 watch 字逐行列 `POLY_UNPINNED`（exit 1）；寫稿者逐一處理：加片內規則、行內 `{顯示|讀}`，或確認讀音無誤後寫進片內 `design/reading.json` 的 `"pinned": ["長期", …]`（`{詞: 拼音}` 亦可），`POLY_OK` 才配音。
  - **ErhuaGate（TTS 後）**：`asr_check` 差異中 ASR 多聽到「兒／儿」而講稿沒有 → 印 `ERHUA` 提示且 `asr-allow` 放不掉；修法＝整詞換字打斷慣用搭配（`回事→回是`），仍兒化就講稿用 `／` 拆兩段合成再拼。
  - **阿嬤**：預設 `阿罵`；仍念一聲 → 片內 `{阿嬤|啊罵}` 試一次，不行就接受一聲，不反覆重生。
## WordReverbFixLaw（中文人聲後期必經）

$$\forall\,seg\in\text{中文人聲（host-zh 等 CosyVoice＋Seed-VC 鏈）}:\;\text{AsrBackreadGate}=OK\to RSI(ch)=\overline{z(corr),\,z(-hnr)}_{\,vfr\geq0.3}\to\big(RSI_1\geq1.3\wedge RSI_1-RSI_2\geq0.3\big)\Rightarrow\text{多種子重生}(\geq6)\to\arg\max_{take}hnr(ch)\to\text{只換該字段}\to\text{混音}$$

- 為什麼：三聲低 F0 的嘎裂聲（如「寶寶」）在合成端就被抹糊（頻譜幀間相關高、諧噪比低），WPE／DeepFilter 去不掉；換同音字也救不了（實測）。只換那一個字段＝其餘句子保持原樣。
- 步驟（腳本在 `scripts/word_reverb/`，venv 見 i128 報告 §5）：
  1. `align_chars.py texts.json align.json seg*.wav`（stable-ts／faster-whisper large-v3 強制對齊，逐字 [t0,t1]）
  2. `char_reverb.py align.json meas.json seg*.wav`（每句列 RSI 前 6 名；清音字 vfr < 0.3 不排）
  3. 命中門檻的句：`run_takes.sh host-zh "<say>" takes/`（≥ 6 種子，flock）→ 對 takes 再跑 1–2，挑該字絕對 hnr 最高的 take
  4. `splice.py base.wav b0 b1 take.wav d0 d1 out.wav`（邊界吸附 ±10 ms 低能點、15 ms 等功率交叉淡入、RMS 對齊）
  4b. 換入後 `word_reverb/register_pick.py <audio/voice> seg_NNN.wav` 登記進 `wr-picks.json`（key／文字／雜湊）：`tts_segments --resume` 見相符且 wav 未變 → 沿用挑選段，不重合成、不丟配速備份；該段文字改動或被重生即自動撤銷登記
  5. 修前修後 hnr／corr／RSI／名次寫 `audio/voice/word-reverb-report.json`；交付報告附修前修後 wav
- 驗收：被換字 hnr 上升、句內名次下降；ASR 回聽仍 OK。
- 不用 WORLD 重合成（方案 B）：∵ 量測更好但有聲碼器嗡嗡味。

- 增量回聽：`asr_check.py --only-changed` 只重聽新合成／wav 雜湊有變的段（未變且已通過者略過）；整片重驗才用 `--full`。

## TermNoteLaw（顯示不念；SSOT＝`videos-contract/references/bilingual-layout-law.formula.md` §五）

$$\texttt{\{\{註\}\}}：spoken=say_{送 TTS}=\text{去註}；\;\text{ASR 回聽參考與語速計數用 }spoken$$

- `segments-timeline.json` 有註記的段多 `spoken` 欄。

## Steps

### Step 1: ValidateInput

$$\text{ValidateInput}(input) = \begin{cases}
\sim\!\exists\;input & \to \text{ERROR: 請提供分段文字檔（JSON 或 markdown 清單）} \\
\text{ext} = json & \to \text{陣列}[\{text, role?, voice?, rate?, pitch?, volume?, gap?, pre?\} \mid \{silence\}] \mid [\text{string}] \\
\text{ext} \neq json & \to \text{逐行解析（去除清單前綴；}\#\,>\,|\,\text{開頭行略過）} \\
\end{cases}$$



### Step 2: VoiceSelect

$$\text{VoiceSelect}(lang) = \begin{cases}
zh\text{-}TW（\text{預設}） & \to \texttt{zh-TW-HsiaoChenNeural}（\text{女，主線}）\mid \texttt{zh-TW-YunJheNeural}（\text{男，備選}）\mid \texttt{zh-TW-HsiaoYuNeural} \\
en（\text{正式音軌，U6}） & \to \texttt{kokoro:am\_michael}（\text{主講男聲}）\mid \texttt{kokoro:am\_puck}（\text{俏皮男聲}）\mid \texttt{kokoro:af\_heart}（\text{AI 搭檔女聲}）；\;\text{edge }\texttt{en-US-*Neural}\text{ 只當草稿導軌}
\end{cases}$$

$$\text{EngineLaw}: voice = [\texttt{edge:}\mid\texttt{kokoro:}\mid\texttt{preset:}]\,name；\;\text{無前綴}=\text{edge}；\;\text{kokoro}=\text{常駐子程序（模型只載一次，}\texttt{KOKORO\_DEVICE}\text{ 預設 cpu，不搶 GPU）}，rate\;{+}x\%\to speed\;1{+}x，volume\to\text{增益}，pitch\;\text{不支援（警告）}，\text{詞級時碼}=\text{Kokoro token 時碼}；\;\text{直譯器序}=\texttt{--kokoro-python}\succ\texttt{KOKORO\_PYTHON}\succ\texttt{\textasciitilde/.cache/venvs/wc-tts}\succ\texttt{\textasciitilde/venvs/kokoro}$$

$$\text{VoicePresetLaw}: \texttt{preset:}name \to \text{配方}=\text{使用者層}\;\texttt{\{AI\_CORE\_USER\_DIR\}/config/voices/}name\texttt{.json}（\texttt{--voice-presets}\succ\texttt{TTS\_VOICE\_PRESETS}\succ\text{預設}）\to \underbrace{synth}_{\text{引擎＋參考音}} \to \underbrace{convert?}_{\text{換音色}} \to \underbrace{pitch}_{\text{半音}} \to \underbrace{post[\,]}_{\text{依配方序}} \to loudness；\;\text{skill 只放機制與 schema，}\neg\text{任何本人參數／檔名／真名}$$

| 階段 | 配方欄 | 實作（`scripts/`） | 依賴（環境變數；缺則清楚報錯） |
|---|---|---|---|
| synth | `engine`＝`gpt-sovits`（ref, prompt_text, aux, speed, params）｜`cosyvoice3`（mode＝zero_shot／zero_shot_instruct／instruct2, ref, ref_text, instruct）｜`chatterbox`（ref, exaggeration, cfg_weight）｜`kokoro`（voice）；`seed`×`seed_mult`＋句序＝種子 | `gsv_server.py`（請求自帶 spec）、`voice_engine_server.py` | `GSV_PYTHON`／`GSV_ROOT`、`COSYVOICE_PYTHON`／`COSYVOICE_ROOT`、`CHATTERBOX_PYTHON`、`KOKORO_PYTHON` |
| convert | `null`｜`seed-vc`（target_ref, f0_condition, auto_f0_adjust, diffusion_steps, cfg_rate, semitone_shift, seed?） | `voice_engine_server.py` | `SEEDVC_PYTHON`／`SEEDVC_ROOT` |
| post | `wpe`（去混響）、`deepfilter`（atten_lim_db）、`compact_pauses`、`tempo`（atempo｜rubberband）、`ffmpeg`（壓縮／EQ／de-ess／低通任意鏈）、`echo`（混響量）、`match_eq`（target 參考曲線、strength、limit_db）、`expander`（字間殘響尾巴） | `voice_post.py` | `VOICE_ENH_PYTHON`（numpy／scipy／librosa／soundfile；nara_wpe、deepfilternet） |
| loudness | `lufs`、`true_peak`、`lra`、`trim`（量 EBU R128 補靜態增益＋限幅） | `voice_post.py` | ffmpeg |

- **GPU**：synth／convert 用到 cosyvoice3／chatterbox／seed-vc 時，`PresetWorker` 取一張 resgate 租約（VRAM 合計申報），模型常駐到 close。
- **快取**：`--resume` 快取鍵含配方指紋（`meta` 以外欄位雜湊）→ 改配方即重合成。詞級時碼不提供（後期變速會位移），字幕走 `clause_cues` 估時。
- **語速**：voice-map 的 `|+x%` 乘到合成 speed（chatterbox 不支援 → 警告；請在 post 加 `tempo`）；變調只認 `pitch_semitones`。
- **工具**：`voice_preset.py validate`（缺欄、未知 op、檔案不存在一次列完）／`show`／`render 名 --text … --out`／`post 名 --in 換音色後檔 --out`（GPU 被佔時只驗後期鏈）。
- **舊做法收編（不留別名）**：`gsv:` 前綴、`GSV_VOICES` 環境變數與 creator-profile `voice.gsv` 已移除，GPT-SoVITS 參考音改寫在配方 `synth`（`engine: gpt-sovits`）。

$$\text{EngineRoadmap}: \text{本人 AI 聲}=\text{GPT-SoVITS（MIT，本機已裝，經 }\texttt{preset:}\text{；零樣本}\to\text{不像再 3–5 分微調）}\succ\text{CosyVoice2（Apache-2.0，跨語言）}；\;\text{低沉故事旁白}=\text{Chatterbox（MIT，內建聲線、情緒強度可調）}\succ\text{kokoro:am\_onyx}\mid\text{am\_fenrir}；\;\neg\{\text{IndexTTS2（授權矛盾）},\text{F5-TTS},\text{XTTS},\text{Fish Speech（非商用）},\text{ElevenLabs 免費層}\}；\;\text{正式用前讀官方 LICENSE}$$

> 授權：Kokoro-82M 權重與程式 Apache-2.0，可商用（營利片正式音軌首選）；edge-tts 走 Edge 朗讀端點、無明文商用條款（灰區），英文片只當草稿導軌（授權調研見 cases.ndjson）。

$$\text{VoiceMap}（\text{逐段覆寫}）: \text{段落欄位} \succ \texttt{--voice-map}\;role=voice|rate|pitch|volume \succ \text{全域}\;\texttt{--voice/--rate/--pitch/--volume}；\;role\;\text{預設 host}$$

> 影片主持慣例：中文 `--voice-map "host=zh-TW-YunJheNeural,ai=zh-TW-HsiaoYuNeural|+10%|+3Hz"`，全域 `--rate` 依片種（心靈 `+0%`、技術 `+10%`、故事 `-12%`；造型短片 `+0%`＋`--pitch=-2Hz`）；英文 `--voice-map "host=kokoro:am_michael,ai=kokoro:af_heart|+5%"`＋`--lexicon "{creator_name}={讀音}"`（讀音由 `creator-profile.md` 提供；直接用 profile 定案讀音，不交多版試聽）。英文底速依 PaceLaw 用 `am_michael|-10%`。

$$\text{EnvCheck}: \texttt{\textasciitilde/venvs/edge-tts/}（\text{缺} \to \texttt{python3 -m venv \textasciitilde/venvs/edge-tts \&\& pip install edge-tts}）$$

$$\text{EdgeVersionLaw}: \text{微軟端會輪換 Sec-MS-GEC 驗證參數，舊版 edge-tts 握手回 403} \Rightarrow \text{追最新版（}\geq 7.3.1\text{）}；\;\text{腳本見 403 自動}\;\texttt{pip install -U edge-tts}\;\text{一次再試（}\texttt{--no-auto-upgrade}\;\text{關閉）}；\;\text{直譯器序}=\texttt{--python} \succ \texttt{EDGE\_TTS\_PYTHON} \succ \texttt{\textasciitilde/venvs/edge-tts}$$

$$\text{ResumeGapLaw}: \texttt{--resume}\wedge\neg\texttt{--gap} \to gap\leftarrow\text{上輪 segments-timeline.json 非末段 gap\_after\_sec 眾數}；\;\text{無上輪} \to 0.5；\;\text{重生後排回渲染前跑 clause\_cues＋complete\_gate（video-update Step 0.7）}$$

$$\text{RetryLaw}: \forall\,seg \to \text{非 0 退出} \vee \text{0 位元組} \Rightarrow \text{指數退避重試}（\texttt{--retries}\;6）；\;\text{耗盡} \to \text{exit 2，已完成段保留}（\texttt{seg\_NNN.mp3}+\texttt{.words.json}+\texttt{.key}）\to \texttt{--resume}\;\text{續跑}；\;\text{男聲 YunJhe 約 1/3 機率 NoAudioReceived，重試即過}$$

$$\text{CompletionGate}: \text{完成段數} \neq \text{輸入段數} \Rightarrow \text{exit 2}\;\wedge\;\text{stdout 最後一行固定}\;\texttt{TTS\_INCOMPLETE k/N → 加 --resume 續跑}\;\wedge\;\text{不寫統計檔}（\text{接 }\texttt{| tail}\text{ 也看得到}）$$

$$\text{ResumeCacheLaw}: \texttt{--resume}\;\text{依內容鍵}\;\text{sha1}(text{+}voice{+}rate{+}pitch{+}volume)\;\text{命中（}\texttt{seg\_NNN.key}\text{）}；\;\text{插入【靜】或刪段造成段號位移仍命中；無 .key 舊段退回段號比對，但須證明文字沒變（上輪 segments-timeline 同段號文字或 words 串接與本段相等，標點空白不計；無證據或不符＝重生，ResumeTextLaw）}；\;\texttt{--lead S}\;\text{合併時前置靜音，調片長免重合成}$$

> 負語速寫 `--rate=-10%`（腳本亦自動相容 `--rate -10%`）。

### Step 3: SegmentSynth

$$\text{SegmentSynth}(segments) = \forall\,seg_i \to \texttt{edge\_tts.Communicate}(seg_i.text,\;voice_i,\;rate_i,\;pitch_i,\;volume_i) \to \texttt{seg\_\{i\}.mp3}；\;\{voice,rate,pitch,volume\}_i = \text{VoiceMap}(seg_i)$$

$$\text{TrimLaw}: \text{edge-tts 每段頭尾自帶約 0.1／0.5 s 靜音} \Rightarrow \text{解碼 24 kHz} \to \text{頭尾低於 −45 dBFS 的 10 ms 框剔除、各留 60 ms＋10 ms 淡入淡出} \to duration\_sec\;(\text{修剪後實測})；\;\text{詞級 offset 同步扣頭裁量}；\;\texttt{--no-trim}\;\text{關閉}$$

### Step 4: TimelineEmit

$$\text{TimelineEmit} = \texttt{segments-timeline.json} = \big[\{index,\;kind,\;text,\;role,\;voice,\;rate,\;pitch,\;volume,\;duration\_sec,\;trim\_head\_sec,\;pre\_sec,\;gap\_after\_sec,\;cum\_start\_sec\}\big] \;\oplus\; \underbrace{\texttt{word-timeline.json}}_{\text{詞級恆輸出}} = \big[\{seg,\;word,\;offset\_sec,\;duration\_sec,\;start\_abs\_sec\}\big]$$

$$\text{SpeechRateLaw}（\text{QG-S2 唯一量法}）: \texttt{speech-stats.json} = \{chars = \#\text{中日韓字} + \#\text{英數詞},\; voiced\_sec = \sum \text{修剪後段長},\; cpm = chars / voiced\_sec \times 60,\; lang,\; wpm（lang{=}en）,\; syl,\; sps（\text{音節／秒，閘與調速用}）,\; by\_role\{cpm, syl, sps\}\}；\;\text{VAD／silencedetect 數字只作參考}$$

$$\textbf{WordBoundaryLaw}: \text{合成時收 edge-tts WordBoundary 事件（詞級實測時間戳）恆輸出；下游「念到哪」對齊（字幕行切換/畫面高亮）一律查實測}$$

$$cum\_start\_sec_i = \sum_{j<i}\big(pre_j + duration\_sec_j + gap_j\big) + pre_i\quad（gap_j = \text{段落 gap} \succ \texttt{--gap}；\text{樣本精確，與 combined.wav 一致}）$$

### Step 5: Merge

$$\text{Merge}(\{seg_i\}) = \text{樣本級拼接}\big(pre, seg_1, gap_1, seg_2, \dots\big) \to \texttt{combined.wav} \oplus \texttt{--combined-name}（\text{mp3／m4a 轉碼}）\oplus \underbrace{\texttt{combined.\{role\}.wav}}_{\text{多角色時各一軌，他段補靜音}}$$

`--no-merge` 可跳過（僅需分段檔+時間軸時）。

## Usage

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/tts_segments.py \
  --input narration.json --voice zh-TW-HsiaoChenNeural \
  --out .ai-core/tasks/{task}/resources/tts_samples

# 本人聲音（VoicePresetLaw；配方在使用者層 config/voices/{名}.json，名稱由 creator-profile cast「聲音」欄指定）＋讀音換字核對
python3 ${CLAUDE_SKILL_DIR}/scripts/voice_preset.py validate
python3 ${CLAUDE_SKILL_DIR}/scripts/zh_reading.py scan design/script.tts.md   # PolyPinGate：POLY_OK 才配音（i156）
python3 ${CLAUDE_SKILL_DIR}/scripts/tts_segments.py --input design/script.tts.md --gap 0.25 \
  --voice-map "host=preset:{host 配方},ai=preset:{搭檔配方}" --combined-name combined.wav --out audio/voice
$GSV_ROOT/.venv/bin/python ${CLAUDE_SKILL_DIR}/scripts/reading_check.py --out audio/voice
python3 ${CLAUDE_SKILL_DIR}/scripts/pace_fit.py --dir audio/voice [--apply]          # PaceFitLaw＋PerSegPaceLaw：逐句出界→只調那幾段→同參數 --resume 重建
python3 ${CLAUDE_SKILL_DIR}/scripts/bilingual_density.py --en audio/voice-en --zh audio/voice-zh [--apply]   # BilingualDensityLaw：中文≈英文時長÷1.07（先 pace_fit 再此）
${ASR_PYTHON:-~/.cache/venvs/wc-tts/bin/python} ${CLAUDE_SKILL_DIR}/scripts/asr_check.py --out audio/voice   # AsrBackreadGate＋StrayEdgeGate＋ShoutGate：ASR_OK（無 STRAY／SHOUT）才進混音

# 英文口白＋雙語講稿（「英文 ‖ 中文」）：Kokoro 本機、名字讀音詞典
python3 ${CLAUDE_SKILL_DIR}/scripts/tts_segments.py --input design/script.tts.md --gap 0.15 --lexicon "{creator_name}={讀音}" \
  --voice-map "host=kokoro:am_michael,ai=kokoro:af_heart|+5%" --combined-name combined.wav --out audio/voice
```

## Confirm

輸出八行摘要：Voice／Segments／Total／Rate（cpm、含停頓、停頓占比）／Reading（換字處數）／Level（逐句響度 VoiceSteadyLaw）／Timeline／Combined（原樣見 cases.ndjson）。
