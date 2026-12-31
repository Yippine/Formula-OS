---
name: note-template
description: "AI Core 筆記（.ai-core/notes）frontmatter 與本文骨架；決策類用 MADR，欄位以 JSON Schema 驗。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, notes-contract]
related: [text-to-template, formula-template]
type: template
context-cost: light
iteration: converge
scope: core
---
# note-template（筆記）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | `.ai-core/notes/{domain}/references/*.md`（排除 `*.formula.md`→formula-template、`*.plain.md`、`resources/`、`archived/`） |
| 讀者 | 使用者＋AI 檢索 |
| 定位 | 知識單元 |
| 目標 | schema 齊、可檢索 |
> 名稱提醒：`note-template` 是**模板**（`-template` 後綴），不是實體 note 的動作；G1 動作集不含 `template`（skills-contract）。
## 規則
R_1：一份筆記一個知識單元；過長拆檔並互相連結。
R_2：引用外部素材標明來源，不改寫成使用者自身情境。
R_3：中文全形標點、中英數間空格。
R_4：notes-contract 只留 I/O 八律等「律」；欄位表以本模板為準。
R_5：`fm_required: [title, created]`；domain 缺＝由目錄推斷，status 缺＝draft。
R_6：`h23: false`：寫檔當下不提示（舊筆記大量缺欄），由 `/distill-audit`（`template_lint --all`）出還債清單。
## 架構
`template.yaml`（`fm_required`、`h23: false`）→ `/distill-audit`（`template_lint --all`）出還債清單；`notes-contract` 只留 I/O 八律，欄位表以本模板為準；時間由 `note_now.py` 產生
## 流程
### frontmatter
```skeleton
---
title: "筆記標題"                     # 必填
persona: hub-{名} | fos | ray          # PersonaTagLaw：ray＝使用者本人內容；AI 撰寫＝本窗人格
domain: work | life | learning | spirit # 建議；缺＝由目錄推斷
tags: []
status: draft | published             # 建議；缺＝draft
created: "{note_now.py ISO 時間}"      # 必填；禁寫死時區
type: decision | howto | reference | …  # 選填
expressed: …                           # 選填
---
```
- 欄位用 JSON Schema 思維驗「有沒有、型別對不對」；跨欄位規則（例：`status: published` 需有本文）另列語意檢查，不塞進 schema。
- `created` 一律由 notes-contract `scripts/note_now.py` 產生。
### 本文骨架
一般筆記：
```
# {標題}

> 一句話：{這份筆記回答什麼}

## {主題一}
…
## 出處
- {來源路徑或網址}
```
決策類（`type: decision`）用 MADR：
```
## Context      ← 當時的情況與限制
## Options      ← 各方案＋優缺點
## Outcome      ← 選了哪個＋為什麼
## Consequences ← 選了之後會怎樣（好／壞）
```
### 反例
- ✗ 沒有 frontmatter、只有內文
- ✗ `created: 2026-11-12T10:00:00+08:00` 手寫死時區
### 自檢
只看 frontmatter，能不能判斷這份筆記屬於哪個領域、何時寫、是否定稿？
$$\delta(\text{note-template})=\text{Schema}(\text{fm})\oplus\text{本文骨架}\;(\text{decision}\to\text{MADR})$$
