---
name: skill-archive
description: "封存 skill 至 skills/archived/。Archive ≠ Delete。User-only。"
argument-hint: [skill-name]
layer: 4
blocked-by: []
blocks: []
references: [skills-contract]
related: [skill-update]
type: crud
context-cost: light
destructive: true
user-invocable: true
scope: core
---
# Skill Archive
## 定義
$$\text{SkillArchive}:\;skill\text{-}name\to\text{確認目錄內容}\to\texttt{mv}\;\to\texttt{.claude/skills/archived/\{name\}/}$$
## 規則
$$R_1:\;\text{目錄移動僅在使用者確認（y）後執行}；\;∵\;destructive:true，移動後原路徑消失；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{skill-update/scripts/fos\_route.py}(\text{FosRoute 三分流})\to\texttt{mv}\to\texttt{archived/\{name\}/}；\;\text{references}=\texttt{skills-contract}；\;\text{無 hook}$$
## 流程
$$\text{SkillArchive} = \text{FosRoute} \to \text{TargetResolve} \to \text{UserConfirm}(\text{dir listing}) \to \text{ArchiveMove}(\texttt{archived/\{name\}/}) \to \text{Confirm}$$
## Step 0: FosRoute（261019，開發機判斷 → 三分流）
```bash
python3 ${CLAUDE_SKILL_DIR}/../skill-update/scripts/fos_route.py {name} --json
```

$$R_3: \text{route} = \begin{cases} (a)\;\text{包}\wedge\text{開發機} & \to \text{ArchiveMove 於}\;\texttt{\$FOS\_SSOT\_ROOT/.claude/skills/}\;+\;\text{PLUGIN.md includes 移除} \to \text{Release+Deploy（見 fos-route）} \\ (b)\;\text{包}\wedge\neg\text{開發機} & \to \textbf{STOP}：\text{禁動 plugin cache；回報 FOS 作者（本 repo 複本存在則只封存該複本）} \\ (c)\;\text{repo 自有} & \to \text{照舊（下述 Step 1–4）} \end{cases}$$

> 細則見 `../skill-update/references/fos-route.formula.md`。
## Step 1: TargetResolve
$$\text{Target} = \text{args}[0] \mid \text{Ask}$$

$$(\texttt{.claude/skills/\{name\}/}\;\nexists \wedge \texttt{.claude/skills/archived/\{name\}/}\;\exists) \to \text{中止 + 提示已封存}$$
## Step 2: UserConfirm

列出目錄完整內容，確認封存範圍：

```
⚠️  即將封存 skill 目錄：.claude/skills/{name}/
內含：
  SKILL.md
  references/{N} 個文件
  scripts/{M} 個文件
確認？(y/N)
```

$$(\sim\text{確認}) \to \text{中止，不執行任何移動}$$

## Step 3: ArchiveMove（目錄移動，非文件移動）

$$R_4: \text{ArchiveDir} = \begin{cases} \texttt{.claude/skills/archived/\{name\}/} & \text{預設（無日期子目錄）} \\ \texttt{.claude/skills/archived/\{yyMMdd\}/\{name\}/} & \texttt{archived/\{name\}/}\;\exists\text{（CollisionLaw：實體改名回收舊名時撞名，舊封存不動）} \end{cases}$$

```bash
mv ".claude/skills/{name}/" "{ArchiveDir}"
```

$$R_2: \text{Archive} \neq \text{Delete}: \texttt{archived/\{name\}/SKILL.md}\;\text{仍可讀}$$

## Step 4: Confirm

```
✅ Skill archived

From: .claude/skills/{name}/
To:   {ArchiveDir}

→ 封存後仍可執行 skill-read archived/{name} 查閱
→ 若需跨 project 同步：等使用到該 project 時再執行 skills-sync
```

---

$$\delta(\text{skill-archive}) = \text{FosRoute}((a)\,\text{SSOT 封存}+\text{includes 移除}\to\text{publish}\to\text{deploy} \mid (b)\,\textbf{STOP} \mid (c)\,\text{照舊}) \to \text{TargetResolve} \to \text{UserConfirm}(\text{dir listing}) \to \text{ArchiveMove}(\text{ArchiveDir};\;\text{撞名加}\;\texttt{\{yyMMdd\}/}) \to \text{Confirm}$$
