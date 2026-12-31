---
name: memory-update
description: memory-update
desc-omitted: grammar
argument-hint: [filepath | topic-keyword]
layer: 1
user-invocable: true
blocked-by: [memory-contract]
blocks: []
references: []
related: [memory-create]
type: crud
context-cost: medium
scope: core
---
# Memory Update
## 定義
$$D=\text{更新既有 memory：}\text{target}\to\text{ModeDetect}\to\text{草稿}\ \text{合併寫回}\to\text{modified＝今天}$$
## 規則
$$R_1:\;\texttt{modified}=\text{今天（必須更新）}；\;∵\;\text{索引與排序依 modified 判新舊}；\;\text{執行者＝自律}$$
$$R_2:\;\texttt{persona}\ \text{只准補欄（缺欄依 session\_id／ACS 推定）、不准改既有歸屬，除非使用者明說}；\;∵\;\text{PersonaTagLaw，歸屬不可事後改寫}；\;\text{執行者＝自律}$$
$$R_3:\;\text{以 }\text{草稿}\text{ 精準修改，保留未修改部分，不整檔覆寫}；\;∵\;\text{避免丟失既有內容}；\;\text{執行者＝自律}$$
## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`，以下主檔寫入沿用該流程與宿主署名。
定義下方的 `xpkg` 函式後，同一個 shell 先跑 `E=$(xpkg ai-core-contract scripts/entity_fm.py) || exit 3`。

$$A=\{\texttt{memory-read}\ (\text{TargetResolve}),\ \texttt{memory-create}\ (\text{persona 取值}),\ \texttt{persona\_paths.py}\ (\text{hook 腳本}),\ \texttt{memory-contract}\}；\;\text{無自帶 scripts}$$
## 流程
$$\text{MemoryUpdate} = \text{TargetResolve} \to (\text{Read} \;\&\; \text{Stat}) \to \text{ModeDetect} \to \text{MergeWrite} \to \text{IndexRefresh} \to \text{Confirm}$$
### Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{memory-read}(\text{keyword}) \mid \text{Ask}$$
### Step 2: 讀取快照
在私有暫存目錄把目標複製成獨立原稿 `$base`，再複製原稿為 `$draft`。只讀原稿，精準修改草稿，保留其他內容。

$$\text{Read}(\text{base}) \;\&\; \text{Bash:stat}(\text{target})$$
### Step 3: ModeDetect
**前置攔截**：使用者提到 importance / 重要性 → 只改草稿的 importance 欄，接第 4 步：

$$\text{ImportanceUpdate}: \text{Read}(\text{target.md frontmatter}) \to \text{update importance field} \to \text{Write}(\text{draft})$$

**PersonaGuard（PersonaTagLaw，R_2）**：`persona` 欄只准補（舊檔缺欄時依 `session_id`／ACS 歸屬推定後加欄，不改正文）、不准改既有歸屬，除非使用者明說；補欄值取法同 memory-create（使用者本人內容＝`ray`，AI 撰寫＝`python3 "$H/persona_paths.py" current`）。

**一般模式**：

$$\text{Mode} = \begin{cases}
\text{content} & \text{"補充內容", "修改"} \\
\text{frontmatter} & \text{"補齊欄位", "fix frontmatter"} \\
\text{both} & \text{無明確指定} \to \text{詢問使用者}
\end{cases}$$
### Step 4: MergeWrite
$$\texttt{modified} = \text{今天（必須更新）}\;(R_1)$$

在草稿同步更新 `modified` 為今天，執行 `python3 "$E" replace "$path" --base "$base" --input "$draft" --apply`，持鎖核對原稿並記錄 `writer_host`、`writer_session`、`writer_at`。主檔已變就從第 2 步重新讀取並合併雙方改動。缺署名即停止。
### Step 5: Confirm
```
✅ Memory updated

File:   {filepath}
Mode:   {content | frontmatter | both | importance}
```

$$\delta(\text{memory-update}) = \text{TargetResolve} \to \text{ModeDetect}(\text{content} \mid \text{frontmatter} \mid \text{importance}) \to \text{MergeWrite}(\text{.md frontmatter SSOT})$$
### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
