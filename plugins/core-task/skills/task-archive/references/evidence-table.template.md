# task-archive 輸出範本（純範本，無判斷邏輯）

## Step 3 Confirm 範本

```
⚠️  封存任務：{task-name}

Status:   {status}
Progress: {current_index}/{total_count}
Agents:   {agent count} 個

目標路徑：.ai-core/tasks/archived/{yyMMdd}/{task-name}/
此操作為檔案移動（非刪除）。確認封存？(y/N)　← Consent（--chained／使用者點名）時改印「已獲授權，續做」不等待
```

## Step 5.7 EvidenceTable 範本

```
[挖寶證據表] task: {task-name}　候選 {N} 個，已逐檔讀取：{N}/{N}（含卡 References {k} 個，必升）
主題戳：{ThemeStamp}
{若有 SplitSuggest：⚠ Atomicity 提示：{stem} 標題含連接詞/混多概念，建議拆分}

  路徑（自 .ai-core/ 起）                         判定   理由（須點名對照物） → 目標（僅「挖」）
  ─────────────────────────────────────────────────────────────────────────────
  tasks/archived/{yyMMdd}/{task-name}/references/a.md   挖     {洞見一句} → notes/{domain}/references/{NewStem}.md
  tasks/archived/.../references/b.md                    已涵蓋 見 notes/.../x.md 第 N 節
  tasks/archived/.../references/c.md                    已物化 見 .claude/skills/y/SKILL.md L12-30
  tasks/archived/.../references/d.md                    純過程 流水帳／偵錯 log，無決策
  tasks/archived/.../references/e.md                    敏感   機敏位置地圖，notes 被 git 追蹤，不 promote

判定分佈：挖 a／涵蓋 b／物化 c／過程 d／敏感 e　　Miss（card.References 演算法未自選）：{m} 個
確認？(y/N)　← 一次 y 放行全表；N／未回應＝不 Promote 且不 Close（停在此處等待，不視為同意）
Consent（--chained／使用者點名）時此行改印「已獲授權，依表升格」並直接 Promote，不等待
```

## Step 6 Close 範本

```
✅ Task archived: {task-name}
→ .ai-core/tasks/archived/{yyMMdd}/{task-name}/
🔎 TreasureHunt：已提升 {M}／判定分佈：涵蓋 a、物化 b、過程 c、敏感 d（證據表 {N}/{N} 列）
🗂  卡：{已移封存區 | 已由 session-archive 移，略過 | 無對應卡}
```
