# SizeLaw（Law 21・檔案體積律）規格

> SSOT：門檻表本檔；機械閘＝`skill-audit/scripts/size_scan.py`（`LIMITS` 須與本表同步）；既有超限＝`skill-audit/references/size-baseline.json`。
> 調研依據見 `resources/ledgers/cases.ndjson`（Law 8：調研不入條文）。

$$\text{SizeLaw}(f) = \text{Classify}(f) \to \text{Metrics}(f) \to \text{Judge}(\text{warn} \mid \text{block}) \to \text{Ratchet}(\text{baseline})$$

## 一、分類（MECE，依路徑判定）

| 類別 | 判定 | 套律 |
|---|---|---|
| `def` | `SKILL.md` | 行數兩級 |
| `rule-ref` | `references/*.formula.md`（會被 StrongRef 載入的規則） | 行數兩級 |
| `doc-ref` | `references/*.md` 其餘（調研、白話、範本） | 只警告；>300 行須有目錄／分節 |
| `data` | `.yaml/.yml/.json/.csv/.toml`（規則表、詞庫） | 只警告；長度＝資料量非設計問題 |
| `script` | `.py/.js/.mjs/.ts/.sh/.ps1` | 行數＋函式長度＋圈複雜度＋子命令數 |
| `test` | `tests/`、`test_*`、`test-*`、`*_test.*` | 只警告 |
| 不套 | `resources/`（Law 3 靜態素材）、根層生成索引、`generated_at` 生成檔、`archived/`、`node_modules` 等 | — |

$$\text{RuleRefLaw}: f\in\texttt{references/*.formula.md}\;\text{是規則} \iff \text{自 SKILL.md（或其載入之規則檔、他 skill SKILL.md／scripts／hooks）可引用到它（檔名或短碼如 E02）}；\;\neg\text{可達}\vee\text{frontmatter }\texttt{type: research-report} \to \text{size\_scan 警告「改 .md」}；\;\text{調研報告恆 }\texttt{.md}\;(\text{doc-ref})$$

## 二、門檻（超過即觸發；warn → 提示，block → skill-audit A10 Fail）

| 類別 | 指標 | warn | block |
|---|---|---|---|
| script | 模組行數 | 500 | 1000 |
| script | 最長函式行數 | 100 | 200 |
| script | 最高圈複雜度（McCabe） | 20 | 50 |
| script | argparse 子命令數（職責代理） | 15 | 30 |
| def | 行數 | 300 | 500 |
| rule-ref | 行數 | 400 | 800 |
| doc-ref | 行數 | 600 | — |
| data | 行數 | 2000 | — |
| test | 行數 | 1500 | — |

$$\text{GodFile}(f) = \text{script}(f) \wedge \text{lines} > 500 \wedge |\{\text{超標指標}\}| \geq 2 \quad（\text{大而雜，不只是大}）$$

## 三、例外與棘輪

$$\text{Ratchet}: f \in \text{baseline} \to \begin{cases} \text{lines} \leq \text{baseline}(f) & \to \text{⏸ 暫緩（不擋）} \\ \text{lines} > \text{baseline}(f) & \to \text{block（只准縮不准長）} \end{cases}；\;f \notin \text{baseline} \wedge \text{block} \to \text{必拆檔}$$

$$\text{Exempt}: \text{檔首 15 行內}\;\texttt{size-exempt: \{理由\}} \to \text{🔓}（\text{理由必填；比照 pylint disable，須能被 grep 盤點}）$$

$$\text{FuncRatchet}: \forall g \in \text{script}.\text{functions},\; CC(g) > 20 \to \text{baseline.functions}[f][g]；\; g \in \text{baseline} \to CC(g) \leq \text{baseline}(g)\;（\text{只准降}）；\; f \in \text{baseline.files} \wedge g \notin \text{baseline} \wedge CC(g) > 50 \to \text{block}$$

> 補洞：檔級 `complexity` 只記全檔最高函式，同檔次高者可偷偷長到最高值也不被抓。函式鍵＝限定名（`Class.method`、`outer.inner`，同名重定義 `name#2`）；改名視同新函式。新程式碼目標 CC ≤ 15（Sonar 認知複雜度預設）～ 20（warn），不設機械閘。

$$\text{baseline 更新}: \texttt{size\_scan.py --write-baseline}\;\text{只在}\;\{\text{拆檔後縮小},\;\text{使用者核可新增}\}\;\text{時執行}；\;\neg\text{為了讓閘通過而重寫}$$

## 四、拆檔準則（block 時怎麼拆）

$$\text{Split}(f) = \text{按職責切}（\text{子命令群}\to\text{模組}）\succ \text{按層切}（\text{I/O}\mid\text{純邏輯}\mid\text{CLI}）\succ \text{按長度硬切}；\;\text{入口檔保留 CLI 相容（舊指令不變）}$$

## 五、機械守門

範圍＝FOS 全域：`.claude/skills`＋`.claude/hooks`＋`.claude/scripts`（後兩者 baseline key＝`../hooks/x.py`）。三道閘同一判準（block＝超限且〔不在 baseline ∨ baseline 指標變大〕），皆含函式級：

| 閘 | 掛點 | 掃描面 | 實測耗時 |
|---|---|---|---|
| 提交閘 | `h36_size_gate.py`（PreToolUse Bash，攔 `git commit`；KC 專屬）＋ git-commit SizeGate 步驟 | `--staged`（同指令先 `git add`／`commit -a` → `--changed`） | 毫秒～0.3 秒（只量本次檔） |
| 守門測試 | `skill-audit/scripts/tests/test_size_guard.py` | 全域＋baseline 死條目檢查 | 約 2.2 秒 |
| 發布閘 | `fos_build.py` release_gates → `size_gate()` | 全域 | 約 2.2 秒 |

$$\text{粒度}: \text{行數-only 全掃} \approx 0.1\,\text{s} \;\mid\; \text{含函式級 AST 全掃} \approx 2.2\,\text{s} \;\mid\; \text{提交閘只掃暫存檔} \Rightarrow \text{函式級恆納入（成本在全掃才顯著，而全掃只在測試／發布）}$$

$$\text{baseline 條目}=\text{files}[f]\{lines, func\_lines, complexity\}\;（\text{三指標各自只准縮}）\;\cup\;\text{functions}[f]\{g: CC\}\;（\text{逐函式只准降}）；\;\texttt{--write-baseline}\;\text{只准全域掃}；\;\text{逃生}=\texttt{SIZEGATE\_ALLOW=1}（\text{只放行提交閘，回報必列；發布閘仍擋}）$$
