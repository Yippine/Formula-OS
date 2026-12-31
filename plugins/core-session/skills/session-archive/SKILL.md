---
name: session-archive
description: "封存 session 至 archived/，status → archived。User-only。"
argument-hint: "[session-id] [--no-task-archive]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [sessions-contract, skills-contract]
related: [task-archive]
type: crud
context-cost: light
destructive: true
scope: core
---

# Session Archive
## 定義
$$\text{SessionArchive}(\text{session-id})=\text{指定 ACS 封存至 archived/，關聯 task 與卡連帶封存}$$
## 規則
$$R_1:\;\text{未明確指定}\vee hub=true\Rightarrow\text{不封存（指定不得 AI 自動推斷）；封存＝搬移，}\neg\text{刪除}；\;∵\;\text{中心 ACS 永不封存、Archive≠Delete}；\;\text{執行者：自律＋sessions-contract}$$
## 架構
連線：sessions-contract、skills-contract。

## Step 1: SessionResolve

$$\text{Session} = \text{args}[0] \mid \text{Ask（}R_1\text{）}$$

## Step 2: StatusCheck

$$status = archived \to \text{中止} + \text{回報「此 session 已封存」}$$
$$hub = true \to \textbf{拒絕} + \text{回報「中心 ACS 永不封存（sessions-contract §二十五 HubLaw）；要換中心請先親手改 hub 欄位」}（\text{不移目錄、不跑 AutoChain}）$$
$$status = active \to \text{繼續}$$

## Step 2.5: ViewMark（AgentViewsLaw）

$$\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../sessions-contract/scripts/session\_views.py acs-mark \{session-id\} A --apply}\;（\text{搬目錄前；本 ACS 全部登記端名稱併入 A，開發端隨即 retire（未 commit 內容守門），討論端保留}）$$

## Step 3: MoveToArchived

$$\sim(\text{archived/ 存在}) \to \texttt{mkdir -p .ai-core/sessions/archived/}；\;\text{Move}: \texttt{sessions/\{session-id\}/} \to \texttt{.ai-core/sessions/archived/\{session-id\}/}$$
$$\text{MoveVerify}: \text{搬完立刻 }\texttt{test ! -e sessions/\{session-id\}}\;\wedge\;\texttt{test -f archived/\{session-id\}/SESSION.md}；\text{原位置仍在（drvfs 遇開啟檔 mv 變複製留殘）→ 重跑 mv／確認內容已全進 archived/ 後 }\texttt{rm -r}\text{ 殘目錄（先 }\texttt{ls -la}\text{ 確認非 symlink），禁以 symlink 補救；之後 callbacks／notify 回寫由 acs\_dir\_of 解析到 archived/（ArchivedTwinLaw），NoReviveLaw 禁止重建作用中目錄}$$

## Step 4: StatusUpdate

$$\text{FmUpdate}(\texttt{archived/\{session-id\}/SESSION.md}): status = archived,\; modified = \text{now}$$

> session-sort 重建 index.json（T3）時，glob 排除 archived/ → 封存 session 自動從活躍列表消失。

## Step 5: AutoChain（skills-contract ChainLaw；`--no-task-archive` 抑制 task 鏈）

$$\text{AutoChain}(\text{session-archive}) = \text{cases}\Big(\forall\,t \in related\_tasks \to \text{task-archive}(t,\,\texttt{--chained}) \;\big|\; \exists\,\text{卡含本 ACS} \to \texttt{session\_views.py cards archive \{repo\} \{card\} --apply}\Big) + \texttt{--no-task-archive}$$
$$related\_tasks = \{\,t \mid \texttt{tasks/}t \in SESSION.md.related\,\}\cup\{SESSION.md.task\}\;\text{（contract 無獨立欄位：task 關聯走 related 統一律）}$$
$$\text{task 鏈}: \text{逐一調用 }\texttt{task-archive \{t\} --chained}\text{（使用者下 session-archive＝同意封存＋挖寶升格，task-archive Step 0 ConsentLaw 兩閘放行、不停等 y）；其挖寶 EvidenceTable＋SensitivityGate 由 task-archive 自管，本 skill 不代判）；}\texttt{--no-task-archive} \to \text{跳過所有 task 鏈（卡移封存仍照做）}；\;\text{task 已 archived｜不存在} \to \text{略過並於 Confirm 註記}$$
$$\text{卡鏈（排在 task 鏈之後）}: \text{cards archive 把卡移封存區（archive}\ne\text{delete，CardLaw WriteTriggers「archive 移卡」）；同卡尚有其他 active ACS／Task 時不移，改回報；寫入守共編律（最小 patch、先乾跑再 }\texttt{--apply}\text{）}$$

> 被接者（task-archive、cards archive）可單跑可重跑；本 skill 僅於自身 δ 串接，不新增 `/auto-chain`。

## Step 6: Confirm

```
✅ Session archived

Session ID:  {session-id}
Title:       {title}
Archived to: .ai-core/sessions/archived/{session-id}/
Turn count:  {turn_count}（turns 內容完整保留）

Task 鏈：{task-archive 結果 | 已抑制 | —}
卡片：{已移封存區 | 同卡仍有 active 實體未移 | 無卡}

→ session-read {session-id} 仍可讀取封存 session
→ session-sort 查看所有封存記錄
→ memory-create 萃取此 session 的精華洞察
```

> **StrongRef**：What＝CardArchive（task-archive＋session-archive 後把卡移封存區，Project 除外）／When＝session-archive 執行 AutoChain 時／**MUST** 讀取 `sessions-contract/references/hub-cards.formula.md` §六，並遵守 `sessions-contract` §十八 CardLaw。

$$\delta(\text{session-archive}) = \text{SessionResolve} \to \text{StatusCheck}(hub{=}true \to \textbf{拒絕}；active \to \text{繼續}) \to \text{MoveToArchived}(\texttt{sessions/archived/}) \to \text{StatusUpdate}(status = archived) \to \text{AutoChain}(\forall\,t\in related\_tasks \to \text{task-archive}(\texttt{--chained})\;[\texttt{--no-task-archive}] \oplus \texttt{cards archive}\;(\text{卡移封存區})) \to \text{Confirm}$$
