---
name: demo-video-record
description: "手冊+URL → AI 現場寫 Playwright 演示腳本錄屏成 mp4+timeline。Trigger: demo 錄製, 錄 demo, demo record."
argument-hint: "<manual.md> <url> [--pace-durations pace.json] [--out <dir>]"
layer: 5
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [browser-verify, demo-video-produce, text-to-speech]
scope: tool
---
# demo-video-record
## 定義
$$\text{DemoVideoRecord} = \text{EnvCheck} \to \text{ManualParse} \to \text{PaceResolve} \to \text{ScriptGen}(\text{AI 現場撰寫}) \to \text{Run} \to \text{Finalize}$$

$$\text{分工}: \text{browser-verify}(\text{驗收/斷言}) \perp \text{demo-video-record}(\text{演示錄屏，不斷言，只走手冊步驟})$$
## 規則
$$R_1:\;\text{只走手冊步驟錄屏、不斷言（斷言歸 browser-verify）；∵ 演示與驗收職責分離；執行者＝自律}$$
$$R_2:\;\text{手冊每步＝一個 act_click／act_type 呼叫，step_label 對應手冊語意；∵ assemble 靠 label 比對；執行者＝自律}$$
$$R_3:\;\text{音畫同步 by construction，不事後對時；無 pace-durations 則 min_duration=0；∵ 對時必偏；執行者＝demo_recorder.py}$$
## 架構
`scripts/demo_recorder.py`（DemoRecorder）→ `demo.mp4`＋`step-timeline.json`；上游 demo-video-produce，姊妹 browser-verify／text-to-speech。
## Step 1: EnvCheck
$$\texttt{python3 -c "import playwright"} \to \text{OK} \mid \texttt{pip install playwright \&\& playwright install chromium}$$

$$\texttt{ffmpeg}/\texttt{ffprobe} \in PATH \to \text{必要（webm→mp4 轉檔內建於 finalize）}$$
## Step 2: ManualParse
$$\text{Manual}(\text{手冊 md}) \to \text{StepList}[1..n]（\text{每步一句操作描述}）\to \text{供 AI 逐步映射為 Playwright locator 操作}$$
## Step 3: PaceResolve
$$\text{PaceDurations}(\text{可選輸入}) = \{step_i \mapsto min\_duration_i\}\quad（\text{通常} = d_a[i] + 0.3s\,\text{margin，由 demo-video-produce 上游算好傳入}）$$

$$\sim\!\exists\,\text{pace-durations} \to min\_duration=0（\text{沿用 spike 固定停頓}）$$
## Step 4: ScriptGen（AI 現場撰寫，風格同 browser-verify）
$$\text{Script} = \text{Playwright sync Python} \to \texttt{import demo\_recorder}\,(\text{sys.path 插入本 skill scripts/}) \to \text{Write}(\texttt{scratchpad/demo-record-\{ts\}.py})$$

```python
import sys
sys.path.insert(0, ".claude/skills/demo-video-record/scripts")
from demo_recorder import DemoRecorder

rec = DemoRecorder(url=URL, out_dir=OUT_DIR).launch()
rec.goto()

new_todo = rec.page.get_by_placeholder("What needs to be done?")
step_t0 = __import__("time").time()
rec.act_type(new_todo, "買牛奶", "step1a_add_買牛奶", min_duration=pace.get("step1", 0))
...
result = rec.finalize()  # -> {"mp4":..., "timeline":..., "steps":[...]}
```

## Step 5: Run
$$\text{Execute}(\text{Write 出的腳本}) \to \text{headless=True 預設} \to \text{Timeout 保護}(\text{整體} \leq 5\,\text{min})$$
## Step 6: Finalize
$$\text{Output} = \{ \texttt{demo.mp4}（720p, \text{recordVideo A 路} \to \text{ffmpeg 轉碼}）,\; \texttt{step-timeline.json} = [\{step, t\_start, t\_end\}] \}$$
## Confirm
```
✅ Demo recording complete

URL:       {url}
Steps:     {n}
Video:     {out_dir}/demo.mp4
Timeline:  {out_dir}/step-timeline.json
Paced:     {yes/no}
```

$$\delta(\text{demo-video-record}) = \text{EnvCheck} \to \text{ManualParse} \to \text{PaceResolve}(d_a + 0.3s) \to \text{ScriptGen}(\text{AI 現場}) \to \text{Run}(\text{假游標} + \text{recordVideo A 路}) \to \text{Finalize}(\text{mp4} + \text{step-timeline.json，禁事後對時})$$
