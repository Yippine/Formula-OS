---
persona: fos
---

# BilingualLayoutLaw：雙語字幕與卡片版面律

> 消費方：`video-subtitle`（clause_cues）、`video-endcard-template`（下一步卡＋收尾卡）、`text-to-speech`（顯示不念註記）、`teach-style`（預告對話段）、`video-shot-template`（主持人佔位立板）、`video-audit`（BilingualGate 機械閘）。
> 原話與日期見 `videos-contract/resources/ledgers/cases.ndjson`（law＝BilingualLayoutLaw）。

$$\text{BilingualLayoutLaw}=\text{VoicePrimacy}\wedge\text{EqualSubSize}\wedge\text{PunctTailLaw}\wedge\text{SingleLineLaw}\wedge\text{GlossAlignLaw}\wedge\text{TermNoteLaw}\wedge\text{OutroRevealLaw}\wedge\text{NameLaw}\wedge\text{NextQuestionsLaw}\wedge\text{NameCardLaw}\wedge\text{NoFlickerLaw}\wedge\text{UnifiedSubLaw}\wedge\text{SemanticCutLaw}\wedge\text{EndcardInvariantLaw}\wedge\text{UiCaptionLaw}\wedge\text{LeadIncompleteLaw}\wedge\text{SemanticBreakLaw}$$

## 一、VoicePrimacy（人聲語言為主）

$$\begin{aligned}&primary=\text{人聲語言}(\text{TTS 講稿主語言}；`clauses.json`.voice\_lang)；\;\forall\,\text{字幕、文字卡、按鈕、icon 標籤、挖坑小卡、版權聲明、佔位立板}:\;primary\to\text{上方或左方},\;secondary\to\text{下方或右方}\\ &\text{AI 大腦頻道}=\text{英文人聲}\Rightarrow\text{英文在上、中文在下}；\text{中文人聲片反之}；\text{左右並排同理}(\text{英文人聲：英左中右；中文人聲：中左英右})；\text{閘}=\text{L3}(`clauses.json` `order`)\wedge\text{L3b}(`bilingual.srt`\;\text{每 cue 首行語言}=\text{人聲語言})\\ &\text{字幕中英字級統一}(\text{同 px；顏色可主白、輔淡灰})；\text{文字卡、按鈕依該幕 UI 設計，輔語言可小一級，順序不得顛倒}\\ &\text{UI 文字英主中輔}(\text{SSOT}=\text{teach-style teach-ui-catalog §14 UiLangLaw})：\text{英文人聲片的影片 UI}(\text{表格格子、四柱副標、圖上標記、邊標籤、板書})\;\forall\,\text{中文}\exists\,\text{英文}；\text{擠就只留英文}；\text{只留中文}\Rightarrow\text{UiGate U13 FAIL}；\because\text{中文單獨出現}=\text{主語言缺席}\\ &\text{機制}：`clause_cues.py --order auto`(\text{預設；依 voice\_lang 排 bilingual.srt 與 clauses.json order})；\text{片尾段 }`render_outro.py`\text{ 讀 }`lang`(\text{spec}\succ\text{cues json}\succ\text{頻道 profile }`lang`)；\text{佔位立板依片語言取 }`host-placeholder-bilingual-{en|zh}.png`\end{aligned}$$

## 二、PunctTailLaw（標點留在上一句尾）

$$\begin{aligned}&\forall\,cue:\;text[0]\notin\{，、。；：！？,.;:!?）」』》〉】”’\}；\;\text{切點}=absorb(\text{切點})\;(\text{吸收其後標點與收尾括號})；\text{開頭的刪節號}(`……`／`...`)\text{ 不在此限}\\ &\text{保護區「」收尾邊界不得被當切點、逗號不得被推到下一句}；\text{機制}=`clause_cues.absorb`(\text{所有切點})\wedge`fix_lead_punct`(\text{保底搬回上一 cue 尾})\wedge\text{lint }`lead_punct`\end{aligned}$$

## 三、SingleLineLaw（每語一行，實測寬度）

