---
name: voice-transcribe
description: "逐字稿/轉錄：上傳音頻或影片檔 → Whisper 純逐字稿（不啟用 AI 摘要）。Trigger: 逐字稿, 轉錄, transcribe, 轉寫."
argument-hint: <file_path> [--model tiny|base|small|medium|large] [--lang chinese|english|auto] [--domain <domain>]
user-invocable: true
layer: 5
type: tool
context-cost: light
blocked-by: []
blocks: []
references: []
related: [note-create, audio-create, audio-update]
scope: tool
entry: note-from-audio
---
# voice-transcribe
## 定義
$$\text{VoiceTranscribe} = \text{ValidateInput} \to \text{CheckService} \to \text{Upload} \to \text{ExtractText} \to \text{OutputNote}$$
## Goal
上傳本地音頻／影片檔 → 呼叫 `voice-text-processor` 外部 API（`enable_llm=false`）→ 回傳 Whisper 純逐字稿，寫入 note 或印出文字。
**不啟用** AI 摘要、說話人分離（預設關閉）。
---
## 規則
$$R_1:\;enable\_llm=false\wedge enable\_diarization=false\;\text{固定}；\;∵\;\text{本 skill 只產 Whisper 純逐字稿，摘要與分離屬他 skill}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_2:\;\text{每次執行 register 一次，}client\_id/api\_key\;\text{只存記憶體}；\;∵\;\text{憑證為 session 級、不落檔}；\;\text{執行者}=\text{自律（SecretHygiene）}$$
$$R_3:\;\text{呼叫方為 audio-create／update}\Rightarrow\text{raw\_text 回寫 audio md}\;\neg\;\text{note-create}；\;∵\;\text{逐字屬 audio，整理後才是 note（audio-contract TranscriptLaw）}；\;\text{執行者}=\text{自律}$$
## 架構
外部服務 `voice-text-processor`（`http://localhost:3082/external/v1`：`auth/register`→`audio/process`）｜輸出 `note-create`／`audio-create`／`audio-update`｜入口 `note-from-audio`
## Steps
### Step 1: ValidateInput
$$\text{ValidateInput}(file) = \begin{cases}
\sim\!\exists\;file & \to \text{ERROR: 請提供錄音檔路徑} \\
\text{ext} \notin \text{ALLOWED} & \to \text{ERROR: 不支援格式，支援} \{wav,mp3,m4a,flac,aac,ogg,wma,mp4,avi,mov,mkv,webm,wmv,flv\} \\
\text{size} > 100\text{MB} & \to \text{WARN: 檔案超過 100 MB，可能被拒} \\
\text{Pass} & \to \text{繼續}
\end{cases}$$
### Step 2: CheckService
$$\text{BASE\_URL} = \texttt{http://localhost:3082/external/v1}$$
$$\text{CheckService} = \text{POST } \text{BASE\_URL}/\text{auth/register} \to \begin{cases}
201 & \to \text{取得 session client\_id + api\_key，繼續} \\
\text{連線失敗} & \to \text{ERROR: voice-text-processor 未啟動} \\
& \quad \text{Dev 路徑：} \texttt{{PROGRAM_BASE}/voice-tools/voice-text-processor} \\
& \quad \text{啟動指令：} \texttt{./manage.sh start-dev}
\end{cases}$$
$$\text{RegisterOnce}: \text{每次執行呼叫一次 register}，\text{client\_id/api\_key 存於記憶體}$$
### Step 3: Upload
$$\text{Upload}(file,\;opts) = \text{POST } \$VTP\_BASE\_URL/\text{audio/process}$$
$$\text{固定參數}: \{enable\_llm=false,\;enable\_diarization=false\}$$
$$\text{可選參數}: \begin{cases}
whisper\_model & = opts.model \mid \texttt{base} \\
language & = opts.lang \mid \texttt{chinese} \\
\end{cases}$$
$$\text{Header}: \{X\text{-}Client\text{-}ID: client\_id,\; X\text{-}API\text{-}Key: api\_key\}$$
### Step 4: ExtractText
$$\text{ExtractText}(response) = \begin{cases}
status = success & \to response.transcription.raw\_text \\
status \neq success & \to \text{ERROR: } response.error
\end{cases}$$
### Step 5: OutputNote
$$\text{OutputNote}(text,\;opts) = \text{note-create}(text,\;domain = opts.domain \mid \text{ContentInfer}(text))$$
> 呼叫方為 `audio-create`／`audio-update` 時：不 note-create，raw\_text 回寫該 audio md 的 `## 逐字稿`（audio-contract TranscriptLaw：逐字屬 audio，整理後筆記才是 note）。
---
## Confirm
```
✅ Transcription complete

File:     {filename}  ({duration}s)
Model:    {whisper_model}
Words:    {word_count}
Output:   {note path}
```
---
$$\delta(\text{voice-transcribe}) = \text{ValidateInput}(file,\;size,\;ext) \to \text{RegisterOnce}(\text{BASE\_URL}) \to \text{Upload}(enable\_llm=false) \to \text{ExtractText}(raw\_text) \to \text{note-create}(domain \mid \text{ContentInfer})$$
