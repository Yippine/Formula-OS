---
name: voice-extract
description: "從影音混音抽出指定講者純淨人聲並合併成 mp3：人聲分離＋詞級對齊毫秒切點＋去噪＋響度統一。Trigger: 抽人聲, 節錄配音, 語者音軌, voice extract."
argument-hint: "<media> [--ranges 11-38,0:57-1:02 | --transcript <txt> --speaker <label> | (無=整檔清理)] [--gap 0.7] [--merge 1.5] [--edge-conf 0.35] [--separate auto|on|off] [--out <mp3>]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: []
related: [voice-transcribe, text-to-speech, video-rough-cut]
scope: tool
---

# voice-extract
## 定義
$$\text{VoiceExtract} = \text{EnvResolve} \to \text{RangeSource} \to \text{Separate} \to \text{Align} \to \text{Refine} \to \text{Assemble} \to \text{Denoise} \to \text{Loudnorm} \to \text{Verify}$$
## 規則
$$\text{PrecisionLaw}: \text{人給秒} \to \text{AI 給毫秒（Align 詞界} \to \text{Refine 10 ms 能量）}；\text{切點 JSON 恆為毫秒}$$
## 架構
腳本＝`scripts/requirements.txt`、`scripts/resgate_client.py`、`scripts/resolve_env.sh`、`scripts/setup.sh`、`scripts/voice_extract.py`
## 流程
## Goal
給一支含背景音樂／噪音／多人對話的影音檔，指定某位講者的片段（手動時間區間，或逐字稿＋講者標籤），產出一支只留該講者、音量平穩、段間有呼吸間隔的純淨人聲 mp3，並附毫秒級切點 JSON。

---

## Steps
### Step 1: EnvResolve
$$\text{EnvResolve} = \texttt{scripts/resolve\_env.sh} \to \{PYTHON,\; DFN\_DIR\} = \begin{cases} \texttt{\$VOICE\_EXTRACT\_PYTHON},\; \texttt{\$VOICE\_EXTRACT\_DFN\_DIR} & \text{env 指定（可指向任何既有 venv／runtime）} \\ \texttt{\{skill\}/.venv},\; \texttt{\{skill\}/.dfn} & \text{env 缺席 → 曾執行 setup.sh} \\ \emptyset & \to \text{執行 } \texttt{scripts/setup.sh} \text{ 自建後重試} \end{cases}$$

$$\text{DEPS} = \text{missing} \to \texttt{setup.sh}；\quad DFN\_DIR = \emptyset \to \text{Denoise 降級略過（fail-soft，不阻斷）}$$

> Skill 本體不寫死任何專案路徑；機器差異全由兩個環境變數承載（venv 與 deep-filter 二進位為不同產物，故分開）。

### Step 2: RangeSource
$$\text{RangeSource} = \begin{cases} \texttt{--ranges}\;\text{"a-b,c-d"} & \text{人工比對的秒或 mm:ss（信心高、精度到秒）→ 交由 Align/Refine 補到毫秒} \\ \texttt{--transcript} + \texttt{--speaker} & \text{解析 } \texttt{語者 N (mm:ss)} \text{ 行；turn}_i = [t_i, t_{i+1})，\text{相鄰同講者合併（來源為手機粗分離，邊界品質受限）} \\ \emptyset & \text{整檔單段清理模式：單人錄音去頭尾靜音＋停頓壓縮＋去噪＋響度} \end{cases}$$

### Step 3: Separate（demucs htdemucs\_ft，Python API 逐視窗）
$$\text{WindowLaw}: \forall r \to \text{只讀取 } [r_s - pad, r_e + pad] \text{ 局部音訊（}\texttt{sf.read(start,stop)}\text{）},\; \text{分離／能量／對齊皆在視窗內} \Rightarrow \text{RAM} \propto \max|r|,\; \text{與檔長無關（整檔載入 100 min 會 OOM 137）}$$

$$\text{Separate}(auto) = \text{取首區間附近 60 s 樣本} \to \text{ratio} = 10\log_{10}\frac{E_{no\_vocals}}{E_{vocals}} \to \begin{cases} > -25\,\text{dB} & \text{用 vocals stem（有配樂／環境音）} \\ \leq -25\,\text{dB} & \text{保留原混音（乾淨會議錄音，避免分離失真）} \end{cases}$$

### Step 4: Align（faster-whisper word timestamps）
$$\text{Align}(r) = \text{transcribe}([r_s - pad,\; r_e + pad],\; \text{words}) \to \text{inside} = \{w \mid r_s - tol \leq \text{mid}(w) \leq r_e + tol\} \to (w_{first}.s,\; w_{last}.e)$$