$$\begin{aligned}&\forall\,cue,\,lang:\;px_{\text{實測}}(text)\leq\text{列寬}\;(16{:}9=1240\,px\text{、字級 }42\,px；9{:}16=900\,px\text{、}46\,px)；\;px_{\text{實測}}=\text{PIL 以渲染字型量}\;(\text{IBM Plex Sans 500｜Noto Sans TC 500／700＋字距 }0.05／0.06\,em)\\ &\text{量尺 SSOT}=`video-subtitle/scripts/sub_metrics.py`(\text{對 Chrome 實量誤差}<0.5\%)；\text{含中文的整行}(\text{含其中英文字母})\text{ 都用 Noto Sans TC 字形＋字距套到每個字元}；\text{判寬只認實測，}\because\text{估寬會漏算英文夾雜、大寫與全形標點}\\ &\text{超界}\Rightarrow\text{BilingualGate L2 FAIL 碼 }`SUB-OVERFLOW`；\text{量不到字型時退回估寬}\times1.08\text{ 並在訊息標明}；\text{生成端 }`clause_cues.build_cues`\text{ 內建 }`fit_split.fit_cues`：\text{超界即自動在語義單位處拆成兩個 cue}(\text{時間軸依實測寬比例分割；另一語言放得下就兩個 cue 都重複顯示}=\text{GlossCarry，放不下才一起切})\\ &\text{超界後果}=\text{字幕框折成第二行}(\text{中英各兩行最多四行，不越出 1920 px 畫面})；\text{不縮字級}；\text{解法順序}：\text{①講稿譯文每子句}\leq14\text{ 字}\to\text{②fit\_split 自動拆}\to\text{③仍超出才回講稿壓短}\\ &\text{英文 }`.`\text{ 只有後接空白／結尾／中文／收尾引號才算句界}(`CLAUDE.md`、`3.5`、`e.g.`\text{ 不切})\end{aligned}$$

## 三之一、SemanticBreakLaw（斷句：不切碎）

$$\begin{aligned}&\text{切點}\in\{\text{。？！}\succ\text{；：}\succ\text{，、}\succ\text{連接詞／介系詞之前（英）}\succ\text{子句起頭詞之前（中）}\succ\text{詞界}\}；\;\text{禁切：冠詞／介系詞／連接詞／助動詞之後、英文詞／數字／檔名／保護區中間、「的了著過嗎呢吧啊」開頭（虛詞往左依附）}\\ &\text{依據}=\text{Netflix／BBC 字幕規範}(\text{全文摘要見 cases.ndjson，law＝SemanticBreakLaw})：\text{最高語法節點斷、同一語義單位不拆}(\text{冠詞與名詞、形容詞與名詞、主詞代名詞與動詞、助動詞／否定與動詞})；\text{句子跨 cue 不加刪節號或破折號，有 2 秒以上停頓才用}\\ &\text{特例}(\text{前句自成完整句、後句以已經／正在／的開頭})：\text{副詞}(\text{已經／正在／就／才／還／都／也／又／再／將／曾})\text{與其後動詞同屬一個語義單位}\Rightarrow\text{寧在副詞之前切，不把副詞掛上一 cue 尾}；\text{上一 cue 尾可有逗號、不補句號}(\because\text{避免讀成已結束})\\ &\text{真找不到任何一行放得下的切法才把副詞掛尾}(\text{最後手段，成本 }+3\text{，lint 可抓})；`xxxx已經`／`xxx`\text{ 式切法違反同一語義單位不拆；兩 cue 都自成完整句}\Rightarrow\text{改到更早的逗號處切，仍不行回講稿改寫}\\ &\text{機制}=`fit_split.best_split`(\text{成本}=\text{切點類型}+\text{兩半實測寬超界罰}+\text{平衡}+\text{上列罰則})；\text{測試 }`video-subtitle/scripts/tests/test_fit_split.py`\end{aligned}$$

## 四、GlossAlignLaw（中英不必逐段對齊，但不能斷語義）

