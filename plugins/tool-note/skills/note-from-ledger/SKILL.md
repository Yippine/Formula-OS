---
name: note-from-ledger
description: note-from-ledger
desc-omitted: grammar
argument-hint: "[slug:]<type> [--since ISO] [--until ISO] [--item ID] [-n work|life|learning] [--out PATH] [--pdf]"
layer: 5
blocked-by: []
blocks: []
references: [ledgers-contract, ledger-read, note-to-pdf]
related: [note-from-task, note-from-session, ledger-read, ledger-sort]
type: conversion
context-cost: light
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---
# note-from-ledger
## 定義
$$\text{NoteFromLedger}([slug{:}]type) = \text{Read}(\texttt{ledger\_store.read}，\text{同名鏈本人格}\to\text{fos}) \to \text{Render}(\text{RenderLaw}) \to \text{frontmatter} \to \text{Write}(\texttt{notes/\{domain\}/references/}) \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}$$
> 帳本實體憲法＝`ledgers-contract`（L13 RenderLaw：帳本目錄不放 md，人看的樣子由 `ledger-read` 即時渲染或本 skill 落成筆記）。只讀帳本、不寫帳本；原記錄逐筆保留出處（ref／quote／since／ts），不摘要、不改寫。
## 規則
$$R_1:\;\text{Render}=\texttt{ledgers-contract}\;L13\;\text{RenderLaw}，\neg\text{自造 md}；\;\text{只讀帳本不寫帳本}；\;∵\;\text{人看的帳本只有一種渲染來源，自造格式會與 ledger-read 漂移}；\;\text{執行者}=\text{h34＋ledger_to_note.py}$$
R_2：落點預設 `.ai-core/notes/{domain}/references/{yyMMdd}-{holder}-{type}-ledger.md`（domain：holder＝hub-work → work，其餘 life；`-n` 覆蓋）；同日重跑覆寫同檔。
R_3：frontmatter：`title`、`persona`（本窗人格，PersonaTagLaw）、`domain`、`tags: [ledger, type, holder]`、`status: published`、`created`、`source: ledger:{holder}:{type}`、`source_path`。
R_4：exit 3＝型別或實例不存在（先查 `archived/`，三態回報 active／archived／missing）；4＝audience 擋（跨人格前綴不可讀）。
## 架構
`scripts/ledger_to_note.py`＋`persona_ledger_view.render_state`（h34）→ `notes/{domain}/references/`；`--pdf` → note-to-pdf；規格見 ledgers-contract L13
## 流程
## Step 1: Render ＋ Write（機械）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ledger_to_note.py [slug:]{type} [--since ISO] [--until ISO] [--item ID] [--domain work|life|learning] [--out PATH]
```
$$\text{Render}=\begin{cases}\text{state 帳本塊（有 sections）} & \to \texttt{persona\_ledger\_view.render\_state}（\text{與 h34 注入、ledger-read 逐字同}）\\ \text{state} & \to \texttt{- [id] 內文 〔since；ref；quote〕}\\ \text{event} & \to \texttt{- \{ts\} [op] 內容 〔ref；quote〕}（\text{--since／--until 篩時間；已撤銷／失效標註}）\\ \text{config} & \to \texttt{- key: value}\\ \text{snapshot} & \to \text{JSON 區塊}\end{cases}$$
## Step 2: Chain
$$\texttt{--pdf} \to \texttt{/note-to-pdf}\;\text{該筆記}（\text{版型依 note-to-pdf 預設判斷：對外／他人閱讀 pc，個人閱讀 pocket}）$$
回報：落檔路徑一行（repo 根起算）＋形狀與筆數一行；`--pdf` 再加 PDF 路徑。
---
$$\delta(\text{note-from-ledger}) = \text{Read}(\text{同名鏈}) \to \text{Render}(\text{依形狀；帳本塊與 h34 同一渲染}) \to \text{Write}(\text{notes/\{domain\}/references；保留 ref}) \xrightarrow{--pdf} \text{note-to-pdf}$$
