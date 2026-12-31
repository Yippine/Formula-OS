---
name: note-from-task
description: note-from-task
desc-omitted: grammar
argument-hint: "<task-slug> [--topic 主題] [--pdf] [--deep] [--force] [--full] [--new] [-p PROJECT | -n DOMAIN]"
layer: 5
blocked-by: []
blocks: []
references: [note-from-session, task-read, note-to-pdf]
related: [note-from-session, note-from-project, note-from-card, note-from-hub]
type: conversion
context-cost: heavy
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---
# note-from-task
## 定義
$$\text{NoteFromTask}(slug) = \text{Collect} \to \text{Reuse?} \to \underbrace{\text{Children}}_{\text{綁定 ACS 一頁結論}} \to \text{Distill} \to \text{CiteGate} \to \text{Write} \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}（pocket）$$
> **Pareto**：task 的價值＝目標（TASK.md）× 進度（TASKLIST 未結項）× 綁定 ACS 的最新共識 → 這三樣全讀，references 只讀檔名能判斷相關的。共用律＝`../note-from-session/references/nf-laws.formula.md`；本 skill 為 transform。
## 規則
$$R_1:\;children=\{acs\mid \text{task 欄}=slug\}；\;\text{ACS 筆記已寫的細節不重抄，改寫成一行＋指向該筆記路徑}；\;∵\;\text{同一事實只留一處，避免兩份漂移}；\;\text{執行者}=\text{自律}$$
$$R_2:\;renew.mode = fresh \wedge \neg\texttt{--force} \Rightarrow \text{回報既有，結束}；\;incremental \Rightarrow \text{只讀 }\texttt{renew.read}\text{＋}\texttt{renew.children\_changed}\text{ 的一頁結論＋既有筆記全文（nf-laws §9）}；\;\forall\,c \in children: \text{一頁結論}(c) = note.fresh\,?\,\text{讀 onepage 段} : handoff.now\,?\,\text{Now} : \text{meta-only}；\;\texttt{--deep} \Rightarrow \text{main 只編排：缺／舊者逐一跑 note-from-session（各自 haiku 讀＋sonnet 整理，不開 opus 子代理）}$$
$$R_3:\;\text{模型照}\;`collect.models`（\text{nf-laws §6}）：\text{待讀量大才派 haiku 讀者抽取}\to\text{sonnet 寫手依 template 合併}；\;renew\Rightarrow\text{改寫成現況}\wedge\textbf{禁}「\text{更新紀錄}」\text{類段落（NoHistoryLaw）}$$
$$R_4:\;\text{cite}\;exit\;4\Rightarrow\text{修完重跑，不落檔}；\;∵\;\text{引用必可回溯，未過閘的筆記不入庫}；\;\text{執行者}=\text{nf_entity.py cite}$$
## 架構
`nf_entity.py`（collect｜cite｜stamp，位於 note-from-session/scripts）→ `references/note-template.md`、`nf-laws.formula.md`（note-from-session）；`--pdf` → note-to-pdf
## 流程
## Step 1: Collect（機械）
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect task {slug} --topic {主題} > {W}/collect.json
```
$$\text{manifest} = \{entity（\text{TASK fm、TASKLIST done/total＋open 項、references 子目錄彙總}）,\;sources（\text{TASK}＋\text{各 handoff}＋\text{references：md}\to B，\text{資料檔}\to C）,\;children（\text{task 欄綁本 slug 的 ACS}）,\;existing,\;dest\}$$
## Step 2: Renew? ＋ Step 3: Children（RenewLaw＋BottomUpLaw＝R_2）
## Step 4: Distill（sonnet；template＝`references/note-template.md`）
$$\text{nf-laws §1 Entity 七段}；\;\text{一頁結論}=\text{task 目標＋各 ACS 現況收斂}；\;\text{附錄 A}=\text{TASKLIST 全表（完成／未結）}；\;\text{附錄 B}=\text{references 清單（repo 根相對）＋子目錄彙總}$$
- 多 ACS 衝突時以較新者為準並標兩邊來源。
## Step 5: CiteGate ＋ Step 6: Write ＋ Chain
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py cite {W}/draft.md --base {dest.container} --acs {主要 ACS}
```
$$\text{跨 ACS 引用寫}\;\texttt{(\{yyMMdd[-hhmmss]\} ACS discuss 003)}；\;\text{寫檔＝note-from-session Step 5 同一程序（cjk\_typo → os.replace → dest → stamp）}$$
回報：落檔路徑＋一頁結論 3 行＋cite 一行＋`meta-only` 下層清單（有才列）。
$$\delta(\text{note-from-task}) = \text{Collect}(\texttt{nf\_entity collect task}) \to \text{Renew}(\text{fresh｜差集｜full}) \to \text{Children}(\text{ACS 一頁結論｜Now｜meta-only；--deep main 編排}) \to \text{Distill}(sonnet，\text{template 七段＋TASKLIST 附錄；現況律}) \to \text{CiteGate} \to \text{Write} \xrightarrow{--pdf} \text{pocket}$$
<!-- inject:core -->
Script: `${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect task <slug> [--topic T] [-p|-n X] [--new] [--full]`；`… cite <md> [--acs ID] [--base 容器]`
Laws: `${CLAUDE_SKILL_DIR}/../note-from-session/references/nf-laws.formula.md`
Template: `${CLAUDE_SKILL_DIR}/references/note-template.md`（迭代式，template_version 落後 → renew=full）；落檔後 `…/nf_entity.py stamp <md> --collect <collect.json>`
<!-- /inject -->