$$\begin{aligned}&\text{譯文}\xrightarrow{\text{語意單位}}U=\text{split}(\text{。？！；：，—})\setminus\{\text{、列舉},\text{保護區}\}；\;\text{DP 單調對齊}(U\to cues)：cost=|P_i-G_j|+brk(\text{句號 0}<\text{；0.02}<\text{，0.06}<\text{：0.08})+0.02\cdot\text{重複}+\text{超長罰}\\ &\text{一組譯文單位可跨數個主語言 cue 重複顯示}(`gloss_carry`)：\text{寧可重複，不斷語義}；\text{列舉中間斷開}\Rightarrow\text{禁止}；\text{句數相同}\to\text{逐句對齊}，\text{不同}\to\text{整塊對齊}\\ &\text{單位超過上限}(\text{略超}\leq1.2\text{ 倍且一行放得下}\to\text{不切})\text{ 才在詞界補切，優先序}=\text{「、」後}\succ\text{保護區邊界}\succ\text{前綴虛詞}(\text{都就也還把被讓給從向對到而但所因如才又再會要能可})\text{之前}\succ\text{助詞}(\text{的了著過嗎呢吧啊})\text{之後}；\text{前綴虛詞之後不切}\to\text{lint }`zh_phrase_cut`\text{ 提醒回講稿改寫}\end{aligned}$$

## 五、TermNoteLaw（術語白話＋括號正式名，字幕顯示、人聲不念）

$$\text{白話詞}\oplus（\text{正式名}）：\begin{cases}\text{輔語言（譯文，不念）} & \text{直接寫括號：}`小幫手（子代理／subagent）`\\ \text{主語言（會念）} & `{{…}}`\text{ 顯示不念：}`小幫手{{（子代理／subagent）}}`\end{cases}$$

$$`{{…}}`\text{ 內容進字幕 }`text`\wedge\neg\text{ TTS}(`say`)\wedge\neg\text{ ASR 回聽參考}(\text{timeline 多 }`spoken`\text{ 欄})；\;\text{每片同一術語只在第一次出現加註}；\text{括號算進字幕寬度}(\text{SingleLineLaw})\text{，放不下就讓括號獨佔下一 cue 的譯文}；\text{英文人聲片}(\text{AI 大腦})\text{ 譯文為中文且不念}\to\text{中文直接括號}，\text{英文主語言通常直接用正式名}(`subagent`)\text{，白話詞放譯文}$$

## 六、OutroRevealLaw（下一步卡＋收尾卡）

| 段 | 規則 |
|---|---|
| 下一步卡底部字幕 | 人聲語言在上，中英同字級（`next.sub.size`，預設 40 px），逐句隨聲音出現 |
| 收尾卡標語（左半部） | 就是字幕：中英**都逐句亮起**（依人聲時間比例），人聲語言在上；中英句數相同時成對上下排（英上中下），否則主語言塊在上、輔語言塊在下 |
| 收尾卡底部字幕 | **不另加**（左半部已是字幕，同字兩遍反而亂）；結尾語起點即隱藏底部字幕 |

$$\text{頻道結尾語中英行}(\text{creator-profile }`tagline_lines`)\text{ 須逐句對應人聲}(\text{英文人聲片英文行}=\text{實際念的英文全句，不得縮寫})$$

## 七、NameLaw（署名只用頻道名）

$$\forall\,\text{影片產物}(\text{講稿、字幕、endcard yaml、說明欄、片尾 config.js、成片設定}):\;\neg\,\text{forbid\_terms}；\;\text{署名}=\text{頻道名}（`creator_name`）；\;\text{禁用詞清單}=\text{creator-profile 片尾卡 yaml 區塊 }`endcard.forbid_terms`(\text{個人名不進 skill})；\;\text{執行者}=`render_endcard.py`(\text{版權署名命中即拒渲})\wedge\text{BilingualGate N1 全目錄掃描}$$

## 八、NextQuestionsLaw（下一步卡問題數與 UU 回應）

$$\begin{aligned}&\text{候選}=\text{complete 式展開}(\geq5\text{ 題，寫 }`design/next-questions.md`)\xrightarrow{\text{打分：核心度＋觀眾想問＋銜接下一片}}\text{挑前 3}；\;|pits|=3\;(\text{預設})\;\vee\;1\;(`pits_core`\text{ 寫明為何單題極核心})；\;|pits|\geq4\Rightarrow\text{FAIL}\\ &\text{主持人挖坑句唸出 3 個方向}(\text{每個}\leq12\text{ 字})，\text{小卡 3 張}；\text{2 題只在 complete 展開後真的只剩 2 題時用，並在 }`pits_reason`\text{ 寫原因}(\text{BilingualGate 給 WARN})\\ &\text{UU 收尾句多樣化}(\text{吐槽、反問、接梗、選邊、耍賴})；\text{固定句「兩個都要聽／I want both」類}\Rightarrow\text{FAIL}(\text{BilingualGate Q3：跨片相似度}\geq0.8\text{ 或命中套句})；\text{格式}=`next-questions.md`\text{ 如下}\end{aligned}$$

