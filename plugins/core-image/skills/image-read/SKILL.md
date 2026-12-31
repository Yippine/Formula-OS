---
name: image-read
description: image-read
desc-omitted: grammar
argument-hint: "[keyword] [--type T] [-n/--domain {d}] [--inbox] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [images-contract]
related: [image-create, image-sort]
type: crud
context-cost: light
scope: core
---
# Image Read
## 定義
$$\text{ImageRead} = \text{QueryParse} \to \text{Search} \to \text{Rank} \to \text{Display} \to \sim(\text{found}) \to \text{suggest}(\text{image-create})$$
## 規則
$$R_1: \text{Display}(\text{看圖})\le 6\;\text{張／次，超過先問}\wedge\text{唯讀不改檔}；\;\because\;\text{多模態讀圖耗上下文}；\;\text{自律}$$
## 架構
`images-contract/scripts/image_entity.py scan --query --json`（比對 title／path／tags，再查正文與圖中 OCR）→ Rank → Display；無 hook；查無建議 `image-create`。
## 流程
## Step 1: QueryParse
$$\text{Query} = \text{keywords} + type? + domain? + tags? + \text{pool}(\text{預設 active}｜\texttt{--archived}｜\texttt{--all}｜\texttt{--inbox})$$
## Step 2: Search
```bash
python3 ${CLAUDE_SKILL_DIR}/../images-contract/scripts/image_entity.py scan --query "{kw}" [--type T] [--domain D] [--inbox|--archived|--all] --json
```
> 腳本比對 title／path／tags，未中再查正文（含圖中文字 OCR）；exit 3＝查無。
## Step 3: Rank
$$\text{Rank} = \text{title 完全符合} > \text{tag 符合} > \text{正文／圖中文字符合}；\;\text{同分} \to taken\_at\;\text{或}\;created\;\text{新者優先}$$
## Step 4: Display
- 單一結果 → Read md 全文＋原檔路徑（單張給檔案、一組給目錄並列出檔名）；使用者要看圖 → Read 圖檔（多模態直接呈現），一次至多 6 張，超過先問。
- 多筆 → 清單後詢問展開哪一筆：
```
Found: {N} images matching "{query}"
1. [{type}] .ai-core/images/{domain}/references/{stem}.md
   {title} | {taken_at|created} | made_with={…} | pair={OK|INFO|WARN}
```
- 無結果 → 回報「未找到」並建議 `image-create`（給檔案＝登記、自然語言＝生圖）；`images/` 不存在＝實體零內容，照實說。
---
$$\delta(\text{image-read}) = \text{QueryParse}(kw+type?+domain?+pool) \to \text{Search}(\texttt{image\_entity.py scan --query --json}) \to \text{Rank}(title>tag>body) \to \text{Display}(\text{single 附原檔，看圖 ≤6 張}|\text{list}) \to {\sim}\text{found}{\to}\text{suggest}(\text{image-create})$$
