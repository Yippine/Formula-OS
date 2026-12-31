---
name: note-from-project
description: note-from-project
desc-omitted: grammar
argument-hint: "<project-slug> [--topic 主題] [--pdf] [--deep] [--force] [--full] [--new] [-n DOMAIN]"
layer: 5
blocked-by: []
blocks: []
references: [note-from-session, note-from-task, project-read, note-to-pdf]
related: [note-from-session, note-from-task, note-from-card, note-from-hub]
type: conversion
context-cost: heavy
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---
# note-from-project
## 定義
$$\text{NoteFromProject}(slug) = \text{Collect} \to \text{Reuse?} \to \underbrace{\text{Children}}_{\text{task＋ACS 一頁結論}} \to \text{Distill} \to \text{CiteGate} \to \text{Write} \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}（pocket）$$
> **Pareto**：project＝範疇（PROJECT.md）＋各 task 進度＋各 ACS 最新共識；不下鑽 turn。共用律＝`../note-from-session/references/nf-laws.formula.md`；本 skill 為 transform。
## 規則
$$R_1:\;children = \text{PROJECT.related}（\texttt{task:x}｜\texttt{session:x}｜\texttt{../../tasks/x/…}） \cup \{acs \mid \text{SESSION.project}=slug\} \cup \{task \mid \text{卡片 Project}=slug\}$$
$$R_2:\;renew.mode = fresh \wedge \neg\texttt{--force} \Rightarrow \text{回報既有，結束}；\;incremental \Rightarrow \text{只讀 }\texttt{renew.read}\text{＋}\texttt{renew.children\_changed}\text{ 的一頁結論＋既有筆記全文（nf-laws §9）}；\;\text{一頁結論}(c)：task \to note.fresh\,?\,\text{onepage} : \text{TASKLIST 進度＋open 項}；\;acs \to note.fresh\,?\,\text{onepage} : handoff.now\,?\,\text{Now} : \text{meta-only}；\;\texttt{--deep} \Rightarrow \text{main 只編排：缺／舊者逐一跑 note-from-task／note-from-session（各自 haiku 讀＋sonnet 整理，不開 opus 子代理）}$$
$$R_3:\;\text{模型照}\;`collect.models`（\text{nf-laws §6}）：\text{待讀量大才派 haiku 讀者抽取}\to\text{sonnet 寫手依 template 合併}；\;renew\Rightarrow\text{改寫成現況}\wedge\textbf{禁}「\text{更新紀錄}」\text{類段落（NoHistoryLaw）}$$
$$R_4:\;\text{dest}=\texttt{projects/\{slug\}/references/}；\;\text{cite}\;exit\;4\Rightarrow\text{修完重跑}；\;∵\;\text{落檔位置固定且引用必可回溯}；\;\text{執行者}=\text{nf_entity.py cite}$$
## 架構
`nf_entity.py`（collect｜cite｜stamp，位於 note-from-session/scripts）→ `references/note-template.md`、`nf-laws.formula.md`（note-from-session）；`--pdf` → note-to-pdf
## 流程
## Step 1: Collect（機械）
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect project {slug} --topic {主題} > {W}/collect.json
```
## Step 2: Renew? ＋ Step 3: Children（RenewLaw＋BottomUpLaw＝R_2）
## Step 4: Distill（sonnet；template＝`references/note-template.md`）
$$\text{nf-laws §1 Entity 七段}；\;\text{關鍵 20\%}=\text{跨 task 的瓶頸／依賴}；\;\text{附錄}=\text{task 進度表（task｜狀態｜done/total｜下一步｜來源）}＋\text{references 清單}$$
## Step 5: CiteGate ＋ Step 6: Write ＋ Chain
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py cite {W}/draft.md --base {dest.container}   # 跨 ACS 引用一律帶 id 前綴
```
$$\text{寫檔＝note-from-session Step 5 同一程序（含 stamp）}$$
$$\delta(\text{note-from-project}) = \text{Collect}(\texttt{nf\_entity collect project}) \to \text{Renew}(\text{fresh｜差集｜full}) \to \text{Children}(\text{task 進度｜ACS 一頁結論；--deep main 編排}) \to \text{Distill}(sonnet，\text{template 七段＋task 進度表；現況律}) \to \text{CiteGate} \to \text{Write} \xrightarrow{--pdf} \text{pocket}$$
<!-- inject:core -->
Script: `${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect project <slug> [--topic T] [-n X] [--new] [--full]`；`… cite <md> [--base 容器]`
Laws: `${CLAUDE_SKILL_DIR}/../note-from-session/references/nf-laws.formula.md`
Template: `${CLAUDE_SKILL_DIR}/references/note-template.md`（迭代式，template_version 落後 → renew=full）；落檔後 `…/nf_entity.py stamp <md> --collect <collect.json>`
<!-- /inject -->
