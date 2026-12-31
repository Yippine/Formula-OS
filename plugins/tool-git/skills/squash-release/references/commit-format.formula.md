# Commit Format

$$\text{CommitMsg} = \text{Title} + \text{Body}$$

## Type 分類

$$\text{Type} = add \mid fix \mid update \mid refactor \mid remove$$

| Type | 用途 |
|------|------|
| `add` | 新增功能、模組、檔案 |
| `fix` | 修正問題 |
| `update` | 改善或調整既有功能 |
| `refactor` | 重構，不影響外部行為 |
| `remove` | 刪除功能或檔案 |

## Title 規則

$$\text{Title} = \text{SameType}(\text{,join}) \mid \text{DiffType}(\text{;join})$$

$$\text{TitleLaw}: \text{列舉主要功能／修復（功能層級）} \to \text{細節放 body，不窮舉檔案名}；\text{風格} \leftarrow `git log main --oneline -5`\text{ 對照一致}；\text{同 type}: `fix: X, Y`\;\mid\;\text{異 type}: `add: X; fix: A, B; remove: C; refactor: D`；\text{版本號前綴（}`v6:`\text{ 等）}\notin \text{Title}\to\text{永遠直接用 type 開頭}；\text{自律}$$

## Body 規則

$$\text{Body} = \sum_i \text{"-"} + \text{ type: description}$$

$$\text{BodyLaw}: \text{每條異動獨立一行 }`- {type}: {description}`\;\wedge\;\text{描述具體技術內容}（\text{模糊詞 "various changes"、"minor updates"、"improvements"}\notin\text{Body}）；\text{同類型多條可併}: `- add: X, Y, Z`；\text{自律}$$

## 完整格式

```
{type}: {change1}, {change2}; {type}: {change3}

- {type}: {concrete description}
- {type}: {concrete description}
- ...
```

## 範例

```
add: squash-release formula redesign; refactor: commit-format extracted to references

- add: SKILL.md rewritten with Formula-Contract notation (148→70 lines)
- add: references/commit-format.formula.md for on-demand loading
- refactor: workflow steps compressed to formula expressions
- remove: disable-model-invocation non-standard field
```
