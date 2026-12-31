---
name: scroll-ledger
description: "一般卡卷軸帳本（SCROLL.json＋SCROLL-*.ndjson）：六原子對照卷軸引擎指令，並規格化被中心接管時的帳本交接（複製進 hub、本卡凍結、退出貼回）。"
argument-hint: "read {acs} | handover --to-hub {acs} (--hub 名|--center 中心ACS) [--apply] | handover --from-hub {acs} [--keep-takeover] [--apply] | audit [--hub 名]"
persona: fos
layer: 1
ledger_type: [scroll-units, scroll-events, scroll-edits, scroll-sent, scroll-writes, scroll-gaps]
user-invocable: true
blocked-by: [ledgers-contract, sessions-contract]
blocks: []
references: [ledgers-contract, sessions-contract, scroll-template]
related: [hub-scroll-ledger, hub-scroll-template, session-scroll-update, session-reply]
type: tool
context-cost: light
iteration: converge
scope: core
---

# scroll-ledger（一般卡卷軸帳本）
## 定義
> 型別＝`ledgers-contract/references/catalog/scroll-{units,events,edits,sent,writes,gaps}.yaml`（本檔不抄欄位）；顯示層 `SCROLL.md` 版面＝`scroll-template`。中心卷軸的單位屬性與案例另由 `hub-scroll-ledger` 管。帳本時間結構（版控、累積、垃圾回收）不在本 skill，見卡 `260101-demo-5ffb7b`。
$$\text{ScrollLedger}(acs)=\underbrace{\texttt{SCROLL.json}}_{\text{scroll-units，正本}}\oplus\underbrace{\texttt{SCROLL-\{events,edits,sent,writes,gaps\}.ndjson}\oplus\texttt{SCROLL-sent-index.json}}_{\text{事件／保留／去重帳}}；\;\{\texttt{SCROLL.md}(\text{顯示層}),\texttt{SCROLL-queue.json}(\text{待執行佇列})\}\cap\text{帳本}=\varnothing$$
`$SV`＝`python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py"`；`$SL`＝`python3 "${CLAUDE_SKILL_DIR}/scripts/scroll_ledger.py"`
## 規則
$$\text{Writer}(\texttt{SCROLL.json},\texttt{SCROLL-*.ndjson})\in\{\text{卷軸引擎},\texttt{scroll\_ledger.py}\}；\;\text{手改}=\text{禁}$$

## 六原子（對到既有指令，不另開 skill）

| 原子 | 指令 | 說明 |
|---|---|---|
| create | `$SV scroll sync {acs} --apply`／`append {acs} --path P --apply` | 新單位恆接尾（AppendLaw）；h3 Stop 自動 sync |
| read | `$SL read {acs}`／`$SV scroll status {acs}` | 帳本檔、單位數、是否凍結、hub 端副本、歷史 |
| update | `$SV scroll rebuild {acs} [--only ID] [--discard ID] --apply`／`consume {acs} [選擇器] --apply` | 改動保留（Preserve）；送出單位清空只留墓碑 |
| archive | `$SV scroll unit {中心} purge [sel] --ledger-seen --apply`（中心）；一般卡＝送出即清（consume） | 正本移出、只留去重鍵（SeenPurge） |
| link | `$SV scroll target {acs} --set 中心 --apply`（現行 taken_by）＋`$SL handover`（規格版接管交接） | 卡↔中心的接管關係；真相以 hub cards 為準（hub-system-unify 定案第 5 點） |
| sort | 單位序＝同檔 S→D→T→Q、跨檔依 seq（UnitLaw）；`$SV scroll render {acs} --apply` 依序接上 | 一般卡不另排；中心排序歸 hub-scroll-ledger |

## 架構
scripts：`scroll_ledger.py`、`tests`；連線：ledgers-contract、sessions-contract、scroll-template。
## 流程
## 接管交接（HandoverLaw）
$$\text{home}(acs)=\begin{cases}\texttt{sessions/\{中心\}/hub-scroll-cards/\{acs\}/}&\texttt{SCROLL.frozen.json}\in acs\\ acs&\text{否則}\end{cases}；\;\text{帳本檔}\in\text{home}，\;\{\text{turns, 原文路徑, 鎖, 佇列, }\texttt{SCROLL.md}\}\in acs\;\text{恆不變}$$
$$\text{to-hub}=\text{Takeover 卡檔}\to\text{cp 帳本}\to\texttt{SCROLL.md}\leftarrow\varnothing\to\underline{\text{凍結}}；\;\text{from-hub}=\text{凍結版入 }\texttt{scroll-history/}（\text{只移不刪，Archive}\neq\text{Delete}）\to\text{貼回}\to\underline{\text{解凍}}\to\text{rm 副本}\to\text{撤管}\quad(\underline{\;\cdot\;}=\text{唯一切換點，中途當掉恆有一份完整})$$
1. **位置解析唯一入口**＝`sessions-contract/scripts/scroll_home.py`；引擎經 `scroll_store.ledger_path` 讀寫，呼叫端照舊傳本卡目錄。副本查無 → 可讀凍結版、寫入一律報錯。
2. **接管**（`$SL handover --to-hub {acs} --hub {名}`）：編輯中、有未送出的字、佇列未空、卡不在該中心卡檔 → 拒絕（未送出的字＝`scroll_unsent.py`：整段對得上 AI turn 檔的舊版排版不算，多一字少一行都算你的）。中心留有舊副本 → 移進本卡 `scroll-history/{時間}-leftover/`，不刪。凍結期本卡閱讀面恆空白，`/session-reply` 指路中心。
3. **退出**（`--from-hub {acs}`）：預設一併撤管；只想搬回帳本、保留接管加 `--keep-takeover`；副本確定遺失才 `--discard-missing`。之後下一次同步自動重畫閱讀面。
4. **一個動作**：凍結期 `scroll target --clear`／改中心被拒，一律走 handover；`$SL audit [--hub 名]` 雙向核對（`frozen_not_taken`／`copy_missing`／`orphan_copy` → exit 1；`taken_not_frozen` 切換前屬正常，只計數）。
5. 一律預設 dry-run；`--apply` 另須 `SCROLL_LEDGER_SWITCH=1`（SwitchGate）。凍結期該卡不可改名（id_migrate 跳過）、不可併卡（acs_merge 拒絕）。

### 切換條件（全部達成才對真資料跑 `SCROLL_LEDGER_SWITCH=1 … --apply`，未齊＝禁）

| # | 條件 | 狀態 |
|---|---|---|
| S1 | 接管真相在 hub cards，`taken_by` 只是快取 | 達成 |
| S2 | 中心聚合讀副本 | 程式完成；兩中心拆換前後逐字回歸待開關實測 |
| S3 | 收工同步遇凍結卡寫副本、不寫本卡 | 達成（`test_scroll_handover.py`） |
| S4 | `scroll-history/` 納入保留規則 | 未做（帳本時間結構卡已定版，缺這一條） |

切換前：`scroll target` 照舊、子卡寫自己的帳本、中心讀聚合。
$$\delta(\text{scroll-ledger})=\text{帳本}(\texttt{SCROLL.json}\oplus\texttt{SCROLL-*})\times\text{六原子}\to\text{引擎指令}\oplus\text{HandoverLaw}(\text{to-hub 凍結}\mid\text{from-hub 貼回}\mid\text{SwitchGate})$$
