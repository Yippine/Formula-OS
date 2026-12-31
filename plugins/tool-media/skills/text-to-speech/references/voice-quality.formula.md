---
title: "聲音品質閘：逐句語速＋故意慢句＋怪音＋喊聲＋有情緒的語助詞（i152 R3）"
persona: fos
created: 2026-11-22
scope: "所有影片（中文、英文、雙語），含已上傳片排查"
---

# 聲音品質閘（VoiceQualityGate）

$$\text{VoiceQualityGate}=\text{PerSegPaceLaw}\wedge\text{ZhPaceFromEnLaw}\wedge\text{StrayEdgeGate}\wedge\text{EmotiveInterjectionLaw}\wedge\text{ShoutGate}；\;\text{執行點}=\texttt{pace\_fit.py}（\text{語速}）\oplus\texttt{asr\_check.py}（\text{其餘}）；\;\text{全過才進混音}$$

## 一、PerSegPaceLaw：每一句都測，不是整部平均

$$\forall\,seg\in role:\;units(seg)\geq\{zh\,10,\;en\,8\}\text{ 音節}\Rightarrow rate(seg)=\frac{\text{音節}}{voiced\_sec}\in[lo(1-0.06),\;hi(1+0.06)]；\;\text{出界}\Rightarrow\text{該段 atempo 到中心}；\;\text{短段}\to\text{跟角色總量的倍率但不越過目標中心；短反應句（「No.」「Ooh!」）不單獨判，改由 ASR 與情緒檢查把關}；\;\text{任何段調完}\leq\text{閘逐句上限}；\;\because\text{整角色平均在範圍內，個別句仍忽快忽慢；詞數口徑看不出多音節句（SyllableUnitLaw）}；\;\text{執行}=`pace_fit.py --dir audio/voice`（\text{預設}\;`--mode seg`；`--mode role`＝\text{舊行為}）\to`pace-report.json`（\text{每角色}\;`segs[]`：rate／factor／judged／slow，\text{與}\;`seg_out`）；\;`--apply`\;\text{只調出界段，原檔備份}\;`pace-raw/`，\text{重跑從原檔算不疊加}$$

## 二、SlowIntent：故意講慢的句子怎麼判

$$slow(seg)=`【慢】`\vee`【重】`\vee`【落】`\vee`【情 哽咽|堅定】`\Rightarrow\text{下限放寬到 }lo\times0.85\text{、不往上拉}；\;\frac{\sum_{slow}voiced}{\sum voiced}>15\%\Rightarrow`WARN SLOW_OVERUSE`；\;\text{無標記句一律照正常範圍判，不以演算法猜語境}；\;\because\text{猜錯會放過真的拖沓句；不拉回中心否則標記白寫；超過 15％整部變慢，屬寫稿問題，回頭刪標記}；\;\text{寫稿者在行首寫}\;`【慢】`（\text{新標記，不改合成，只告訴語速閘「故意」；適用真理句、夢想句、高潮後落地句、哽咽句}；`【重】【落】【情 哽咽|堅定】`\text{本就是減速標記}）；\;\text{時間軸}\;`segments-timeline.json`\;\text{各段多}\;`marks`（emph／tone／soft／emotion／slow），`pace_fit`\;\text{靠它判定，不進快取鍵，加標記不重合成}$$

## 三、ZhPaceFromEnLaw：中文範圍怎麼比照英文定

$$rate_{zh}^{syl}=rate_{en}^{syl}\times\frac{\rho}{\sigma}\times(1+7\%)；\;rate_{en}^{syl}=177.5\text{ WPM（認可錨點）}\times\sigma\div60=\mathbf{3.93}\text{ 音節／秒}；\;\sigma=\text{音節／詞}=1.33（認可錨點稿實測，算法見 `syllable\_pace.py` 檔頭）；\;\rho=\frac{\text{中文字}}{\text{英文詞}}\big|_{\text{同義口白}}=1.60\text{（以原生中文口白量，}\neg\text{字幕 1.47）}$$

$$\text{同語義同時長：}3.93\times1.60/1.33=4.73\text{ 音節／秒（聽起來慢）}\to\times1.07=\mathbf{5.07}（\approx304\text{ 字／分，與舊推導同值，+7％照用：中文一字本就一音節，換單位不影響字數側}）；\;\text{範圍}=\texttt{complete\_gate.PACE}\times1.14：\text{中文主持人 4.75–5.51（中心 5.13）、UU 中文 4.85–5.70、英文主持人 3.66–4.21（中心 3.93）、UU 英文 3.33–4.21}；\;\text{逐句中英對照片另用 BilingualDensityLaw（中文時長}=\text{英文}\div1.07\text{）}；\;\text{範圍 SSOT}=`complete\_gate.PACE`，\text{改範圍須同改本節換算紀錄}$$

