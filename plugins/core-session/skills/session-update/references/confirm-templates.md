# session-update 範本（逐字自 SKILL.md 抽出）

## State File JSON 範本

```json
{"skill": "session-update", "mode": "AddTurn", "session": "{session_id}", "task": "{task}", "started": "{iso-timestamp}"}
```

## StatusUpdate concluded 確認提示

```
⚠️ 即將標記此對話為「已結束」（concluded: true）

Session: {session-id}  —  {title}
此操作表示對話不會再繼續，session-sort --ongoing 將不再顯示此 session。

確認標記為已結束？（yes / no）
```

## Confirm 輸出範本（通用＋BackfillMissing）

```
✅ Session updated

Session:  {session-id}
Mode:     BackfillMissing | MetadataUpdate | StatusUpdate
```

**BackfillMissing 額外顯示：**
```
補齊 turn：{n1, n2, ...}（共 {count} 輪）
Turn count: {new_turn_count}
新綁定 CCS：{cc-id}（若本次觸發 AutoBind）
```

## Confirm 輸出範本（MetadataUpdate／StatusUpdate）

**MetadataUpdate 額外顯示：**
```
Title:    {new_title}
Tags:     {new_tags}
```

**StatusUpdate 額外顯示：**
```
Concluded: {true | false}
→ /session-sort --ongoing 可確認是否已從未完成列表移除
```
