---
name: video-subtitle
description: "字幕管線：zh 轉錄｜en 可懂度 Gate + stable-ts 強制對齊（非翻譯）｜輸出 zh/en/bilingual 三軌。Trigger: 字幕, subtitle, srt, 對齊"
argument-hint: "<media_path> --lang zh|en [--slug <slug>] [--script <en_script>] [--burn] [--model large-v3-turbo]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [video-plan, video-update, video-package, voice-transcribe]
type: tool
context-cost: light
scope: tool
---

# Video Subtitle
## 定義
$$\text{VideoSubtitle} = \text{ValidateInput} \to \begin{cases} \text{zh path} & \text{Transcribe} \to \text{人工校對} \\ \text{en path} & \text{IntelligibilityGate} \to \text{ForcedAlign} \end{cases} \to \text{EmitBilingual} \to \text{Burn?} \to \text{EntityUpdate?}$$
## 規則
$$\text{SpacingLaw}: \text{zh 定稿同 video-rough-cut/scripts/zhfmt.spacing（CJK⟷半形英數補空格、CJK 夾半形標點轉全形）——rough-cut 已套用者免二次校對}$$
## 架構
腳本＝`scripts/bilingual_merge.py`、`scripts/clause_cues.py`、`scripts/dub_map.py`、`scripts/dub_map_cluster.py`、`scripts/dub_map_consts.py`、`scripts/dub_map_lattice.py`、`scripts/dub_map_probe.py`、`scripts/dub_review.py`、`scripts/en_gate_align.py`、`scripts/fit_split.py`、`scripts/gloss_align.py`、`scripts/resgate_client.py`、`scripts/semantic_cut.py`、`scripts/sub_metrics.py`、`scripts/test_distill.py`
## 流程
## Step 1: ValidateInput + EnvCheck
$$\text{ext} \in \{mp4,mkv,mov,webm,m4a,wav,mp3\}；\quad \text{Env} = \texttt{\textasciitilde/venvs/whisper/}\;(\text{faster-whisper} + \text{stable-ts；缺} \to \texttt{pip install})$$

## Step 2a: zh path（轉錄，導軌/定稿皆同）
$$\text{Transcribe}(\text{faster-whisper large-v3-turbo, word\_timestamps, VAD}) \to \text{cue 切分}(\leq 6s, \leq 22c) \to \texttt{\{stem\}.zh.srt} \to \text{人工快速校對（human-gate：ASR 錯字/術語）} \to \text{繁體定稿}$$

$$\text{GlossaryLaw}: \exists\,\texttt{.ai-core/videos/glossary.csv}(\text{wrong,correct,note；跨影片正字資產，rough-cut FIX 提煉累積}) \to \begin{cases} \text{hotwords} & correct\;\text{欄注入 initial\_prompt 提升辨識} \\ \text{正字建議} & wrong \to correct\;\text{命中處高亮供校對，}\textbf{不盲替換} \end{cases}$$

## Step 2b: en path（IntelligibilityGate → 強制對齊）
**前置**：`--script`＝英文稿（storyboard EN v2 節選或獨立檔）。

$$\text{MarkerClean（前置）}: \text{en 錄音先過 marker 清理}(\text{"cut cut" 疊詞孤立段偵測+重講錨定，同 video-rough-cut cutlist.py，}\texttt{--from-segs}\text{ 可用}) \to \text{清理後才進 IntelligibilityGate}$$

$$\text{IntelligibilityGate}: \text{Transcribe}(\text{en 錄音}) \to \forall\,\text{句}: \text{fuzzy}(\text{ASR 聽寫},\;\text{英文稿}) \to \begin{cases}
\text{sim} \geq 0.8 & \text{pass} \\
\text{sim} < 0.8 & \to \text{列入重錄清單（句號+稿文+聽寫文+時間點）}
\end{cases}$$

$$\text{Gate 出口}: \exists\,\text{重錄清單} \to \text{STOP 回報，使用者裁定}\{\text{重錄該句} \mid \text{接受續行}\}；\;\nexists \to \text{直進對齊}$$

$$\text{ForcedAlign}(\textbf{非翻譯}): \texttt{stable-ts align(en 錄音, 英文稿)} \to \texttt{\{stem\}.en.srt}\quad(\text{已知文本+音檔} \to \text{時間軸；MFA 為精度備援})$$

$$\text{Translate fallback（唯一殘存翻譯情境）}: \nexists\,\text{英文稿之舊素材補字幕} \to \text{LLM 逐 cue 譯}$$