```
| # | 問題（zh） | en | 核心 | 想問 | 銜接 | 選 |
|---|---|---|---|---|---|---|
| 1 | AI 的記憶放在哪？ | Where does AI keep a memory? | 5 | 5 | 5 | ✓ |
```

## 機制對照

| 規則 | 機制 | 位置 |
|---|---|---|
| VoicePrimacy／EqualSubSize（字幕） | `--order auto`、clauses.json `voice_lang` | `video-subtitle/scripts/clause_cues.py` |
| PunctTail／SingleLine／GlossAlign | `absorb`、`fix_lead_punct`、`realign_gloss`、lint `lead_punct`／`wrap`／`zh_phrase_cut` | 同上 |
| TermNote | `{{…}}` 顯示不念 | `text-to-speech/scripts/tts_segments.py`、`zh_reading.py`、`asr_check.py` |
| OutroReveal | `lang`、`next.sub.size`、標語成對逐句亮 | `video-endcard-template/scripts/render_outro.py`、`assets/{outro,next,copyright}.js` |
| NextQuestions | pits 數、`next-questions.md`、UU 收尾句多樣 | `teach-style` OutroBlock、BilingualGate Q1–Q3 |
| 全部機械閘 | `bilingual_gate.py {製作目錄｜vN}` | `video-audit/scripts/` |

## 九、NameCardLaw（名稱卡位序＋稱謂）

$$\text{card}(r)=\langle zh,\,en\rangle\;(\text{cast.md 介紹卡「中／英」任意順序})\xrightarrow{\text{引擎依 }primary\text{ 重排}}\begin{cases}primary=en: & `<b>`en`</b>`\;/\;`<span>`zh`</span>`\\ primary=zh: & `<b>`zh`</b>`\;/\;`<span>`en`</span>`\end{cases}；\;px(zh)\geq30$$

| 角色 | 中 | 英 | 依據 |
|---|---|---|---|
| host | AI 帥哥 {本人名} | {NAME} · AI HEARTTHROB | 自嘲式稱謂（實值見本人人格外型帳）；英文取同樣自嘲效果的 heartthrob，格式比照 UU「名 · 稱謂」 |
| pet | AI 寵物 大 UU | BIG UU · AI PET | 沿用 |

$$\begin{aligned}&\text{所有 UI 版面}(\text{名稱卡、佔位立板、字卡、挖坑小卡、版權})\text{ 同一條 VoicePrimacy}；\text{機制}=\text{kit }`v6-engine.js`\text{ 名稱卡段}(\text{偵測 CJK 決定哪行是中文，不信 cast.md 書寫順序})；\text{樣板 }`cast.template.md`\text{、creator-profile }`cast`\text{ 表}\\ &\text{適用所有影片}：\text{稱謂}=\text{pet 一律全名 }`AI 寵物 大 UU`／`BIG UU · AI PET`(\text{只改 UU→大 UU／BIG UU，「AI 寵物」「AI PET」不動})；\text{host 也必有名稱卡}(\text{外型未定案也照顯示})；\text{機制}=\text{kit }`build_v6.py`\text{ 讀 cast.md 時自動把 }`UU`／`· UU`\text{ 正規化成全名}\\ &\text{時機}(\text{每角色全片只亮一次})：\text{①會進客廳}(\text{sofa})\text{的角色}=\text{自己第一次出現的客廳幕，幕首 }+0.4\text{ s 起亮 3.2 s}(\text{同幕者同時亮})\text{，之後再進客廳、一般幕頭貼都不亮}(\text{只有 }`reflash===true`\text{ 才恢復再進客廳時閃 1.6 s})；\text{②從未進客廳的角色}=\text{標題後第一次以頭貼開口時亮 3.2 s；③片頭標題段}(0\text{–}1\text{ s 淡入})\text{內不亮卡；④客廳卡遇幕尾或第一次切鏡頭提前結束}\\ &\text{引擎}(\text{已實作})：\text{事件表由 }`video-create/assets/v6-kit/namecard-events.js`(\text{純函數 }`planNameCards`\text{，測試 }`assets/v6-kit/tests/test_namecard_events.py`)\text{ 規劃，}`v6-engine.js`\text{ 依事件表顯示}；\text{片頭標題段長度}=`spec.title_end`(\text{預設 1.0 s})；\text{sofa 事件不超出所屬幕}\\ &\text{排查}：\text{抽每角色第一次進客廳幕 }`t0+0.6`\text{（從未進客廳者抽第一次頭貼開口 }`+1 s`\text{）的幀，名稱卡須在；pet 卡文字須含 }`大 UU`／`BIG UU`；\text{驗證}=\text{抽名稱卡出現幀}(`FIRST[r].t+1`)\text{截圖，英文人聲片上行必為拉丁字母}\end{aligned}$$

