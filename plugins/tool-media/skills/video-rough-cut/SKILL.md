---
name: video-rough-cut
description: "raw 錄影→AI 粗剪：轉錄（繁體律）→cut list→review.html 三態人審→渲染；OTIO 出口接 Resolve。Trigger: 粗剪, rough cut, 剪片"
argument-hint: "<raw_video> [--slug <slug>] [--render] [--export otio|xml]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [video-plan, video-package, video-subtitle]
type: tool
context-cost: light
scope: tool
---
# Video Rough Cut
## 定義
$$\text{RoughCut} = \text{Transcribe} \to \text{CutListGen} \to \underbrace{\text{人審 review.html}}_{\text{唯一必經 human-gate}} \to \text{Render} \mid \text{Export}$$

> 核心設計（w4 裁定）：AI 只做機械判斷（靜音/贅字/重複句），人只做「逐字稿三態標色」低認知負荷審核（看文章不看片）；cut list CSV=決策 SSOT，review.html=單向投影，改 CSV 重渲染秒級。
## 規則
$$R_1:\;\text{CSV=剪輯決策 SSOT}\wedge\text{segs.json=逐字稿 SSOT}\wedge\text{review.html=單向投影，禁雙向同步}；\;∵\;\text{雙向同步使審核結果分叉}；\;\text{執行者}=\text{自律（review.py）}$$
$$R_2:\;\text{人審}=\text{唯一必經 gate}\wedge\text{綠態僅人可產生，AI 只做機械判斷}；\;∵\;\text{低認知負荷、看文章不看片}；\;\text{執行者}=\text{自律（cutlist.py）}$$
$$R_3:\;\text{轉錄出檔}\Rightarrow\text{OpenCC s2twp}\circ\text{zhfmt.spacing，嚴禁簡體}；\;∵\;\text{繁體律與 SpacingLaw}；\;\text{執行者}=\text{自律}$$
$$R_4:\;\text{素材含錄屏}\Rightarrow\texttt{/video-redact}\;\text{先掃，exit 2 停下重錄}；\;∵\;\text{螢幕畫面可能外洩}；\;\text{執行者}=\text{自律}$$
$$R_5:\;\text{語速異常只提示不阻擋}\wedge\text{畫面秒級自動嵌回恆否決}；\;∵\;\text{使用者自決}\wedge\text{畫面=主時間軸}；\;\text{執行者}=\text{自律}$$
## 架構
`scripts/`＝cutlist.py→review.py→render.py（align.py／reshoot.py／takecore.py 旁支）；無 hook；ledger＝`.ai-core/videos/glossary.csv`；上下游＝video-redact、video-subtitle（dub_map.py）、video-plan。
## Step 0: Redact（素材含錄屏時）
$$\text{RedactLaw}（R_4）: \text{馬賽克版取代原檔進 Step 1}$$
## Step 1: Transcribe
$$\text{faster-whisper}(\text{word\_timestamps}) \xrightarrow{\text{OpenCC s2twp（繁體律：嚴禁簡體出檔）}} \xrightarrow{\text{zhfmt.spacing（SpacingLaw：CJK⟷半形英數補空格、CJK 夾半形標點轉全形）}} \texttt{\{base\}.segs.json}\quad(\text{與 video-subtitle 共用 venv 工具鏈})$$
## Step 2: CutListGen（scripts/cutlist.py）
$$\text{候選} = \begin{cases}
\textbf{marker（主軸）} & \text{疊詞口令}\{\text{zh}「重來重來」,\;\text{en "cut cut"}\}\;\text{孤立成段（嵌句中}\neq\text{marker）} \to \text{廢棄}[\text{重講錨定起點},\;\text{marker 尾}] \\
\text{silence} & \text{無語音區間} > 1.5s（\text{VAD；首尾} > 0.8s） \\
\text{filler} & \text{贅字詞表}\{嗯, 啊, 呃, 那個, 就是說...\}\;\text{獨立出現} \\
\text{retake（backstop）} & \text{全域相似度比對}(\text{rapidfuzz}) \geq 0.75\;\text{之重複意群} \to \textbf{保留最後一次}，\text{前次列刪除候選（禁窗口制：take 常隔數十段，260705 實測窗口必漏；marker 覆蓋段不入比對；實測精確率 3/5 故降級為 backstop，顯式 marker 為主）}
\end{cases}$$
$$\text{MarkerLaw}: \text{錨定} = \text{marker 後首句往前找最相似起點}(\geq 55\text{，近似平手取最近，回看不跨上一 marker}) \to \text{fallback} = \text{marker 前最近} > 1.5s\;\text{停頓邊界} + \text{低 confidence（再失敗僅刪 marker 留人審）}；\text{操作紀律四步} = \text{備好重講起點} \to \text{畫面就緒才喊} \to \text{喊完停半秒} \to \text{從句首乾淨重講}$$
$$\text{輸出} \texttt{\{stem\}.cutlist.csv}: \text{start, end, reason, confidence, preview\_text, keep(空=刪)}；\texttt{--from-segs segs.json}\;\text{迭代/自測免重轉錄}$$
### Step 2.5: ScriptAlign（scripts/align.py，∃ 口播稿才跑）
$$\text{align.py}(\texttt{segs.json} + \text{稿句 txt}) \to \forall\,\text{seg 三帶}: \begin{cases} \text{hit}(\geq 88) & \to \textbf{直接採稿文}（text{=}稿句，asr{=}原文保留） \\ \text{near}(60\text{-}87) & \to \text{不改字，附 ref 稿句供人裁（唸錯 vs ASR 錯，文字層不可分辨，聽力範圍壓縮至此帶）} \\ \text{off}(<60) & \to \text{判定稿外 ad-lib，人自行潤字} \end{cases}$$
$$\text{SSOT 律}: \texttt{segs.json}\;\text{文字欄}=\text{本片逐字稿唯一權威（寫入路徑僅二：align pass + FIX 回寫）}；\texttt{cutlist.csv}\;preview\_text=\text{生成時快照，恆不回寫}$$
$$\text{GlossaryFlow}: \text{FIX 中可重用詞對（人名/術語）} \xrightarrow{\text{AI 提煉}} \texttt{.ai-core/videos/glossary.csv}(\text{跨影片正字資產}) \to \text{video-subtitle 消費（hotwords+正字建議）}$$
### PaceCheck（語速健檢，advisory：**只提示不阻擋、不進 cut list**）
$$\forall\,\text{段}(dur \geq 3s): \text{pace} = \frac{\text{字數}}{dur} \times 60 \to \begin{cases}
150 \leq \text{pace} \leq 220 & \text{正常（中文教學參考帶）} \\
> 220 & \text{[偏快] 提示：英文配音時長恐被拖累} \\
< 150 & \text{[偏慢] 提示}
\end{cases} \to \texttt{\{stem\}.pace.txt}$$
$$\text{不阻擋律}: \text{語速異常} \nRightarrow \text{重錄/重剪；使用者自決}\{\text{順手重錄} \mid \text{留作下次改進參考}\}$$
## Step 3: 人審（human-gate，唯一必經）——review.html 三態逐字稿
$$\text{scripts/review.py}(\texttt{segs.json} + \texttt{cutlist.csv}\;[+\texttt{scenes.json} + \texttt{pace.txt} + \texttt{--audio}]) \to \texttt{\{base\}.review.html}\;(\text{自包含免網路})$$
$$\text{P1 音檔跳播（r05 連續播放）}: \texttt{ffmpeg -i raw -vn -c:a copy \{base\}.review.m4a}\;(\text{單音檔，}\textbf{禁逐段切檔}) \xrightarrow{\texttt{--audio}} \text{header 單鍵連續播放}+\text{紅色廢棄段自動跳過}+\text{藍系播放中高亮}+\text{手勢空間分離}(\text{時間戳/行留白=跳播}\perp\text{文字本體=編輯})——\text{補「≈稿待裁帶必須用耳朵」最後一哩（音檔與 html 同目錄）}$$
$$\text{三態律}: \begin{cases} \text{白（一般色）} & \text{中性：AI 未標、人未動} \\ \text{紅+刪除線} & \text{剪除：AI 原判（silence/retake/fumble 徽章）} \vee \text{人〔✂剪除〕手動標記} \\ \text{綠} & \textbf{僅人操作可產生}：\text{〔保留〕否決 AI 剪除建議} \end{cases}$$

