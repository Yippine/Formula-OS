---
name: note-from-session
description: note-from-session
desc-omitted: grammar
argument-hint: "<acs-id | 關鍵字> [--topic 主題] [--pdf] [--force] [--full] [--new] [-t TASK | -p PROJECT | -n DOMAIN]"
layer: 5
blocked-by: []
blocks: []
references: [session-read, note-to-pdf, notes-contract]
related: [note-from-task, note-from-project, note-from-card, note-from-hub, text-to-template]
type: conversion
context-cost: heavy
iteration: converge
user-invocable: true
scope: tool
entry: note-from-note
---

# note-from-session

## 定義
$$\text{NoteFromSession}(acs) = \underbrace{\text{Collect}}_{\text{腳本}} \to \underbrace{\text{Renew?}}_{\text{fresh 即停｜只讀差集}} \to \underbrace{\text{Read}}_{haiku} \to \underbrace{\text{Distill}}_{sonnet} \to \underbrace{\text{CiteGate}}_{\text{AI＋腳本}} \to \underbrace{\text{Write＋stamp}}_{\text{腳本定點}} \xrightarrow{\texttt{--pdf}} \texttt{/note-to-pdf}（pocket）$$
## 規則
> **Pareto**：ACS 的「最新共識＋使用者原話裁決＋下一步」就是筆記的 80% 價值 → 交接包 Now／Verdicts 與 `-user`／`-writer-main` 原話全讀，AI 長回覆只補數字。共用律 SSOT＝`references/nf-laws.formula.md`（骨架 §1、CiteGate §2、BottomUp §3、落點 §4〔卡綁實體優先〕、模型 §6、template §8、renew §9）；骨架正本＝`references/note-template.md`（迭代式，帶版本號）。本 skill 為 transform（原文即 ACS 本身，不另 note-import）。
## 架構
腳本＝`scripts/nf_cite.py`、`scripts/nf_core.py`、`scripts/nf_entity.py`；references＝`references/nf-laws.formula.md`、`references/note-template.md`；契約／依賴＝session-read、note-to-pdf、notes-contract
## 流程
## Step 1: Collect（機械，0 token）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/nf_entity.py collect session {acs} --topic {主題} [-t|-p|-n X] > {W}/collect.json
```

$$\text{manifest} = \{entity（\text{綁定 task／project、卡名、TASKLIST 進度}）,\;sources（rank\downarrow，tier\;A/B/C，sig，delta）,\;existing,\;renew,\;template,\;dest,\;segments,\;models,\;sigs\}$$

$$\text{來源} = \text{交接包}(\text{rank }3) \succ \text{SCROLL}(2.5) \succ \text{TASK}(2.2) \succ \text{SESSION}(2) \succ \text{turn}(\tfrac{idx}{max} + w_{role})，\;w = user\,1 > plain\,.6 > writer\,.3 > ai\,.2；\;\text{系統通知}\to C$$

## Step 2: Renew?（RenewLaw，nf-laws §9）
$$renew.mode = \begin{cases} fresh \wedge \neg\texttt{--force} & \to \text{回報既有路徑＋一頁結論，結束（}\texttt{--pdf}\text{ 仍可鏈）} \\ incremental & \to \text{只讀 }\texttt{renew.read}\text{（自上次筆記後新增／變動的來源）＋既有筆記全文；}\texttt{renew.removed}\text{ 相關敘述拿掉} \\ full｜new & \to \text{全量（template 改版、無側檔、}\texttt{--full}\text{ 或首次）} \end{cases}$$

## Step 3: Read（haiku）＋ Distill（sonnet）（ModelFitLaw，nf-laws §6）
$$models.readers = 0 \Rightarrow [sub,\,sonnet]\;\text{直接讀待讀 tier A＋寫草稿}；\;models.readers = n > 0 \Rightarrow \forall\,seg: [sub,\,haiku]\;\text{抽取五欄（時間線｜原話逐字＋turn｜數字｜未結｜被推翻→現行）} \to \{W\}/seg\text{-}n.md \to [sub,\,sonnet]\;\text{依 template 合併成草稿}$$

- 寫手照 `collect.template.path` 骨架（Entity 七段）；renew 照 §9（改寫成現況、整篇覆寫、禁更新紀錄類段落）。
- tier B（`-ai.md`、他窗 writer）只在要查數字或原話上下文時單檔讀；tier C 只列存在。
- 現況以交接包 Now 最新段為準；與 turn 衝突時取較新者並註明；sonnet 判不了的矛盾裁決 → 回報 main 親判（唯一用到 opus 的地方）。
- 「現況由來」≤ 5 條；裁決只收使用者自己的話、只留現行有效者。

## Step 4: CiteGate
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/nf_entity.py cite {W}/draft.md --base {dest.container}   # exit 4 → 修完重跑，不得落檔
```

