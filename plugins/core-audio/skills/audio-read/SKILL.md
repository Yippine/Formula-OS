---
name: audio-read
description: audio-read
desc-omitted: grammar
argument-hint: "[keyword] [--type T] [-n/--domain {d}] [--inbox] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [audio-contract]
related: [audio-create, audio-sort]
type: crud
context-cost: light
scope: core
---
# Audio Read
## 定義
$$\text{AudioRead} = \text{QueryParse} \to \text{Search} \to \text{Rank} \to \text{Display} \to \sim(\text{found}) \to \text{suggest}(\text{audio-create})$$
## 規則
$$R_1:\;\text{唯讀：只 scan／Read 不寫檔；∵ 查詢不得改動實體；執行者＝自律}$$
$$R_2:\;\text{Rank＝title≻tag≻正文，pool 預設 active，加旗標才擴；∵ 精確命中先於全文、封存不混入；執行者＝audio_entity.py scan}$$
$$R_3:\;\text{無結果→回報未找到並建議 audio-create，目錄未建＝零內容照實說；∵ 不臆測；執行者＝自律}$$
## 架構
`audio-contract/scripts/audio_entity.py scan` ← audio-read；references＝audio-contract；未中導向 audio-create，姊妹＝audio-sort。
## Step 1: QueryParse
$$\text{Query} = \text{keywords} + type? + domain? + tags? + \text{pool}(\text{預設 active}｜\texttt{--archived}｜\texttt{--all}｜\texttt{--inbox})$$
## Step 2: Search
```bash
python3 ${CLAUDE_SKILL_DIR}/../audio-contract/scripts/audio_entity.py scan --query "{kw}" [--type T] [--domain D] [--inbox|--archived|--all] --json
```

> 腳本比對 title／path／tags，未中再查正文（含逐字稿）；exit 3＝查無。
## Step 3: Rank
$$\text{Rank} = \text{title 完全符合} > \text{tag 符合} > \text{逐字稿／正文符合}$$
## Step 4: Display
- 單一結果 → Read md 全文；附原檔路徑與 `resource_status`：`local` 給本機路徑、`refetch` 給 `source_url`、`backup-only` 給 `backup`；pair=WARN（唯一副本不在本機）時提示 `audio-update --status`／補 backup。
- 多筆 → 清單後詢問展開哪一筆：

```
Found: {N} audio matching "{query}"
1. [{type}] .ai-core/audio/{domain}/references/{stem}.md
   {title} | {duration} | transcript={…} | pair={OK|INFO|WARN}
```

- 無結果 → 回報「未找到」並建議 `audio-create`；目錄尚未建立＝實體零內容，照實說。

$$\delta(\text{audio-read}) = \text{QueryParse}(kw+type?+domain?+pool) \to \text{Search}(\texttt{audio\_entity.py scan --query --json}) \to \text{Rank}(title>tag>body) \to \text{Display}(\text{single 附 resource\_status 對應位置}|\text{list}) \to {\sim}\text{found}{\to}\text{suggest}(\text{audio-create})$$
