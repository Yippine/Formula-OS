---
name: session-frontmatter-schema
description: SESSION.md frontmatter 欄位定義（session-from-md Scaffold 步驟參考）
type: schema
---

# SESSION.md Frontmatter Schema

```yaml
session_id: "{session-id}"
created: "{datetime ISO 8601 +08:00}"
modified: "{today ISO 8601 +08:00}"
status: active
concluded: {Concluded}
title: "{FormalTitle}"
tags: ["{tag1}", "{tag2}"]
turn_count: {|Turns[]|}
claude_session_id: "{claude_session_id}"
references: []
related: []
```

$$\text{欄位說明}: \begin{cases}
session\_id & \to \text{IDGen 生成（yyMMdd-slug，IdFormatLaw）} \\
created & \to \text{mtime(SourcePath) 或 today} \\
modified & \to \text{today（import 當下）} \\
status & \to \text{固定 active（import 視為活躍）} \\
concluded & \to \texttt{--concluded}\text{ arg 或預設 true} \\
turn\_count & \to |Turns[\;]|\text{（含 pending）} \\
claude\_session\_id & \to \text{Session 欄位值或空字串} \\
references & \to \text{FallbackPath 非本地實體的外部引用} \\
related & \to \text{session-link 寫入的本地實體雙向連結}
\end{cases}$$