## 十、NoFlickerLaw（同句不閃爍）

$$\begin{aligned}&\forall\,k:\;line_L(k)=line_L(k{-}1)\wedge t_0(k)-t_1(k{-}1)<0.35\,s\Rightarrow run_L(k)=run_L(k{-}1)\;(\text{該行不重新淡入、不熄滅，只換另一行})；\text{兩個方向都適用}(\text{英文同句、中文換句亦同})；\text{GlossAlignLaw 的 }`gloss_carry`\text{ 同句重複，渲染端須合併成一段 run}\\ &\text{機制}=\text{kit }`v6-engine.js`\;`RUNS()`\text{＋}`lineOp()`(\text{每行各自淡入、底框取兩行較大值})；\text{驗證腳本}=(`noflicker_test.js`：\text{同句跨 cue 不透明度恆 1、另一行重新淡入})\\ &\text{產生器層}：`clause_cues`\text{ 輸出 }`run_zh`／`run_en`(\text{同 id}=\text{同一段})，\text{段內停頓}\leq1.5\text{ s}(`HOLD_GAP_S`)\text{ 直接把前一 cue 的 end 延到下一 cue 的 start}(\because\text{中英停頓常落在 0.41–1.21 s，大於 0.35 s 會判成兩段而閃})；\text{kit }`build_v6.py`\text{ 把 run id 帶進 timeline}(`rzh`／`ren`)\text{，}`v6-engine.js`\;`RUNS()`\text{ 優先用 run id，舊資料退回「同字＋停頓}<1.5\text{ s」}\\ &\text{停頓}>1.5\text{ s 仍同句}\to\text{lint }`flicker`(\text{回講稿縮停頓或併句})；\text{機制}=`video-subtitle/scripts/semantic_cut.py mark_runs`；\text{排查}=\text{對每部片 }`clauses.json`\text{ 跑 }`mark_runs`(\text{或重跑 clause\_cues})\text{ 看 }`flicker`；\text{舊片 timeline 找「同一行同字、}t_0-\text{前 }t_1\geq0.35\text{ s」即會閃處}\end{aligned}$$

## 十一、UnifiedSubLaw（字幕一套到底）

$$\begin{aligned}&\text{正片字幕}\equiv\text{下一步卡底部字幕}\equiv\text{收尾卡標語}：\text{灰底 }rgba(6,8,18,.62)\text{ 圓角 12}\;\wedge\;\text{白字（輔語言淡灰）}\;\wedge\;px(primary)=px(secondary)；\;\text{差別只在 }primary\text{ 在上／左}\\ &\text{中文人聲片}(\text{心靈科學、八字})=\text{英文人聲片完全對調，中英仍同字級}\\ &\text{下一步卡挖坑小卡}：\text{人聲語言 36 px、輔語言 32 px}(\text{中文永不小於 32 px；版權聲明與 CC 授權宣告除外})；\text{卡片流式堆疊、等間距 }`next.pit.gap`(\text{PitFlowLaw})\text{，卡間虛線連線長度一致}\\ &\text{收尾卡標語}：`render_outro.tag_rows`\;`equal_size`(\text{預設開})\text{ 中英取同一字級；每行灰底膠囊}；\text{機制}=`video-endcard-template/assets/{outro.html,outro.js,defaults.yaml}`\text{、}`scripts/render_outro.py`\text{；kit }`v6-engine.css`\;`#sub`\end{aligned}$$

## 十二、SemanticCutLaw（語義斷句）

