---
name: note-sort
description: note-sort
desc-omitted: grammar
argument-hint: "[filter: domain|tag|keyword|quadrant] [--archived | --all | --inbox] [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [note-link, ai-core-contract]
related: [graph-query]
type: crud
context-cost: light
scope: core
---
# Note Sort
## 定義
$$\text{NoteSort} = \text{GraphPriority}(\text{list --label note}\;\xrightarrow{exit\;1\vee3}\;\text{Fallback}) \to \text{Scan} \to \text{Index} \to \text{Group}(\text{mode}) \to \text{Display}$$
## 規則
$$R_1:\;\text{InboxFiles} = \text{Glob}(\texttt{.ai-core/notes/\_inbox/*/*.md})\;（\text{SystemDirLaw：}\texttt{\_}\text{ 前綴＝系統目錄，非 domain；預設不顯示、不入 index.json}）$$
$$R_2:\;\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \exists\,\texttt{-t/-p/-n} \to \text{略過 Step 0，ActiveFiles}=\texttt{.ai-core/\{C\}/references/**/*.md}\;\text{only}；\;\text{無旗標} \to \text{ActiveFiles} \mathrel{\cup}= \text{本 ACS 綁定（SESSION.md task／project）之}\;\texttt{\{C\}/references/}（\text{非 ACS 不加}）；\;\text{Display 標來源容器}；\;\text{容器檔只顯示、不入}\;\texttt{notes/index.json}$$
$$R_3:\;\text{index.json}\perp\text{display flag}；\;\text{全量寫入 AllFiles（active}\cup\text{archived）}；\;∵\;\text{index 是 SSOT，不隨顯示旗標縮水}；\;\text{執行者}=\text{ai_core_indexer.py --entity note --incremental}$$
$$R_4:\;\text{GraphPriority}：exit\;1\vee3\Rightarrow\text{Fallback 走 Scan}；\;\text{indexer 找不到}\Rightarrow\texttt{XPKG\_MISSING}\text{ 停}；\;∵\;\text{圖查詢與跨包腳本皆可能缺，缺時降級而非靜默錯}；\;\text{執行者}=\text{graph-query／xpkg 查找}$$
$$R_5:\;\text{note\_type（frontmatter）}\neq\text{file\_suffix（檔名）}；\;\text{衍生檔與主體共享 note\_type}；\;∵\;\text{兩維度混用會讓分組與統計失真}；\;\text{執行者}=\text{自律}$$
## 架構
`graph-query list --label note`（圖優先，失敗 fallback glob）→ `ai_core_indexer.py`（core-foundation 包 graph-rebuild/scripts，經 xpkg 查找）→ `.ai-core/notes/index.json`；範圍規則見 notes-contract
## 流程
## Step 0: GraphPriority（I04 additive・圖優先，未動 Scan/Index 邏輯）
$$\text{Bash}(\texttt{graph-query list --label note}) \to \begin{cases} exit\;0 \vee 4 & \to \text{以回傳 nodes[]（path/title/status/properties）取代 Step 2 Index 之逐檔讀} \\ exit\;1 \vee 3 & \to \text{Fallback：直接進入 Step 1 現行 Scan+Index（glob+逐檔讀）} \end{cases}$$
## Step 1: Scan（Law 10 全量律）
$$\text{ActiveFiles} = \text{Glob}(\texttt{.ai-core/notes/**/references/*.md},\; \overline{archived/},\; \overline{\texttt{\_*/}})$$
$$\text{ArchivedFiles} = \text{Glob}(\texttt{.ai-core/notes/archived/**/references/*.md})$$
$$\text{AllFiles} = \text{ActiveFiles} \cup \text{ArchivedFiles},\quad \forall f: f.\text{archived} = (f \in \text{ArchivedFiles})$$
$$\text{DisplayPool} = \begin{cases}
\texttt{--archived} & \to \text{ArchivedFiles only} \\
\texttt{--all} & \to \text{AllFiles} \\
\texttt{--inbox} & \to \text{InboxFiles only（略過 Step 0 圖查詢；Group 固定按來源子目錄 google-ai／gemini／zhihu… 分組）} \\
\text{no flag} & \to \text{ActiveFiles only}
\end{cases}$$
## Step 2: Index
$$\text{每個檔案提取}: \text{domain} + \text{tags} + \text{created} + \text{modified} + \text{note\_type} + \text{related count} + \text{file\_suffix}$$
$$\text{file\_suffix} = \begin{cases} \texttt{.formula.md} & \text{公式化衍生} \\ \texttt{.mermaid.md} & \text{圖表衍生} \\ \texttt{.xmind.md} & \text{心智圖衍生} \\ \texttt{.md} & \text{主體筆記} \end{cases}$$
## Step 3: Group（依 mode）
$$\text{Mode} = \begin{cases} \text{domain} & \text{按領域分組（預設）} \\ \text{tag} & \text{按 tags 分組} \\ \text{keyword} & \text{全文搜尋後分組} \\ \text{date} & \text{按建立時間排序} \\ \text{quadrant} & \text{按重要} \times \text{緊急四象限分類} \end{cases}$$
**quadrant 模式**（AI 自主排查時最有價值）：
$$\text{Importance} = f(\text{related count} + \text{note\_type=permanent} + \text{tags 覆蓋度})$$
$$\text{Urgency} = f(\text{modified 近期} + \text{fleeting type} + \text{上下文相關度})$$
$$\text{Quadrant} = \begin{cases} \text{Q1: 重要且緊急} & \to \text{優先閱讀} \\ \text{Q2: 重要不緊急} & \to \text{深度參考} \\ \text{Q3: 緊急不重要} & \to \text{快速瀏覽} \\ \text{Q4: 不重要不緊急} & \to \text{略過} \end{cases}$$
## Step 4: Display
**note_type 兩個維度說明**：
$$\text{note\_type（frontmatter）} \neq \text{file\_suffix（檔名）}$$
$$\text{note\_type} = \begin{cases} \text{permanent} & \text{你自己的洞察、長青知識（主觀沉澱）} \\ \text{literature} & \text{外部文獻、研究報告、匯入資料（客觀參考）} \\ \text{fleeting} & \text{速記、待整理} \\ \text{MOC} & \text{目錄索引頁} \end{cases}$$
同一個主題可同時有多個 file\_suffix：`API-Design.md` + `API-Design.formula.md` + `API-Design.mermaid.md`，三者共享相同的 `note_type`。
```
📚 Knowledge Base  [{mode}]

{domain: work}  ({N} notes)
  [permanent]   API-Design.md              2026-03-01  tags: [api, design]
  [permanent]   API-Design.formula.md      2026-03-01  ← .formula.md 衍生
  [literature]  Effective-Java.md          2026-02-15  tags: [java, book]
  [literature]  Effective-Java.mermaid.md  2026-02-15  ← .mermaid.md 衍生

{domain: learning}  ({N} notes)
  ...

─────────────────────────────────────────────────────
Summary: {N} notes total

  By note_type:  permanent {N}  ·  literature {N}  ·  fleeting {N}  ·  MOC {N}
  By file type:  .md {N}  ·  .formula.md {N}  ·  .mermaid.md {N}  ·  .xmind.md {N}
```
## Step 5: GenerateIndex（Law 10 IndexLaw，I₁ 改接統一 indexer）
$$\text{index.json} \perp \text{display flag},\quad \text{全量寫入 AllFiles（active + archived）}$$
$$\text{Bash}(\texttt{python3 "\$I" --entity note --incremental})$$
> I 定位（indexer 屬 core-foundation 包 graph-rebuild/scripts，與本包不同包，PackageLocalLaw）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; I=$(xpkg graph-rebuild scripts/ai_core_indexer.py) || exit 3`（XpkgSh v1，i68 R1：原 `ls … | head -1` 在外掛佈局取到快取最舊版；找不到 → XPKG_MISSING 停）
> 輸出格式（unchanged，SSOT 邏輯已抽至腳本，本 skill 只負責呼叫）：
> ```json
> { "generated_at": "{ISO 8601，tz＝locale.json（note_now.py）}", "total_active": 0, "total_archived": 0,
>   "entries": [{ "path": "", "title": "", "domain": "", "note_type": "",
>     "tags": [], "created": "", "modified": "", "archived": false }] }
> ```
> 寫入 `.ai-core/notes/index.json`
$$\delta(\text{note-sort}) = \underbrace{\text{GraphPriority}(\texttt{graph-query list --label note} \xrightarrow{exit\,1\vee3} \text{Fallback})}_{\text{I04 additive}} \to \text{Scan}(\text{全量 active+archived},\; \texttt{**/references/*.md};\;\text{ContainerFlag}:\texttt{-t/-p/-n}\to\{C\}\text{ only}\mid\varnothing\to\cup\,ACS\text{ 綁定容器，標來源}) \to \text{Group}(domain \mid tag \mid keyword \mid date \mid \text{QuadrantMatrix}(\text{importance} \times \text{urgency}),\; \text{DisplayPool}[--archived|--all|--inbox|\text{no flag}]) \to \text{Display} \to \text{GenerateIndex}(\texttt{notes/index.json}[archived])$$
