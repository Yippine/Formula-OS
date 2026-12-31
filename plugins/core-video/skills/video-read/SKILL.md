---
name: video-read
description: video-read
desc-omitted: grammar
argument-hint: "[keyword|slug] [--type T] [-n/--channel {c}] [--status S] [--share work|personal] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract]
related: [video-sort, video-update, video-create, video-plan]
type: crud
context-cost: light
scope: tool
---
# Video Read
## 定義
$$\text{VideoRead} = \text{QueryParse} \to \text{Search} \to \text{Rank} \to \text{Display} \to \sim(\text{found}) \to \text{suggest}(\text{video-plan} \mid \text{video-create})$$
## 規則
$$R_1:\;\text{read-only}\wedge\text{路徑一律經}\;\texttt{video\_paths.py}\;(resolve\to scan)；\;∵\;\text{路徑與版面 SSOT 在 videos-contract，自行拼路徑會漏舊版面}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{Rank}=\text{slug／title}>\text{tag／genre}>\text{正文}，\text{同分}\to modified\;\text{新者先}；\;\text{無結果}\to\text{建議}\;\texttt{video-plan}\mid\texttt{video-create}\;\text{而非自行建檔}；\;∵\;\text{讀取不產生副作用}；\;\text{執行者}=\text{自律}$$
## 架構
`videos-contract/scripts/video_paths.py`（`resolve`／`scan --query --json`；exit 1 走 scan、exit 3 查無）｜下游建議 `video-plan`／`video-create`｜`warn` 非空提示 `video-update --field`
## 流程
## Step 1: QueryParse
$$\text{Query} = \text{keywords} \mid slug + type? + domain? + status? + share? + \text{pool}(\text{預設 active}｜\texttt{--archived}｜\texttt{--all})$$
## Step 2: Search
```bash
P=${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_paths.py
python3 $P resolve "{slug}" --json        # 參數像 slug／製作目錄／主檔路徑時先試；exit 1 再走 scan
python3 $P scan --query "{kw}" [--type T] [--channel C] [--status S] [--share W] [--archived|--all] --json
```
> scan 比對 title／slug／tags／genre，未中再查主檔正文（含逐字稿）；exit 3＝查無。
## Step 3: Rank
$$\text{排序依 R}_2；;\text{slug/title 須完全符合}$$
## Step 4: Display
- 單一結果 → Read 主檔全文；附製作目錄 `work`、成品（`final` ＞ `out/` 最新影片）、`backup` 有無、`publish_urls`；`warn` 非空（缺 type／share_scope、status 不合法）時提示 `video-update --field`。
- 多筆 → 清單後詢問展開哪一筆：
```
Found: {N} videos matching "{query}"
1. [{type}] .ai-core/videos/{channel}/references/{slug}.md
   {title} | {track} | {status} | share={share_scope} | pair={OK|INFO|WARN}
```
- 無結果 → 回報「未找到」並建議 `video-plan`（新企劃）或 `video-create {檔案}`（登記既有影片）。
---
$$\delta(\text{video-read}) = \text{QueryParse}(kw|slug+type?+domain?+status?+share?+pool) \to \text{Search}(\texttt{video\_paths.py resolve} \to \texttt{scan --query --json}) \to \text{Rank}(slug>tag>body) \to \text{Display} \to {\sim}\text{found}{\to}\text{suggest}(\text{video-plan}|\text{video-create})$$
