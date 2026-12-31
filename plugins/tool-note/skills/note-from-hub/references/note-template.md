---
template_kind: hub
template_version: 1
updated: 2026-11-04
---
<!-- TemplateLaw（SSOT＝note-from-session/references/nf-laws.formula.md §8）：本檔＝note-from-hub 筆記骨架，迭代式。
     用法：Distill 照下方骨架填寫（HTML 註解是給寫手的提示，不抄進筆記）；落檔後 `nf_entity.py stamp` 把 template_version 記進筆記 frontmatter。
     迭代：使用者對「結構」的回饋（要加段、刪段、改順序、改表格欄）→ skill-update 改本檔、template_version +1、下面版本行加一行；
           只針對某篇內容的回饋 → 改那篇筆記，不動本檔。下次 collect 見筆記 template_version 落後 → renew=full，依新骨架整篇重整。
     版本：
     v1 首版（起源見 resources/ledgers/cases.ndjson law=TemplateLaw）
-->
# {主題} Hub 完整整理（{副標}）

> 先看一頁結論與總覽表，其餘當查表用。現況截至 {source_snapshot 日期}。

<!-- NoHistoryLaw：全篇＝此實體「現況介紹」。被推翻的舊說法直接改寫成現況、不留；禁「更新紀錄／本次更新／變更紀錄」類段落（cite 機械擋）。 -->

## 一、一頁結論

- **整體**：{一句}
- **在動／卡住**：{…}
- **先做**：{前三項}

## 二、卡片總覽

| group | 卡 | 狀態 | 一句現況 | 下一步 | 來源 |
|---|---|---|---|---|---|
| {group} | {卡名} | {…} | {…} | {…} | {card-note｜acs-note｜handoff-now｜meta-only} |

## 三、每卡一頁結論

<!-- 每卡 ≤ 5 行；來源＝下層筆記「一頁結論」段 ≻ 交接包 Now ≻ meta-only（標明「僅 meta」） -->
### {名稱}

- {…}（{來源}）

## 四、跨卡風險與依賴

<!-- `A | B` 卡名＝A 被 B 擋（blocked_by） -->
- {…}

## 五、附錄

- hub_stats：{groups} 組、{cards} 卡、{acs} ACS；分層實讀約 {layered_est_chars} 字
- 僅 meta 的卡（建議先跑 note-from-card）：{…}

