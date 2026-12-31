---
created: 2026-04-11T00:00:00+08:00
modified: 2026-04-11T00:00:00+08:00
tags: [ai-core, hooks, mece, obligation-audit, enforcement]
source_system: ai-generated
note_type: permanent
title: "AI Core Hooks Obligation MECE Audit"
task: 260101-demo-1ae0e4
item: 1
---

# AI Core Hooks 義務操作 MECE 清單

$$\text{ObligationMECE} = \text{Scan}(\forall\;\text{skill SKILL.md}) \to \text{Classify}(T_{1..5}) \to \text{GapTag}(SD \mid EG) \to \text{PriorityRank}$$

---

## 一、義務類型分類（T1–T5）

$$\begin{cases}
T1\text{-FileWrite} & \text{Write 新檔或覆寫既有檔} \\
T2\text{-FmUpdate} & \text{更新既有檔案 frontmatter 欄位（FmUpdate）} \\
T3\text{-Index} & \text{更新 JSON 索引檔（SESSIONLIST / TASKLIST / SCHEDULELIST 等）} \\
T4\text{-Log} & \text{append to *.log（執行軌跡記錄）} \\
T5\text{-Status} & \text{StatusWriteObligation：agent-update(status: completed | failed)}
\end{cases}$$

---

## 二、義務清單（27 條，MECE）

| # | Skill | 義務操作 | 類型 | Gap 分類 | 風險 |
|---|-------|---------|------|---------|------|
| O1 | session-update AddTurn | Write `turns/{n}-user.md` | T1 | EG | Low |
| O2 | session-update AddTurn | Write `turns/{n}-ai.md` | T1 | **EG** | **High** |
| O3 | session-update AddTurn | FmUpdate SESSION.md (turn_count+1, modified) | T2 | **EG** | **High** |
| O4 | session-update AddTurn | Update SESSIONLIST.json (append turn entry) | T3 | **EG** | **High** |
| O5 | session-create | Write SESSION.md | T1 | EG | Low |
| O6 | session-create | Write SESSIONLIST.json | T3 | EG | Low |
| O7 | session-create | ChildrenWriteback: FmUpdate parent/SESSION.md (children+=, modified) | T2 | EG | Med |
| O8 | agent-create | Write agents/{role}.md | T1 | EG | Low |
| O9 | agent-create | Write agents/{role}.log | T4 | EG | Low |
| O10 | agent-create → RoleExecution | agent-update(status: completed\|failed) | T5 | **SD+EG** | **High** |
| O11 | agent-update | FmUpdate agents/{name}.md (modified, status) | T2 | EG | Low |
| O12 | agent-update | Log append agents/{name}.log | T4 | EG | Low |
| O13 | workflow-create | Write workflows/{name}.md | T1 | EG | Low |
| O14 | workflow-create | Write workflows/{name}.log | T4 | EG | Low |
| O15 | workflow-update | FmUpdate workflows/{name}.md (modified, status) | T2 | EG | Low |
| O16 | workflow-update | Log append workflows/{name}.log | T4 | EG | Low |
| O17 | task-create | Write TASK.md | T1 | EG | Low |
| O18 | task-create | Write TASKLIST.json | T3 | EG | Low |
| O19 | task-update advance | TASKLIST.json (current_index++, modified, status) | T3 | EG | Med |
| O20 | task-update content | FmUpdate TASK.md (modified) | T2 | EG | Low |
| O21 | task-update references | Write references/{slug}.formula.md + FmUpdate TASK.md (references[]) | T1+T2 | EG | Med |
| O22 | note-create | Write note.md（PathResolve caller-path 或 domain/references/） | T1 | EG | Low |
| O23 | note-update | MergeWrite (frontmatter.modified + content) | T1 | EG | Low |
| O24 | memory-create | Write .ai-core/memory/{yyMMdd}/{topic}.md | T1 | EG | Low |
| O25 | event-create | Write event.md | T1 | EG | Low |
| O26 | schedule-create | Write SCHEDULELIST.json + SCHEDULE.md | T1+T3 | EG | Low |
| O27 | session-link | BiLink: FmUpdate both endpoints related[] + source.modified | T2 | EG | Med |

