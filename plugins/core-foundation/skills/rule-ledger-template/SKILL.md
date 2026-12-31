---
name: rule-ledger-template
description: "規則帳模板：準規則，條目只收 when→then＋status，≤ 12 條 active；案例進流水帳，進場查衝突／取代，3 個 ACS 引用即升包。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, ledgers-contract, formula-contract]
related: [ledger-create, ledger-update, ledger-audit, entity-mark-observe, skill-create]
type: template
context-cost: light
iteration: converge
scope: core
---

# rule-ledger-template（規則帳＝FormulaDef⟨D,R,A,P⟩）
## 定義
$$\text{RuleLedger}=\langle\underbrace{D}_{\texttt{purpose}：\text{情境域}},\;\underbrace{R}_{\texttt{items}=\{when_i\to then_i\}_{i\le12}},\;\underbrace{A}_{\texttt{writer}\times\texttt{readers}},\;\underbrace{P}_{\text{寫入}\to\text{A11}\to\text{升格}}\rangle；\;when_i\cap when_j=\emptyset\;\wedge\;\textstyle\bigcup when_i=D$$
## 規則
$$R_1:\;\text{Lifecycle}(x_{new}):\;\forall i\in active:\;when_{new}\cap when_i\begin{cases}=\emptyset&\text{新增 }active\\\neq\emptyset\wedge\text{同向}&\text{併入 }i\text{，改 }then_i\\\neq\emptyset\wedge\text{衝突}&i.status{=}superseded\wedge i.superseded\_by{=}x_{new}.id\end{cases}；\;\text{情境消失}\to deprecated；\;\neg\text{刪條}$$
$$R_2:\;\text{Case}(c):\;c\in when_i\Rightarrow\text{記進流水帳}\wedge v.rule\_ref{=}\texttt{\{type\}\#\{i\}}；\;\text{同 }when_i\text{ 第 3 案}\Rightarrow\text{改 }then_i\vee\text{重切 }when；\;c\notin\textstyle\bigcup when_i\Rightarrow\text{重切 mece}，\neg\text{加條}$$
$$R_3:\;\text{Promote}:\;|\{ref_{ACS}\mid rule\_ref=type\#i\}|\ge3\to\text{A15 候選}\to\texttt{work\_mode.py note obs:rule-ledger:\{type\}}\to\begin{cases}origin=persona&iterate：\texttt{skill-create}\\origin=package&review：\text{⚖️ 裁決給使用者，未過審不升格}\end{cases}$$

| 稽核 | 燈 | 擋什麼 |
|---|---|---|
| A11 | 黃 | 混入案例、未標 when、when 字面重複、active 條目 > 上限 |
| A15 | 黃 | 同一 `rule_ref` 在 ≥ 3 個不同 ACS 的案例出現＝升包候選 |
| A16 | 黃 | 兩條 active 的 when 字詞重疊（Jaccard ≥ 0.6）＝衝突候選；`superseded` 缺 `superseded_by` 或指向的條目不存在／非 active；`status` 不在三值內 |
## 架構
| 欄 | 落在 | 寫法 |
|---|---|---|
| D 定義 | 型別 `purpose` | 一句：「回答『遇到 {情境域} 怎麼做』」；規則帳＝準規則，條目和 FOS 定義同樣須被遵循（注入＋稽核） |
| R 規則 | 實例 `items[]` | `{id, when: 情境, then: 公式或一句做法（舊名 `text`）, status?, superseded_by?}`；`status` 省略＝active；不寫日期、原話、案例 |
| A 架構 | 型別 `writer`／`readers` | 誰寫、誰依它決策；主索引＝`when` 觸發鍵 |
| P 流程 | 引擎＋稽核 | `type-create --kind rule` → 進場生命週期 → `set` → `ledger_audit A11／A15／A16` → 升級梯（下式） |
```skeleton
items:
  - id: {R1}
    when: {情境}
    then: {公式或一句做法}
```
## 流程
### 自檢
- 拿掉所有原話與日期，每條還成立嗎？不成立＝它是案例，移到流水帳。
- 新條進場前先比對既有 when：重疊就併或取代，不並存兩條互相打架的規則。
- active 條目超過 12 條＝情境切得太細，先 `/task-run -w refine` 合併。