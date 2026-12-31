---
name: persona-sort
description: persona-sort
desc-omitted: grammar
argument-hint: [filter: class|status|--all]
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [persona-read]
type: crud
context-cost: light
scope: tool
---

# Persona Sort
## 定義
$$\text{PersonaSort} = \text{Scan} \to \text{Group}(\text{class} \times \text{status}) \to \text{StateCheck} \to \text{Display} \to \text{GenerateIndex}$$
## 規則
$$R_1:\;\text{掃描唯讀，僅寫}\;\texttt{personas/index.json}（T3\;derived，全量含 archived）；\;\because\;\text{派生物可重建、不得夾帶來源改動}；\;\text{自律（Step 5）}$$
## 架構
無腳本／hook；掃 `.ai-core/personas/`（含 `archived/`）、讀 `.ai-core/self/STATE.json` → 產 `personas/index.json`；下游 `persona-create`／`persona-read`。
## Step 1: Scan
$$\text{Glob}(\texttt{.ai-core/personas/*.formula.md}) \cup \text{Glob}(\texttt{.ai-core/personas/*/PERSONA.md}) \cup \text{Glob}(\texttt{.ai-core/personas/archived/\{*.formula.md,*/PERSONA.md\}}) \to \text{ReadFrontmatter}$$

## Step 2: Group
$$\text{Group} = \text{class}(\text{hub} \mid \text{user} \mid \text{fos} \mid \text{play}；\;\text{缺欄} \to \texttt{persona\_paths.persona\_class}\;\text{由舊 type 對應，仍無} \to \text{未分類}) \times \text{status}(\text{draft} \mid \text{published} \mid \text{archived})$$

## Step 3: StateCheck
$$\text{Read}(\texttt{.ai-core/self/STATE.json}) \to \{\text{overlay.persona}, \text{role\_active}\} \to \text{標記當前扮演中之 persona}$$

## Step 4: Display
```
🎭 Persona Roster

hub:
  ✅ published  hub-personal

play:
  ✅ published  buddha             （扮演中）
  📝 draft      elon-musk

🗄 archived:
  einstein

當前扮演：{overlay.persona | "無"}  |  role_active: {true|false}

→ persona-create 新增
→ persona-read {slug} 進場扮演
```

## Step 5: GenerateIndex
$$\text{生成 personas/index.json（T3 derived，全量含 archived）}$$

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": {N},
  "total_archived": {M},
  "entries": [ ... ]
}
```

$$\delta(\text{persona-sort}) = \text{Scan}(\text{全量含 archived}) \to \text{Group}(class \times status) \to \text{StateCheck}(\texttt{self/STATE.json}) \to \text{Display}(\text{扮演中標記}) \to \text{GenerateIndex}(\texttt{personas/index.json})$$
