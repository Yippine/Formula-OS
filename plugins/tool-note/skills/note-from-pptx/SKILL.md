---
name: note-from-pptx
description: note-from-pptx
desc-omitted: grammar
argument-hint: "[pptx-path] [domain?] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [note-create, note-import, notes-contract, skills-contract]
related: []
type: conversion
context-cost: medium
disable-model-invocation: false
scope: tool
entry: note-from-note
accepts: [pptx, ppt]
extract: scripts/extract.py
---

# Note From Pptx

## 定義
$$\text{NoteFromPptx} = \text{Locate}\to\text{ImportGate}\to\text{Confirm}(\text{孿生路徑})$$
## 規則
$$\text{Step 0 ImportGate（note-io-laws L5）}: \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../note-import/scripts/ni\_locate.py <src>} \to \text{已歸檔→直接用｜未歸檔→先調用 note-import（-t/-p/-n）再續｜歧義/找不到→停下}$$

$$\text{ContainerFlag（note-io-laws L4 / flag-registry）}: \texttt{-t/-p/-n} \to \text{透傳 note-import 決定落點 }\{C\}；\;\text{已歸檔來源}\to C=\text{來源所在容器，旗標與之不符}\Rightarrow\text{停下列出兩者}；\;\text{本 skill 產物（digest／拆檔）落}\;\texttt{\{C\}/references/}；\;\text{無旗標}\to\text{ContainerInfer 預設鏈}（\text{ACS 綁定}\succ\text{CWD}\succ\text{NL}\succ\text{notes/DomainResolve}）$$
## 架構
腳本＝`scripts/cli_common.py`、`scripts/convert.py`、`scripts/extract.py`；契約／依賴＝note-create、note-import、notes-contract、skills-contract
## 流程
## Step 1: Locate
$$\text{PptxFile} = \text{args}[0] \mid \text{Ask}，\;\text{Ext}\in\{.pptx,.ppt\}；\;\text{Domain}\to\texttt{notes-contract/references/domain-resolve.formula.md}$$

## Step 2: 產物（原文孿生已由 Step 0 產出，本 skill 不重寫）
$$\text{ImportGate 後}: \texttt{\{C\}/references/\{stem\}.md}（\text{逐字孿生}）\wedge \texttt{\{C\}/resources/\{stem\}.pptx}\wedge \texttt{\{C\}/resources/\{stem\}/}（\text{L6}）\Rightarrow \textbf{禁}\;\text{再寫}\;\texttt{references/\{stem\}.md}，\textbf{禁}\;\texttt{cp}\;\text{原檔}$$

轉換腳本（供 note-import 與手動重跑；零 LLM、逐字、禁摘要／改寫／刪減／重排）：

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/extract.py" "{pptx}" --image-dir "{C}/resources/{stem}" 2>/dev/null \
  | python3 "${CLAUDE_SKILL_DIR}/scripts/convert.py" - "{rel}"
```

$$\text{FilterCli（Law 22）}: \text{上列管線預設行為不變}；\;\text{各支另收 }\texttt{-o/--out PATH}（\text{原子落檔}）\text{、}\texttt{--json}（\text{stdout 單行結果，需 --out}）；\;\text{exit }0｜1\,\text{未預期}｜2\,\text{用法／缺套件／輸入格式錯}｜5\,\text{輸入不存在}；\;\text{外殼＝同目錄 }\texttt{scripts/cli\_common.py}（\text{VendorRule 複本，SSOT＝notes-contract，fetch-laws §7–§8}）$$

$$\text{ConvertCli（S7）}: \texttt{convert.py <extracted.json> -o OUT [--image-prefix P]}\;\text{五支（pdf／docx／pptx／xlsx／html）一致}；\text{舊第二位置參數（圖片前綴）保留相容；以 }\texttt{.md}\text{ 結尾視為輸出檔並印 stderr 警告}\;\text{rc=0 必有產檔，否則 rc≠0}$$

`{rel}`＝`os.path.relpath({C}/resources/{sub}/{stem}, dirname(最終 md))`（有 `{sub}` 時圖片目錄同加；經 note-import 時由 `ni_dispatch.py` 自動代算，見 note-import spec §6 圖片連結律）。

$$\text{SlideMap}(s_i)=\texttt{<!-- Slide N -->}+\text{title}\to\#\#+\text{bullet}\to\text{巢狀清單}+\text{table}\to\text{MD table}+\text{image}\to\texttt{![..](\{rel\}/slide\_N\_fig\_M.ext)}（\text{群組內圖遞迴}）+\text{notes}\to\text{blockquote}；\;\text{投影片間以 }\texttt{---}\text{ 分隔}$$

$$\text{SlideQuality}=\{\text{rich}(>30\text{字}),\text{sparse},\text{image-only}\}$$

## Step 3: Digest（僅在使用者明確要求結構化／摘要時）
$$\text{AI 層（摘要／分型／結構化）} \neq \text{孿生} \to \texttt{\{C\}/references/\{stem\}.digest.md}（\text{寫前 }\texttt{python3 "\$(xpkg notes-contract scripts/cjk\_typo.py)" --code}）；\;\text{無 AI 層} \to \text{不另寫任何檔}$$

> 跨包定位 `xpkg`＝XpkgSh v1（i68 R1，ai-core-contract/references/plugin-layout-law.formula.md §一；同一 Bash 呼叫先定義）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }`

## Step 4: Confirm
```
✅ Pptx ready（ImportGate）
Twin:     .ai-core/{C}/references/{stem}.md
Resource: .ai-core/{C}/resources/{stem}.pptx
Slides:   {N}  |  Rich: {R}  Sparse: {S}  Image-only: {I}
Images:   {N} in resources/{stem}/ | none
Digest:   references/{stem}.digest.md | none
```

若 {I} > 0（image-only 頁文字為空）：提示「{I} 頁為純圖片投影片；需圖中文字請用 `note-from-image`」。

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀})；\;\text{kind}=\text{mirror}，\text{twin}\leftarrow\text{note-import}$$

$$\delta(\text{note-from-pptx}) = \text{ImportGate}(\texttt{ni\_locate}\to\text{note-import}) \to \text{Scripts}(\text{verbatim mirror}) \to [\text{Digest}(\texttt{\{stem\}.digest.md})] \to \text{Confirm} + \text{ContainerFlag}(-t/-p/-n)$$

$$\text{ExternalContentLaw}(L_{19}): \text{mark}(source{=}untrusted) \to \text{provenance 標記（source\_url + content\_provenance:external\_fetched）；injection flag 不阻斷}$$

$$\text{LegacyPpt（C10）}: .ppt\xrightarrow{\texttt{soffice --headless --convert-to pptx}}.pptx\to\text{現行腳本}；\;\text{soffice 不在 PATH 或轉檔失敗}\to\text{明確報錯「需 LibreOffice」（rc=2）}$$
