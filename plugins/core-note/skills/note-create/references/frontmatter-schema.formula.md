# Note Frontmatter Schema（.formula/notes/ 版）

> 適用於所有 `.formula/notes/{domain}/references/*.md` 筆記。

## 必填欄位

$$\begin{array}{lll}\text{欄位} & \text{格式} & \text{說明} \\
\text{`created`} & \text{ISO 8601＋locale 時區偏移} & \text{建立時間（匯入時用 `stat Modify` 時間）；產生＝`notes-contract/scripts/note_now.py [--from <檔>]`} \\
\text{`modified`} & \text{ISO 8601＋locale 時區偏移} & \text{修改時間（每次更新必須更新此欄位）；產生＝`note_now.py`}\end{array}$$

$$\begin{array}{lll}\text{`tags`} & \text{`[tag1, tag2]`} & \text{lowercase-kebab，3–8 個} \\
\text{`source_system`} & \text{見下表} & \text{來源追溯} \\
\text{`note_type`} & \text{見下表} & \text{筆記類型} \\
\text{`persona`} & \text{slug} & \text{PersonaTagLaw：使用者本人內容（原話、口述、匯入使用者給的檔）＝`ray`；AI 撰寫＝本窗人格，取自 `python3 "$H/persona_paths.py" current`（`hub-personal`／`hub-work`／`fos`）；舊檔缺欄讀成 `fos`，不補。note-from-* 經 note-create FrontmatterGen 統一帶，不逐支改}\end{array}$$
> 時區偏移取自 `.ai-core/personas/ray/ledgers/locale.json` `default.timezone`，**禁**寫死 `+08:00`；下方範例以 `Asia/Taipei` 呈現。

### source_system 值

$$\text{source\_system} = \text{manual} \mid \text{web} \mid \text{ai-generated} \mid \text{eagle} \mid \text{notion} \mid \text{pdf} \mid \text{docx} \mid \text{xlsx} \mid \text{html} \mid \text{unknown}$$

### note_type 值

$$\text{note\_type} = \text{permanent} \mid \text{literature} \mid \text{fleeting} \mid \text{MOC} \mid \text{memory}$$

$$\text{note\_type 語意}：\text{`permanent`：個人洞察、長青知識}；\text{`literature`：文獻、深度研究報告}；\text{`fleeting`：速記、待整理}；\text{`MOC`：Map of Content，索引目錄}；\text{`memory`：專用於 `.formula/memory/`（notes 不用）}$$

## 選填欄位

$$\begin{array}{lll}\text{欄位} & \text{格式} & \text{說明} \\
\text{`related`} & \text{`[[note1]], [[note2]]`} & \text{雙向對等連結（任意實體；見 ai-core-contract RelationLaw）} \\
\text{`references`} & \text{`[path]`} & \text{單向引用（我消費此知識，來源不必追蹤我；見 ai-core-contract RelationLaw）} \\
\text{`canvas`} & \text{`"[[resources/name.html]]"`} & \text{HTML Canvas 視覺化} \\
\text{`para_type`} & \text{`resource \| project \| area \| archive`} & \text{PARA 分類（可選，向後相容）} \\
\text{`visibility`} & \text{`public \| private`} & \text{選填，可見性標注；留空 → L2 domain fallback（notes.json domains[].visibility；查無（新 domain／缺 domain）→private）}\end{array}$$

## 最小範本

```yaml
---
created: 2026-03-02T10:00:00+08:00
modified: 2026-03-02T10:00:00+08:00
tags: [topic-tag]
source_system: manual
note_type: permanent
persona: ray  # ray | hub-{名} | fos（PersonaTagLaw）
---
```

## 完整範本

```yaml
---
created: 2026-03-02T10:00:00+08:00
modified: 2026-03-02T10:00:00+08:00
tags: [ai-core, formula-contract, skills]
source_system: manual
note_type: permanent
persona: ray  # ray | hub-{名} | fos（PersonaTagLaw）
related: [[other-note]], [[another-note]]
canvas: "[[resources/my-note.html]]"
para_type: resource
visibility: private  # 選填；留空走 domain fallback
---
```

## Merge 規則（note-update 用）

$$\text{Merge} = \text{原有欄位值保留} + \text{缺少必填欄位補齊} + \texttt{modified} = \text{今天}；\neg\,\text{覆蓋使用者已填寫的欄位值，只補缺少的}$$
