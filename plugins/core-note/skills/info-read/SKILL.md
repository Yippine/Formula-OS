---
name: info-read
description: info-read
desc-omitted: grammar
argument-hint: "[slug|keyword] [--depth 1|2] [--unconfirmed]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract]
related: [info-create, info-sort, graph-query, note-read]
type: crud
context-cost: light
scope: core
---
# Info Read
## 定義
$$\text{InfoRead} = \text{QueryParse} \to \text{Locate} \to \text{ReadTriples} \to \text{Display} \to \sim\text{found} \to \text{suggest}(\text{info-create})$$
## 規則
$$R_1: \text{唯讀：只讀 triple，不改檔}\;\because\;\text{查詢路徑不得產生副作用}\;[\text{自律}]$$
$$R_2: \text{graph-query exit }1\vee3\to\text{Glob＋解析器降級，排除 archived/}\;\because\;\text{索引失效時仍可答}\;[\text{自律}]$$
## 架構
$$\text{graph-query}\to\text{Glob/Grep}(\texttt{.ai-core/info/**/*.info.md})；\text{infos-contract TripleIndexLaw}；\text{info-create}$$
## Step 1: QueryParse
$$\text{Query} = slug \mid keyword \;+\; depth \in \{1,2\}（\text{預設 1}）\;+\; \texttt{--unconfirmed?}$$
## Step 2: Locate（圖優先找檔）
$$\text{Bash}(\texttt{graph-query node \{query\}}) \to \begin{cases} exit\;0\vee4 \wedge label{=}info & \to path \\ exit\;1\vee3 \vee \neg\text{命中} & \to \text{Glob}(\texttt{.ai-core/info/**/*.info.md},\overline{archived/}) \;\&\; \text{Grep}(slug,title) \end{cases}$$
## Step 3: ReadTriples（TripleIndexLaw）
```bash
python3 "$P" triples "{path}"            # 出邊＋屬性（$P 定位見末節）
python3 "$P" refs {slug}                 # 入邊
```

$$depth{=}2 \to \texttt{graph-query neighbors \{path\} --depth 2}（\text{邊帶 }subject/object/unconfirmed；exit\,1\vee3 \to \text{對出邊 slug 逐一再跑 triples}）；\;\text{懸空 slug 不在圖的結果裡，由 triples 補列並標「無檔」}$$

$$\texttt{--unconfirmed} \to \texttt{triples --unconfirmed}\text{：只列 }\texttt{-> 未確認*}\text{ 行與 }\texttt{\#q\{n\}}\text{ 待答節點}$$
## Step 4: Display
```
Found: {slug}（{title}）  {path}

Out:
  -(任職於)-> acme-corp
  -(生日)-> 未確認            ⏳
In:
  li-dahua -(師徒)-> {slug}
[depth 2] acme-corp -(位於)-> 台北
```

$$\sim\text{found} \to \text{「未找到」} \to \text{建議 info-create}；\text{敘事背景另用 note-read}（\text{依 source\_ref}）$$
---
$$\delta(\text{info-read}) = \text{QueryParse}(slug|kw,depth{\leq}2) \to \text{Locate}(\texttt{graph-query node} \xrightarrow{exit\,1\vee3}\text{Glob+Grep}(\overline{archived/})) \to \text{ReadTriples}(\texttt{triples}＋\texttt{refs},depth2{\to}\texttt{neighbors},\texttt{--unconfirmed}) \to \text{Display} \to {\sim}\text{found}{\to}\text{info-create}$$
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