$$\text{EdgeConf}: \text{inside 頭尾連續 } p(w) < 0.35 \text{ 的詞剔除}\quad(\text{多人同時說話／他人殘句在 Whisper 上表現為低信心})$$

> 詞界決定「講者歸屬」：區間邊緣的他人台詞自然被排除。`--strict` 跳過此步只用能量。
> 限制：無 diarization 時，完全同時的重疊語音只能部分削弱；來源時間戳越準（人工比對 > 手機自動），成品越乾淨。

### Step 5: Refine（能量包絡 10 ms）
$$\text{Refine}(s,e) = \begin{cases} db[s] \leq THR & \to s \leftarrow \text{向內第一個有聲幀} \\ db[s] > THR \wedge \exists\,\text{靜音} \in [s-0.25, s] & \to s \leftarrow \text{靜音後一幀（貼齊語音起點）} \\ db[s] > THR \wedge \nexists\,\text{靜音} & \to \text{hard}：\text{講者交接的連續語音，鎖定詞界不外擴，改用 50 ms 淡入} \end{cases} \quad(e\;\text{對稱})$$

$$THR = \begin{cases} -38\,\text{dBFS} & \text{vocals stem（底噪} \approx -88\text{）} \\ \text{clip}(\max(P_{10}+15,\;P_{90}-25),\;-55,\;-30) & \text{原混音，且先做視窗級 DFN 去噪再取能量（手機操作雜音會被誤判為語音）} \end{cases}$$

### Step 6: Assemble
$$\text{Blocks}(seg) = \text{能量語音區塊}(\text{停頓} < 1.5\,s \text{ 合併},\; < 0.15\,s \text{ 丟棄}) \to \text{去頭尾靜音（逐字稿末輪無下一講者時區間延伸到檔尾，藉此截斷）} + \text{段內長停頓壓成 gap}$$

$$\text{Assemble} = \forall block: \text{pad}(60\,ms \mid 0\;\text{if hard}) \to \text{fade}(30 \mid 50\,ms) \to \text{RMS} \to -20\,\text{dBFS} \;\Rightarrow\; \text{concat}(\text{gap} = 0.7\,s)$$

### Step 7: Denoise（DeepFilterNet3，`deep-filter -D -a 30`）
$$\text{Denoise} = \text{48 kHz 升頻} \to \text{deep-filter}(\text{延遲補償},\; \text{衰減上限 30 dB}) \to \text{殘留伴奏／嘶聲清除}$$

### Step 8: Loudnorm
$$\text{Loudnorm} = \text{highpass}(70\,Hz) \to \text{EBU R128 兩段式}(I=-16\,\text{LUFS},\; TP=-1.5,\; LRA=9) \to \text{mp3}(320k,\; \text{mono},\; 44.1k)$$

### Step 9: Verify
$$\text{Verify} = \text{ASR}(\text{out.mp3}) \to \text{逐段文字對照} + \text{實測 LUFS／TP} \to \text{Confirm}；\;\text{發現他人台詞} \to \text{調 } tol \text{ 或以 } \texttt{--ranges} \text{ 鎖點重跑}$$

---

## Usage
```bash
PY=$(bash scripts/resolve_env.sh | sed -n 's/^PYTHON=//p')
$PY scripts/voice_extract.py "<video.mp4>" --ranges "11-38,0:57-1:02" --label 男主角
$PY scripts/voice_extract.py "<meeting.m4a>" --transcript "<meeting.txt>" --speaker "語者 5"
$PY scripts/voice_extract.py "<solo-recording.m4a>"            # 整檔清理模式
```

## Confirm
```
✅ voice-extract
Out:       {out.mp3}  ({duration}s, {segments} 段, gap {gap}s)
Cutpoints: {out_切點.json}
Loudness:  {lufs} LUFS / {true_peak} dBTP   Separated: {yes/no}
Verify:    {ASR 逐段文字}
```

## Roadmap（未來方向，非本版範圍）
$$\text{Diarize} = \text{pyannote／NeMo 自動講者分離} \to \text{取代 transcript 依賴}；\quad \text{Speaker-ID} = \text{以參考音色 embedding 自動挑講者}$$

---

$$\delta(\text{voice-extract}) = \text{EnvResolve}(\texttt{\$VOICE\_EXTRACT\_PYTHON},\texttt{\$VOICE\_EXTRACT\_DFN\_DIR} \mid \texttt{setup.sh}) \to \text{RangeSource}(\texttt{--ranges} \mid \texttt{--transcript+--speaker}) \to \text{Separate}(\text{demucs},auto) \to \text{Align}(\text{whisper words}) \to \text{Refine}(\text{energy},\text{hard-boundary}) \to \text{Assemble}(\text{gap}) \to \text{Denoise}(\text{DFN3}) \to \text{Loudnorm}(-16) \to \text{Verify}(\text{ASR})$$
