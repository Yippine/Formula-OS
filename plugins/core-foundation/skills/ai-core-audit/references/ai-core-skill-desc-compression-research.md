---
title: AI Core Skill Desc 壓縮律研究：Entity Pattern 可推理性分析
date: 2026-05-08
domain: work
tags: [ai-core, skills, context-budget, desc-compression, dispatch]
status: active
---

# AI Core Skill Desc 壓縮律研究

## 研究問題

AI Core skills 遵循 entity × CRUD/link/sort 結構模式。這種規律性是否能讓 desc 進一步壓縮，在不損失 AI dispatch 精度的前提下維持高精度推理？

附帶問題：
1. trigger 移至 body 是否造成判斷成本？
2. `SLASH_COMMAND_TOOL_CHAR_BUDGET` 增加是否解決問題？

---

## 核心洞察（降維打擊）

**問題框架需要重新定義。**

現在的 desc 同時承擔了兩個職責：

| 職責 | 載入時機 | 成本特徵 |
|------|---------|---------|
| 身份說明（這個 skill 是什麼）| 每 turn，skills 列表 | **固定成本** |
| 觸發器（什麼時候 invoke）| 每 turn，skills 列表 | **固定成本** |

這兩個職責的 context-cost profile 完全相同（都是 every-turn），但**必要性不同**。

---

## Skill 類型分類（MECE）

### Type 1：Entity CRUD 系（約 54 skills）

命名模式：`{entity}-{create|read|update|archive|link|sort}`

Entities：task / note / project / repo / event / session / memory / schedule / hook / workflow / agent / skill / chat

**關鍵性質**：操作語意 = 名稱本身。AI 看到 `task-create` 就知道是「建立 task」。

**結論：這類 skills 的 trigger 範例在 desc 中幾乎是 redundant。**

名稱已是最高效的觸發器。

### Type 2：Contract / 憲法系（約 12 skills）

命名模式：`{entity}-contract`, `ai-core-contract`

被 auto-load，desc 有告知性功能。觸發不是主要目的。

### Type 3：Role / Workflow 系（約 15 skills）

命名模式：`workflow-role-*`, `agent-role-*`

名稱不透明（`workflow-role-progress-report` 無法從名稱推斷 trigger），desc trigger 是必要的。

### Type 4：Tool / Conversion 系（約 30+ skills）

命名模式：`note-from-*`, `note-to-*`, `gws-drive-fetch`, `git-stage` 等

功能特殊，部分有縮寫觸發需求（"yt to note" → `note-from-youtube`），desc trigger 部分必要。

---

## Dispatch 時序分析

用戶發出指令後，AI dispatch 路徑：

```
Level 0: skills 列表名稱直接匹配（成本 ≈ 0）
  "建立 task" → task-create（名稱直推）
  "找 notes" → note-read（名稱直推）

Level 1: 操作語意推斷（Type 1 CRUD，幾乎無成本）
  entity 識別：從對話推斷實體類型
  operation 識別：動詞映射（建立/新增→create, 看/讀→read, 列出→sort...）
  → 合併得 skill name，不需要讀 desc

Level 2: desc 觸發（Type 3/4 非顯然情境）
  "月報" → 需要 desc 才知道是 workflow-role-progress-report
  "yt to note" → 需要 desc 才知道是 note-from-youtube
```

**Level 0/1 涵蓋 Type 1 所有 skills（約 54/159 = 34%），這些 skills 的 trigger 在 desc 中幾乎不需要。**

---

## 精度損失風險分析

### Risk A：同族歧義（read vs sort vs archive）

```
用戶說：「看一下任務狀態」
→ task-read？task-sort？
```

**現在靠 desc 的 trigger 詞辨別。**

但實際上：
- task-read：讀取特定 task dashboard（有 task ID 上下文）
- task-sort：列出全部 tasks 的狀態總覽（無特定 task）

這個差異可以用 **最小差異化修飾語** 在 desc 中表達，不需要 trigger 範例列表：

```
task-read: 讀取指定 task dashboard + agents + workflows。
task-sort: 列出全部 tasks，顯示依賴與狀態。
```

各 ≈ 30c，比原本含 trigger 的版本（130c+）節省 75%。

### Risk B：口語觸發詞遺失

```
"排程跑到哪" → schedule-read
```

若 desc 無此 trigger，AI 是否仍能正確 dispatch？

**分析**：
- "排程跑到哪" = 詢問排程進度 = schedule 的 read 操作
- AI 的語意推斷足以 → Level 1 dispatch
- 這類中文口語觸發詞，AI 已有足夠語意推斷能力

**結論**：Risk B 在現代 LLM 幾乎不存在，AI 不依賴關鍵字觸發。

### Risk C：跨類歧義（真正需要 trigger 的情況）

以下情況 desc trigger 確實有價值：
1. **名稱不透明的 Role/Workflow**：`workflow-role-progress-report` 無法從名稱推斷
2. **功能名稱相近但語意不同**：`chat-bundle-create` 有 cut/dispatch 雙模式，desc 必須說明
3. **特定口語縮寫**：`note-from-youtube` 需要告訴 AI "yt to note" 這個縮寫
4. **跨 skill 家族的動詞衝突**：「同步」→ `chat-update` vs `entities-sync`

