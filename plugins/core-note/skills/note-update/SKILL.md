---
name: note-update
description: note-update
desc-omitted: grammar
argument-hint: "[filepath|keyword] [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [note-create]
type: crud
context-cost: medium
scope: core
---

# Note Update
## 定義
$$\text{NoteUpdate} = \text{TargetResolve} \to (\text{Read} \;\&\; \text{Stat}) \to \text{ModeDetect} \to \text{MergeWrite} \to \text{Confirm}$$
## 規則
$$R_1\;\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \text{keyword 定位走 note-read 同一範圍}（\texttt{-t/-p/-n}\to\texttt{\{C\}/references/}\text{ only}；\varnothing\to notes \cup \text{本 ACS 綁定 task／project}）；\;\text{原地改寫，}\textbf{不搬容器}$$
$$R_2:\;\text{MergeWrite}=\text{entity\_fm.py replace；草稿精準替換}\;\wedge\;\text{未點名區塊原樣保留}\;\wedge\;modified=\text{今天}；\;\because\;\text{整檔覆寫會毀未改動內容}；\;\text{自律（Step 4）}$$
$$R_3:\;\text{Mode 無明確指定}\to\text{詢問使用者}；\;\because\;\text{content／frontmatter 誤判會改錯區塊}；\;\text{自律（Step 3）}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`，以下主檔寫入沿用該流程與宿主署名。
定義下方的 `xpkg` 函式後，同一個 shell 先跑 `E=$(xpkg ai-core-contract scripts/entity_fm.py) || exit 3`。

無自有腳本／hook；呼叫 `note-read`（keyword 定位）；schema 讀 `note-create/references/frontmatter-schema.formula.md`；容器旗標範圍同 `note-io-laws` L4。
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{note-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: 讀取快照
在私有暫存目錄把目標複製成獨立原稿 `$base`，再複製原稿為 `$draft`。只讀原稿，精準修改草稿，保留其他內容。

$$\text{Read}(\text{base}) \;\&\; \text{Bash:stat}(\text{target})$$

## Step 3: ModeDetect
$$\text{Mode} = \text{content} \mid \text{frontmatter} \mid \text{both}$$

- "補充內容", "修改內文" → `content`
- "補齊 frontmatter", "缺少欄位", "fix frontmatter" → `frontmatter`
- 無明確指定 → 詢問使用者

## Step 4: MergeWrite
### Frontmatter 更新（`frontmatter` | `both` mode）
Schema 參考 `.claude/skills/note-create/references/frontmatter-schema.formula.md`。

$$\text{Merge} = \text{原有欄位保留} + \text{缺少必填欄位補齊} + \texttt{modified} = \text{今天}$$

在草稿合併完整清單。

### 所有模式共用
在草稿同步更新 `modified` 為今天，執行 `python3 "$E" replace "$path" --base "$base" --input "$draft" --apply`，持鎖核對原稿並記錄 `writer_host`、`writer_session`、`writer_at`。主檔已變就從第 2 步重新讀取並合併雙方改動。缺署名即停止。

## Step 5: Confirm
```
✅ Note updated

File:   {filepath}
Mode:   {content | frontmatter | both}
Added:  {新增的欄位或內容摘要}
Kept:   {保留的欄位清單}
```

---

$$\delta(\text{note-update}) = \text{TargetResolve}(\text{args}\|\text{keyword}\|Ask;\;\text{ContainerFlag}=\text{note-read 範圍，原地不搬}) \to \text{Read}\|\text{Stat} \to \text{ModeDetect}(\text{content}|\text{frontmatter}|\text{both}) \to \text{MergeWrite}(\text{entity\_fm.py replace, modified=today}) \to \text{Confirm}$$

### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
