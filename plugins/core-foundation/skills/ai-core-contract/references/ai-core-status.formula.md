---
title: AI Core — 實體 Status 參考對照表（Status Reference）
source_skill: ai-core-contract
source_section: "Section 二（實體全景）"
created: 2026-04-07
modified: 2026-04-07
trigger: 判斷任何實體 status 枚舉值、初始值、語意差異時按需載入
---

# AI Core 實體 Status 參考對照表

$$\text{StatusRef} = \forall e \in \text{Entities}: e.status \in \text{EnumSet}(e),\quad \text{BehavioralSSoT} = \text{各 entity-contract（行為律留在原 contract）}$$

> **本文件職責**：跨實體 status 全景參考（Reference Table），供快速查閱枚舉值與語意差異。
> **各實體 LifecycleLaw**（status 轉換規則、前置條件、寫入義務）仍以各自 entity-contract 為 SSOT。本文件不重複定義行為律。

---

## 完整 Status 對照表

| 實體 | Status 枚舉值 | 初始值 | 說明 | BehavioralSSoT |
|------|--------------|--------|------|----------------|
| **task** | `pending → in_progress → completed → archived` | `pending` | `pending` = blocked_by 阻擋或未開始 | `tasks-contract` |
| **task.increment** (TASKLIST items) | `pending → in_progress → completed` | `pending` | 無 `archived`（非頂層主體，不獨立封存） | `tasks-contract` |
| **agent** | `in_progress → completed \| failed → archived` | `in_progress` | 無 `pending`：建立即執行（agent-create 即啟動） | `agents-contract` |
| **workflow** | `pending → active → completed → archived` | `pending` | 無 `in_progress`：workflow 是結構體（用 `active`，非 agent 驅動） | `workflows-contract` |
| **session** | `active → archived` | `active` | 無 `pending`：建立即 active（類比 agent） | `sessions-contract` |
| **project** | `idea → planning → active → shipped → archived` | `idea` | 領域特定生命週期（進度語意，非工作管理語意） | `projects-contract` |
| **repo** | `assess → trial → adopt → hold → archived` | `assess` | ThoughtWorks Technology Radar 語意 | `repos-contract` |
| **schedule** | `active ⇄ paused → archived` | `active` | 登記簿條目；封存只動登記、不動 OS | `schedule-contract` |
| **event** | `planned → ongoing → done → cancelled` | `planned` | 無 `archived`：由 `events/index.json`（T3）管理歸檔 | `events-contract` |
| **memory** | （無 status 欄位） | — | 跨對話持久記憶，無生命週期概念，不需 status | `memory-contract` |

---

## 語意差異公式

$$\text{active} \neq in\_progress: \begin{cases}
in\_progress & \text{「正在被 agent 主動驅動」} \quad \text{（task, task.increment, agent）} \\
active & \text{「此實體/時期正在運作中」（被動時間流淌，非 agent 驅動）} \quad \text{（workflow, session）}
\end{cases}$$

$$\text{pending 有無判據}: \begin{cases}
\text{有 pending} & \text{建立後可等待（task: blocked\_by；workflow: 規劃後延後；task.increment: 推進前）} \\
\text{無 pending} & \text{建立即啟動（agent: 立即執行；session: 立即 active）}
\end{cases}$$

$$\text{failed 有無判據}: \begin{cases}
\text{有 failed} & \text{agent：Claude SDK runtime 可能異常中止（外部力量無法控制）} \\
\text{無 failed} & \text{其他實體：由使用者或流程控制完成與否，失敗由人工回收}
\end{cases}$$

$$\text{archived 有無判據}: \begin{cases}
\text{頂層主體（有 archived）} & \text{task, agent, workflow, session, project, repo} \\
\text{非頂層主體（無 archived）} & \text{task.increment（隸屬父實體，不獨立封存）} \\
\text{特殊（無 archived）} & \text{event（index.json 管理）; memory（無生命週期）}
\end{cases}$$

---

## 分類公式

$$\text{WorkManagement} = \{task,\; task.increment,\; agent,\; workflow\}$$

$$\text{DomainSpecific} = \{project,\; repo,\; event\} \quad \text{（領域特定語意，不共享 WorkManagement 枚舉值）}$$

$$\text{MinimalLifecycle} = \{session\} \quad \text{（最簡：active → archived）}$$

$$\text{NoStatus} = \{memory\} \quad \text{（跨對話持久記憶，無生命週期概念）}$$

---

## 新增 entity-contract 設計律

$$\text{NewEntityContract}: \begin{cases}
\text{WorkManagement 型} & \to \text{從 WorkManagement 枚舉值選取子集，不自創新值（除非有充分語意理由）} \\
\text{DomainSpecific 型} & \to \text{可使用領域術語（如 Radar、lifecycle stages）並在 contract 說明理由} \\
\text{status 語意差異} & \to \text{若使用 active/in\_progress 須確認符合本文件語意定義} \\
\text{LifecycleLaw 格式} & \to \text{在各自 entity-contract 定義，並可加 → 參照本文件} \quad \text{（cross-reference 非強制）}
\end{cases}$$
