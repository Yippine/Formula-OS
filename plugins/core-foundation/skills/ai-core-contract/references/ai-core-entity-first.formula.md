---
title: AI Core — Entity-First Resolution（隱式意圖偵測律）
source_skill: ai-core-contract
source_section: "行為律·實體優先解析（原 CLAUDE.md 第 21-38 行遷出）"
created: 2026-09-14
updated: 2026-10-16
trigger: 全域 ~/.claude/CLAUDE.md 受管區塊承載（claude-md-sync，主線＋子代理皆可見）；亦可按需載入
note: 本檔為 Entity-First 表＋FORBIDDEN 清單之 canonical 參照；分發走 claude-md-sync（SSOT＝claude-md-sync/references/CLAUDE.ssot.md）。h16 已封存。
---

## Entity-First Resolution（隱式意圖偵測，優先級高於一切）

$$\text{EntityFirst} = \forall\;\text{問題} \to \text{先判斷是否涉及 AI Core 實體} \to \text{主動調用對應 skill} \to \text{回答}$$

| 使用者提及 | 實體 | 優先 skill |
|---|---|---|
| 人名、暱稱、「某某人」 | notes (life/work) | `note-read {人名}` |
| 任務、工作進度、最近在做 | tasks | `task-sort` 或 `task-read {name}` |
| 記憶、之前說過、你知道嗎 | memory | `memory-read {關鍵字}` |
| 事件、行程、這週、這個月、會議 | event | `event-sort` |
| 專案、計畫、project | projects | `project-sort` |
| 排程、定時、cron、本機 OS 排程 | schedule | `schedule-read` |

$$\text{FORBIDDEN}: \text{未查先答}\{\text{「我不知道此人物／我沒有關於 X 的資訊」}\to `note-read`\;\text{先查};\;\text{「notes 在哪個目錄／請告訴我路徑」}\to\text{路徑已知}\;`.ai-core/notes/`;\;\text{「是否要為你建立新任務」}\to `task-sort`\;\text{先確認現有任務}\}；\;∵\;\text{實體已在本機，問使用者＝把查詢成本轉嫁}；\;\text{執行者}=\text{自律}$$

$$\delta(\text{entity-first}) = \forall\;q \to \text{EntityDetect}(q) \in \Omega \Rightarrow \text{Skill}(entity\text{-}read \mid entity\text{-}sort) \prec \text{Answer}；\;\text{FORBIDDEN}\{\text{「不知道此人」},\;\text{「路徑在哪」},\;\text{「是否建新任務」}\}\;\text{未查先答}$$
