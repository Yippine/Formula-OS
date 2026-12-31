---
name: graph-rebuild
description: "markdown SSOT → SQLite 圖索引（trigram FTS）：full 原子換檔、增量子圖寫回、dirty-only 秒級結算；零 LLM 決定性抽取"
argument-hint: "[--incremental [--dirty-only]] [--stats] [--json]"
user-invocable: true
layer: 4
blocked-by: []
blocks: [graph-query]
references: []
related: [graph-query, entity-recall, note-link]
type: tool
context-cost: medium
scope: core
---

# Graph Rebuild

## 定義
$$\text{GraphRebuild} = \text{markdown SSOT} \to \text{SQLite 圖索引}；\;\text{模式}=\{\text{full（預設）},\;\texttt{--incremental},\;\texttt{--incremental --dirty-only}\}$$

## 規則
$$\text{DailyPathLaw（WSL2 /mnt/c 9P 環境）}: \text{日常結算} = \texttt{--dirty-only}（\text{秒級}） \succ \text{定期兜底} = \texttt{--incremental}（\text{全樹快篩，捕捉 hook 外異動/刪檔}） \succ \text{災難重建} = \text{full}$$

$$\text{ZeroLLM 律}: \forall\;\text{步驟} \notin \{\text{HTTP}, \text{LLM API}\} \quad \text{（純 Python：yaml+re+hashlib+sqlite3；yaml=PyYAML 第三方依賴，缺失 exit 1）}$$

## 架構
scripts：`ai_core_indexer.py`、`rebuild.py`、`info_parse.py`（.info.md 唯一解析器，info-* 共用）｜連線：graph-query、entity-recall、note-link

## Step 1: Scan
$$\text{Root} = \text{KC 根目錄}，\quad \text{Files} = (\{.\text{ai-core}/**/*.md\} \setminus \{.\text{cache}/,\; .\text{obsidian}/,\; \text{resources}/,\; \text{node\_modules}/,\; .\text{git}/,\; \texttt{.scroll-snapshots/}（\text{卷軸自動備份}）,\; \texttt{.ai-core/tmp/}（\text{暫存區，僅此一層}）,\; \texttt{\_shape.info.md},\; \text{sessions/**/turns/}（\text{formula 層 *.l\{n\}.formula.md 仍收}）\}) \;\cup\; (\{.\text{claude/skills}/**/\text{SKILL.md}\} \setminus \text{archived}/)$$

$$\text{Label}(f) = \text{DIR\_TO\_LABEL}[\text{parts}(f)[1]] \mid \underbrace{\text{目錄名去尾複數 s 單數化}}_{\text{v4 fallback：新增實體型別免改程式碼}} \quad \text{（依 .ai-core/\{X\}/ 第一段目錄推斷；label 不影響是否入圖，掃描邊界由 \_skip\_dir 管）}$$

## Step 2: Extract
$$\text{Node}(f) = (\text{id}=\text{relpath}(f),\; \text{label},\; \text{name}=\text{stem}(f)\;(\texttt{CANONICAL\_FILES}\text{（含 VIDEO.md）}\to\text{父目錄名}；\texttt{.info.md}\to\text{去 .info}),\; \text{title/status}\gets\text{frontmatter},\; \text{path},\; \text{properties}=\text{其餘 frontmatter JSON})$$

$$\text{Edge 來源} = \underbrace{\text{frontmatter}\{related,references,blocked\_by,blocks,parent,follows\_from\}}_{\text{各自成 type}} \cup \underbrace{[[\text{wikilink}]]}_{type=wikilink} \cup \underbrace{\text{相對路徑}.\text{md 連結}}_{type=link} \cup \underbrace{\texttt{.info.md}\;\text{的 triple}}_{type=\text{關係詞},\;reason=\texttt{triple}}$$

$$\text{InfoEdge}: \text{受詞是實體引用才成邊（判準 SSOT＝infos-contract info-schema §五）}，\;properties=\{subject,object,unconfirmed?\}；\;\text{引用只認未封存檔}；\;\text{info 檔增刪或 }\texttt{\_shape.info.md}\text{ 變更（meta.info\_shape\_sha）}\to\text{全部 info 檔重抽}；\;\text{形狀檔不入圖}；\;\text{壞行}\to\text{stderr 警告「檔:行」並略過}$$

$$\text{Confidence} = 1.0,\quad \text{Reason} = \texttt{extracted} \quad \text{（首版零 LLM，無 INFERRED 邊）}$$

