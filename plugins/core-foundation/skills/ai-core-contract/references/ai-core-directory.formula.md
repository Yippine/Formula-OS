---
title: AI Core — 目錄架構（Directory Architecture）
source_skill: ai-core-contract
source_section: "Section 6"
created: 2026-04-07
trigger: 導航/建目錄結構時按需載入
---

# AI Core 目錄架構

## 三大根公式

$$\text{AI Core 目錄} = \underbrace{\text{docs/}}_{\text{專案文件（靜態）}} + \underbrace{\texttt{.claude/skills/}}_{\text{原子化 Skills}} + \underbrace{\texttt{.ai-core/}}_{\text{知識・記憶・任務・排程・專案・調研}}$$

## 完整 Directory Tree

```
.claude/skills/
├── [Layer 0] *-contract/               ← M1–M5 + entity contracts (12 個)
│   ├── ai-core-contract/
│   │   ├── SKILL.md
│   │   └── references/                 ← 按需載入的詳細定義
│   ├── thought-sphere-contract/
│   ├── formula-contract/
│   ├── skills-contract/
│   ├── agents-contract/
│   ├── workflows-contract/
│   ├── memory-contract/
│   ├── sessions-contract/
│   ├── tasks-contract/
│   ├── projects-contract/
│   ├── repos-contract/
│   ├── schedule-contract/
│   └── events-contract/
├── [Layer 1] note-*/memory-*/repo-*/event-*/session-*/   ← 知識・記憶・調研 (30 個)
├── [Layer 2] task-*/project-*/                        ← 任務・排程・專案 (19 個)
├── [Layer 3] agent-*/workflow-*/                        ← 代理・協作 (12 個)
├── [Layer 4] skill-*/                                   ← 元管理 (3 個現有 + 4 個待建)
└── [Layer 5] note-to/from-*/, agent-role-*/, tools/    ← 格式轉換・角色・工具 (34 個)

.ai-core/
├── notes/{channel}/references/          ← 知識庫（*.md, *.formula.md...）
├── images/{domain}/{references,resources}/  ← 圖（主檔 md＋原檔；EntityLayoutLaw）
├── videos/{channel}/{references,resources}/  ← 影（主檔＝原 VIDEO.md；影音二進位不進 git）
├── audio/{domain}/{references,resources}/   ← 音（有內容才建；影音二進位不進 git）
├── memory/{yyMMdd}/                    ← 運作記憶（importance in frontmatter）
├── tasks/{name}/
│   ├── TASK.md
│   ├── TASKLIST.json
│   ├── agents/                         ← {name}.md + {name}.log
│   ├── workflows/                      ← {name}.md + {name}.log
│   └── references/                     ← 任務執行參考文件
├── projects/{slug}/PROJECT.md          ← 己方專案
├── repos/{slug}/REPO.md                ← 開源調研
├── sessions/{session-id}/SESSION.md    ← 對話持久化
├── schedule/{slug}.md                  ← 本機 OS 排程登記簿（扁平一檔一筆）
└── events/{yyMMdd}/                    ← 時間錨定事件
```

> 圖文影音四實體（notes／images／videos／audio）共用 domain 層、frontmatter 欄位與 MediaBinaryLaw → `references/entity-layout-law.formula.md`（SSOT）。

## 目錄即類型律（File-Based System）

$$\text{目錄即類型律}: \texttt{.ai-core/tasks/} \to \text{每個子目錄都需要 agents}$$

$$\text{結論}: \text{目錄分離是 AI 導航的最優架構，不是設計缺陷；不合併成 actions/ 萬能實體}$$

## 固定名稱律

$$\text{固定名稱律}: SKILL.md \parallel TASK.md \parallel PROJECT.md \parallel REPO.md \quad \text{（非 *.formula.md，但內容為 formula 格式）}$$

## 同檔名映射律

$$
\text{同檔名映射律}: \begin{cases}
\text{主檔（必須存在其一）} & \to A.md \mid A.formula.md \\
\text{映射（需主檔存在才能建立）} & \to A.mermaid.md,\; A.html,\; A.pdf,\; A.xlsx,\; \ldots \\
\text{.ai-core/ 格式優先級} & \to A.formula.md > A.md \quad \text{（formula 可單獨作主檔）}
\end{cases}
$$

$$\text{resources 律}: \forall f \in \text{resources/},\; \exists\; \text{references/}(\text{同名主檔}) \quad \text{（A.ext 需有 A.md 或 A.formula.md 映射入口）}$$
