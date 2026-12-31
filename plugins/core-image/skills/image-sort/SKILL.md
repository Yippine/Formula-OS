---
name: image-sort
description: image-sort
desc-omitted: grammar
argument-hint: "[type|domain|provenance|status|date|quadrant] [--inbox] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [image-link, images-contract]
related: [image-read]
type: crud
context-cost: light
scope: core
---
# Image Sort
## 定義
$$\text{ImageSort} = \text{Scan} \to \text{Group}(\text{mode}) \to \text{Display} \to \text{GenerateIndex}$$
## 規則
$$R_1: \text{Scan}=\text{全量}（\text{active＋archived}）\wedge\texttt{index.json}\;\text{不隨 display flag 變}；\;\because\;\text{IndexLaw}（\text{Law 10}），\text{半量索引會漏封存實體}；\;\texttt{image\_entity.py}$$
## 架構
`images-contract/scripts/image_entity.py scan --all --json --write-index` → `images/index.json`；PairCheck 孤兒 FAIL 置頂；無 hook。
## 流程
## Step 1: Scan（Law 10 全量律）
```bash
I=${CLAUDE_SKILL_DIR}/../images-contract/scripts/image_entity.py
python3 "$I" scan --all --json --write-index    # 全量（active＋archived）＋PairCheck；寫 images/index.json
```
$$\text{DisplayPool} = \begin{cases} \texttt{--archived} & \to archived\;only \\ \texttt{--all} & \to \text{全部} \\ \texttt{--inbox} & \to \texttt{images/\_inbox/**}\;only \\ \text{無旗標} & \to active\;only \end{cases}$$
> PairCheck′：exit 1＝孤兒原圖 FAIL（resources 有檔、無同 stem md）→ 置頂顯示；exit 3＋目錄不存在＝實體零內容，照實回報。
## Step 2: Group
$$\text{Mode} = \begin{cases} type & \text{五值分組（預設）} \\ domain & \text{依 domain} \\ provenance & self\_made \mid external\_fetched \mid external\_provided \\ date & taken\_at \succ created\;\text{依年月} \\ status & \text{待處理：孤兒 FAIL} \succ \text{frontmatter warn（type 不合法、缺 provenance、含 GPS）} \succ \_inbox\;\text{殘留} \succ \text{screenshot 無 describe} \\ quadrant & \text{重要} \times \text{緊急} \end{cases}$$
$$\text{quadrant}: \text{Importance} = f(\text{related 數},\; \text{被 notes／videos／decks 引用}) ；\;\text{Urgency} = f(\text{FAIL／warn},\; \_inbox\;\text{停留天數},\; modified\;\text{近期})$$
## Step 3: Display
```
🖼 Images  [{mode}]  pool={active|archived|all|inbox}
{type: photo}  ({N})
  {title}  {taken_at|created}  {domain}  pair={…}
...
─────────────────────────────
Summary: {N} images · active {a} · archived {r} · PairCheck FAIL {f}｜WARN {w}
```
## Step 4: GenerateIndex
已於 Step 1 `--write-index` 完成：`.ai-core/images/index.json`（全量，`archived: true|false`，與 display flag 無關，Law 10 IndexLaw）。
---
$$\delta(\text{image-sort}) = \text{Scan}(\texttt{image\_entity.py scan --all --write-index}，\text{PairCheck}) \to \text{Group}(type \mid domain \mid provenance \mid date \mid status \mid \text{Quadrant},\;\text{DisplayPool}) \to \text{Display} \to \text{GenerateIndex}(\texttt{images/index.json})$$