$$\text{Resolve}(\text{ref}) = \begin{cases}
1)\;\text{相對來源路徑精確比對（含目錄型實體）} & \to \text{命中} \\
2)\;\text{全域路徑精確比對}（\pm.\text{md}, \pm.\text{ai-core/} \text{前綴}） & \to \text{命中} \\
3)\;\text{路徑 suffix 唯一比對（ref 含 / 時，兄弟目錄引用）} & \to \text{命中} \\
4)\;\text{實體名唯一比對（stem 或 TASK.md 等目錄名）} & \to \text{命中} \\
\text{皆未命中} & \to \text{邊照存} + \texttt{unresolved}=1 + properties.raw\_ref
\end{cases}$$

$$\text{NoiseFilter}(\text{wikilink}) : \text{raw\_ref} \ni \$\;\vee\;\text{raw\_ref} \ni \backslash n\;\vee\;\text{raw\_ref} \in \text{純數字/時間戳樣式} \to \text{skip} \quad \text{（數學記號/時間戳誤抓過濾）}$$

## Step 3: Write
```bash
# 全量（首建 / schema 升版 / 快取炸毀重建）—— 寫 graph.db.tmp → os.replace 原子換檔，重建期間舊 db 可查
python3 "${CLAUDE_SKILL_DIR}/scripts/rebuild.py" --root . --stats
# 日常結算（秒級；只消費 h11 hook 標髒的 dirty-list，跳過全樹掃描）
python3 "${CLAUDE_SKILL_DIR}/scripts/rebuild.py" --root . --incremental --dirty-only --stats
# 定期兜底（全樹 mtime 快篩，捕捉 hook 外異動與刪檔；graph.db 不存在/meta 未過 → 自動 fallback 全量）
python3 "${CLAUDE_SKILL_DIR}/scripts/rebuild.py" --root . --incremental --stats
# machine-readable 統計（settle 端可解析：消費幾檔/剩幾檔/是否 no_op）
python3 "${CLAUDE_SKILL_DIR}/scripts/rebuild.py" --root . --incremental --dirty-only --json
```

$$\text{Output} = \texttt{.ai-core/graph.db}\;(\text{gitignored}) \quad \text{schema v6} = \{nodes,\; edges(+\texttt{unresolved 專欄}),\; file\_hashes,\; meta,\; nodes\_fts(\text{FTS5 trigram，body 含 frontmatter description 前綴})\}$$

$$\text{Schema v4 索引}: \text{idx\_edges\_source} + \text{idx\_edges\_target} + \text{idx\_edges\_unresolved(partial)} + \text{idx\_nodes\_name} \quad \text{（圖走訪免全表掃）}$$

$$\text{AtomicSwapLaw（M1 封口）}: \text{full} = \text{寫}\;\texttt{graph.db.tmp} \to \text{資料+meta 同 transaction commit} \to \texttt{wal\_checkpoint} \to \texttt{os.replace} \quad \text{（∄ 半成品 db 視窗；中斷只損 tmp）}$$

$$\text{MetaLaw}: \texttt{meta}\{\text{schema\_version}{=}6,\; \text{info\_shape\_sha},\; \text{build\_complete},\; \text{built\_at}\} \quad \text{query 端以 build\_complete 判定圖完整性；增量前置檢查未過} \to \text{自動全量}$$

$$\text{ConcurrencyLaw（M2 封口）}: \text{寫端} = \text{WAL} + \text{busy\_timeout}(10s)；\; \text{dirty-list 讀寫} = \texttt{fcntl.flock}(\texttt{.ai-core/graph-dirty.lock})$$

$$\text{FTS 繁中律}: \texttt{tokenize='trigram'}\;(\text{SQLite} \geq 3.34) \to \text{substring 語意，繁中檢索可用；查詢} < 3\;\text{字元由 query 端 LIKE 降級（trigram 無完整三元組）}$$

## Step 3b: Incremental（I02/I03）

$$\text{Detect} = \underbrace{\texttt{.ai-core/graph-dirty.list}}_{\text{h11 hook 標髒，優先消費}} \cup \underbrace{\{f \mid \text{mtime\_ns} \neq \text{DB} \vee \text{size} \neq \text{DB}\}}_{\text{快篩兜底（\texttt{--dirty-only} 時跳過）}} \xrightarrow{\text{sha256}} \text{真變更檔}$$

