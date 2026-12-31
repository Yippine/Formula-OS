---
name: code-graph-query
description: "codebase-memory-mcp CLI 唯讀封裝八子命令（含 reindex/remove）；通用短名解析+濾test+全域StalenessGate；exit 0/1/3/4 契約"
argument-hint: "<fts|node|neighbors|path|list|stats|reindex|remove> [args...] [--human]"
user-invocable: true
layer: 4
blocked-by: []
blocks: []
references: []
related: [graph-query, repo-code-fetch]
type: tool
context-cost: medium
scope: domain
domain_tag: codebase-memory-mcp
---

> **SSOT = Castle 中心端**（`{CASTLE_ROOT}/.claude/skills/code-graph-query/`）。user-level 副本
> （`~/.claude/skills/code-graph-query/`）僅供跨專案調用之部署鏡射，修改一律先落地 Castle 中心端，
> 再以 `cp -r`（或 `skills-sync`）重新同步，切勿直接改 user-level 副本。

# Code Graph Query
## 定義
$$\text{CodeGraphQuery} = \text{ResolveTarget}(\text{短名/路徑} \to \text{realpath} \to \text{slug}) \to \text{StalenessGate}(\text{git HEAD} \neq \text{全域 stamp} \to \text{警示不阻塞}) \to \text{Dispatch}\{fts, node, neighbors, path, list, stats, reindex, remove\} \xrightarrow{\text{subprocess}} \texttt{codebase-memory-mcp cli}\;\to\;\text{JSON}(\text{default}) \mid \texttt{--human}$$

本 skill 是 `codebase-memory-mcp`（任一已索引 repo/project 之程式碼圖：Function/Class/Route/... × CALLS/IMPORTS/...）的**唯讀**（除 reindex/remove 外零寫入圖資料）CLI 封裝，介面手感仿 `graph-query`（AI Core 實體圖，不同資料源，互不相關）。零 LLM，純標準庫，`subprocess` 呼叫外部 binary。**手動按需調用，不掛任何 fetch 流程自動觸發**（選項 C）。任一本機路徑皆可查詢/reindex。

$$\text{ExecutionFact}: \text{binary}=\texttt{\textasciitilde/.local/bin/codebase-memory-mcp}\;\texttt{cli <tool> '<json>'} \quad \text{（stderr 恆吐一行 mem.init log，本 script 只 parse stdout）}$$

## 架構：子命令
| 子命令 | 對應 cbm tool | 要點 |
|---|---|---|
| `fts <repo> <詞...>` | search_graph（`--text` 改走 search_code） | limit 25 廣召回 → 客端路徑 regex 濾 tests（`tests?/\|__tests__/\|\.test\.\|\.spec\.\|_test\.`）→ 截 `--limit`（預設 5）；`--tests` 保留 |
| `node <repo> <name>` | search_graph 精確 name 解析 + get_code_snippet | 定位+讀碼一步；多筆精確同名 → `ambiguous_matches` |
| `neighbors <repo> <name>` | query_graph（Cypher `CALLS` 1-hop） | `--direction in\|out\|both`（預設 both） |
| `path <repo> <name>` | trace_path | 固定 `direction=both`（見 workaround 2） |
| `list [--all]` | list_projects | 兩態輸出：已索引（含 stale 標記）+ 候選（repos/projects 分組，symlink 標記）；預設彙總計數，`--all` 展開 |
| `stats <repo>` | index_status（`--schema` 附 get_graph_schema） | 零掃描，不觸發索引稅 |
| `reindex <repo> [--force]` | index_repository | realpath 去重 → 巢狀自動排除（瞬時 .gitignore，`--force`=連巢狀一併索引）→ 顯式 opt-in 執行前印稅警示；完成寫全域 stamp + 透傳 `excluded` + 上游 gap 提示 |
| `remove <repo>` | delete_project | 刪 cbm 專案 + 刪全域 stamp |

`fts`/`node`/`neighbors`/`path`/`stats` 前置 StalenessGate（`list`/`reindex`/`remove` 不需要）。

## <repo> 短名解析（四層）