$$\text{AI 自查}（\text{外部素材標出處、「未查到」、原話逐字}） \wedge \text{腳本}（\text{turn 存在｜已裁決有來源｜機敏樣式｜檔名解析}） \Rightarrow \text{pass}$$

## Step 5: Write ＋ Chain
$$\text{draft} \xrightarrow{\texttt{cjk\_typo.py --code}} \text{暫存} \xrightarrow{\texttt{os.replace}} dest.path（\text{frontmatter 依 nf-laws §5}） \to \texttt{stamp}（\text{指令見下；}\text{寫 }\texttt{\{stem\}.sources.json}\text{＋回填 snapshot／template\_version}）；\;\texttt{--pdf} \to \texttt{/note-to-pdf \{md\}}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/nf_entity.py stamp {dest.path} --collect {W}/collect.json
```

下次 renew 只看差集。

> 跨包定位 `xpkg`＝XpkgSh v1（同一 Bash 呼叫先定義）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }`；正規化：`python3 "$(xpkg notes-contract scripts/cjk_typo.py)" --code < draft.md`

回報：落檔路徑（repo 根相對）＋一頁結論 3 行＋cite 結果一行＋renew 模式一行（incremental 附差集檔數）＋卡登記一行（stamp 輸出 `card_register.status`：registered／unchanged 照報，`pending-api`／error 則列「待登記 References」；nf-laws §4 CardDocLaw）；不在對話複述全文。

$$\textbf{FORBIDDEN}: \text{改寫原話} \vee \text{外部素材寫成使用者情境} \vee \text{無來源裁決／數字} \vee \text{印出機敏值} \vee \text{寫 dest 以外的檔（子代理只寫自己的分段暫存）} \vee \text{haiku 做 Distill} \vee \text{opus 子代理讀分段} \vee \text{歷史堆疊段} \vee \text{落檔後漏 stamp}$$

---

$$\delta(\text{note-from-session}) = \text{Collect}(\texttt{nf\_entity.py collect session}) \to \text{Renew}(\text{fresh 重用｜差集增量｜full}) \to \text{Read}(haiku\text{ 分段抽取}) \to \text{Distill}(sonnet；\text{note-template.md 七段；現況律}) \to \text{CiteGate}(\texttt{cite}\;exit\,4\;擋) \to \text{Write}(\text{cjk\_typo}\to dest\to\texttt{stamp}) \xrightarrow{--pdf} \text{note-to-pdf pocket}$$

<!-- inject:core -->
Script: `${CLAUDE_SKILL_DIR}/scripts/nf_entity.py collect session <acs> [--topic T] [-t|-p|-n X] [--new] [--full]`；`… cite <md> [--acs ID] [--base 容器]`；`… stamp <md> --collect <collect.json>`；`… --selftest`
Template: `${CLAUDE_SKILL_DIR}/references/note-template.md`（迭代式，template_version）
ExitCodes: 0=ok；2=用法／找不到／歧義／stamp 來源不符；4=cite 不過（缺 turn／裁決無來源／機敏／歷史堆疊段）。stdout＝一個 JSON，人讀行走 stderr。
Laws: `${CLAUDE_SKILL_DIR}/references/nf-laws.formula.md`
<!-- /inject -->