### Step 2b′: DubReview 閉環（V6/V7/V9/V9a，scripts/dub\_map.py + dub\_review.py；重唸簇／鬼段／選 take 共用 video-rough-cut/scripts/takecore.py）
$$\text{Distill 前處理（raw 多 take 錄音}=\text{標點停頓+短語重唸習慣）}: \texttt{dub\_map.py distill}(\text{raw}\times\texttt{blocks.json}) \xrightarrow{\underbrace{\text{全檔 VAD 轉錄}}_{\text{文字權威·有上下文}}\times\underbrace{\text{SilenceLattice}}_{\text{時間權威·silencedetect 中點切+MARGIN\_CAP}}\times\underbrace{\text{align\_tokens\_mono}}_{\text{順序單調結婚·DRIFT\_WIN}}\to\text{詞gap細分+單元內重唸切分+相鄰破碎合併+順序窗救回（RESCUE\_TH）+取代裁決+script-anchored 雙鎖聚簇（num\_norm，dur-excess 第三鎖取最大 span）+靜音錨定修邊（trim\_to\_extent）+分級停頓（PAUSE\_PHRASE/BLOCK）拼接}} \texttt{clean.m4a}+\texttt{\{stem\}.segs.json}(\text{供 build --from-segs 免二次轉錄})+\texttt{\{stem\}.takes.json}(\text{全 take+junk+merges/rescued/trims+未覆蓋短語=補錄卡，不猜）}\quad[\texttt{--words-cache}\;\text{token 快取免二次轉錄，調參迭代用}]$$

$$\text{DistillLaw}: \text{歸屬／切點取證}=\text{能量域＋時間軸訊號}\succ\text{word-ts 絕對值（DTW 漂移、長靜音後可達 10s）}；\;\text{切點恆落軟靜音中點（repeat-split 須能量否決）}；\;\text{whisper 重唸抑制}\to\text{以 DUR\_EXCESS=span/期望時長 補文字軸盲點}；\;\text{低信單元（sim<0.65）以窗口重轉錄探針翻案}；\;\text{咳嗽驗收}=\text{能量域（burst 圖譜），不以 clean 軌重轉錄}；\;\text{救回限順序窗}\;\because\;\text{幻覺濾器誤殺誤聽句、遠處短語劫持}；\;\text{子切分首尾不沿用父界}\;\because\;\text{會把 -35\textasciitilde-30dB 死寂黏回（6.3s 級停頓）}；\;\neg\texttt{clip\_timestamps}\;\text{逐塊限域轉錄}\;\because\;\text{無上下文 clip 大面積 "Thank you." 幻覺}；\;`min\_silence\_duration\_ms`\;\text{只控 VAD 切塊不控輸出段界；全案例見 cases.ndjson}$$

$$\text{BlockMap（V9a，en 音軌真身}=\text{段}\to\text{音檔+起迄，補錄=改指標恆不拼軌）}: \texttt{dub\_map.py build}(\text{整檔 en 錄音}\times\texttt{blocks.json}) \xrightarrow{\text{marker 清理+DP 順序對齊+Gate 打分}} \texttt{\{stem\}.blockmap.json}$$

$$\text{對照頁}: \texttt{dub\_review.py}(\text{blockmap}) \to \text{dub-review.html}\;\{\text{zh 定稿}/\text{EN 稿}/\text{ASR 聽寫}/\text{sim 分數}/\text{詞級差異高亮}/\text{V7 時長徽章（DubFit 色帶}\leq5\%\text{綠}/5\text{-}10\%\text{黃}/>10\%\text{紅）}\} + \text{RETAKE 勾選審核碼} + \text{提詞卡籤（V9 補錄模式）} + \text{▶ 原音跳播（多音檔指標）}$$

$$\text{補錄閉環（V9 批次一檔制）}: \texttt{RETAKE: ids} \to \text{提詞卡照清單順序連續錄一檔} \to \texttt{dub\_map.py pickup}(\text{順序}\times\text{內容雙鎖切分歸位，}<0.5\text{ 標 mismatch 不猜}) \to \text{blockmap 指標更新}；\text{V9b 門檻}(\leq3\text{ 段}\wedge\leq30\%\text{，超標警告建議整支重錄}) + \text{PickupLaw}(\text{round}\geq3\to\text{稿診斷前置})$$

## Step 2c: SentenceReveal（TTS 口白片，`scripts/clause_cues.py`）
$$\text{SentenceRevealLaw}: \text{text-to-speech 時間軸}(\texttt{segments-timeline}+\texttt{word-timeline}，\text{gloss}=\text{雙語講稿 ‖ 右側}) \to \text{句塊（講稿 ／ 切開的同一句併回：gloss\_cont，或同角色、前段未收句、停頓}\leq0.85\,s\text{）} \to \text{一 cue}=\text{一句} \to \text{太長才切半（遞迴）}$$

$$\text{切點}=\text{子句標點}\approx\text{括號／引號整段邊界}\approx\text{講稿停頓}\succ\text{連接詞前}\succ\text{詞界（中文在虛詞後）}；\;\text{取最接近中點者}；\;\textbf{保護區不切}:〈〉《》「」『』（）()【】“”‘’\text{ 與成對 "…"、英文詞、中英混排詞組}；\;\text{譯文同步在比例最近的強切點切，切不開整句掛前半＋GlossCarry}$$

$$\text{門檻}=\text{英文}>42\text{ 字元／中文}>14\text{ 字（9:16 為 30／12）}\vee>5\,s\text{ 才切}；\;\text{只剩弱切點且}\leq1.2\text{ 倍上限}\to\text{整句不切}；\;\text{強切點半句}\geq0.6\,s、\text{其餘}\geq0.83\,s；\;\text{短於 0.83 s 的句子併下一句（譯文同步併）}；\;\text{lint 加 span\_cut（保護區被切斷）}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/clause_cues.py <vd>/audio/voice --stem <slug> [--aspect 9:16] [--order en-zh]
# → <vd>/subs/<slug>.clauses.json（HTML 合成逐 cue 顯示：人聲語言在上，--order auto）＋ .en.srt／.zh-TW.srt／.bilingual.srt（NamingLaw：語言碼 zh-TW；有 publish/ 時另發 publish/{slug}.{en,zh-TW}.v{N}.srt）
```

$$\text{ReadingSplitLaw（v7）}: \text{字幕}=\texttt{segments-timeline}.text\;(\text{顯示原字})；\;\neg\,say\;(\text{text-to-speech ReadingLaw 送 TTS 的換字，例「春節孩梅到」})；\;\texttt{word-timeline}\;\text{的 word 已由 TTS 換回顯示字}；\;\text{lint：cue 文字含 timeline 任一段 }say\text{ 片段而不含原字}\to\text{reading\_leak}$$

$$\text{GlossCarryLaw}: \text{雙語片譯文子句}<\text{主子句} \to \text{空譯文 cue 沿用上一 cue 譯文（同段或間隔}\leq1\,s\text{，延長顯示、下排不閃掉）}；\;\text{其餘空白}\to\text{lint zh\_empty}$$

> **SubsSyncLaw**：`--out` 指到 `subs/` 以外（如 `work/clauses`）時，輸出（clauses.json＋srt）自動同步複製到 `<片>/subs/`（build_v6 讀的位置，避免重配後組片吃舊 clauses）；`--no-sync` 關閉。
> 中文口白（無 gloss）同樣逐句出現；有 gloss 時中英成對。GlossCarry 沿用規則收在 clause_cues，comp 不必再各自補。字幕條用 compose-guide 選擇器（`#sub`／`[data-fos-sub]`）讓 lint V9 抓碰撞。

### Step 2c′: SemanticCutLaw＋NoFlickerLaw 產生器層（SSOT＝bilingual-layout-law §十、§十二；`scripts/semantic_cut.py`）
$$\text{切點}=\text{標點}\succ\text{保護區}\succ\text{語義邊界（白名單，詞內恆不切）}；\;\text{一行放得下}\Rightarrow\text{整段}；\;\text{同行同句}\to run\_\{zh,en\}+\text{停頓}\leq1.5\,s\text{ 橋接}；\;>1.5\,s\to\text{lint flicker}$$

- 所有影片適用：中文一句、英文兩句 → 中文同一 run 持續顯示、只換英文；不再產生 `從一張幾｜乎` 類切詞、`written in｜stone` 類介系詞收尾（排查見 formula §十、§十二）。
- **LeadIncompleteLaw（formula §十五）**：上行不得自成完整句、下行以「已經／正在／的……」修飾它（花園路徑：觀眾先收尾再重組）→ lint `garden_path`；首選改寫成上行明顯未完（停在「那些」），否則修飾詞留上行（「……夢想已經｜實現的人」）。

### Step 2d: BilingualLayoutLaw（SSOT＝`videos-contract/references/bilingual-layout-law.formula.md`）
$$\text{clause\_cues}=\text{SentenceReveal}\oplus\underbrace{\text{absorb}+\text{fix\_lead\_punct}}_{\text{PunctTailLaw：標點留上一句尾}}\oplus\underbrace{\text{realign\_gloss}}_{\text{GlossAlignLaw：語意單位 DP，寧重複不斷語義}}\oplus\underbrace{\text{line\_px}}_{\text{SingleLineLaw：每語一行}}\oplus\underbrace{\texttt{--order auto}}_{\text{VoicePrimacy：人聲語言在上}}$$

- 譯文切在「。？！；：，」後，「、」列舉與括號／書名號內不切；英文切三段、中文兩段時，第二段中文在後兩段英文下**重複顯示**（`zh_carry`）。
- `CLAUDE.md`、`3.5` 的句點非切點；切點後的「，、。」一律吸收回上一句。
- 生成端自動分段：`fit_split.fit_cues`（build_cues 內建）依 `sub_metrics` 實測寬，超界 cue 在語義單位處拆成多 cue（SemanticBreakLaw：副詞與動詞同單位、不切碎；SSOT 見 bilingual-layout-law §三之一）；`wrap` lint 改用實測寬。
- 新 lint：`lead_punct`（字幕以標點開頭）、`wrap`（估寬 > 1240 px／42 px 字級，9:16 為 900／46，會換兩行）、`zh_phrase_cut`（譯文子句超長、只能詞界補切 → 回講稿改寫）。
- `clauses.json` 多 `voice_lang`；`bilingual.srt` 與 `order` 依人聲語言自動排（中文人聲＝中上英下）。
- 術語括號註記：輔語言直接寫括號；主語言用 `{{（正式名）}}`＝字幕顯示、人聲不念（text-to-speech TermNoteLaw）。

## Step 3: EmitBilingual（三軌制）
$$\text{恆產出三檔}: \begin{cases}
\texttt{\{stem\}.zh.srt} & \text{中文單軌} \\
\texttt{\{stem\}.en.srt} & \text{英文單軌} \\
\texttt{\{stem\}.bilingual.srt} & \text{雙語軌（每 cue 兩行：人聲語言上／輔語言下，VoicePrimacy；以 en 時間軸為主，zh cue 按重疊率併入）}
\end{cases}$$

YT：三軌全掛 CC（bilingual 為建議預設）；CC 一次僅顯示一軌 → 雙語顯示恆靠 bilingual 軌。

### TimestampLaw（時間戳單源律）
$$\text{最終發布時間軸單源} = \textbf{EN 實錄}: \begin{cases}
\text{語音} & \text{僅英文（正式音軌）；中文錄音=前製草稿導軌，}\textbf{恆不進}\text{最終音軌} \\
\text{en.srt 時間戳} & = \text{ForcedAlign 對 EN 錄音實際講話時間（真實，非估算）} \\
\text{zh 字幕時間戳} & = \textbf{借用 en cue 時間戳}（\text{--paired 稿句順序配對}），\sim\text{中文錄音原始時間} \\
\text{zh 錄音之 srt} & \text{僅供粗剪/回填/字幕素材，不直接作發布字幕時間軸}
\end{cases}$$

## Step 4: Burn?（`--burn` → 抖音雙語燒錄版）
```bash
ffmpeg -i "{video}" -vf "subtitles={stem}.bilingual.srt:force_style='Fontsize=15,Alignment=2,MarginV=40'" -c:a copy "{OutDir}/{stem}.douyin.mp4"
```

## Step 5: EntityUpdate?
$$\exists\,\texttt{--slug} \to \text{Patch}(\text{主檔}[\texttt{video\_paths.py resolve}]: status \to dubbed,\;modified)$$

## Confirm
```
✅ Subtitles

Path:    {media_path}  Lang: {zh|en}
Gate:    {IntelligibilityGate: pass | N 句待重錄（清單）| —}
SRT:     zh + en + bilingual {| partial}
Burn:    {stem}.douyin.mp4 | —
Next:    zh→人工校對｜en→video-package 對時合成
```

---

$$\delta(\text{video-subtitle}) = \text{Validate+Env} \to \{\text{zh: Transcribe+校對} \mid \text{en: MarkerClean} \to \text{IntelligibilityGate}(\text{fuzzy} \geq 0.8 \mid \text{重錄清單 STOP}) \to \text{DubReview 閉環}(\texttt{dub\_map}+\texttt{dub\_review}+\text{RETAKE pickup}) \to \text{stable-ts ForcedAlign}(\textbf{非翻譯})\} \to \text{BilingualLayoutLaw} \to \text{EmitBilingual}(\text{三軌}) \to \texttt{--burn} \to \text{EntityUpdate?} + \text{Translate 僅剩無稿舊素材 fallback}$$
