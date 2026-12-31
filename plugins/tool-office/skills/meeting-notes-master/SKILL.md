---
name: meeting-notes-master
description: "會議記錄生成（主持人視角+StrategyInsights+DACI+Timecode+風險）。強制存入 notes/+formula；雙源參照（精準原文×語意壓縮）。"
argument-hint: "[file-path | formula-slug] [--facilitator 姓名]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
blocked-by: []
blocks: []
references: [meeting-output-template]
related: [note-to-formula]
scope: tool
entry: [note-from-audio, note-from-video]
---

# Meeting Notes Master
## 定義
$$\text{MeetingNotesMaster} = \text{SourceResolve} \to \text{FacilitatorDetect} \to \text{StructuredExtract} \to \text{QualityGate} \to \text{Write} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{原文與公式檔俱備才進行擷取，S1 已含之區塊不另設，輸出過 QualityGate}；\;∵\;\text{缺來源會捏造內容，重複區塊造成資訊分裂}；\;\text{執行者：自律}$$
## 架構
references meeting-output-template.md；無腳本／hook。

---

## Step 1: SourceResolve
$$\text{SourceResolve} = \begin{cases}
\text{args}[\text{file-path}] & \to \text{note-create}(\text{逐字稿},\; domain=work) \to \text{note-to-formula}(\text{slug}) \to \text{Read}(\{slug\}.md + \{slug\}.formula.md) \\
\text{args}[\text{formula-slug}] & \to \text{Read}(\texttt{\{slug\}.md} + \texttt{\{slug\}.formula.md}) \\
\sim\!\text{args} & \to \text{Ask}(\text{請提供逐字稿路徑或 formula-slug})
\end{cases}$$

$$\text{Gate}_{S1}: \exists\; D_{\text{raw}} \wedge \exists\; D_{\text{formula}} \to \text{proceed} \mid \sim\!\exists \to \textbf{ABORT} + \text{report missing file}$$

$$\text{DualSource}: D_{\text{raw}} = \texttt{\{slug\}.md}\;(\text{精準原文}),\quad D_{\text{formula}} = \texttt{\{slug\}.formula.md}\;(\text{語意壓縮}) \quad \to \text{並行持有，缺一不得進入 Step 2}$$

---

## Step 2: FacilitatorDetect
$$\text{Facilitator} = \begin{cases}
\texttt{--facilitator}\;N & \to N \\
\sim\!\text{args} & \to \underset{p \in \text{Speakers}}{\arg\max}\;\text{SpeakingTime}(p) \vee \text{IsChair}(p)
\end{cases}$$

$$\text{IsChair}(p) = |\{\text{「開始」,「決定」,「總結」,「大家」}\} \cap \text{Semantics}(p)| \geq 2$$

$$\text{Anchor}(\text{Facilitator}) \to \text{全文組織中心}$$

---

## Step 3: StructuredExtract
$$\text{Role} = \text{ChiefOfStaff}:\; \text{Facts-only} \times \text{Facilitator-anchored} \times \text{Anti-Repetition} \times \text{zh-TW}$$

$$\text{DualSourceUse}: D_{\text{formula}} \to \text{結構骨架（主題/決策/行動）},\quad D_{\text{raw}} \to \text{細節驗證（引語/Timecode/人名確認）}$$

$$\text{Anti-Repetition}: \forall\;\text{event} \to \exists!\;\text{section} \in \{S_1, S_2, S_3, S_4, S_5\} \mid \text{event 僅出現一次}$$

$$\text{Constraints} = \begin{cases}
\text{Owner} & \neq \text{模糊代詞（team/大家）} \to \text{具名} \mid \text{「待確認」} \\
\text{Deadline} & = \text{具體日期（相對時間推算）} \\
\text{Timecode} & = \texttt{[hh:mm:ss]} \mid \text{關鍵字引用}
\end{cases}$$

### 3a: StrategyInsights（$S_1$）
$$S_1 = \text{Cluster}(\text{戰略主題，非時間序}) \to \forall\;\text{topic}:\; \{What,\; Why,\; \text{Timecode錨點}\}$$

$$S_1 \supset \{\text{執行摘要},\;\text{議題摘要}\} \Rightarrow \text{禁止另設此二區塊}$$

### 3b: ActionItems（$S_2$）
$$S_2 = \text{Scan}(\text{未來承諾} \cup \text{決策衍生任務}) \to \text{Table}[\text{分類} \times \text{DACI} \times \text{優先度} \times \text{依賴} \times \text{Timecode}]$$

$$\text{Col} = \{\text{任務分類},\; \text{任務說明},\; R,\; A,\; \text{期限},\; \text{優先度}[\text{🔴/🟡/🟢}],\; \text{前置依賴},\; \text{Timecode}\}$$

### 3c: Risks（$S_3$）
$$S_3 = \text{Scan}(\{\text{風險,阻塞,不確定,等待}\}) \to \begin{cases}
\text{🔴 Red Flag} & \to \text{緩解措施} + \text{Owner} \\
\text{🟡 Watch List} & \to \text{Owner}
\end{cases}$$

$$S_3 \cap S_2 \neq \emptyset \Rightarrow \text{引用任務 ID，不重述}$$

### 3d: Admin（$S_4$）
$$S_4 = \{\text{公告} \mid \text{補助} \mid \text{行政決議}\} \times \neg\;\text{需後續追蹤}$$

### 3e: Pending（$S_5$）
$$S_5 = \{\text{會中未決定} \mid \text{需後續跟進}\} \times \neg\;\exists\;\text{Owner-Deadline}$$

---

## Step 4: QualityGate
$$\text{QualityGate} = \forall\;\text{item} \in S_2: \begin{cases}
\text{Owner} \neq \text{模糊代詞} & \checkmark \\
\exists\;\text{Deadline} & \checkmark \\
\exists\;\text{Timecode} & \checkmark \\
\text{Decision} \neq \text{Discussion} & \checkmark
\end{cases} \to \text{Pass} \mid \text{Fail}(\text{標記未滿足項})$$

---

## Step 5: Write
$$\text{OutputPath} = \begin{cases}
\text{args}[\texttt{-o}] & \to \text{指定路徑} \\
\sim\!\text{args} & \to \texttt{.ai-core/notes/work/references/\{date\}-\{slug-zh\}-會議記錄.md}
\end{cases}$$

$$\text{OutputFormat} \xrightarrow{\text{MUST}} \texttt{references/meeting-output-template.md}$$

---

## Step 6: Confirm
```
✅ 會議記錄已生成

主持人：{Facilitator}（{判斷依據}）
行動項目：{n} 條 | 風險：{n} 條
QualityGate：{Pass / Fail(n項待補)}
輸出路徑：{path}
```

---

$$\delta(\text{meeting-notes-master}) = \text{SourceResolve}(\text{file-path} \to \text{note-create} \to \text{note-to-formula} \mid \text{slug} \to \text{Read}) \times D_{\text{raw}+\text{formula}} \to \text{FacilitatorDetect}(\arg\max\text{SpeakTime} \vee \text{IsChair}) \to \text{StructuredExtract}(D_{\text{formula}}\!\to\!\text{骨架},\; D_{\text{raw}}\!\to\!\text{驗證};\; S_1[What+Why] + S_2[\text{DACI}+\text{Timecode}] + S_3[\text{Risks}] + S_4[\text{Admin}] + S_5[\text{Pending}]) \to \text{QualityGate} \to \text{Write} \to \text{Confirm}$$