$$\texttt{--dirty-only}: \text{候選} = \text{DirtyList 路徑（存在} \to \text{sha256 確認；不存在} \to \text{按刪除處理）}，\; \text{掃描邊界同 Step 1（被排除者若已入圖則清除）},\; \text{解析索引} = \text{DB 已知路徑全集}，\; O(|\text{dirty}|)\;\text{stat}$$

$$\text{SubgraphWrite} = \text{Delete}(\text{nodes/edges/FTS/hashes} \mid \text{source} \in \Delta) \to \text{Reparse}(\Delta) \to \text{Insert} \quad O(|\Delta|)$$

$$\text{DeletedFile}(\text{DB 有磁碟無}) \to \text{節點+出邊清除}，\; \text{入邊} \to \texttt{unresolved}{=}1(\text{raw\_ref}=\text{舊路徑})$$

$$\text{ShadowResolve}: \Delta \neq \emptyset \to \forall\,e \in \{\texttt{unresolved}{=}1\} \xrightarrow{\text{resolve\_target}} \text{命中則補 target\_id} + \texttt{unresolved}{=}0 \quad \text{（改名/搬移反向引用修復）}；\;\text{邊被刪檔／補檔重解析時保留 subject／object}$$

$$\text{LazySettle}: \text{hook（h11）只 append（零解析）} \perp \text{結算在查詢端；commit 後 flock 內重讀 dirty-list 只移除已消費項（並行標髒不丟失；解析失敗項保留重試）}$$

## DirtyList 協議（SSOT — h11 / graph-rebuild / graph-query 三方共守）

| 項 | 約定 |
|---|---|
| 路徑 | `.ai-core/graph-dirty.list` |
| 行格式 | 相對 KC root 路徑、正斜線、一行一路徑、UTF-8 |
| 互斥 | 讀寫皆須 `fcntl.flock` 排他鎖，鎖檔 `.ai-core/graph-dirty.lock` |
| 寫入者 | h11 hook（append 去重）；消費者 = rebuild（結算後移除已消費項） |

## Exit Code 契約

| Code | 語意 |
|---|---|
| 0 | 成功（full / incremental / no_op 皆同）；另一 rebuild 執行中而讓路亦為 0（`mode: skipped`，本次未重建） |
| 1 | 內部錯誤 / PyYAML 依賴缺失 / SQLite 錯誤 |
| 2 | 參數誤用（argparse 保留） |

## Step 4: Confirm

```
✅ Graph rebuilt

DB:     .ai-core/graph.db
模式:   {full | incremental}
Nodes:  {N}（依 label 分組）
Edges:  {E}（依 type 分組，unresolved: {U}）
耗時:   {T}s（incremental 另列：候選/重解析/刪除/shadow-resolved）
```

$$\text{絕對禁止}=\begin{cases}\text{呼叫任何 LLM API} & \text{首版 EXTRACTED 層 only，INFERRED 語意邊屬未來擴充}\\\text{修改 markdown 原檔} & \text{圖恆為單向衍生，SSOT 不可逆寫}\\\text{增量模式跳過 sha256 確認直接重解析} & \text{mtime 誤報會放大 I/O}\\\text{full 模式直接寫 graph.db} & \text{必須 tmp + os.replace，否則重建視窗擊穿 query FallbackLaw}\end{cases}$$

$$\delta(\text{graph-rebuild}) = [\text{full}: \text{Scan}(.\text{ai-core}, \text{排除}\{.\text{cache}, \text{resources}, \texttt{.scroll-snapshots}, \texttt{.ai-core/tmp}\}) \mid \text{incr}: \text{MetaCheck} \to \text{DirtyList} \cup \text{mtime 快篩} \to \text{sha256} \mid \text{dirty-only}: \text{DirtyList 路徑 only（秒級日常路徑）}] \to \text{Parse}(\text{frontmatter+body，零 LLM}) \to \text{Extract}(\text{edges}: \text{frontmatter 六欄位} \cup \text{wikilink}(\text{NoiseFilter}) \cup \text{link} \cup \text{info triple}, \text{4 級 Resolve}) \to \text{Write}(\text{SQLite v6: full 寫 tmp} \xrightarrow{\texttt{os.replace}} \text{原子換檔} \mid \text{WAL 子圖寫回} + \text{ShadowResolve}) \to \text{LazySettle}(\text{flock 內清已消費 dirty 項}) \to \text{Confirm}$$