## 四、StrayEdgeGate：怪音 vs 語助詞

$$\text{語助詞／狀聲詞}\equiv\text{寫在講稿裡的音（保留，要聽得出情緒）}；\;\text{怪音}\equiv\text{ASR 在句首／句尾多聽到、講稿沒有的音}\Rightarrow`STRAY`\to\text{裁掉或重生}；\;\text{判準}=\text{講稿有無，不論聽起來像不像語助詞}（\text{句尾「那」聽成}\;Nah、\text{句首「區」聽成}\;Shh\;\text{皆怪音：未寫、也表達不出情緒}）；\;\text{中段多出的音仍歸}\;`ASR_MISMATCH`$$

$$\text{STRAY}\not\in`asr-allow.json`：\text{一般 allow 條目放不掉}；\;\text{真要留}\Rightarrow\text{寫進講稿（變成語助詞）}，\neg`stray_ok`\text{偷渡（只給人耳確認是 ASR 幻聽者，}`why`\text{ 必填）}；\;\because\text{漏網根因＝ASR 聽到了卻被整批 allow 放掉}；\;\text{修法}：\text{①裁掉（}`ffmpeg atrim`\text{ 到最後一詞結束＋60 ms，}`asr-check.json`\text{ 該段 }`words`\text{ 有逐詞時間）}\to\text{②裁不乾淨就刪該段 seg 重生（換種子）}\to\text{再跑}\;`asr_check`\;\text{到無 STRAY}$$

## 五、EmotiveInterjectionLaw：語助詞要聽得出情緒（583:91、141）

| 情緒 | 英文（美式慣例） | 中文 | 標記 |
|---|---|---|---|
| 驚訝 | *Whoa!*、*Wait, what?*、*Huh?!*、*Oh!*、*No way!* | 咦？、欸？！、哇、蛤？ | `【升】` |
| 驚訝＋擔心（發現糟了） | *Uh-oh.*、*Yikes.* | 糟了、欸……不妙 | — |
| 困惑 | *Hmm…*、*Huh?* | 嗯……、蛤？ | — |
| 開心、期待 | *Ooh!*、*Yay!* | 好耶、喔～ | `【升】` |
| 被抓包、自嘲 | *Oops.* | 啊糟、嘿嘿 | — |
| 猶豫、改口（「不是……」前） | *Uh…*、*Well…* | 額（念額頭的額 é，講稿寫「呃」自動換字；禁悶聲「痾」） | — |

- **禁用**：*Shh*／噓（英文和中文都是「叫人安靜」，不是驚訝）；句尾拖「那／Nah」；沒有字形的音（「區」）。
- 修法範例：誤用 *Shh* 的句改成驚訝句 *Wait, what? So the boss forgets the plan?!* ‖ 「咦？所以主管會忘記計畫？！」（驚訝＋擔心也可用 *Uh-oh*）。
- 份量與位置照 `ai-hamster.formula.md` VoiceColorLaw（每 2–3 句 ≥ 1、一句最多一個、放句首或句尾、不蓋術語）。
- 來源（字典釋義）：Merriam-Webster「whoa」（used to express surprise）、「uh-oh」（used to express alarm, dismay, or realization of a mistake）、「shh」（used to urge silence）；Cambridge Dictionary「huh」（used to express surprise or confusion）。

## 六、ShoutGate：喊可以，不能像嗆人（583:113）

$$\forall\,word\in seg:\;\Delta F0=12\log_2\frac{\widetilde{F0}_{word}}{\widetilde{F0}_{seg}}\geq7\text{ 半音（持續}\geq0.15\,s）\;\vee\;\Delta L\geq6\,dB\Rightarrow\texttt{SHOUT}$$

$$\text{ShoutRule}: \text{主判準}=\text{音高，響度輔助}；\;\because\text{「太大聲」多是音高爆衝，VoiceSteadyLaw 已拉平逐句響度，量響度量不到}；\;\text{持續}\geq0.15\,s\;\text{濾掉 pyin 瞬間八度誤判}；\;\text{硬判}\;`SHOUT`（\text{擋混音}）=\text{音高爆在句首}\vee\text{ASR 聽成帶「!」}\vee\Delta L\geq+6\,dB；\;\text{句中詞音高突出}\Rightarrow`SHOUT_CHECK`（\text{只列出、人耳複聽；常是持續八度誤判，約 +12 半音}）；\;\text{喊人典型}=\text{句首單字（}No!\text{）}；\;\text{門檻 7 半音}=\text{「可大聲、有情緒」上限（一般強調 2–5）}；\;\text{修法}：\text{①重生該段（換種子、拿掉}\;`【升】`\text{）}\to\text{②寫稿面改軟（單字否定開頭 }No.／\text{「不用。」}\to Nope\text{ —}／Not\text{ really.}／Actually\text{, no.）}\to\text{再跑到無 SHOUT}；\;\text{需 librosa（}`wc-tts`\;\text{venv 已有），}`--no-shout`\;\text{可關；實測範例見 cases.ndjson}$$