$$\text{ResolveTarget}(\text{arg}) = \begin{cases}
① & \texttt{.ai-core/repos/*/.cache/code} \text{ 子目錄名（symlink 亦 realpath 解析）} \\
② & \texttt{.ai-core/projects/*/.cache/code} \text{ 子目錄名（多為 symlink 指向活專案）} \\
③ & \text{①②皆未命中 } \wedge \text{ arg 本身是現存目錄路徑} \to \text{直接視為 target（realpath 正規化）} \\
④ & \text{③命中但無 anchor 對應} \to \texttt{basename(realpath)} \text{ 小寫化作顯示短名（純顯示，非映射鍵）}
\end{cases}$$

「已索引」判定 = **realpath** 對 `list_projects` 之 `root_path` 比對，非短名字串比對——**去重律**：reindex 一律先 realpath 正規化目標再傳 cbm，故同一實體 repo 經 symlink 路徑或實路徑恆解得同一 realpath、不會各得一個 slug。

## 規則
## 巢狀 `.git` 守門 v2（reindex 前置，自動排除律）

判斷依據：目標樹內存在**任何**嵌套 `.git`（排除根自身），與名稱無關。窮盡掃描（命中即剪枝不下鑽，成本≈外層樹；同構 cbm「不追 symlink」，`os.walk(followlinks=False)`；prune 四大排除目錄）。

$$\text{AutoExcludeLaw}: \text{偵測巢狀根} \to \text{瞬時寫入目標 .gitignore 標記區塊} \to \text{索引其餘} \to \text{byte 級還原} \quad (\texttt{--force} = \text{不掃描，連巢狀內容一併索引})$$

排除通道實證：cbm **直接解析 `.gitignore`**（ignored 目錄進其 excluded 清單）、**不認 `.git/info/exclude`**、巢狀 repo 內容確會漏入索引，故以 `.gitignore` 瞬時標記區塊為唯一可靠排除通道；崩潰殘留區塊自識別，下次注入時冪等清除。non-git 目標含巢狀 → ABORT（exit 3，無 `.gitignore` 通道保證）。

## StalenessGate（stamp 全域化）

$$\text{stamp} = \texttt{\textasciitilde/.cache/codebase-memory-mcp/stamps/\{slug\}.stamp}（\text{slug}=\text{cbm 回傳之 project 名；內容}=\text{索引當下 git HEAD}）$$

$$\text{查詢時} \to \texttt{git -C \{realpath\} rev-parse HEAD}（\sim\!10ms）\text{ 比對 stamp}: \begin{cases} \text{同} & \to \text{直查} \\ \text{異} & \to \{stale\_warning: true\} + \text{建議 reindex，\textbf{照樣執行查詢}} \\ \text{stamp 缺失} & \to \{stamp\_initialized: true\}\text{（以現行 HEAD 為假定基準寫入）} \\ \text{non-git（目標自身無 }\texttt{.git}\text{；}\neg\text{靠 }\texttt{git -C}\text{ 上溯外層 repo}） & \to \text{優雅降級，不比對不警示} \end{cases}$$

**永不自動 reindex**——80s(hermes)~2m(openclaw) 稅只在顯式 `reindex` 子命令發生。

## 已知限制（決策 B：僅記錄，不建自動追蹤）

- `index_repository` 上游無 `exclude` 參數，`build`/`target`/`.next`/`vendor` 等頂層目錄**不會**被 cbm 自動排除（僅 `.git`/`node_modules`/`.venv`/`dist` 內建排除）；reindex 回應恆附 `excluded` 清單 + 命中上述目錄時的「上游 gap」提示（不阻塞，僅提醒索引可能膨脹）。
- 修復時點不可控，本 skill 不建排程/輪詢追蹤——**執行 `codebase-memory-mcp update` 升級版本後，應重新驗證 build/ 等目錄排除行為與 exclude 參數是否已補上**，屆時可能可移除此限制註記。

## `remove` 子命令定位（決策 C：不升格實體）