呈現：逐字稿連續可讀＋對齊三帶徽章（✓稿/≈稿+稿句/稿外）＋✎就地改字＋靜音佔位卡＋重錄雙向配對錨點＋成片時長即時預估＋localStorage 保存。審完按〔複製審核結果〕得審核碼三行（`KEEP:` 否決列＋`CUT:` 手動加剪＋`FIX:` 改字 diff），貼回對話由 AI 回寫：KEEP/CUT→CSV、FIX→segs.json＋提煉 glossary（R_1）。不需逐幀看片。
## Step 4: Render / Export
$$\texttt{--render}: \text{scripts/render.py 讀確認後 CSV} \to \text{ffmpeg segment+concat（無損切軌）} \to \texttt{\{stem\}.roughcut.mp4}$$
$$\texttt{--export otio|xml}: \text{auto-editor} \to \text{OTIO/Premiere XML} \to \text{DaVinci Resolve 免費版（格式相容最佳）} \mid \text{LosslessCut（輕量微調）接手}$$
$$\text{迭代律}: \text{不滿意} \to \text{改 CSV} \to \text{重跑 --render（秒級，不重轉錄）}；\text{精修=optional exit ramp 非必經}$$
$$\text{PickupLaw}: \text{AI 處理 RETAKE 補錄時查 block map 輪次，round} \geq 3 \to \text{補錄清單}\textbf{前置}\text{「稿診斷+改稿草案」（最常見根因=字數預算超標），禁純重試；無硬上限（使用者主權）}$$
$$\text{SceneReshootLaw（V13 三層修復階梯）}: \begin{cases} \text{音軌層（壞聲音）} & \to \texttt{video-subtitle/scripts/dub\_map.py pickup}\;(\text{段/改指標/全自動}) \\ \textbf{鏡層（壞畫面整鏡可重演）} & \to \texttt{scripts/reshoot.py}\;(\text{RESHOOT 分鏡卡}\to\text{連續補拍一檔，鏡間停}\geq2s\to\text{ASR}\times\text{順序雙鎖切分}\to\text{concat 三段嵌回+該鏡下游重跑；split/embed=TODO 骨架；重唸偵測共用核心 scripts/takecore.py，dub\_map 同源}) \\ \text{幀層（鏡太長只壞幾幀）} & \to \texttt{--export otio} \to \text{Resolve/LosslessCut 手動} \end{cases}；\text{秒級畫面自動嵌回=恆否決（V13a）}$$
## Step 5: EntityUpdate?
$$\exists\,\texttt{--slug} \to \text{主檔}[\texttt{video\_paths.py resolve}]: status \to rough\text{-}cut$$
## Confirm
```
✅ Rough cut

Raw:      {raw_video}（{dur}s）
Cut list: {N} 候選（silence:{n} filler:{n} retake:{n}）→ 預估剪除 {sec}s
Review:   {base}.review.html ← 人審三態標色 → 審核碼貼回
CSV:      {base}.cutlist.csv（SSOT）← 回寫後 --render
Output:   {roughcut.mp4 | otio | 待人審}
```

---
$$\delta(\text{video-rough-cut}) = \text{Transcribe}(\text{segs.json，OpenCC s2twp 繁體律}) \to \text{CutListGen}(\textbf{marker 疊詞口令主軸}(\text{孤立成段+重講錨定，fallback 停頓邊界}) + \text{silence}{>}1.5s + \text{filler 詞表} + \text{retake 全域相似度}{\geq}0.75\text{ backstop 保留末次}) \to \text{review.html 人審（唯一 gate，三態：白中性/紅剪除/綠=僅人可否決；}\texttt{--audio}\text{ 單音檔時間戳跳播；審核碼 KEEP/CUT 回寫 CSV=SSOT）} \to \text{Render}(\text{ffmpeg 秒級，可迭代}) \mid \text{Export}(\text{OTIO/XML} \to \text{Resolve/LosslessCut 接手}) \to \text{EntityUpdate?} + \text{PickupLaw}(\text{RETAKE round}{\geq}3 \to \text{稿診斷前置，禁純重試})$$
