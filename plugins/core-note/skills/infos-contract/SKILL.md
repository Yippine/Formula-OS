---
name: infos-contract
description: "Entity Contract Layer 0：info 實體憲法（路徑／身份欄／arrow triple／未確認律）。Auto-loaded by info-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [info-create, info-update, info-link]
references: [ai-core-contract]
related: [info-archive, info-read, info-sort, notes-contract, graph-query]
type: contract
context-cost: light
scope: core
---

# Infos Contract（info 實體憲法）
## 定義
$$\text{entity}_{info} \triangleq \text{一主語實體的原子事實集（who/which/where）}，\quad \text{note} = \text{敘述（what/why/how）}，\quad \text{graph.db} = \text{衍生索引}$$
## 規則
$$R_1: \text{DirLaw}: \texttt{.ai-core/info/\{domain\}/\{slug\}.info.md}，\;\text{archived} \to \texttt{.ai-core/info/archived/\{yyMMdd\}/}，\;domain = \text{free-text}（\text{先 ls 復用既有})\;;\;\text{IdentityLaw}: \text{frontmatter} = \{slug, title, status, created, modified\}_{必填} + \{domain, source\_ref\}_{選填} \wedge \neg type \wedge \neg\text{內容屬性}$$
$$R_2: \text{TripleLaw}: \text{Body} = \{\texttt{subject -(predicate)-> object}\}_n，\;\text{半形、一行一條、不折行；ContinuationLaw：}\texttt{-(predicate)-> object}\text{ 沿用上一條完整行的主語，標題後首行必須完整，禁逗號多值；中介節點} = \texttt{\{slug\}\#\{tag\}}\;(\text{同檔須有定義行})\;;\;\text{SlugRefLaw}: \text{entity-ref} = slug\;(\neg title)，\;\text{懸空引用合法}$$
$$R_3: \text{ConfirmLaw}: object \sqsupseteq \text{「未確認」起首} \Leftrightarrow \text{未確認事實}；\;\text{AI} \neg\text{代填}；\;\text{待答題} = \texttt{\{slug\}\#q\{n\}}\;;\;\text{PredicateLaw}: \neg\text{封閉詞表} \oplus \text{RecallBeforeWrite}(\text{predicate 頻率，指令見 references §3.0}) \oplus \text{反向不自動雙寫}\;;\;\text{ShapeLaw（選配）}: \texttt{.ai-core/info/\_shape.info.md}\text{ 宣告關係詞的值型／值域／基數，未宣告者自由}$$
$$R_4: \text{BoundaryLaw}: \text{info} \perp \text{note}（\text{可並存，info.source\_ref 指回 note；被動遷移；抽成 info 後不刪來源敘述，含原因／條件／否定的句子留 note}）\perp \text{graph.db}（\text{非 SSOT}）\perp \text{code-graph}；\neg\text{profile 實體}\;;\;\text{TimeSplit}: \text{info}=\text{目前狀態；時點回溯}\to\text{append-only 事件帳；有序清單／腳本狀態機}\to\text{YAML／JSON}\;;\;\text{InfoParseLaw}: \text{讀 triple 一律經 }\texttt{graph-rebuild/scripts/info\_parse.py}（\neg\text{直接 grep 主語}）\;;\;\text{TripleIndexLaw}: \text{關係／多跳} \to \texttt{graph-query neighbors}，\;\text{屬性} \to \texttt{triples}$$
$$R_5: \text{HardConstraints}: \text{Archive}\neq\text{Delete} \wedge source\_ref\;\text{不可移除} \wedge \text{AI 提案過 MergePreviewGate} \wedge \text{secret} \notin \text{info}$$
## 架構
> **StrongRef**：What＝完整 schema（BNF、範例、邊界表、硬約束）／When＝任何 info-* 寫入或解析 triple 前／**MUST** 讀 `references/info-schema.formula.md`。
## 流程
$$\delta(\text{infos-contract}) = \text{Path}(\texttt{.ai-core/info/\{domain\}/\{slug\}.info.md}) \to \text{Identity}(\neg type,\neg\text{內容屬性}) \to \text{Body}(\{A\text{-}(C)\text{-}{>}B\}_n,\;slug\text{ 引用},\;\text{未確認前綴}) \to \text{RecallBeforeWrite} \to \texttt{info\_parse check}（exit\,1\Rightarrow\text{必修}） \to \text{Query}(\text{關係：graph-query}\mid\text{屬性：}\texttt{triples})$$
