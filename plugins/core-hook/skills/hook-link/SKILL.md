---
name: hook-link
description: hook-link
desc-omitted: grammar
argument-hint: "[hN] [--skill {skill-name}] [--obligations {O2,O3,O4}] [--rebuild] [--init]"
user-invocable: true
layer: 4
type: crud
context-cost: light
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-read, hook-update, hook-archive, hook-sort]
scope: core
---

# Hook Link
## 定義
> **設計偏差說明（skills-consistency）**：一般實體的 sort skill 均採 `index.json` 命名，由 sort skill 自行建立並維護。hooks 為例外：
> (1) **主體非 .md**：hooks 的 SSOT = `settings.json`，無 frontmatter 可掃描，不符合標準 sort-index 建立前提；
> (2) **自管理實體**：`hook-index.json` 的完整生命週期（Create/Rebuild/Merge/Archive 記錄）由 hook-link 統一管理，非 hook-sort 的副產品；
> (3) **命名前綴有意義**：`hook-` 標示索引歸屬，與通用 `index.json` 刻意區分，避免誤認為標準 sort 產物。
> 結論：`hook-index.json` + `hook-link` 自管理是刻意的 MECE 偏差，非命名不一致。

$$\text{HookLink} = \text{ModeDetect} \to \text{SettingsLoad} \to \text{LinkResolve} \to \text{IndexWrite} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{hook-index.json 為 hooks 唯一索引，id 取 script 檔名前綴（h1\_xxx→h1）}\;\text{∵ hooks 的 SSOT 是 settings.json，無 frontmatter 可承載 sort-index｜執 自律}$$
$$R_2:\;\text{--init 由 scripts/build-index.py 決定性執行並保留既有 eg／description／skill\_links}\;\text{∵ 避免 AI 推斷造成漂移｜執 build-index.py}$$
$$R_3:\;\text{--rebuild 才允許 AI 重推 skill\_links／obligations／eg}\;\text{∵ AI 推斷有誤差，須顯式要求｜執 自律}$$
$$R_4:\;\text{Merge 保留 archived 記錄，更新 active 記錄}\;\text{∵ 封存史不得被重建洗掉｜執 自律}$$
$$R_5:\;\text{skill\_links 由 Obligations 的 WritePath ⊆ matcher 機械推導，手動 --skill／--obligations 優先}\;\text{∵ 推導可重現，覆寫保留人為裁量｜執 自律}$$
## 架構
`settings.json`（hooks SSOT）→ `scripts/build-index.py` → `hook-index.json`；義務表 `hooks-obligation-mece.md`；hook-sort／hook-read 讀索引，hook-archive／hook-update 寫索引
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases}
\texttt{--init} & \to \text{腳本模式：執行 scripts/build-index.py（結構欄位自動化，以 (script,event,matcher) 為 key 保留既有 id/eg/skill\_links）} \\
\texttt{--rebuild} & \to \text{全量重建（含 AI 推斷 skill\_links/obligations/eg；腳本負責結構，AI 補全語意）} \\
hN + \texttt{--skill} & \to \text{單一 hook ↔ skill 關聯新增/更新（skill\_links 欄位）} \\
hN + \texttt{--obligations} & \to \text{單一 hook 義務清單手動指定（obligations 欄位，e.g. O2,O3,O4）} \\
hN \text{ only} & \to \text{AI 自動推斷 skill\_links + obligations（依 matcher 路徑 + 義務清單）}
\end{cases}$$

> `--init` 模式由 `scripts/build-index.py` 執行（零 AI 成本）：從 settings.json 解析結構欄位，保留既有 eg/description/skill_links，缺失欄位留白。適用於其他 hook skills 偵測到 `∄ hook-index.json` 的最小自動鏈觸發。
## Step 2: SettingsLoad
$$\text{Hooks} = \texttt{settings.json}[\text{hooks}] \to \text{FlatList}[H_i = \{id,\; event,\; matcher?,\; script\}]$$

> `id` 由腳本從 script 檔名前綴提取（`h1_xxx.py` → `h1`）；同腳本多 matcher 時自動加後綴（`h2a`, `h2b`）
## Step 3: LinkResolve
$$\text{LinkResolve}(H_i) = \text{PathMatch}(H_i.\text{matcher}) \to \text{Obligations} = \{O_j \mid O_j.\text{WritePath} \subseteq H_i.\text{matcher}\}$$

$$\text{SkillLinks}(H_i) = \{s \mid \exists\; O_j \in \text{Obligations},\; O_j.\text{skill} = s\}$$

> Obligations 對照表 → `hooks-obligation-mece.md`（task references，或 hook-index 建立後可內嵌）

$$\texttt{--skill}\;\{skill\text{-}name,...\} \to \text{手動指定 skill\_links，覆蓋 AI 推斷結果}$$

$$\texttt{--obligations}\;\{O2,O3,...\} \to \text{手動指定 obligations 編號，覆蓋 AI 推斷結果（同步更新對應 skill\_links）}$$
## Step 4: IndexWrite
$$\text{IndexSchema} = \begin{cases}
id & \text{hook 識別符（script 檔名前綴，e.g. h1 / h2a / h2b）} \\
event & \text{觸發事件（PostToolUse | Stop | SubagentStop | PreCompact）} \\
matcher & \text{路徑 pattern（可選，對應 settings.json matcher）} \\
script & \text{腳本檔名（bare filename，e.g. h1\_verify\_session\_turn.py）} \\
eg & \text{EG-level（High | Med | Low）—— AI 語意推斷} \\
description & \text{hook 功能說明 —— AI 語意推斷} \\
skill\_links & \text{覆蓋的 skill 名稱清單 —— AI 語意推斷} \\
obligations & \text{覆蓋的義務編號（O2, O3, ...）—— AI 語意推斷} \\
archived & \text{false（預設）| true} \\
archived\_reason & \text{（archived=true 時填入）} \\
archived\_at & \text{（archived=true 時填入）}
\end{cases}$$

$$\text{IndexWrite} = \begin{cases}
\texttt{--init} & \to \text{scripts/build-index.py（自動；結構欄位 + Merge 保留語意欄位）} \\
\texttt{--rebuild} & \to \text{AI 全量推斷後 Write（腳本先跑結構，AI 再填 eg/desc/skill\_links）} \\
\sim\!\exists\;\texttt{hook-index.json} & \to \text{Write（新建）} \\
\exists & \to \text{Merge（保留 archived 記錄，更新 active 記錄）}
\end{cases}$$

## Step 5: Confirm

```
✅ Hook Link Updated: hook-index.json

{id} → skills: {[skill-name, ...]}  obligations: {[O2, O3, ...]}
{id} → ...

Total: {N} hooks indexed  Archived: {M}
→ /hook-sort 查看象限視圖（索引加速）
```

$$\texttt{--rebuild} \to \text{重建全量，Confirm 顯示全部 id 更新摘要}$$

---

$$\delta(\text{hook-link}) = \text{ModeDetect}(\texttt{--init}[\text{腳本自動}] \mid \texttt{--rebuild}[\text{腳本+AI}] \mid \text{single}[hN] \mid \text{auto}) \to \text{SettingsLoad} \to \text{LinkResolve}(\text{PathMatch} + \text{SkillLinks};\;\texttt{--init} \Rightarrow \text{skip}) \to \text{IndexWrite}(\text{Schema: id/event/matcher/script/eg/desc/skill\_links/obligations/archived}) \to \text{Confirm}$$
