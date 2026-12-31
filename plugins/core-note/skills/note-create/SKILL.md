---
name: note-create
description: note-create
desc-omitted: grammar
argument-hint: "[source] [domain?] [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [note-from-docx, note-from-image, note-from-pdf, note-from-pptx, note-read, note-to-canvas, note-to-formula, note-to-markdown, note-to-mermaid, note-to-notebooklm, note-to-xmind, note-to-zh, note-update, web-feature-create]
type: crud
context-cost: medium
scope: core
---

# Note Create

## 定義
$$\text{NoteCreate} = \text{SourceDetect} \to \text{PathResolve} \to (\text{Read} \;\&\; \text{Stat}) \to \text{FrontmatterGen} \to \text{Write} \to \text{Confirm}$$

## 規則
$$\text{DomainGate}(d) = \text{DomainResolve}(d) \quad \text{SSOT} \to \texttt{notes-contract/references/domain-resolve.formula.md}（\text{讀 }\texttt{\~/.ai-core/personas/fos/ledgers/notes.json}\text{；缺檔＝free 模式}）；\text{Gate 必含 SourceDomainCheck（MUST NOT 以來源當 domain）＋}\texttt{domain=X ← 依據：…}\text{ 證據行}$$

$$\text{ContainerFlag（note-io-laws L4 / flag-registry）}: C = \text{ContainerInfer}（\texttt{note-import} \text{ Step 2 SSOT}：\texttt{-t/-p/-n} \succ \text{ACS 綁定（SESSION.md task／project）} \succ \text{CWD} \succ \text{NL} \succ \texttt{notes/\{domain\}}）；\;\text{多候選}\to\text{併入 DomainGate 一次列出（首位推薦＋理由），不另開問句}；\;\text{無語境且非 ACS}\to\texttt{notes}；\;\text{DomainGate 只在 }C=\texttt{notes}\text{ 時}$$

## 架構
### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。

定義上方的 `xpkg` 函式後，同一個 shell 先跑 `E=$(xpkg ai-core-contract scripts/entity_fm.py) || exit 3`。

## 流程
## Step 1: SourceDetect
$$\text{Source} = \text{args}[0] \to \begin{cases} \text{外部路徑（含 / 或副檔名）} & \to \text{Read}(\text{file}) \\ \text{純文字內容} & \to \text{直接使用} \end{cases}$$

$$\text{Domain} = \text{args}[1] \mid \text{ContentInfer}(\text{source}) \quad \text{（AI 自動推斷）}$$

$$\text{Title} = \text{ContentInfer}(\text{source}) \quad \text{（永遠 AI 推斷，不接受使用者輸入）}$$

$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/\{C\}/references/}$$

## Step 2: PathResolve
$$\text{PathOverride}: \exists\;\text{caller-path} \to \text{Path} = \texttt{\{caller-path\}/\{filename\}.md}$$

$$\text{Default}: \text{Path} = \texttt{.ai-core/\{C\}/references/\{filename\}.md}\;（C\;\text{預設}\;\texttt{notes/\{domain\}}）$$

$$\text{filename} = \begin{cases} \texttt{\{yyMMdd\}-\{topic-en\}} & \text{有明確時間} \\ \texttt{\{topic-en\}} & \text{長青知識} \end{cases}$$

`topic-en`：英文 Title Case，空格分隔，≤ 60 字元。

## Step 3: 讀取來源（並行）
$$(\text{匯入模式}) \to \text{Read}(\text{source file}) \;\&\; \text{Bash:stat}(\text{source file})$$

$$(\text{建立模式}) \to \text{今天} = \text{created time}$$

## Step 4: FrontmatterGen
參考 `references/frontmatter-schema.formula.md`。

必填：`created`, `modified`, `tags`, `source_system`, `note_type`, `persona`（PersonaTagLaw：使用者本人內容＝`ray`；AI 撰寫＝本窗人格（`python3 "$H/persona_paths.py" current`，`$H` 見檔末〈跨包 hook 定位〉）；舊檔不補，缺欄讀成 `fos`）

> note-from-*（21 支）一律經本步驟 FrontmatterGen 統一帶 `persona`，不逐支改；只有 `note-from-monologue`、`note-import` 固定 `ray`。

$$\text{Merge 規則}: \text{原有欄位保留},\; \text{缺少必填欄位補齊}$$

推斷邏輯：

- `note_type`：深度研究 → `literature`；個人洞察 → `permanent`；速記 → `fleeting`；索引 → `MOC`
- `source_system`：手動建立 → `manual`；AI 生成 → `ai-generated`；網頁匯入 → `web`

## Step 5: Write
先讀 `ai-core-contract/references/entity-write.formula.md`，依其 `create` 流程建立筆記。TaskRefSync 另取 TASK.md 快照，以 `replace` 合併去重。
將完整檔頭和正文寫到私有暫存草稿 `$draft`，用 `python3 "$E" create "$path" --input "$draft" --apply` 原子建立並記錄 `writer_host`、`writer_session`、`writer_at`。目標已存在或無法署名就停，保留原檔。匯入時只取來源正文，避免重複檔頭。

$$\text{TaskRefSync}: C = \texttt{tasks/x} \to \text{合併 TASK.md 既有}\;\texttt{references:}\;\text{清單追加}\;\texttt{references/\{filename\}.md}（\text{沿該檔 block／inline 寫法}）；\;\nexists\;\text{該欄}\to\text{不新增欄位，Confirm 註明未登記}$$

匯入模式 → 原始檔不刪除（由使用者決定）。

$$\text{Visibility（選填）} = \texttt{public} \mid \texttt{private} \mid \varnothing \to \begin{cases} \varnothing & \to \text{domain fallback（notes.json domains[].visibility；查無（新 domain／缺 domain）→private）} \\ \exists & \to \text{原值採用} \end{cases}\;；\text{建立後順手一句提示（不阻斷）：要不要標注 visibility？}$$

## Step 6: Confirm
```
✅ Note created

Path:    {resolved-path}/{filename}.md
Container: {C}  ← 依據：{flag | ACS 綁定 | CWD | NL | notes 預設}
Domain:  {domain}
Tags:    {tags}
Type:    {note_type}
Source:  {source_path | "new"}
```

---

$$\delta(\text{note-create}) = \text{SourceDetect} \to \text{ContainerFlag}(\texttt{-t/-p/-n} \succ ACS \succ CWD \succ NL \succ notes；\text{多候選併 Gate}) \to \text{DomainGate}(d) \to \text{PathResolve}(\text{caller-path} \mid \texttt{.ai-core/\{C\}/references/}) \to \text{FrontmatterGen} \to \text{Write}(+\text{TaskRefSync}) \to \text{Confirm}$$

<!-- inject:core -->
Write: entity_fm.py create，僅新建，重名停下。
PathResolve: caller-path 優先；容器 C＝`-t/-p/-n` ≻ ACS 綁定 ≻ CWD ≻ NL ≻ notes（note-import ContainerInfer）；預設 `.ai-core/{C}/references/{yyMMdd}-{topic-en}.md`（有時間）| `{topic-en}.md`（長青知識）
FrontmatterGen: 必填 `created/modified/tags/source_system/note_type/persona`（PersonaTagLaw）；note_type AI 推斷（literature/permanent/fleeting/MOC）；選填 `visibility: public|private`（留空→domain fallback：notes.json domains[].visibility；查無（新 domain／缺 domain）→private）
Output: 能公式化 → `.formula.md`；純 prose → `.md`
<!-- /inject -->
