# task-next Confirm 輸出範本（純範本）

```
📋 Task Next — {task}

Completed : {item-id} {item-name}
Remaining : {N} items — {next item preview}
Context   : {High(≥70%) | Medium(50-70%) | Low(<50%)} — {context% est.}
Round     : {r## of completed item（refs/ 計數）}
UI Review : {Yes | No}
Blocking  : {Yes: detail | No}

Decision  : {retry | done | block | force_new_chat | new_chat | ui_pause | continue}

{retry}          → ⚠️ Gate Fail：{detail} → 修復：{suggestion}
                   重跑：/task-run -t {task} {same flags}
{done}           → ✅ task-update all 已執行（Skill tool 呼叫完成） 全部完成
{block}          → ✅ task-update all 已執行（Skill tool 呼叫完成）
                   ⛔ 阻塞：{detail} → 建議：{step}
{force_new_chat} → ✅ task-update all 已執行（Skill tool 呼叫完成）
                   ⛔ Context ≥70%（Θ3）強制截斷，立即新對話：/task-run -t {task} {flags}
{new_chat}       → ✅ task-update all 已執行（Skill tool 呼叫完成）
                   新對話執行：/task-run -t {task} {flags}
{ui_pause}       → ✅ task-update all 已執行（Skill tool 呼叫完成）
                   驗收 checklist：{items}
                   驗收完成後：/task-run -t {task} {flags}
{continue}       → ✅ task-update all 已執行（Skill tool 呼叫完成）
                   /task-run -t {task} {flags}
```