$$\begin{aligned}&\text{切點}\in\text{標點}\succ\text{保護區邊界}\succ\text{語義單位邊界}；\;\forall\,\text{切點}:\neg\,\text{詞內}；\;\text{單位一行放得下}(\leq1.5\times\text{上限}\wedge px\leq\text{列寬})\Rightarrow\text{整段不切}；\;\text{否則 }A\mid BC\;\vee\;AB\mid C；\text{逗號、句號後換下一句字幕，一句或半句太長才依語義切，絕不切斷詞}\\ &\text{中文語義邊界白名單}(`semantic_cut.zh_word_ok`)：\text{助詞／連接詞之後}(\text{的了著過嗎呢吧啊是和與及或且並})\text{、前綴虛詞之前}(\text{都就也還把被讓給從向對到而但所因如才又再會要能可在往當})\text{、名詞片語起頭}(\text{一／這／那／每／幾＋量詞})\text{之前、「、」之後、中英交界}；\text{固定詞}(\text{幾乎、一樣、一起、可以、因為……})\text{內不切}；\text{有 jieba 時再加分詞保險}；\text{字與字之間}\notin\text{預設切點}\\ &\text{英文只切空白}；\text{前一詞是冠詞／介系詞／所有格／助動詞}(\text{a、the、in、of、to、for、your、will……})\text{ 不切}\\ &\text{對齊}(\text{GlossAlignLaw 補充})：\text{一行放得下的整包譯文不再罰「超長」}；\text{多個譯文單位整包重複到多個 cue 加罰}(`lump`)\text{，讓 }`目標一樣，`\leftrightarrow`Same goal,`\text{、}`但下一步做什麼，有三種決定的方法。`\leftrightarrow\text{第二句}\\ &\text{機制}=`video-subtitle/scripts/semantic_cut.py`(`zh_word_ok`\text{、}`en_space_ok`\text{、}`mark_runs`)\text{、}`clause_cues.split_candidates`\text{、}`gloss_align.{gloss_units,phrase_cuts,_step_cost}`\text{；測試 }`scripts/tests/test_semantic_cut.py`\\ &\text{排查}：\text{重跑 }`clause_cues.py <vd>/audio/voice --out /tmp/…`\text{，比對舊 }`subs/*.clauses.json`\text{ 的 zh／en 欄有差即該片需重出字幕；或掃舊 clauses.json 找 cue 尾與下一 cue 頭能拼成固定詞（例「幾｜乎」）與英文 cue 以介系詞收尾}\end{aligned}$$

## 十三、EndcardInvariantLaw（收尾卡固定 vs 可客製）

| 類 | 項目 | 規則 |
|---|---|---|
| **不變**（所有影片一致，單片 yaml 不得覆蓋） | 使用者簽名照（照片卡位置、大小、外框）、大 UU 噴金幣（coins 變體與節奏）、字幕呈現（灰底膠囊、白／淡灰字、**同一字級**）、版權聲明、收尾人聲音檔 | 字級鎖定：`tagline.lock_px`（**同頻道同一值**、各頻道可不同，見 §十四；超寬 → 語義折 ≤ 2 行，不縮字）；人聲＝預錄固定音檔直接播放 |
| **可客製**（每片可不同） | `next.fx`／html 特效（星星、問號、火花……）、渲染方式（背景粒子、轉場、慢推幅度）、挖坑小卡內容 | 只能透過 `next.fx`、`presets/next-fx/*`、`zoom` 等欄位改 |

$$\begin{aligned}&\text{鎖字級}：`defaults.yaml`\;`tagline.lock_px`(\text{預設 36})\to`render_outro.tag_rows`\text{ 中英全用此值；換字級}=\text{改 }`lock_px`\text{ 全頻道一起換}；\text{折 2 行仍超寬 }`render_outro`\text{ 擋}(\text{ValueError})\text{，改句子拆短}；\because\text{依最長行縮字會使各片字級各異}；\text{測試 }`video-endcard-template/scripts/tests/test_outro_layout.py`\\ &\text{OutroVoiceLaw}：\text{收尾卡人聲}(\text{「我是\{主持人\}……」／}`I'm {host}, …`)\text{ 不再每片 TTS}；\text{預錄一次固定音檔}(\text{主持人名讀音依 creator-profile }`creator_name`\text{ 的 TTS 讀音，逐字對齊不可走音})\text{，放 creator-profile 片尾卡資產}(`endcard.outro_voice.{en,zh}`)\text{，template 直接播放；每片只對齊時間軸}\\ &\text{排查}：\text{抽每部已上傳片收尾卡 }`voice_end−1 s`\text{ 幀量標語字高；聽收尾人聲 ASR 對主持人名讀音；兩者與基準片不同}\Rightarrow\text{該片需重拼片尾}\end{aligned}$$

