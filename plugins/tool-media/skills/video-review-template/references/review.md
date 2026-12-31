---
persona: fos
---

# review.md 骨架（審閱包③：審查紀錄）

> 樣本見 `video-review-template` 定位列。新片首審沒有前版 → ①②③ 各寫一行「首審：無前版」，④ 列本片自檢後仍擔心的閘缺口（可無）。

```skeleton
---
title: "審查：{yyMMdd-序號} {片名}（v{n}）——不一致、根因、閘門缺口"
video: {slug}
mode: {task-run -w review｜首審}
verdict: {退回草稿｜送審｜可渲染}
created: {YYYY-MM-DD}
---

## 結論
- 主要根因：…
- 新框架：架構＝…；流程＝…；規則＝…
- 閘門沒擋住的原因：…

## ① 不一致清單（時間／畫面或台詞／錯在哪）
- {m:ss–m:ss｜行 n} {幕 id `元件`}：{畫面或台詞}｜{錯在哪}

## ② 根因
- R1 …
- R2 …

## ③ 為何 complete／接近 truth 的目標下仍出錯（指到判準行）
- `{skill}/{檔}:{行}`：…

## ④ 建議補的閘（只描述，不實作）
- G1 …

## 審片帳對照（LedgerMapLaw：交審前逐條對帳，帳號清單由閘產）
| 帳號 | 意見（摘） | 講稿位置 | 判定 | 說明 |
|---|---|---|---|---|
| RN:R1 | {該片 review-notes.json 條目} | 行 n｜幕 id｜全片 | 符合｜已修｜不適用｜已被 {新條} 取代 | {怎麼改／為何不適用} |
| FB:2 | {slate feedback 意見事件（未併入 RN 者）} | … | … | … |
| XL:X01 | {跨片審片律 review-lessons.yaml} | … | … | … |

## 產物
- `script.md`：…（逐字稿先行，ScriptFirstReviewLaw）
- `formula-def.md`：…
- `diagrams/`：{n} 張圖稿，`manifest.yaml` 全數 pending
```

- 不一致每條都要能回到片子或講稿定位（時間或行號＋幕 id）；根因與閘缺口分開寫，閘缺口要指到 skill 正本的檔與行。
- 審片帳對照：先跑 `review_pack_gate.py check {包} --require` 看 L0／L1 列出的適用帳號（該片 review-notes.json 全條＋slate feedback 未併入條＋`~/.ai-core/videos/review-lessons.yaml` 適用的跨片律），一條一列；判定只收「符合／已修／不適用／已被 {新條帳號} 取代」，「未符合」＝先改稿；同主題意見衝突以時間較新者為準（ConflictNewerWinsLaw）：舊條寫「已被 RN:R5 取代」、取代方須在表上且符合、且不早於舊條（L5），被取代的跨片律不做 L4 抽查；符合／已修要寫講稿位置，不適用要寫理由。跨片律帶 forbid／require 的另有機械抽查（L4），表上寫符合也照擋。
- ④ 的建議閘被採納後，實作走 skill-update（FosRoute）並在產物段補一行「落地：…」。
