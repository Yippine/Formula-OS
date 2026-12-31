---
name: video-highlights
description: "reframe 分類結果→亮點照片：highlights/＋接觸表＋AI 技術瑕疵審片（僅糊/截斷/遮擋）"
argument-hint: "<feature-set-dir> [ok | ok+sr | ng.<reason>] [--verdict FRAME=STATUS[@ai|@user][:reason]] [--by ai|user] [--select weighted|apex-first]"
layer: 5
user-invocable: true
blocked-by: [video-reframe]
blocks: []
references: []
related: [video-reframe, video-assemble]
type: tool
context-cost: heavy
scope: tool
---
# Video Highlights
## 定義
$$\text{Highlights} = \text{stills.py}(\text{候選→硬條件→評分→全域門檻→去重}) \to \underbrace{\text{AI 審接觸表（必經）}}_{\text{只駁技術瑕疵}} \to \text{stills.py 重跑}(\text{--verdict @ai}) \to \text{Confirm}$$
## 規則
$$R_1:\;\text{AI 審片只駁技術瑕疵}\{\text{motion blur},\text{body cut off},\text{occlusion}\}；\;\text{構圖／內容偏好}\notin\text{AI 權限}；\;∵\;\text{挑選主權屬使用者，AI 代判會蓋掉使用者意圖}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_2:\;\text{by:user 裁決}\succ\text{by:ai 裁決}\succ\text{auto}；\;\text{僅 by:user 跨重跑持久}；\;∵\;\text{重跑自 highlights.json 重讀，ai 裁決無持久層}；\;\text{執行者}=\texttt{stills.py}$$
$$R_3:\;\text{解碼單執行緒}\wedge\texttt{nice -n 10}\wedge\text{GPU}\le\sim35\%；\;∵\;\text{長時間重載曾致睡眠中 BSOD}；\;\text{執行者}=\text{自律}$$
$$R_4:\;\texttt{--select apex-first}=\text{EXPERIMENTAL}\Rightarrow\text{預設}\;weighted，\neg\text{推薦}；\;∵\;\text{驗證未選到使用者挑的頂點幀}；\;\text{執行者}=\text{自律（Pending iteration）}$$
## 架構
`scripts/stills.py`（候選→評分→去重→輸出）｜runtime＝`~/.venvs/fbcrop`｜輸出＝`highlights/`、`highlights.rejected/`、`highlights.json`、`highlights.contact.jpg`｜上游 `video-reframe`，下游 `video-assemble`
## 流程
## Step 0: Runtime
$$\text{python}=\texttt{\~/.venvs/fbcrop/bin/python}\;(\text{cv2, numpy, scipy；建立方式見 video-reframe Step 0})$$
## Step 1: Run（`scripts/stills.py`）
```bash
nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/stills.py --dir "<feature-set-dir>" [ok|ok+sr|ng.<reason>] [--top 5%] [--fps 10] [--select weighted]
```
$$\text{輸出（--dir 內；預設類別 ok 無後綴）}: \begin{cases}
\texttt{highlights/} & \text{kept + borderline 原生像素 JPEG} \\
\texttt{highlights.rejected/} & \text{rejected} \\
\texttt{highlights.json} & \text{合併分數＋每張 }review\{status\;kept|borderline|rejected,\;by\;ai|user,\;reason\} \\
\texttt{highlights.contact.jpg} & \text{全部照片依時間序；像素不動，狀態只用細框＋說明列色：kept 黑／borderline 琥珀／rejected 紅}
\end{cases}$$
$$\text{非預設類別} \to \texttt{highlights.<cats>}\;(\text{限定詞}\;\texttt{.}\text{，如 }\texttt{highlights.ok+sr},\;\texttt{highlights.ok+sr.rejected/},\;\texttt{highlights.ok+sr.json})$$
> `--dir`＝`<stem>/<nnn>-<fs>.v<K>/`（指定版，不另開版號）；照片自 4K 原片原生像素取（非 1080p 成片截圖），原片須保留。接觸表＝**總覽圖**（審片用，含 rejected），非對外拼圖；對外排版（欄×列、有／無標示兩版）不在本 skill。
選片：`--select weighted`（預設）＝銳度＋動作頂點＋姿態加權。評分以全部候選幀百分位正規化、單一全域門檻、0.5 s 去重（`--burst` 關閉）。
## Step 2: Verdict（`--verdict`，覆寫與持久化）
$$\texttt{--verdict FRAME=STATUS[@ai|@user][:reason]},\;\;STATUS\in\{kept, borderline, rejected\}；\;\texttt{--by}\;\text{設預設作者（預設 user）}$$
kept／borderline 可強制納入未被選中的幀；持久規則＝R_2。
## Step 3: AI 審片（MANDATORY，腳本之後必做）
$$\text{AI 檢視 }\texttt{highlights.contact.jpg}\to R_1；\;\textbf{禁止駁回}: \text{「沒有動作」「沒面向鏡頭」「臉沒露出」等構圖／內容偏好}$$
→ 以 `--verdict "<frame>=rejected@ai:<技術原因>"`重跑 stills.py；之後使用者改判用 `@user`。
## Pending iteration（尚未達標）
$$\texttt{--select apex-first} = \textbf{EXPERIMENTAL}：\text{銳度僅作糊度門檻，分數}=\text{動作頂點項}$$
- 驗證**失敗**（細節見 cases.ndjson）：需補 (1) **每鏡 top-1**（各鏡至少保證一張代表）；(2) **踢腿感知（kick-aware）的頂點項**。完成前預設維持 `weighted`，勿推薦 `apex-first`。
- 使用者 `@user` 強制納入的幀（weighted 分數低於門檻者）＝校準標準答案；下次 `/skill-update video-highlights` 以此驗證。
- `by:ai` 不自動重套（僅 `by:user` 持久，R_2）；每次重跑須重新傳 `--verdict …@ai`（或重審接觸表）。
## Resource law（資源律）
$$\text{依 R}_3;(\text{GPU}\le\sim 35\%；\text{本 skill 為 CPU 解碼})$$
> **警告使用者**：長時間 GPU 作業期間不可讓電腦睡眠（BSOD 事故見 cases.ndjson）。
## Confirm
```
✅ Highlights  {cats}  kept {n} / borderline {n} / rejected {n}（by ai {n}, by user {n}）
Dir: {nnn}-{fs}.v{K}/highlights{.cats}/  接觸表: highlights{.cats}.contact.jpg  紀錄: highlights{.cats}.json
```
$$\delta(\text{video-highlights}) = \text{stills.py} \to \text{AI 審接觸表} \to \text{--verdict @ai 重跑} \to \text{highlights}\{/,.rejected/,.json,.contact.jpg\}\;+\;\text{Pending}$$