「已索引清單」屬衍生快取狀態（可 `delete_project` + `reindex` 無損重建，無獨立資訊增量），不符 AI Core 實體資格：不建 `code-graph-*` CRUD 實體目錄，僅由 `remove <repo>`（`delete_project` + 刪全域 stamp 檔）補生命週期最後一環。

## 已知 cbm 缺陷 workaround（內藏於 script，勿在消費端重複處理）

1. BM25 忽略 `file_pattern` → 客端固定 `limit:25` 廣召回 + 路徑 regex 濾 tests
2. `trace_path` 參數名是 `function_name`（非 schema 所述 `entry_point`）；`direction` 僅 `both` 已驗證有效，其餘值（`out`/`forward`/`callees`...）cbm 靜默回空——故本 wrapper 固定傳 `both`，不對外暴露壞掉的旗標
3. `search_code` 參數名是 `pattern`（非 `query`）
4. `query_graph` 參數名是 `query`（非 `cypher`）
5. `index_repository` 無 exclude 參數（見上「已知限制」）

## Exit Code 契約（沿用 graph-query v2，避開 argparse 保留的 2）

| Code | 語意 |
|---|---|
| 0 | 正常，有結果 |
| 1 | 內部/查詢錯誤（cli 呼叫失敗、JSON 解析失敗） |
| 3 | repo 短名未映射/未索引/binary 不存在/non-git 目標巢狀守門 ABORT（消費端應退回 grep 等其他手段） |
| 4 | 查無結果（合法空，非錯誤） |

`found: true` ⟺ exit 0；恆含 machine-readable `reason`。

## 流程：Usage

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py list --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py fts openclaw telegram outbound send --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py fts hermes-agent yaml config load --tests --limit 10
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py node openclaw sendCoreMessage --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py neighbors openclaw sendCoreMessage --direction in --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py path openclaw sendCoreMessage --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py stats graphify --schema --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py reindex graphify --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py reindex /path/to/any/repo --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py reindex demo-platform --human  # 巢狀 repo 自動排除後索引其餘
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py list --all --human
python3 ${CLAUDE_SKILL_DIR}/scripts/query.py remove some-test-repo --human
```

## 限制

- `neighbors` 僅走 `CALLS` 邊（未涵蓋 IMPORTS/INHERITS/... 等其餘 16 種邊型）
- `impact`（反向依賴遞迴）、`export`（視覺化）未實作——首版範疇裁定（references 表），cbm 自帶 `--ui` HTTP viz 已覆蓋後者
- `node`/`neighbors` 的節點解析依賴 `search_graph` bm25 排序取精確 name 命中，非圖資料庫原生 O(1) 查找；同名多節點（跨檔案）僅回 ambiguous 清單，不猜測

## 消費者

`repo-code-fetch`（深度調研程式碼結構時優先查圖，取代逐檔 grep/read）。本 skill 不假設任何特定消費者，僅提供穩定 CLI + exit code 契約。

沿革：`resources/ledgers/cases.ndjson`。

---

$$\delta(\text{code-graph-query}) = \text{ResolveTarget}(\text{短名/路徑} \to \text{realpath}，\text{四層解析}) \to \text{DedupLaw}(\text{realpath 正規化}) \to \text{NestedGitGuard v2}(\text{窮盡掃描} \to \text{瞬時 .gitignore 自動排除} \to \text{byte 級還原}\perp\texttt{--force 全含}；\text{non-git+巢狀}\to\text{ABORT}) \to \text{StalenessGate}(\text{git HEAD vs 全域 stamp，警示不阻塞，永不自動 reindex，non-git 降級}) \to \text{Dispatch}\{fts(\text{濾test}), node, neighbors(\text{CALLS 1-hop}), path(\text{trace\_path workaround}), list(\text{已索引}\oplus\text{候選}), stats, reindex(\text{顯式 opt-in 吃稅+透傳 excluded+上游gap提示}), remove(\text{delete\_project+刪stamp})\} \xrightarrow{\text{subprocess cli}} \text{JSON}(\texttt{reason}+\texttt{found}{\iff}exit\,0) \to exit\{0{=}ok, 1{=}error, 3{=}fallback, 4{=}empty\}$$