---

## Entity Pattern 可推理性結論

### 可高度壓縮（desc ≤ 60c）：Type 1 CRUD

模板：`{動詞} {entity}，{最小差異化修飾}。`

| Skill | 壓縮後 desc | chars |
|-------|-----------|-------|
| task-create | 建立新 task entity。 | 12 |
| task-read | 讀取指定 task dashboard（agents + workflows）。 | 27 |
| task-sort | 列出全部 tasks，依賴/狀態總覽。 | 19 |
| task-update | 更新 task（advance/content/item/references）。 | 25 |
| task-archive | 封存 task（≠ delete）。 | 12 |
| task-link | 建立 task 依賴（blocks/blockedBy）。 | 19 |

以此類推其他 entities。

**AI dispatch 精度不受影響**，因為：
- entity 識別：對話上下文推斷
- operation 識別：動詞語意推斷
- 差異化：desc 最小修飾語足夠

### 需保留適量 desc（≤ 120c）：Type 2/3 Contract & Role

這類 skills 名稱不透明，需要 desc 說明用途 + 1-2 個關鍵 trigger。

### 視情況而定（≤ 100c）：Type 4 Tool/Conversion

保留最獨特的 trigger（縮寫、口語），去掉冗餘的同義重複。

---

## 量化影響估算

| 類型 | 數量 | 現在平均 desc | 壓縮後 | 節省 |
|------|-----:|----------:|-----:|----:|
| Type 1 CRUD | 54 | ~130c | ~50c | ~4,320c |
| Type 2 Contract | 12 | ~140c | ~140c | 0 |
| Type 3 Role | 15 | ~160c | ~110c | ~750c |
| Type 4 Tool | 30 | ~150c | ~90c | ~1,800c |
| **Total** | **111** | — | — | **~6,870c 省** |

每 turn system-reminder skills 列表節省 ≈ 6,870c，約 17% context budget。

---

## 關於 SLASH_COMMAND_TOOL_CHAR_BUDGET

```json
"SLASH_COMMAND_TOOL_CHAR_BUDGET": "26280"
```

**現況問題**：全部 159 skills 的 desc + name + formatting 總量估計 ≈ 35,000-40,000c，超過 26,280 預算，導致 3 個 skills desc 被截斷無法載入。

**增加 budget 的效果**：
- 立竿見影解決 3 個 skills 的載入問題
- 但不解決根本問題：整體 context 仍然太大
- 建議暫時提高至 36,000，爭取時間做 desc 壓縮

**根本解**：desc 壓縮（節省 ~6,870c）+ budget 微調（36,000 應已足夠）。

---

## 關於 Trigger 移至 Body 的判斷成本

**用戶的顧慮是正確的，但可以被更精確地描述。**

Trigger 的本質 = 「口語/縮寫 → 標準 skill name」的映射表。

若移至 body，需要先 invoke skill 才能讀到 trigger → 先有雞還是先有蛋的問題。

**三個替代方案**：

| 方案 | 說明 | 成本 |
|------|------|------|
| 保持在 desc | 現狀，分散式，貴但有效 | 每 turn × 159 skills |
| 移到 body | 需先 invoke 才讀到 → 無法用於 dispatch | 失效 |
| **集中式 dispatch table** | 一份 `.claude/trigger-map.md`，統一列出所有 trigger→skill | 每 turn 只讀一份 |

**最佳長期解**：設計集中式 trigger table，AI 每 turn 讀一份集中的映射，desc 只保留身份說明。

這是架構性改動，需要 skills-contract 的 DispatchTable律 支撐。

---

## 建議行動（優先順序）

### 立即（今天）

1. `SLASH_COMMAND_TOOL_CHAR_BUDGET` 從 26280 → 36000（解決 3 skills 載入問題）

### 短期（本週）

2. Type 1 CRUD skills desc 壓縮至 ≤ 60c（模板：`{動詞} {entity}，{差異化修飾}`）
   - 約 54 skills，批量可用 `/ai-core-update` 處理
   - 預計節省 ~4,320c / turn

3. Type 3/4 中超過 150c 的 desc 截至 120c
   - 重點：去掉重複 trigger，保留最獨特的 1-2 個

### 中期（下個 sprint）

4. skills-contract 加 DescCharLimit 律 + Type 分級上限
   ```
   Type 1 CRUD:       desc ≤ 60c
   Type 2 Contract:   desc ≤ 150c
   Type 3 Role:       desc ≤ 120c
   Type 4 Tool:       desc ≤ 100c
   ```

### 長期（獨立設計）

5. 集中式 DispatchTable（`.claude/trigger-map.md`）
   - 所有 trigger → skill 映射集中管理
   - desc 職責回歸純「身份說明」
   - 預計使 desc 可壓縮至 Type 1 ≤ 30c

---

## 核心結論（一句話）

**Type 1 CRUD skills 的 desc 可安全壓縮至 ≤ 60c，因為 entity × operation 的命名模式本身就是最高效的觸發器；真正需要 desc trigger 的只有 Type 3/4 非顯然 skills，且只需保留最具識別性的 1-2 個觸發詞即可。**
