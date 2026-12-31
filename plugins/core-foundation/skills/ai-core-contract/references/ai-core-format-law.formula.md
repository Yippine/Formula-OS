---
title: AI Core — 格式律（Format Law）
source_skill: ai-core-contract
source_section: "Section 8"
created: 2026-04-07
trigger: 判斷檔案格式/索引類型時按需載入
---

# AI Core 格式律

## 三分格式律

$$
\text{AI Core 格式律} = \begin{cases}
\text{INDEX（索引、狀態、計數）} & \to \texttt{.json} \\
\text{CONTENT（描述、公式、協議、輸出）} & \to \texttt{.md} / \texttt{.formula.md} \\
\text{TRACE（時序執行日誌）} & \to \texttt{.log}
\end{cases}
$$

## DomainIndexLaw — JSON 三層命名律（T1/T2/T3）

$$
\text{DomainIndexLaw} = \begin{cases}
T_1\text{（per-entity item list）} & \to \texttt{\{ENTITY\}LIST.json}\text{，個體目錄內，skills 維護} \\
T_2\text{（SSOT 域索引）} & \to \texttt{\{ENTITY\}.json}\text{（大寫），域根目錄，僅在實體無法 glob 枚舉時建立} \\
T_3\text{（derived 域 dump）} & \to \texttt{index.json}\text{（小寫），域根目錄，\{entity\}-to-json 按需生成，for web UI}
\end{cases}
$$

### T1 vs T3 語義邊界

> **T1**：`TASKLIST.json` = 「此 task 的 increment 清單」（per-entity，由 task-* skills 維護，SSOT）
>
> **T3**：`memory/index.json` = 「整個 memory 域的 derived dump」（by memory-sort，可重新生成，非 SSOT）

$$T_1 \neq T_3: \quad T_1 \text{ 是 SSOT（不可重新生成）},\quad T_3 \text{ 是 derived artifact（可重新生成）}$$

### T2 建立條件

$$T_2 \text{ 建立條件}: \text{實體存儲結構無法被直接 glob 枚舉} \;\wedge\; \text{索引包含「無法從個別 .md 重建的數據」}$$

> 目前無現行 T2 案例（memory 已降格為 T3）。大寫保留給 T2 SSOT；小寫 `index.json` 是語義信號——derived artifact。

### event 索引特例

$$\text{event 索引}: \text{date-dir 存儲（可 glob）} + \text{所有數據在 frontmatter} \to \texttt{events/index.json}\text{（T3）}$$

## 8 大實體格式表

| 實體             | T1（per-entity list）   | T2（domain SSOT）  |                     CONTENT                      |   TRACE    |
| ---------------- | :---------------------: | :----------------: | :----------------------------------------------: | :--------: |
| Task             |     TASKLIST.json       |         —          |                     TASK.md                      |     —      |
| Project          |           —             |         —          |                    PROJECT.md                    |     —      |
| Repo             |           —             |         —          |                     REPO.md                      |     —      |
| Agent / Workflow |           —             |         —          |                    {name}.md                     | {name}.log |
| Memory           |           —             |         —          | {yyMMdd}/{hhmmss}-{topic}.md（importance in frontmatter） |     —      |
| Session          |   SESSIONLIST.json      |         —          |    SESSION.md（+TurnsDir(role)/{n}-user.md/{n}-ai.md；舊 ACS 平鋪 turns/ 雙相容）    |     —      |
| Event            |           —             |         —          |           {yyMMdd}/{hhmmss}-{topic}.md           |     —      |
| （所有實體）     |           —             |         —          |  — T3: index.json（域根，by {entity}-to-json）—  |     —      |

## 格式表示優先級

$$\text{表示優先級}: \text{*.formula.md} > \text{*.md} > \text{其它格式}$$
