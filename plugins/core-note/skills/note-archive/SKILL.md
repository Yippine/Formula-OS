---
name: note-archive
description: "封存 note/domain 至 notes/archived/。User-only。"
argument-hint: "[domain/references/name.md | keyword]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [ai-core-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---
# Note Archive
## 定義
$$D=\text{封存 note：}\text{TargetResolve}\to\text{UserConfirm}\to\texttt{move}\to\texttt{notes/archived/\{yyMMdd\}/}$$
## 規則
$$R_1:\;archive\ne delete：\text{note 只 }\texttt{move}\text{ 進 }\texttt{.ai-core/notes/archived/\{yyMMdd\}/}，\neg\texttt{rm}；\;∵\;\text{封存可回溯}；\;\text{執行者＝自律}$$
$$R_2:\;\text{封存前必經 UserConfirm（user-only）}；\;∵\;\text{移動後原路徑引用失效，須使用者點頭}；\;\text{執行者＝自律}$$
## 架構
$$A=\{\texttt{note-read}\ (\text{TargetResolve}),\ \texttt{move},\ \texttt{.ai-core/notes/archived/\{yyMMdd\}/}\}；\;\text{無自有腳本／hook}$$
## 流程
$$\text{NoteArchive} = \text{TargetResolve} \to \text{UserConfirm} \to \text{ArchiveMove} \to \text{Confirm}$$
### Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{note-read}(\text{keyword}) \mid \text{Ask}$$
### Step 2: UserConfirm（R_2）
```
⚠️  即將封存：{filepath}
確認？(y/N)
```
### Step 3: ArchiveMove（R_1）
先讀 `ai-core-contract/references/entity-write.formula.md`，單檔依 `move` 搬移。整個 domain 則保留目錄結構，先核對目標未撞名再搬整個目錄，不對目錄呼叫單檔命令。
$$\text{ArchiveDir} = \texttt{.ai-core/notes/archived/\{yyMMdd\}/}$$
$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/notes/archived/\{yyMMdd\}/}$$
```bash
python3 "$E" move "{filepath}" --to ".ai-core/notes/archived/{yyMMdd}/{filename}" --base "$base" --apply
```
### Step 4: Confirm
```
✅ Note archived

From: {original_path}
To:   .ai-core/notes/archived/{yyMMdd}/{filename}
```
$$\delta(\text{note-archive}) = \text{TargetResolve}(\text{args}\|\text{keyword}\|Ask) \to \text{UserConfirm}(\text{user-only}) \to \text{ArchiveMove}(\text{move}{\to}\texttt{notes/archived/\{yyMMdd\}/}) \to \text{Confirm}$$
