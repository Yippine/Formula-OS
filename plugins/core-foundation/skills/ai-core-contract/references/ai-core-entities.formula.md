---
title: AI Core — 實體全景（Entity Panorama）
source_skill: ai-core-contract
source_section: "Section 2"
created: 2026-04-07
trigger: 判斷「建什麼實體」時按需載入
---

# AI Core 實體全景

$$\text{AI Core} = \bigcup_{e \in \text{Entities}} \text{notes}_e \quad \text{（差異在「它能做什麼」，結構都是 frontmatter + formula body）}$$

## 基礎實體總表

> 後來新增的實體（audio、image、video、info、ledger、persona、hub、monitor）不在下表，定義見各自的 `*-contract` 或 `{實體}-create`；判定實體看 `skills-contract`〈實體判定律〉。

| 實體         | 本質（特化方向）                    | 目錄                              | 入口檔                                       | Contract                | Layer |
| ------------ | ----------------------------------- | --------------------------------- | -------------------------------------------- | ----------------------- | ----- |
| **notes**    | 被記錄的知識                        | `.ai-core/notes/{domain}/`        | `*.md`                                       | —                       | 1     |
| **memory**   | 被記憶（跨對話保留）                | `.ai-core/memory/`                | `{yyMMdd}/{hhmmss}-{topic}.md`（importance in frontmatter） | `memory-contract` ✅    | 1     |
| **session**  | 對話持久化記錄（filesystem-based）  | `.ai-core/sessions/{session-id}/` | `SESSION.md`                                 | `sessions-contract` ✅  | 1     |
| **repo**     | 他人開源調研（Ownership = 他人）    | `.ai-core/repos/{slug}/`          | `REPO.md`                                    | `repos-contract` ✅     | 1     |
| **task**     | 被深度執行（需 agent 協作）         | `.ai-core/tasks/{name}/`          | `TASK.md`                                    | `tasks-contract` ✅     | 2     |
| **project**  | 己方主導構想/實作（Ownership = 我） | `.ai-core/projects/{slug}/`       | `PROJECT.md`                                 | `projects-contract` ✅  | 2     |
| **schedule** | 機器到點自己跑（OS 排程登記簿）    | `.ai-core/schedule/`              | `{slug}.md`                                  | `schedule-contract` ✅ | 2     |
| **event** | 時間錨定事件（datetime）            | `.ai-core/events/`                | `{yyMMdd}/{hhmmss}-{topic}.md`               | `events-contract` ✅    | 1     |
| **chat**     | Google Chat 訊息同步（Pool + View） | `.ai-core/chat/`                  | `spaces/{spaceId}--{name}/messages.jsonl`    | `chats-contract` ✅     | 1     |
| **plugin**   | 己方封裝發布（Ownership = 我）      | `.ai-core/plugins/{slug}/`        | `PLUGIN.md`                                  | `plugins-contract` ✅   | 2     |

## WorkItem 判決公式

$$
\text{WorkItem 判決}: \begin{cases}
\text{深度執行 + 交付物} & \to \text{task} \\
\text{時序清單 + 推進節奏} & \to \text{parent task（TASKLIST items；item 可升格子 task）} \\
\text{己方主導 + 長期管理} & \to \text{project} \\
\text{他方開源 + 調研評估} & \to \text{repo} \\
\text{有具體 datetime} & \to \text{event（events-contract）} \\
\text{對話持久化記錄} & \to \text{session（sessions-contract）} \\
\text{任務的一個步驟} & \to \text{task 的 increment（非頂層實體）}
\end{cases}
$$

## ContractTierLaw

$$
\text{ContractTierLaw} = \begin{cases}
\text{Constitutional（M1-M5，固定 5）} & \to \delta \text{ 傳播所有 subagent，隨 M 層變動需同步 ai-core.md} \\
\text{Entity（實體，動態增長）} & \to \text{按需 auto-loaded，登記於 ai-core-contract，不入 δ}
\end{cases}
$$

---

## EntityDisplayLaw（實體顯示雙軌律）

$$\text{EntityDisplayLaw}: \forall e \in \text{Entity},\; e.\text{frontmatter} \supseteq \{identifier,\; title\}$$

$$\text{Identifier} = \text{kebab-case 英文（機器識別，SSOT）},\quad \text{Title} = \text{中文顯示名（人讀）}$$

$$\text{Fallback 律}: \text{UI / sort output} = \begin{cases} title & title \neq \text{""} \\ identifier & title = \text{""} \end{cases}$$

| 實體 | Identifier 欄位 | Title 欄位 | 必填？ | Fallback |
|------|----------------|------------|:------:|---------|
| task | `task_name` | `title` | **必填** | task_name |
| event | 路徑 hhmmss-topic | `title` | **必填** | — |
| project | `slug` | `title` | **必填** | slug |
| repo | `slug` | `title` | **必填** | slug |

> **設計律**：identifier 是機器 SSOT（目錄名、連結 key）；title 是人讀顯示層（sort 輸出、web UI 卡片）。
> 所有實體 title 均為必填，確保 web UI 卡片可讀性；空字串時 fallback 為 identifier（作為降級保護，非預期常態）。
