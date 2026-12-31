---
name: event-read
description: event-read
desc-omitted: grammar
argument-hint: [keyword | date | date-range]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [events-contract]
related: [event-create]
type: crud
iteration: eternal
context-cost: light
scope: core
---

# Event Read
## 定義
$$\text{EventRead} = \text{QueryParse} \to \text{Scope} \to (\text{IndexScan} \;\&\; \text{FileSearch}) \to \text{Rank} \to \text{Display}$$
## 規則
$$R_1:\;\text{預設範圍依 RouteLaw：}\{me,team\}\text{；問 AI 工作}\to\{ai\}\text{；問主管}\to\{boss\}；∵\;\text{行程歸屬以日曆 who 座標判定}；\text{自律（Step 1.5）}$$
$$R_2:\;\text{只讀不寫；index.json 缺則交 event-sort 生成，結果依 datetime 近→遠再 status 排序}；∵\;\text{讀取不得改動來源}；\text{自律}$$
## 架構
`events/index.json`（event-sort 生成）＋`calendars.json`（who 座標）＋`.ai-core/events/**/*.md`；契約＝events-contract；缺口補建＝event-create。
## Step 1: QueryParse

$$\text{Query} = \text{keywords?} + \text{date\_range?} + \text{status?} + \text{tags?}$$

- `date_range`：可接受「本週」「下個月」「yyMMdd–yyMMdd」等語意輸入
- 無 args → 顯示近期 14 天事件

## Step 1.5: Scope（events-contract RouteLaw $R(q)$）

$$\text{Scope}(q)=\{c:\;x(c)\in X(q)\}；\;X=\begin{cases}\{\text{me},\text{team}\} & \text{預設：整理使用者行程} \\ \{\text{ai}\} & \text{問 AI 工作} \\ \{\text{boss}\} & \text{問主管動向／空檔}\end{cases}；\;x(c)=\varnothing\;\text{（假日、生日）}\to\text{只當日期註記}；\;\text{未登記}\to\text{不列}$$

$x(c)$＝`calendars.json` 該本的 `who`；entry 的日曆＝index `calendar`（＝事件 `gcal.calendar`；無 gcal＝本地事件，列入）。

## Step 2: Search（並行）

$$\text{IndexScan}: \begin{cases} \exists\; \texttt{events/index.json} & \to \text{Read + 欄位過濾} \\ \nexists & \to \text{Invoke event-sort（生成 index.json）} \to \text{Read + 欄位過濾} \end{cases}$$

$$\text{FileSearch}: \text{Grep}(\text{keywords},\; \texttt{.ai-core/events/**/*.md})$$

DateDir 過濾：`date_range` 直接對目錄名 `yyMMdd` 做範圍篩選，跳過不符合日期的目錄。

## Step 3: Rank

$$\text{Rank} = \text{datetime}(\text{近} \to \text{遠}) > \text{status}(planned \succ ongoing \succ done \succ cancelled) > \text{keyword match}$$

## Step 4: Display

$$(\text{單一結果}) \to \text{Read 完整內容展示}$$

$$(\text{多個結果}) \to \text{列出清單} + \text{詢問展開哪一個}$$

$$(\text{無結果}) \to \text{回報「未找到」} + \text{建議 event-create}$$

```
Found: {N} events matching "{query}"

1. .ai-core/events/{yyMMdd}/{hhmmss}-{topic}.md
   Title: {title} | Datetime: {datetime} | Duration: {duration}
   Status: {status} | Tags: {tags}
```

$$\delta(\text{event-read}) = \text{QueryParse}(keywords \cdot date\_range \cdot status) \to \text{Scope}(R(q)：\text{預設 me}\cup\text{team}) \to (\text{IndexScan}(\texttt{events/index.json} \mid \text{Invoke event-sort}) \;\&\; \text{FileSearch}) \to \text{Rank}(datetime) \to \text{Display}$$
