---
name: memory-read
description: memory-read
desc-omitted: grammar
argument-hint: "<keywords> [date-range] [tags] [--persona P]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [memory-contract]
related: [memory-create]
type: crud
context-cost: light
scope: core
---
# Memory Read
## 定義
$$\text{MemoryRead} = \text{QueryParse} \to (\text{IndexScan} \;\&\; \text{FileSearch}) \to \text{Rank} \to \text{Display}$$
## 規則
$$R_1: \text{IndexScan 與 FileSearch 並行，排除 archived/}\;\because\;\text{索引快、grep 補漏，封存另走深度召回}\;[\text{自律}]$$
$$R_2: \text{未指定 persona 預設讀本窗人格+fos+about:ray}\;\because\;\text{他人格記憶不預設召回}\;[\text{自律}]$$
## 架構
$$\texttt{memory/index.json}（memory-sort）；\text{Grep}(\texttt{.ai-core/memory/**/*.md})；\texttt{recall\_engine.py}；\texttt{persona\_paths.py}$$
## Step 1: QueryParse
$$\text{Query} = \text{keywords} + \text{date\_range?} + \text{tags?} + \texttt{--persona P?}$$

從使用者請求或對話上下文提取搜尋意圖。
## Step 2: Search（並行）
$$\text{IndexScan}: \begin{cases} \exists\; \texttt{memory/index.json} & \to \text{Read + 欄位過濾} \\ \nexists & \to \text{Invoke memory-sort（生成 index.json）} \to \text{Read + 欄位過濾} \end{cases}$$

$$\text{FileSearch}: \text{Grep}(\text{keywords},\; \texttt{.ai-core/memory/**/*.md},\; \text{exclude: archived/})$$

IndexScan 直接對 JSON `entries` 做欄位過濾，無需解析 formula 格式。

**PersonaFilter**：`--persona P` 只取 `persona == P` 的條目（缺欄＝`fos`）；未指定時預設讀「本窗人格（`python3 "$H/persona_paths.py" current`）＋`fos`＋`about: ray`」，其餘人格的記憶不預設召回。index.json 無 `about` 欄時，對命中候選讀 frontmatter 補判。
## Step 3: Rank
$$\text{EffectiveRank}(m, ctx) = 0.5 \cdot \text{importance} + 0.3 \cdot \text{TagOverlap}(m.tags,\; ctx.keywords) + 0.2 \cdot \text{Recency}(m.date)$$

- `importance`：從 frontmatter 或 index.json cache 讀取
- `TagOverlap`：m.tags 中有幾個出現在當前對話關鍵字
- `Recency`：越新越高，但不主導排序
## Step 4: Display
$$(\text{單一結果}) \to \text{Read 完整內容展示}$$

$$(\text{多個結果}) \to \text{列出清單} + \text{詢問展開哪一個}$$

$$(\text{無結果}) \to \text{回報「未找到」} + \text{建議 memory-create}$$

```
Found: {N} memories matching "{query}"

1. .ai-core/memory/{yyMMdd}/{hhmmss}-{topic}.md
   Tags: {tags} | Importance: {1–5} | Created: {date}
   Preview: {first 100 chars of content}
```

$$\delta(\text{memory-read}) = \text{QueryParse} \to (\text{IndexScan}(\texttt{memory/index.json}) \;\&\; \text{FileSearch}) \to \text{Rank}(\text{EffectiveRank}) \to \text{Display}$$
## 跨實體深度召回（M05'）
$$\text{跨實體/封存域/關聯擴展召回} \to \text{Bash}(\texttt{python3 "\$H/recall\_engine.py" '<query>' [-k N] [--type T] [--archived]})$$

$$\text{Score} = 0.5 \cdot \text{match} + 0.3 \cdot \text{salience} + 0.2 \cdot \text{depth}\;(\text{越熟越先想起}) + 1\text{ 跳 link 延伸}；\text{封存命中讀取本體即觸發 revive}$$
## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
