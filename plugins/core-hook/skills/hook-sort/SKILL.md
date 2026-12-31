---
name: hook-sort
description: hook-sort
desc-omitted: grammar
argument-hint: "[--by-skill] [--by-N] [--all]"
user-invocable: true
layer: 4
type: crud
context-cost: light
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-read, hook-link, hook-audit]
scope: core
---

# Hook Sort
## 定義
$$\text{HookSort} = \text{SourceRead} \to \text{ViewSelect} \to \text{Render} \to \text{Dashboard}$$
## 規則
$$R_1:\;\text{唯讀看板，不改任何檔}\;\text{∵ 排序檢視不得有副作用｜執 自律}$$
$$R_2:\;\text{索引缺則先 hook-link --init；settings.json 缺則 Abort}\;\text{∵ 來源不全不出圖｜執 自律}$$
$$R_3:\;\text{視圖僅 default／--by-skill／--by-N 三種，自然語言只在三者中選最近一種}\;\text{∵ 輸出格式固定才好掃讀｜執 自律}$$
$$R_4:\;\text{預設不含 archived，--all 才含}\;\text{∵ 封存項不干擾現役視圖｜執 自律}$$
## 架構
`.claude/hooks/hook-index.json`（缺則 hook-link --init）＋ `settings.json` → 三種視圖 → Dashboard；後續品質稽核交 hook-audit
## Step 1: SourceRead
$$\text{Source} = \begin{cases}
\texttt{.claude/hooks/hook-index.json} & \exists \to \text{快速路徑（含 skill\_links/EG 評級）} \\
\sim\!\exists \text{ index} & \to \text{hook-link --init} \to \text{快速路徑（EG/skill\_links 留空；可後續 --rebuild 補全）}
\end{cases}$$

$$\sim\!\exists\;\texttt{.claude/settings.json} \to \text{Abort} + \text{"settings.json 不存在"}$$
## Step 2: ViewSelect
$$\text{View} = \begin{cases}
\text{default（無旗標）} & \to \text{event × EG-level 象限矩陣（I–IV）} \\
\texttt{--by-skill} & \to \text{skill × coverage 矩陣（哪些 skills 被哪些 hooks 覆蓋）} \\
\texttt{--by-N} & \to \text{hN 序號清單（扁平，按 hN 升序）} \\
\text{自然語言描述} & \to \text{AI 推薦最接近視圖（在以上 3 種中選一）}
\end{cases}$$
## Step 3: Render
### 預設視圖（event × EG-level 象限）
$$\text{QuadrantMatrix} = \begin{array}{c|c|c|c}
& \text{EG-High} & \text{EG-Med} & \text{EG-Low} \\\hline
\text{PostToolUse} & \text{I（核心寫入驗證）} & — & — \\\hline
\text{Stop} & \text{II（最終一致性）} & — & — \\\hline
\text{SubagentStop} & — & \text{III（代理完成確認）} & — \\\hline
\text{PreCompact} & — & — & \text{IV（保護層）}
\end{array}$$

### --by-skill 視圖

每個 skill → 列出覆蓋它的 hooks（依 hook-index.json.skill\_links）

### --by-N 視圖

hN 升序列表：`hN  event  if_glob  script  EG`

## Step 4: Dashboard

**預設視圖：**

```
📊 Hook Sort — event × EG-level
（{today}）

Quadrant I  — PostToolUse × EG-High
  {hN} {script}  → covers: {skill_links | "—"}

Quadrant II — Stop × EG-High
  {hN} {script}  → covers: {skill_links | "—"}

Quadrant III — SubagentStop × EG-Med
  {hN} {script}  → covers: {skill_links | "—"}

Quadrant IV — PreCompact × EG-Low
  {hN} {script}  → covers: {skill_links | "—"}

Other（待評級）
  {hN} {script}  → {event}

Total: {N} hooks  Index: {✅ | ⚠️ 剛初始化（/hook-link --rebuild 補全 skill_links/EG）}
→ /hook-audit  品質稽核
```

$$\texttt{--all} \to \text{顯示全部（含 archived，若 hook-index.json 有 archived 記錄）}$$

---

$$\delta(\text{hook-sort}) = \text{SourceRead}(\text{index} \mid \sim\!\exists \Rightarrow \text{--init first}) \to \text{ViewSelect}(\text{default: event×EG} \mid \texttt{--by-skill} \mid \texttt{--by-N}) \to \text{Render} \to \text{Dashboard}$$
