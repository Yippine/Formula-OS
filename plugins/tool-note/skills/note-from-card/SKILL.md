---
name: note-from-card
description: note-from-card
desc-omitted: grammar
argument-hint: "<卡名 | {center}:{group}/{卡名}> [--topic 主題] [--pdf] [--deep] [--force] [--full] [--new] [-t TASK | -p PROJECT | -n DOMAIN]"
layer: 5
blocked-by: []
blocks: []
references: [note-from-session, note-from-task, hub-cards-ledger, note-to-pdf]
related: [note-from-session, note-from-task, note-from-project, note-from-hub]
type: conversion
context-cost: heavy
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---
# note-from-card
## 定義
$$\text{NoteFromCard}(card) = \text{Collect} \to \text{Reuse?} \to \underbrace{\text{Children}}_{\text{Task／Project／ACS 一頁結論}} \to \text{Distill}_{\text{Aggregate}} \to \text{CiteGate} \to \text{Write} \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}（pocket）$$
> **Pareto**：一張卡＝一件事的入口；價值在「這件事現在到哪、卡在哪、下一步」→ 以下層一頁結論組合，References 只列不讀全文。卡片來源＝`.ai-core/sessions/hub-cards-{center}.yaml` 的一張卡（含其 Task／Project／References／ACS）；底線鍵（`_帳密`、`_notes`）引擎讀入時即略過。共用律＝`../note-from-session/references/nf-laws.formula.md`；本 skill 為 transform。
## 規則
$$R_1:\;\text{Children}(c)=\text{一頁結論}\succ\text{Now}\succ\text{meta-only}；\;\text{不下鑽原始 turn}；\;∵\;\text{卡片與 ACS 已收斂，下鑽讀 turn 成本隨歷史線性增}；\;\text{執行者}=\text{nf_entity.py collect}$$
$$R_2:\;renew.mode = fresh \wedge \neg\texttt{--force} \Rightarrow \text{回報既有，結束}；\;incremental \Rightarrow \text{只讀 }\texttt{renew.read}\text{＋}\texttt{renew.children\_changed}\text{ 的一頁結論＋既有筆記全文（nf-laws §9）}；\;\forall\,c \in \{Task, Project, ACS\}: \text{一頁結論}(c) = note.fresh\,?\,\text{onepage} : handoff.now\,?\,\text{Now} : \text{meta-only}；\;\texttt{--deep} \Rightarrow \text{main 只編排：缺／舊者逐一跑 note-from-\{session,task,project\}（各自 haiku 讀＋sonnet 整理，不開 opus 子代理）}$$
R_3：模型照 `collect.models`（nf-laws §6）：卡片聚合通常不需 haiku 讀者，sonnet 寫手依 template 合併；renew 時改寫成現況，禁「更新紀錄」類段落（NoHistoryLaw）。
$$R_4:\;\text{dest} = \texttt{-t/-p/-n} \succ \text{卡綁 Task} \succ \text{卡綁 Project} \succ \texttt{notes/\{domain\}/references/}（\text{nf-laws §4 CardBoundDest；產物登記卡 References，見 CardDocLaw}）；\;\text{寫檔＝note-from-session Step 5 同一程序（含 stamp；卡片欄位改了也算變動）}；\;\texttt{--pdf} \to \texttt{/note-to-pdf}$$
$$R_5:\;\text{cite}\;exit\;4\Rightarrow\text{修完重跑，不落檔}；\;∵\;\text{引用必可回溯，未過閘的筆記不入庫}；\;\text{執行者}=\text{nf_entity.py cite}$$
## 架構
`nf_entity.py`（collect｜cite｜stamp，位於 note-from-session/scripts）→ `references/note-template.md`、`nf-laws.formula.md`（note-from-session）；`--pdf` → note-to-pdf
## 流程
## Step 1: Collect（機械）
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect card "{卡名}" --topic {主題} > {W}/collect.json
```
$$\text{卡名歧義（同名跨中心／子字串多筆）} \to exit\;2 \text{ 列候選，改用}\;\texttt{\{center\}:\{group\}/\{卡名\}}；\;\texttt{A | B} \to entity.blocked\_by = B$$
## Step 2: Renew? ＋ Step 3: Children（RenewLaw＋BottomUpLaw）
見 R_2。
## Step 4: Distill（sonnet，Aggregate 骨架＝`references/note-template.md`）
nf-laws §1 Aggregate 五段；各段順序與欄位照 `references/note-template.md`。
## Step 5: CiteGate ＋ Step 6: Write ＋ Chain
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py cite {W}/draft.md --base {dest.container}
```
---
$$\delta(\text{note-from-card}) = \text{Collect}(\texttt{nf\_entity collect card}；\_\text{鍵略過}) \to \text{Renew}(\text{fresh｜差集｜full}) \to \text{Children}(\text{Task／Project／ACS 一頁結論；--deep main 編排}) \to \text{Distill}(sonnet，\text{template Aggregate 五段；現況律}) \to \text{CiteGate} \to \text{Write}(\text{卡綁實體}\succ\text{notes/\{domain\}}) \xrightarrow{--pdf} \text{pocket}$$
<!-- inject:core -->
Script: `${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect card "<卡名|center:group/卡名>" [--topic T] [-t|-p|-n X] [--new] [--full]`；`… cite <md> [--base 容器]`
Laws: `${CLAUDE_SKILL_DIR}/../note-from-session/references/nf-laws.formula.md`
Template: `${CLAUDE_SKILL_DIR}/references/note-template.md`（迭代式，template_version 落後 → renew=full）；落檔後 `…/nf_entity.py stamp <md> --collect <collect.json>`
<!-- /inject -->
