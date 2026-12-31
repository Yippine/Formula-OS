---
name: demo-video-produce
description: "手冊→完整 demo 成片（口白+配速錄製+字幕）薄編排。Trigger: demo 影片, 教學影片生成, demo produce."
argument-hint: "<manual.md> <url> [--slug <slug>] [--voice zh-TW-HsiaoChenNeural]"
layer: 5
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [text-to-speech]
related: [demo-video-record, text-to-speech, video-package, video-subtitle]
scope: tool
---
# demo-video-produce
## 定義
核心同步策略見
`.ai-core/tasks/260708-demo-video-automation/agents/i3_orchestrator.def.md`（TTS 先行、錄製配速、
音軌按實際步起點組裝、SRT 直生、禁止事後對時）。
## 規則
$$R_1:\;\text{編排薄接線，不重寫底層（text-to-speech／demo-video-record）；∵ 單一出處防漂移；執行者＝自律}$$
$$R_2:\;\text{音畫同步 by construction：TTS 先行、錄製配速（pace=d_a+0.3s）、SRT 直生；∵ 事後對時必偏；執行者＝assemble.py}$$
$$R_3:\;\textbf{SingleLineLaw}\text{（畫面恆單行字幕：長句拆成逐行獨立 cue，非兩行同框；行首禁則、行寬 ≤20 全形字）}\wedge\textbf{WordBoundaryLaw}\text{（行切換點}=t_v[n]+\text{行首詞之 WordBoundary 實測 offset，來源 text-to-speech word-timeline.json；禁寬度／字數佔比估算）；∵ 中英混排時寬度}\perp\text{音節，估算必偏 0.4s+；執行者＝assemble.py}$$
$$R_4:\;\text{燒錄版缺字型→記錄原因，軟字幕版照出；∵ 不 block 整體流程；執行者＝assemble.py}$$
## 架構
`scripts/assemble.py`；呼叫 text-to-speech（`tts_segments.py`）→ demo-video-record → assemble；related＝video-package／video-subtitle。
## ConsentLaw 承接
$$\text{調用即同意（text-to-speech ConsentLaw，引用不複寫）}\Rightarrow \sim\exists\;\text{channel 判斷，恆放行 AI 配音}$$
## Step 1: Narration（AI 依手冊撰寫分段口白）
$$\text{Narration}[1..n] \leftrightarrow \text{ManualSteps}[1..n]（\text{一步一段，語意對應，供後續 step-timeline 索引對齊}）$$

寫成 JSON 陣列 `[{"text": "..."}]`，段數必須與後續錄製腳本的 act_click/act_type 呼叫數一致。
## Step 2: TextToSpeech（呼叫既有 skill，不重寫）
```bash
python3 ${CLAUDE_SKILL_DIR}/../text-to-speech/scripts/tts_segments.py \
  --input narration.json --voice zh-TW-HsiaoChenNeural \
  --out {out_dir}/tts
```

$$d_a[n] = \text{segments-timeline.json}[n].duration\_sec（\text{實測，非估算}）$$
## Step 3: DemoVideoRecord（帶配速參數）
$$\text{pace\_durations}[n] = d_a[n] + 0.3s \to \text{傳入 demo-video-record}（\text{每步最短停留}）$$

呼叫 `demo-video-record` 現場撰寫錄製腳本，per-step `min_duration=pace_durations[n]`。
## Step 4: Assemble（音軌組裝 + SRT + mux）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/assemble.py \
  --video {out_dir}/demo.mp4 \
  --step-timeline {out_dir}/step-timeline.json \
  --tts-timeline {out_dir}/tts/segments-timeline.json \
  --word-timeline {out_dir}/tts/word-timeline.json \
  --tts-dir {out_dir}/tts \
  --out {out_dir} --slug {slug}
```

$$\text{Assemble} = \text{AudioMix}(\text{adelay@}t_v[n] + \text{amix}) \to \text{SRT}(\text{SingleLineLaw}) \to \text{Mux}(\text{軟字幕 mov\_text} \oplus \text{燒錄版})$$

## Step 5: Emit
$$\text{Output} = \{ \texttt{\{slug\}.mp4}（\text{軟字幕}）,\; \texttt{\{slug\}.burned.mp4}（\text{燒錄，可選}）,\; \texttt{narration.srt},\; \texttt{step-timeline.json} \}$$
## Confirm
```
✅ Demo video produced

Slug:      {slug}
Soft-sub:  {out_dir}/{slug}.mp4
Burned:    {out_dir}/{slug}.burned.mp4 (or: 失敗原因)
SRT cues:  {n}
配速驗證:  {N}/{N} 步 t_v[n] 實際停留 >= d_a[n]
```

$$\delta(\text{demo-video-produce}) = \text{ConsentLaw} \to \text{Narration} \to \text{TextToSpeech}(d_a[n]) \to \text{DemoVideoRecord}(d_a+0.3s) \to \text{Assemble}(\text{音軌@}t_v[n] \to \text{SRT 直生} \to \text{mux}) \to \text{Emit}$$
