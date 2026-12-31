---
name: workload-book
description: "預約未來輕／重載時段：book｜list｜cancel（WorkloadLaw BookLaw）。"
argument-hint: "heavy|light FROM [TO] [--note 說明] [--replace] | list | cancel ID|all"
user-invocable: true
layer: 5
blocked-by: [self-management-contract]
blocks: []
references: [self-management-contract]
related: [workload-mode, workload-run]
type: tool
context-cost: light
scope: core
persona: fos
---
# workload-book（預約輕／重載時段）
## 定義
$$\text{WorkloadBook}(arg)=\begin{cases}\texttt{book }m\;s\;e & arg=m\in\{heavy,light\}\\\texttt{books} & arg=list\vee\varnothing\\\texttt{unbook }id & arg=cancel\end{cases}；\;s,e\in\{\text{ISO},\;HH{:}MM\;(\text{下一次}),\;e\in\{3h,90m\}\}$$
- 例：`/workload-book heavy 12:00 14:00 --note 午休外出`、`/workload-book light 2026-12-02T19:00 3h --note 晚上要剪片`、`/workload-book light 20:00`（省略 TO＝到下一個改寫點 06:00／18:00）。
- 預約起訖都是改寫點：預約時段內優先於排程與預約前的手動設定，預約開始後再手動改則以手動為準；結束回該時刻預設；預約重載不被「使用者在用電腦」自動降載。
## 規則
$$R_1:\;\text{重疊預約}\Rightarrow\text{拒（exit 2，列出衝突）}\vee\texttt{--replace}；\;e\le s\vee e\le now\Rightarrow\text{拒}；\;∵\;\text{兩筆重疊無從判定誰贏}；\;\text{執行者}=\texttt{workload.py book}$$
$$R_2:\;\text{到期預約自動失效}，\neg\text{需手動清}；\;∵\;\text{預約有起訖}；\;\text{執行者}=\texttt{workload.py}$$
## 架構
`self-management-contract/scripts/workload.py`（`book`／`books`／`unbook`）｜存於狀態檔 `bookings[]`｜律文 `self-management-contract/references/workload-law.formula.md` §BookLaw
## 流程
```bash
WL="python3 ${CLAUDE_SKILL_DIR}/../self-management-contract/scripts/workload.py"
set -- $ARGUMENTS
case "$1" in
  heavy|light) $WL book "$@" ;;
  list|"")     $WL books ;;
  cancel)      shift; $WL unbook "$@" ;;
  *) echo "用法：/workload-book heavy|light FROM [TO] [--note …] | list | cancel ID|all"; exit 2 ;;
esac
$WL status
```
- 回報只給 `BOOKED…` 一行＋`status`。
$$\delta(\text{workload-book})=arg\to\texttt{workload.py}\{book\mid books\mid unbook\}\to\text{status}$$
