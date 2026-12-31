---
name: info-sort
description: info-sort
desc-omitted: grammar
argument-hint: "[domain|predicate|keyword|quadrant] [--archived | --all]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract, info-link]
related: [graph-query]
type: crud
context-cost: light
scope: core
---
# Info Sort
## 定義
$$\text{InfoSort} = \text{GraphPriority} \to \text{Scan} \to \text{Index} \to \text{Group}(\text{mode}) \to \text{Display} \to \text{GenerateIndex}$$
## 規則
$$R_1: \text{index.json 與顯示旗標正交，內容全量（active+archived）}\;\because\;\text{索引是機器讀取面，不隨檢視縮減}\;[\text{自律}]$$
$$R_2: \text{triple 統計走解析器，不 Read 全檔}\;\because\;\text{TripleIndexLaw：省 context}\;[\text{自律}]$$
## 架構
$$\text{graph-query list}\to\text{Glob}；\text{info\_parse stats}；\texttt{.ai-core/info/index.json}；\text{infos-contract}$$
## Step 0: GraphPriority
$$\text{Bash}(\texttt{graph-query list --label info}) \to \begin{cases} exit\;0\vee4 & \to nodes[]\text{（path/title/status）取代 Step 1 逐檔讀 frontmatter} \\ exit\;1\vee3 & \to \text{Step 1 Glob} \end{cases}$$

triple 統計恆走 Step 2 解析器（InfoParseLaw）。
## Step 1: Scan（Law 10 全量律）
$$\text{Active} = \text{Glob}(\texttt{.ai-core/info/**/*.info.md},\overline{archived/})，\; \text{Archived} = \text{Glob}(\texttt{.ai-core/info/archived/**/*.info.md})$$

$$\text{DisplayPool} = \texttt{--archived} \to \text{Archived} \mid \texttt{--all} \to \text{Active} \cup \text{Archived} \mid \varnothing \to \text{Active}$$

$$\sim(\text{Active} \cup \text{Archived}) \to \text{提示：尚無 info，用 info-create 建立}$$
## Step 2: Index
```bash
python3 "$P" stats        # 每檔 triple_count／unconfirmed／in_degree（JSON，active）；$P 定位見末節
python3 "$P" predicates   # predicate 頻率
python3 "$P" triples {archived 檔} | wc -l   # 封存檔條數（stats 不含封存）
```

$$\text{InDegree}(slug) = |\{f \neq self \mid f\text{ 有 triple 指向 }slug\}|，\; slug \in \text{現有檔名}（\text{literal 與本檔中介節點不計}）；\;\texttt{\_shape.info.md}\;\text{不列入任何清單與計數}$$
## Step 3: Group
$$\text{Mode} = \begin{cases} domain & \text{按領域（預設）} \\ predicate & \text{按 predicate 頻率（alias 合併候選：近義詞並列提示）} \\ keyword & \text{全文 grep 後分組} \\ quadrant & \text{QuadrantMatrix}(\text{Importance} \times \text{Urgency}) \end{cases}$$

$$\text{Importance} = \text{入度} + \text{triple 數} \geq \text{中位數}，\quad \text{Urgency} = \text{未確認數} > 0 \vee modified \leq 7d$$

$$\text{自適應}: |\text{Active}| \geq 10 \wedge \text{未指定 mode} \to \text{建議 quadrant}$$
## Step 4: Display
```
📇 Info Base  [{mode}]

{domain: life}  ({N} infos)
  {slug}  {title}   {N} triples  ⏳{M}  in:{K}  modified: {date}

Summary: {N} infos · Top predicates: 是 {N} · 任職於 {N} · …
```
## Step 5: GenerateIndex（Law 10 IndexLaw）
$$\text{index.json} \perp \text{display flag}，\;\text{全量（active＋archived）} \to \texttt{.ai-core/info/index.json}$$

```json
{ "generated_at": "{ISO 8601}", "total_active": 0, "total_archived": 0,
  "entries": [{ "path": "", "slug": "", "title": "", "domain": "",
    "triple_count": 0, "unconfirmed": 0, "in_degree": 0, "modified": "", "archived": false }] }
```
---
$$\delta(\text{info-sort}) = \text{GraphPriority}(\texttt{list --label info} \xrightarrow{exit\,1\vee3}\text{Glob}) \to \text{Scan}(\text{全量},\text{DisplayPool}) \to \text{Index}(\text{解析器 stats＋predicates}) \to \text{Group}(domain|predicate|keyword|\text{QuadrantMatrix}) \to \text{Display} \to \text{GenerateIndex}(\texttt{info/index.json})$$
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
