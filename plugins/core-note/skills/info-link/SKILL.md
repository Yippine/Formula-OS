---
name: info-link
description: info-link
desc-omitted: grammar
argument-hint: "[source-slug] [target-slug...] [predicate?]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [infos-contract]
related: [info-read, info-sort, note-link]
type: crud
context-cost: light
scope: core
---
# Info Link
## 定義
$$\text{InfoLink} = \text{ModeDetect} \to \text{SourceResolve} \to \text{RelatedFind?} \to \text{RecallPredicates} \to \text{CandidateConfirm} \to \text{TripleAppend} \to \text{Confirm}$$
## 規則
$$R_1: \text{只對 source 追加有向 triple，不自動反向}\;\because\;\text{info 圖由 triple 方向定義，反向屬另一事實}\;[\text{自律}]$$
$$R_2: \text{auto-discover 候選須經 CandidateConfirm，AI 推斷帶 confidence}\;\because\;\text{推斷不得冒充確認事實}\;[\text{自律}]$$
## 架構
$$\text{infos-contract §3.3}；\texttt{.ai-core/info/**/*.info.md}；\text{info-read}；\text{info-create Step 3}$$

> 與 note-link 差異：note-link 雙向寫對等 `related:`；info-link 只在 source 檔追加**有向** triple，不自動寫反向（infos-contract §3.3）。
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{explicit} & \text{args} = [source, target, predicate?] \\ \text{auto-discover} & \text{args} = [source] \end{cases}$$
## Step 2: SourceResolve
$$\text{Source} = \text{args}[0] \mid \text{info-read}(keyword) \mid \text{Ask}$$
## Step 3: RelatedFind（auto-discover）
$$\text{Candidates} = \text{Grep}(source.title \vee slug \in \text{他檔 literal}) \;\&\; \text{Grep}(\text{他檔 title} \in source\text{ literal}) \;\&\; \text{同 source\_ref}$$

範圍 `.ai-core/info/**/*.info.md`，排除 `archived/`、自身、已存在的 `source -(*)-> target` 事實（以 `triples` 投影判，延續行才不會漏）。literal 命中 → 建議把 literal 改為 slug 引用（SlugRefLaw）。
## Step 4: RecallPredicates（同 info-create Step 3）
## Step 5: CandidateConfirm
```
Found {N} candidate relations for: {source}

1. [✓] {source} -(同事)-> {target_1}          explicit
2. [ ] {source} -(認識)-> {target_2}           confidence 0.6
Link all? (Y) / Select (1,2...) / Cancel (n)
```

explicit 模式且使用者已給 predicate → 免確認；AI 推斷候選 MUST 標 confidence 並經人工選擇（INFERRED 須 confidence＋Gate）。
## Step 6: TripleAppend
先讀 `ai-core-contract/references/entity-write.formula.md`，只對來源用 `replace`，合併時逐條去重，保留有向關係。
$$\text{Append}(\text{確認之 triple} \to source\text{ Body 末尾}) \wedge modified = today$$

先跑 `python3 "$P" triples "{path}"` 看既有事實；追加行一律寫完整 triple（檔尾上一條主語可能是中介節點），寫後 `python3 "$P" check "{path}"` 須 exit 0。
## Step 7: Confirm
```
✅ Info links created

Source: {path}
  {source} -(同事)-> {target_1}
```
---
$$\delta(\text{info-link}) = \text{ModeDetect}(\text{explicit}|\text{auto}) \to \text{SourceResolve} \to \text{RelatedFind}?(\text{grep 互提及＋同 source\_ref}) \to \text{RecallPredicates} \to \text{CandidateConfirm}(\text{推斷須 confidence＋Gate}) \to \text{TripleAppend}(\text{有向},\text{完整行},\neg\text{自動反向}) \to \texttt{check} \to \text{Confirm}$$
## 解析器定位（$P，InfoParseLaw）
> XpkgSh v1，同一 Bash 呼叫先定義：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; P=$(xpkg graph-rebuild scripts/info_parse.py) || exit 3`；在 repo 根執行。
