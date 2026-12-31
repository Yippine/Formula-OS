---
name: audio-sort
description: audio-sort
desc-omitted: grammar
argument-hint: "[type|domain|provenance|status|quadrant] [--inbox] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [audio-link, audio-contract]
related: [audio-read]
type: crud
context-cost: light
scope: core
---
# Audio Sort
## 定義
$$\text{AudioSort} = \text{Scan} \to \text{Group}(\text{mode}) \to \text{Display} \to \text{GenerateIndex}$$
## 規則
$$R_1:\;\text{Scan 恆全量（active∪archived）並寫 index.json，DisplayPool 只過濾顯示；∵ IndexLaw 全量；執行者＝audio_entity.py --write-index}$$
$$R_2:\;\text{PairCheck 孤兒原檔 FAIL 置頂顯示；∵ 資源遺失最先處理；執行者＝audio_entity.py exit code＋自律}$$
$$R_3:\;\text{Group 只讀不改實體；∵ 排序是檢視；執行者＝自律}$$
## 架構
`audio-contract/scripts/audio_entity.py scan --all --write-index` → `audio/index.json`；references＝audio-link／audio-contract；姊妹＝audio-read。
## Step 1: Scan（Law 10 全量律）
```bash
A=${CLAUDE_SKILL_DIR}/../audio-contract/scripts/audio_entity.py
python3 "$A" scan --all --json --write-index    # 全量（active＋archived）＋PairCheck；寫 audio/index.json
```

$$\text{DisplayPool} = \begin{cases} \texttt{--archived} & \to archived\;only \\ \texttt{--all} & \to \text{全部} \\ \texttt{--inbox} & \to \texttt{audio/\_inbox/**}\;only \\ \text{無旗標} & \to active\;only \end{cases}$$

> PairCheck′（entity-layout-law §4）：exit 1＝孤兒原檔 FAIL（resources 有檔、無同 stem md）→ 置頂顯示；WARN＝唯一副本不在本機；INFO＝可回復缺檔；exit 3＋目錄不存在＝實體零內容，照實回報。
## Step 2: Group
$$\text{Mode} = \begin{cases} type & \text{七值分組（預設）} \\ domain & \text{依 domain} \\ provenance & self\_made \mid external\_fetched \mid external\_provided \\ status & \text{待處理：孤兒 FAIL} \succ \text{pair WARN} \succ \text{self\_made 缺 backup} \succ transcript \in \{pending, none\}（voice/podcast）\succ \_inbox\;\text{殘留} \succ \text{缺 license（external music/sfx）} \\ quadrant & \text{重要} \times \text{緊急} \end{cases}$$

$$\text{quadrant}: \text{Importance} = f(\text{related 數},\; transcript{=}reviewed,\; \text{被 videos／notes 引用}) ；\;\text{Urgency} = f(\text{pair WARN},\; transcript{=}pending,\; \_inbox\;\text{停留天數},\; modified\;\text{近期})$$
## Step 3: Display
```
🎧 Audio  [{mode}]  pool={active|archived|all|inbox}
{type: voice}  ({N})
  {title}  {duration}  {domain}  transcript={…}  pair={…}
...
─────────────────────────────
Summary: {N} audio · active {a} · archived {r} · PairCheck FAIL {f}｜WARN {w} · 待轉錄 {p}
```
## Step 4: GenerateIndex
已於 Step 1 `--write-index` 完成：`.ai-core/audio/index.json`（全量，`archived: true|false`，與 display flag 無關，Law 10 IndexLaw）。

$$\delta(\text{audio-sort}) = \text{Scan}(\texttt{audio\_entity.py scan --all --write-index}，\text{PairCheck}) \to \text{Group}(type \mid domain \mid provenance \mid status \mid \text{Quadrant},\;\text{DisplayPool}[--archived|--all|--inbox|\text{無}]) \to \text{Display} \to \text{GenerateIndex}(\texttt{audio/index.json})$$
