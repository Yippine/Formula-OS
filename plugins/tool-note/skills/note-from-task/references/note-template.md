---
template_kind: task
template_version: 1
updated: 2026-11-04
---
<!-- TemplateLaw（SSOT＝note-from-session/references/nf-laws.formula.md §8）：本檔＝note-from-task 筆記骨架，迭代式。
     用法：Distill 照下方骨架填寫（HTML 註解是給寫手的提示，不抄進筆記）；落檔後 `nf_entity.py stamp` 把 template_version 記進筆記 frontmatter。
     迭代：使用者對結構的回饋（要加段、刪段、改順序、改表格欄）→ skill-update 改本檔、template_version +1、下面版本行加一行；
           只針對某篇內容的回饋 → 改那篇筆記，不動本檔。下次 collect 見筆記 template_version 落後 → renew=full，依新骨架整篇重整。
     版本：
     v1 首版（起源原話見 resources/ledgers/cases.ndjson）
-->
# {主題} Task 完整整理（{副標}）

> 先看一頁結論與關鍵 20%，其餘當查表用。現況截至 {source_snapshot 日期}。

<!-- NoHistoryLaw：全篇＝此實體「現況介紹」。被推翻的舊說法直接改寫成現況、不留；禁「更新紀錄／本次更新／變更紀錄」類段落（cite 機械擋）。 -->

## 一、一頁結論

- **最新共識**：{一句}（{來源}）
- **現況**：{一句}（TASKLIST {done}／{total}）
- **下一步**：{一句}

## 二、關鍵 20%

<!-- Pareto：決定結果的 3–5 件事，每條一行 -->
1. {…}（{來源}）

## 三、現況由來

<!-- ≤ 5 條：只寫解釋「為什麼現在是這樣」的關鍵轉折（日期＋一句＋來源）；不是逐日流水帳 -->
- {yyMMdd}：{轉折}（{來源}）

## 四、已裁決事項

<!-- 只收現行有效的裁決；使用者原話逐字放引號內；每條必附來源（cite 擋無來源）；被新裁決取代者刪掉、只留新的 -->
1. {主題}：「{使用者原話逐字}」（{develop NNN}）

## 五、未結、待裁與風險

- {…}（{來源}）

## 六、下一步

- [ ] {…}

## 七、附錄

### A. TASKLIST（{done}／{total}）

| 項 | 標題 | 狀態 |
|---|---|---|
| {I1} | {…} | {completed｜pending｜…} |

### B. 綁定 ACS

| ACS | 一句現況 | 筆記 |
|---|---|---|
| {yyMMdd-slug} | {…} | `{ACS 筆記路徑｜—}` |

### C. references 清單

- `{repo 根相對路徑}`：{一句用途}（子目錄只寫檔數彙總）

### D. 關鍵數字

| 項目 | 數值 | 來源 |
|---|---|---|

