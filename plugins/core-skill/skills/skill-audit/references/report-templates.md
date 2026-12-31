# Skill Audit 報告範本（formula 模式 + DSL 模式）

## formula 模式（AuditChecks A1–A10，用於 Step 5: Report）

```
🔍 Skill Audit: {name}

A1 DNA律     [Pass/Fail] {說明}
A2 極簡律    [Pass/Fail] {枚舉值數量 vs 警戒線}
A3 純淨律    [Pass/Fail] {有無參考資料混入}
A4 δ律       [Pass/Fail] {δ公式 or 缺失}
A5 架構律    [Pass/Fail] {layer/type/frontmatter}
A6 體積律    [Pass/Fail] {行數 | ExtractScan 結果 | StrongRef 狀態}
A7 DescChar  [Pass/Fail] {desc長度}c ≤ {Type上限}c（Type{N}）
A8 Locale    [Pass/Fail] {命中關鍵字+行號 or 無命中 or LocaleExempt}
A9 R4Flag    [Pass/Fail/Warn] {保留字母異義+ExceptionList判定 or 短旗標缺長名}
A10 Size     [Pass/Fail/Warn] {size_scan.py 結果：❌block 檔＋超標指標／⚠️warn／⏸baseline 數}

Score: {n}/10  Grade: {✅/⚠️/❌}

改善建議：
→ {具體指出違反項 + 最小修正方向}

→ skill-update {name} 執行修正
```

## DSL 模式（DSLChecks D1–D5，用於 Step 3': DSLChecks）

```
🔍 Skill Audit (DSL mode): {name}
Source: tasks/{T}/skills/{name}.def.md + .log

D1 Mission  [Pass/Fail] {一句話職責是否存在且可理解}
D2 Input    [Pass/Fail] {輸入邊界是否定義}
D3 Steps    [Pass/Fail] {執行邏輯是否可執行}
D4 Output   [Pass/Fail] {交付物 + 路徑是否明確}
D5 Log      [Pass/Fail] {.log 存在且有建立原因記錄}

Score: {n}/5  Grade: {✅/⚠️/❌}
→ 升級指令：/skill-to-role {task} {name}
```