## 十四、UiCaptionLaw（UI 字幕：收尾卡標語、UI 字卡）

$$\text{UI 字幕}\neq\text{底部字幕}:\begin{cases}\text{收尾卡標語} & px=\text{lock\_px}(ch)\wedge\text{超寬語義折}\leq2\text{ 行}\wedge|sec|>0\\ \text{UI 短語}(\leq\text{一行}\times1.15) & \text{縮一級放成一行，不換行}\\ \text{UI 字卡（疊在畫面上）} & \text{灰底膠囊}\vee\text{描邊陰影（CardPlateLaw）}\end{cases}；\;\text{底部字幕}=\text{SingleLineLaw 不變}$$

$$\begin{aligned}&\text{OutroTaglineSize}：`lock_px`\text{ 為頻道層}(\text{creator-profile }`endcard.channels.{ch}.tagline.lock_px`；\text{心靈科學 48、AI 大腦沿用 36})；\text{字級統一}=\text{同頻道統一}，\text{單片 spec 覆寫會被 }`render_endcard.resolve`\text{ 還原}；\text{結尾語少字的頻道可放大}\\ &\text{TaglineWrapLaw}：`defaults.yaml`\;`tagline.wrap_rows: 2`；`render_outro.wrap_rows`\text{ 中文優先「，、；：」後、英文只切空白且前一詞非冠詞／介系詞；折不進 2 行才擋}\\ &\text{BilingualOutroGate}：\text{標語缺輔語言行}\Rightarrow`render_outro`\text{ 拒渲}；\because\text{頻道簽名欄無英文}\Rightarrow\text{每個頻道在 profile 給齊 }`tagline_lines`\text{ 中英逐句對應}；\text{順序仍 VoicePrimacy}(\text{中文人聲中上英下；心靈科學英文人聲片英上中下})\\ &\text{UI 短語單行}：\text{UI 字卡裡的單一短語寧縮一級也不換行；整段結尾語才走 TaglineWrap，兩條不衝突}\\ &\text{CardPlateLaw}：\text{疊在畫面}(\text{圖、影片、粒子})\text{上的中英字卡}\Rightarrow\text{灰底膠囊}(\text{UnifiedSubLaw 同色})\vee\text{描邊陰影}；\text{kit 元件預設帶底，}`ui_gate`\text{ 對比檢查擴到 UI 字卡}(\text{已實作 B6})：`v6-engine.js`\text{ title／big 恆描邊、image／clip 幕自動灰底膠囊；UI 短語}\leq1.15\text{ 倍可用寬自動縮一級單行；UiGate U7 擋 image／clip 幕 }`plate: False`(\text{teach-ui-catalog §7})\\ &\text{排查}：\text{收尾卡抽 }`voice_end−1 s`\text{ 幀，標語兩語都在、字級}=\text{該頻道 lock\_px；UI 字卡抽首幀看有無底}\end{aligned}$$

## 十五、LeadIncompleteLaw（斷句不讓觀眾先收尾）

$$\begin{aligned}&\forall\,\text{相鄰 cue }(a\mid b),\;a\text{ 無句末標點}:\;\neg\big(a\text{ 可自成完整句}\wedge b\text{ 以修飾成分起頭（已經／正在／曾經／的／所……）}\big)；\;\because\text{先收尾再重組＝花園路徑}\\ &\text{中文關係子句「修飾語在前、名詞在後」}：\text{首選改寫成上行明顯未完}(\text{上行停在指示詞})；\text{不改寫時選「上行留未完訊號」的切法}(\text{「已經｜實現」是詞界，SemanticCutLaw 不禁})\\ &\text{機制}=`video-subtitle/scripts/semantic_cut.py garden_path／garden_lint`(`clause_cues`\text{ lint }`garden_path`)；\text{測試 }`test_semantic_cut.py::test_garden_path_lead_incomplete_law`；\text{人稱見 }`teach-style`\text{ PersonShiftLaw}\end{aligned}$$