## 八、RedrawVsRewordLaw：重抽無效就改字

$$\text{TTS}(\text{同文字},\text{同參數})\approx\text{決定性}\Rightarrow\text{同段失敗第 2 次}:\;\neg\text{原句重抽}\to\{\text{改拼法}\mid\text{改句型}\mid\text{換字}\mid\text{併句}\}；\;\text{判法}=\text{新舊 wav md5 相同}\vee\text{ASR heard 與上輪相同}$$

- **名字念偏（NameReadingLaw 的修法順序）**：①先比新舊 `seg_*.wav` md5／`asr-check.json` heard，與上輪相同＝別再重抽；②使用者層 `name-pronunciation.json` 換讀音拼法，**連寫不加連字號**（`Will-ih-son` 會被 ASR 拆成 *Willis son*；`Willisun` 一次過）；③改句型：名字移到句首或換鄰字（「I'm {主持人名}」前後的連音會把名字拉偏）；④ASR 拼法與目標同音（如 *Yeping*／*Ye Ping* 對 Yee-ping）＝ASR 拼字差而非念錯，交本人人耳判，不算 FAIL 也不寫 allow。
- **名字讀音都白名單判**：只有「聽成目標讀音的拼法」算過，不在白名單即重生；**別用舊讀音黑名單掃描**（ASR 錯拼無窮，黑名單會漏掉名字的錯拼變體）；`asr-allow.json` 不放行任何名字變體，專名誤聽也不 allow（人耳確認不了）。
- **ASR 近音／閃音換字表（SubCoverage 反覆失敗）**：英文閃音與弱讀是 TTS 穩定行為，不是隨機變異；allow 只過 ASR 閘、不過字幕覆蓋閘（SubCoverageGate 用 ASR 詞對字幕）。⇒ 同段 SubCoverage／ASR_MISMATCH 且 heard 是近音詞 → **直接換不會閃音的同義詞（中文字幕不動）**，刪該段 allow 條目再重生，不原句重生第二次。已知案例：

| 講稿原字 | ASR 聽成 | 改用 |
|---|---|---|
| *writing (all that)* | *riding* | *typing (all that out)* |
| *feeds* | *fed* | 改句型讓動詞落在重音位，或換 *gives* |
| *wakes* | *wigs* | *wakes up*（補虛詞拉長母音） |
| 句中 *the*（弱讀被吞） | *a*／缺字 | 改 *this*／*that* 或去冠詞改寫 |

  新案例補進本表（同類案例先查表再動手）。
- **單字／極短獨立句會爆音（SHOUT）**：一兩個詞自成一段（*Ridiculous.*、*No!*、「不用。」）音高最容易爆衝或被八度誤判；寫稿面就**併入前後句**（*That's ridiculous, right?*、*No — not really.*），講稿寫作規則見 `video-script-template` 寫法規則 3.5；已配好的段先照 §六 修法，重生兩次仍 SHOUT＝改併句，不第三次重抽。
- **續跑快取會把舊音洗成新鍵（LegacyLexLaw）**：任何改「送 TTS 文字」的規則（讀音詞表、`reading.json`、念法修正）上線時，同輪掃所有未公開片受影響段的 wav mtime 早於上線時間者，移走重配；別只靠 `--resume`。
- **殘留 wav 先查時間軸**：NAME_FAIL／ASR_MISMATCH 的 heard 是舊台詞時，先查 `segments-timeline.json` 該 index 是否已成 `silence`（講稿插刪行致段號位移）；是＝把殘留 wav 移到 `_stale_*`，不重配、不排回。

## 七、排查方法（已上傳片）

```bash
# 在複本上跑，免動正式目錄的快取：複製 segments-timeline.json＋seg_*＋design/asr-allow.json
python3 ${CLAUDE_SKILL_DIR}/scripts/pace_fit.py --dir {copy}/audio/voice            # 看各角色 seg_out
$ASR_PYTHON ${CLAUDE_SKILL_DIR}/scripts/asr_check.py --out {copy}/audio/voice        # 看 STRAY／SHOUT
```

- 判讀：`seg_out` 非空＝有句子出界（列段號與 rate）；`STRAY n`＝怪音段數；`SHOUT n`＝喊太大段數。
- 已上傳片的排查結果寫在任務報告（`i152-R3/report.md`），第二段逐片修時照表處理；**使用者點名不重配的片只記錄不改**。
