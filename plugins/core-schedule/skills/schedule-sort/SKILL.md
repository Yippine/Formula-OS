---
name: schedule-sort
description: "列出並排序全部 OS 排程（雙層合併，可篩平台／狀態）。"
argument-hint: "[--all|--archived] [--platform P] [--status S] [--live] [--check [--window HH:MM-HH:MM]]"
user-invocable: true
layer: 2
blocked-by: []
blocks: []
references: [schedule-contract]
related: [schedule-read]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Schedule Sort
## 定義
$$\text{ScheduleSort} = \text{Scan}(global \cup project) \to \text{Filter?} \to \text{Sort} \to \text{Display} \;\mid\; \texttt{--check} \to \text{StaggerCheck} \to \text{Quadrant}$$
## 規則
$$R_1: \text{Sort}=\text{唯讀檢視}\;(\neg\text{改登記簿},\neg\text{改 OS})；\;∵\;\text{排序／檢查不得動狀態}；\;\text{schedule.py sort}$$
$$R_2: \text{Sort}: status(active \prec paused \prec archived) \to platform \to slug$$
$$R_3: \text{active} \wedge cron \to \text{週時間軸} \to \text{SlotLaw}(1\,\text{格}{=}15\,min：L\,1 \mid M\,2 \mid H\,\max(4,\lceil(p95{+}15)/15\rceil)\,\text{格}；next.follows\_from = prev \vee prev \in next.blocked\_by \Rightarrow \text{豁免}) \wedge \text{JitterLaw}(\text{:00／:30 警告；jitter\_waiver 豁免}) \wedge \text{LedgerLaw}(\text{缺欄警告，含舊條目缺 catch\_up\_window})；\;every \mid event \mid wake\_source \to relative$$
$$R_4: \text{Quadrant}(weight \times \text{時段擁擠}) = \begin{cases} \text{I: H/M＋擠（有 fail）} & \to \text{先搬時刻或串鏈} \\ \text{II: H/M＋空} & \to \text{守住獨佔} \\ \text{III: L＋擠} & \to \text{錯開分鐘} \\ \text{IV: L＋空} & \to \text{不動} \end{cases}$$
## 架構
`schedule-contract/scripts/schedule.py sort`（--all／--live／--check）＋`schedule-contract/references/stagger-law.formula.md`；池＝`~/.ai-core/schedule/*.md`∪`{git 根}/.ai-core/schedule/*.md`；相鄰 `schedule-read`
## 流程
## Step 1: Scan
$$\text{Pool} = \texttt{\textasciitilde/.ai-core/schedule/*.md} \cup \texttt{\{git 根\}/.ai-core/schedule/*.md}；\;\text{同 slug: } project \succ global；\;\texttt{--all} \Rightarrow +\texttt{archived/}$$
## Step 2–4: Filter → Sort → Display
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" sort [--platform windows-task] [--status active] [--all] [--live]
```
## Step 5: StaggerCheck（`--check`，StaggerLaw 機械檢查；數值為試行值）
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" sort --check [--window 06:00-08:00]   # FAIL exit 1
```
> **StrongRef**：What＝錯峰七律完整公式、格子佔用與先後關係豁免／When＝判讀 `--check` 結果、提重排建議前／**MUST** 讀取 `../schedule-contract/references/stagger-law.formula.md` 套用。
$$\delta(\text{schedule-sort}) = \text{Scan}(global \cup project) \to \text{Filter}(platform, status) \to \text{Sort}(status \to platform \to slug) \to \text{Display} \mid \texttt{--check}(\text{Slot} \wedge \text{Jitter} \to \text{Quadrant}(weight \times \text{擁擠}))$$
