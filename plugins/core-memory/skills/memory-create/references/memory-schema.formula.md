# Memory Frontmatter Schema

> 適用於所有 `.ai-core/memory/{yyMMdd}/{hhmmss}-{topic}.md` 記憶條目。

## 必填欄位

| 欄位          | 格式               | 說明                                                           |
| ------------- | ------------------ | -------------------------------------------------------------- |
| `created`     | ISO 8601 `+08:00`  | 建立時間（對話發生時間）                                       |
| `modified`    | ISO 8601 `+08:00`  | 修改時間                                                       |
| `tags`        | `[tag1, tag2]`     | lowercase-kebab，3–6 個                                        |
| `note_type`   | `memory`（固定值） | 標識為記憶條目                                                 |
| `description` | 一句話             | 這個記憶的描述（SSOT，memory/index.json.description 由此讀取） |
| `importance`  | integer 1–5        | AI 評分（SSOT 在此）；memory-sort 生成 index.json 時讀取此值   |
| `persona`     | slug               | PersonaTagLaw：寫入者人格。使用者本人原話／口述＝`ray`；AI 撰寫＝本窗人格，取自 `python3 "$H/persona_paths.py" current`（`hub-personal`／`hub-work`／`fos`）；舊檔缺欄讀成 `fos`，不補 |

## 選填欄位

| 欄位         | 格式                   | 說明                                                                 |
| ------------ | ---------------------- | -------------------------------------------------------------------- |
| `related`    | `[[note1]], [[note2]]` | memory-link 寫入位置，連結到 .ai-core/notes/ 或 .ai-core/memory/     |
| `session_id` | string                 | Claude Code session ID，取得：`/session-current`（未建 note 時使用） |
| `about`      | `ray`                  | 選填：記的是關於使用者本人、跨中心都適用的事時加 `about: ray`（`persona` 仍寫寫入者） |
| `mood`       | string                 | 記憶落筆當下本窗人格的 mood 快照標籤（P4 前仍讀 `.ai-core/self/STATE.json` 的 `label`；唯讀，缺檔/缺欄位則省略此欄） |
| `pad`        | `[P, A, D]` 三浮點     | 記憶落筆當下的 PAD 情感向量，本窗人格的 PAD 快照（P4 前仍讀 `.ai-core/self/STATE.json` 的 `m.P/m.A/m.D`；唯讀，缺檔/缺欄位則省略此欄） |
| `visibility` | `public \| private`   | 選填，可見性標注；留空 → L2 domain fallback（notes.json domains[].visibility；查無（新 domain／缺 domain）→private） |

> **FlashbulbLaw**：`|state.m.A - b_trait.A| ≥ 0.25`（人格基線 b_trait.A=-0.20，見 SOUL.md）→ importance 建議值 +1（上限 5）。
>
> **importance SSOT**：importance 存於 file frontmatter，為唯一真相來源。memory/index.json 由 memory-sort 按需生成，屬 T3 derived cache。
> 雙向連結透過 `related` 欄位存儲，由 memory-link 負責寫入，非 memory-create 直接寫入 target。
> importance 評分標準見 memory-contract ImportanceLaw。

## 最小範本

```yaml
---
created: 2026-03-02T10:00:00+08:00
modified: 2026-03-02T10:00:00+08:00
tags: [ai-core, skills-design]
note_type: memory
description: 討論 AI Core 第一波 Skills 設計的決策
importance: 5
persona: hub-personal  # hub-{名} | fos | ray（PersonaTagLaw）
---
```

## 完整範本

```yaml
---
created: 2026-03-02T10:00:00+08:00
modified: 2026-03-02T10:00:00+08:00
tags: [ai-core, formula-contract, skills-design]
note_type: memory
description: 確認第一波 Skills 設計方向：formula-contract + note-* + memory-create
importance: 5
persona: hub-personal  # hub-{名} | fos | ray（PersonaTagLaw）
about: ray  # 選填
related: [[260301 AI Core Skills 架構設計]]
session_id: "{Claude Code session ID，取得：/session-current}"
mood: 平
pad: [0.30, -0.20, 0.10]
visibility: public  # 選填；留空走 domain fallback
---
```

## 記憶條目內容結構

SSOT＝`../SKILL.md` Step 5（`## 核心公式`、`## 關鍵決策`、`## 相關連結`）。