**分布統計：**

$$T1\text{-FileWrite}: 14\text{ 條} \quad T2\text{-FmUpdate}: 7\text{ 條} \quad T3\text{-Index}: 5\text{ 條} \quad T4\text{-Log}: 4\text{ 條} \quad T5\text{-Status}: 1\text{ 條}$$

$$\text{EG-High}: \{O2, O3, O4, O10\} \quad \text{EG-Med}: \{O7, O19, O21, O27\} \quad \text{EG-Low}: \text{其餘 19 條}$$

---

## 三、Skill Design Gaps（SD：應然定義不完整，優先修 skill）

$$SD1: \text{session-update SessionResolve}$$

$$\text{缺陷}: \text{無 session-current} \to \text{session-find 自動鏈（P2：context compression 後 session ID 不匹配）}$$

$$\text{影響}: \text{context 壓縮後 session-update 無法定位正確 AI Core session} \to \text{寫入錯誤 session 或失敗}$$

$$\text{修補}: \texttt{skill-update(session-update):}\;\text{SessionResolve 加入 session-find fallback + 使用者確認 + FmUpdate(claude\_session\_id)}$$

$$SD2: \text{session-update AddTurn 無 completion\_gate}$$

$$\text{缺陷}: O1\text{–}O4 \text{ 4 個原子操作無 transaction 語義，部分完成無法自偵測}$$

$$\text{影響}: \text{AI 輸出確認文字，實際寫入僅完成 O1（user.md），O2–O4 遺漏 → session 狀態不一致}$$

$$\text{修補}: \text{AddTurn 後加 verification sub-step（Read \{n\}-ai.md 確認存在；失敗 → retry）}$$

$$SD3: \text{agent-create StatusWriteObligation（O10）無外部可驗證觸發機制}$$

$$\text{缺陷}: \text{「MUST agent-update(status)」聲明在 SKILL.md，但無任何機械機制確認此呼叫發生}$$

$$\text{影響}: \text{agent.status 停留 in\_progress → workflow PhaseReady Gate 誤判執行中}$$

$$\text{修補}: \text{hooks 作為第二道防線；SD2 修補後 completion\_gate 可覆蓋部分場景}$$

---

## 四、Gap 邊界原則（判準）

$$\text{skill-design-gap}: \text{義務在 skill DSL 中定義不完整（缺步驟 / 缺分支 / 缺驗證邏輯）}$$

$$\text{enforcement-gap}: \text{義務定義完整，但執行僅依賴 LLM instruction-following，無硬性驗證}$$

$$\text{混合型（O10）}: \text{先修 skill（根本），再補 hook（輔助）；禁止用 hook 代替 skill 設計缺陷修補}$$

---

## 五、Hooks 設計輸入

$$\text{EG-High 群}（O2+O3+O4+O10）= \text{hooks 最優先保護目標}$$

$$\text{最小充分設計方向}: \begin{cases}
\text{Stop hook} & \to \text{session AddTurn 完成後驗證 O2–O4（.ai-core 寫入一致性）} \\
\text{PostToolUse hook} & \to \text{agent-update 寫入後確認 O10 status 已更新} \\
\text{不設 hook for EG-Low} & \to \text{SESE 原則：過度設計成本 > 收益}
\end{cases}$$

$$\text{P2 殘餘邊界}: \text{session-find 仍失敗（極端壓縮）} \to \text{降級：使用者確認，非強制覆蓋}$$

---

## 六、MECE 完整性驗證

$$\text{5 類型}\times\text{9 entity 域（session/agent/workflow/task/note/memory/event/schedule/skill）}；\;\text{27 條唯一}（\text{O10 跨 SD+EG 仍計一條}）；\;\text{skill-create 的 relation hint 義務屬 EG-Low}$$
