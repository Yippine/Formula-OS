---
title: "Trigger Map 全面遷移策略調研"
domain: work
tags: [ai-core, skills, trigger-map, desc-compression]
status: published
note_type: permanent
source_system: ai-generated
created: 2026-05-10
modified: 2026-05-10
---

# Trigger Map 全面遷移策略調研

## 背景

v66 完成 chat-* 四個 skills 的 trigger 遷移（desc 清空 → trigger-map.md 新增 Chat CRUD 區塊）。待決策：其餘約 19 個 skills 是否全面遷移，以及該遷移是否破壞平衡。

---

## 結論

- **Q1** **chat-* 遷移不破壞平衡**：trigger-map.md 按需讀取、不在 system-reminder auto-load 路徑；CLAUDE.md 已引用它；「Chat CRUD（特殊 Type 2）」區塊 dispatch 路徑清晰，chat-* 仍可被 AI dispatch。
- **Q2** **其餘 19 個全部遷移，且安全**。
- **Q3** **trigger-map 不宜過大，仍有效但未觸上限**：現狀（v66）~60 行，遷移 19 個後 ~90 行，安全閾值 150–200 行（餘裕 > 60 行）。真正風險是它被誤放進 auto-load，目前未發生。

---

## 核心分析

### 成本結構

| 位置 | 觸發成本 | 每 turn 消耗 |
|------|---------|------------|
| skill desc 中的 trigger 句 | 40–80 chars/skill | 固定，每 turn |
| trigger-map.md 中的 trigger 行 | 3 chars/entry | 按需讀，不 auto-load |

把 trigger 從 desc 移到 trigger-map，每 turn 節省固定成本。

### Trigger 所有權分類

| Type | 說明 | Trigger 放哪 |
|------|------|------------|
| Type 1 CRUD（54 skills） | 命名即語意（note-create, task-read…） | 兩邊都不需要 |
| Type 2 Special（chat-*, session-* 等） | 名稱不透明，使用者不一定知道叫 chat-read | trigger-map |
| Type 3 非顯然（device-setup, text-punctuate…） | 最需要 trigger-map，desc trigger 最冗餘 | trigger-map |
| Type 4 Background Roles | auto-loaded，使用者不 dispatch | 兩邊都不需要 |

### 19 個待遷移 skills

| 群組 | Skills | 建議 trigger-map 區塊 |
|------|--------|----------------------|
| Audit 三件組 | skill-audit, agent-audit, workflow-audit | Audit & Meta |
| 執行入口 | task-run | Audit & Meta |
| Session | session-current, session-find | 現有 Tools/Special |
| Repo 操作 | repo-code-fetch, project-code-link | 現有 Tools/Special |
| JSON 匯出 | project-to-json, repo-to-json | 現有 Tools/Special |
| GWS/Dev 工具 | device-setup, gh-repo-create, gitignore-sync, git-stage, skills-sync | GWS / Dev Tools（新區塊） |
| 雜項 | text-punctuate, hook-audit, web-feature-create, report-weekly | 部分已在 trigger-map |

備註：hook-audit, web-feature-create, report-weekly 已在 trigger-map，只需清除 desc trigger 句。

---

## 建議行動

對應 TASK.md Increment：

| Increment | 內容 | 狀態 |
|-----------|------|------|
| I0 | Type 1 CRUD desc 壓縮（≤60c） | pending |
| I1 | 清除 19 個 skills desc trigger + 補入 trigger-map | 下一步 |
| I2 | skills-contract DescCharLimit 律固化 | pending |
| I3 | 四個守衛 skills 更新 | pending |

I1 執行建議：
1. trigger-map.md 新增「Audit & Meta」與「GWS / Dev Tools」兩個區塊
2. 批量更新 19 個 SKILL.md，移除 desc 中的 Trigger 句
3. 確認 report-weekly / hook-audit / web-feature-create 三個已在 trigger-map 的 skills 也一併清除 desc
