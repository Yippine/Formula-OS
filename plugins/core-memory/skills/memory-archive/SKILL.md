---
name: memory-archive
description: "封存 memory 至 memory/archived/。User-only。"
argument-hint: "[filepath | memory-slug | topic-keyword]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [memory-contract]
related: []
type: crud
context-cost: light
destructive: true
scope: core
---
# Memory Archive
## 定義
$$\text{MemoryArchive} = \text{TargetResolve} \to \text{UserConfirm} \to \text{ArchiveMove} \to \text{Confirm}$$
## 規則
$$R_1: \text{封存須 UserConfirm，且 move 不刪除}\;\because\;\text{Archive}\neq\text{Delete，保留可復原}\;[\text{自律}]$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 memory-read；封存至 `.ai-core/memory/archived/{yyMMdd}/`。
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{memory-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: UserConfirm
```
⚠️  即將封存：{filepath}
確認？(y/N)
```
## Step 3: ArchiveMove
先讀 `ai-core-contract/references/entity-write.formula.md`，單檔依 `move` 搬移。
$$\text{ArchiveDir} = \texttt{.ai-core/memory/archived/\{yyMMdd\}/}$$

```bash
mkdir -p ".ai-core/memory/archived/{yyMMdd}/"
python3 "$E" move "{filepath}" --to ".ai-core/memory/archived/{yyMMdd}/{filename}" --base "$base" --apply
```
## Step 4: Confirm
```
✅ Memory archived

From:   {original_path}
To:     .ai-core/memory/archived/{yyMMdd}/{filename}
```

$$\delta(\text{memory-archive}) = \text{TargetResolve} \to \text{UserConfirm} \to \text{ArchiveMove}(\texttt{archived/\{yyMMdd\}/})$$
