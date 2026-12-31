---
name: note-from-hub
description: note-from-hub
desc-omitted: grammar
argument-hint: "<personal | work | hub-cards-*.yaml> [--topic 主題] [--pdf] [--deep] [--force] [--full] [--new] [-n DOMAIN]"
layer: 5
blocked-by: []
blocks: []
references: [note-from-card, note-from-session, hub-cards-ledger, note-to-pdf]
related: [note-from-session, note-from-task, note-from-project, note-from-card]
type: conversion
context-cost: heavy
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---
# note-from-hub
## 定義
$$\text{NoteFromHub}(center) = \text{Collect} \to \text{Reuse?} \to \underbrace{\text{Children}}_{\text{每卡一頁結論}} \to \text{Distill}_{\text{Aggregate}} \to \text{CiteGate} \to \text{Write} \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}（pocket）$$
> **Pareto**：中心＝整份 `hub-cards-{center}.yaml` 的所有卡；讀者要的是「哪些卡在動、哪些卡卡住、先做哪張」→ 每卡只用一頁結論（BottomUpLaw），**禁**平鋪全讀 turn（personal 中心實測平鋪 12.3 MB vs 分層 ≈ 10 萬字）。卡序＝yaml 順序＝優先序；底線鍵略過。共用律＝`../note-from-session/references/nf-laws.formula.md`；本 skill 為 transform。
## 規則
$$R_1:\;\text{Children}(card)=card\text{-}note\succ acs\text{-}note\succ handoff\text{-}now\succ meta\text{-}only；\;\text{不整併原始 turn}；\;∵\;\text{中心原始 turn 逾 12 MB，分層才讀得動}；\;\text{執行者}=\text{nf_entity.py collect}$$
$$R_2:\;renew.mode = fresh \wedge \neg\texttt{--force} \Rightarrow \text{回報既有，結束}；\;incremental \Rightarrow \text{只讀 }\texttt{renew.read}\text{＋}\texttt{renew.children\_changed}\text{ 的一頁結論＋既有筆記全文（nf-laws §9）}；\;\forall\,card: \text{一頁結論}=summary\_source\;(R_1\;\text{序})；\;\texttt{--deep} \Rightarrow \text{main 只編排：缺或不新鮮的卡逐一跑 note-from-card（各自 haiku 讀＋sonnet 整理，不開 opus 子代理）}$$
$$R_3:\;\text{模型照 `collect.models`（nf-laws §6）}：\text{卡片列抽取}=haiku，sonnet\;\text{寫手依 template 合併}；\;\text{卡數}>20\Rightarrow\text{依 group 分批派 haiku 讀者各抽「卡片列」（只抄一頁結論與狀態，}\neg\text{判斷）暫存}\to sonnet\;\text{寫手合併，每卡}\le5\;\text{行}$$
$$R_4:\;renew=incremental\Rightarrow\text{只重抽 `children_changed` 的卡}；\;full\Rightarrow\text{全部卡重抽（collect 不給 `children_changed`）}；\;\forall\,renew:\;\text{改寫成現況，}\neg\,\text{「更新紀錄」類段落（NoHistoryLaw）}$$
$$R_5:\;\text{dest} = \texttt{-n} \succ \texttt{notes/\{domain\}/references/}；\;\text{寫檔＝note-from-session Step 5 同一程序（含 stamp）}；\;\texttt{--pdf} \to \texttt{/note-to-pdf}$$
$$R_6:\;\text{cite}\;exit\;4\Rightarrow\text{修完重跑，不落檔}；\;∵\;\text{引用必可回溯，未過閘的筆記不入庫}；\;\text{執行者}=\text{nf_entity.py cite}$$
## 架構
`nf_entity.py`（collect｜cite｜stamp，位於 note-from-session/scripts）→ `references/note-template.md`、`nf-laws.formula.md`（note-from-session）；`--pdf` → note-to-pdf
## 流程
## Step 1: Collect（機械）
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect hub {center} > {W}/collect.json
```
$$entity.hub\_stats = \{groups,\,cards,\,acs,\,tasks,\,flat\_turn\_bytes,\,layered\_est\_chars,\,summary\_sources\{card\text{-}note,\,acs\text{-}note,\,handoff\text{-}now,\,meta\text{-}only\}\}$$
## Step 2: Renew? ＋ Step 3: Children（RenewLaw＋BottomUpLaw）
見 R_2、R_3、R_4。
## Step 4: Distill（sonnet，Aggregate 骨架＝`references/note-template.md`）
$$\text{一頁結論（中心整體：活躍／卡住／下一步前三）} \to \text{卡片總覽表（group｜卡｜狀態｜一句現況｜下一步｜來源）} \to \text{每卡一頁結論} \to \text{跨卡風險／依賴（}\texttt{A | B}\text{）} \to \text{附錄（hub\_stats、meta-only 清單）}$$
## Step 5: CiteGate ＋ Step 6: Write ＋ Chain
```bash
python3 ${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py cite {W}/draft.md --base {dest.container}   # 引用一律帶 ACS id 前綴
```
$$\delta(\text{note-from-hub}) = \text{Collect}(\texttt{nf\_entity collect hub}；\text{hub\_stats}) \to \text{Renew}(\text{fresh｜差集｜full}) \to \text{Children}(\text{每卡一頁結論：card-note}\succ\text{acs-note}\succ\text{Now}\succ\text{meta；--deep main 編排}) \to \text{Distill}(sonnet，\text{template Aggregate；分 group haiku 抽卡片列；現況律}) \to \text{CiteGate} \to \text{Write} \xrightarrow{--pdf} \text{pocket}$$
<!-- inject:core -->
Script: `${CLAUDE_SKILL_DIR}/../note-from-session/scripts/nf_entity.py collect hub <personal|work|yaml> [--topic T] [-n X] [--new] [--full]`；`… cite <md> [--base 容器]`
Laws: `${CLAUDE_SKILL_DIR}/../note-from-session/references/nf-laws.formula.md`
Template: `${CLAUDE_SKILL_DIR}/references/note-template.md`（迭代式，template_version 落後 → renew=full）；落檔後 `…/nf_entity.py stamp <md> --collect <collect.json>`
<!-- /inject -->
