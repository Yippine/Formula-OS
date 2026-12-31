---
name: gitignore-sync
description: "Sync the AI Core .gitignore template into a repo or all opted-in repos (--all): merge missing rules, dry-run first, then gitignore-clean."
argument-hint: "[target-path...] [--all] [--rules r1,r2] [--replace] [--apply]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: []
related: [gitignore-clean]
type: tool
context-cost: medium
scope: tool
---

# gitignore-sync

## 定義

$$\text{gitignore-sync} = \text{TemplateLoad} \to \text{TargetRead} \to \text{SectionDetect} \to \text{DiffCompute} \to \text{DryRun} \to \text{Confirm} \to \text{Write} \to \text{gitignore-clean}$$

## 規則
$$R_1:\;\text{只改 BEGIN／END AI-CORE MANAGED 區塊，其餘 .gitignore 內容不動}\wedge\text{DryRun 後經 Confirm 才寫入；}∵\text{使用者自訂規則不可被覆寫；執行者：自律（Steps／Confirm）}$$

## 架構
scripts：`gitignore_sync.py`｜references：`gitignore.template`｜連線：gitignore-clean

## Steps

$$\text{Template} = \texttt{.claude/skills/gitignore-sync/references/gitignore.template}$$

$$\text{Target} = \text{args}[0] \mid \texttt{.gitignore} \quad \text{(default: current repo root)}$$

$$\text{TargetRead}: \sim\exists\;\text{Target} \to \text{Create(empty)} \mid \exists \to \text{Read}$$

$$\text{SectionDetect}: \exists\;\texttt{BEGIN AI-CORE} \in \text{Target} \to (\texttt{--replace} \to \text{ReplaceMode} \mid \text{MergeMode}) \mid \sim\exists \to \text{PurgeAppendMode}$$

$$\text{MergeMode (default, i65 261028)}: \text{append template rules missing from the section before END (under the template group header)};\; \text{every local line inside the section is kept};\; \texttt{--rules}\;\text{limits the merge to the named rules (roll out one new rule without resyncing drift)}$$

$$\text{AllRepos}\;(\texttt{--all}): \text{targets} = \{repo \in \texttt{AI\_CORE\_REPOS\_DIR}.\text{children} \mid .gitignore \ni \texttt{BEGIN AI-CORE MANAGED}\}\;(\text{prior opt-in});\; \text{never adds a section to a repo without one (colleague / third-party repos would inherit *.png, /references/ ...) — for those use}\;\texttt{.git/info/exclude}$$

$$\text{ApplyGuard}: \texttt{--apply}\;\text{skips branch} \in \{main, master, prod\}\;\vee\;\text{.gitignore already dirty};\; \text{the script never stages or commits (commit per repo with explicit path)}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/gitignore_sync.py [repo...] [--all] [--rules 'r1,r2'] [--replace] [--apply] [--quiet-diff]
```

$$\text{DiffCompute}: \Delta = \text{Template} \ominus \text{CurrentSection} \quad \text{(}\Delta = \emptyset \to \text{already in sync, stop)}$$

$$\text{DryRun}: \text{show preview (MergeMode: rules to add | ReplaceMode: old/new section diff | PurgeAppendMode: rules to delete + section to add)};\; \text{script default = dry-run}$$

$$\text{Write} = \begin{cases}
\text{MergeMode} & \to \text{append missing rules before END; local lines kept} \\
\text{ReplaceMode} & \to \text{replace the whole section in place: section content} \Leftarrow \text{full Template content (drops local lines in the section)} \\
\text{PurgeAppendMode} & \to \text{Purge (delete all scattered AI Core rules)} \to \text{Append at end (full managed section)}
\end{cases}$$

$$\text{Purge}: \text{match Template rules; delete every matching line in Target (including its adjacent comment lines above)}$$

$$\text{IdempotenceLaw}: \forall n \geq 1,\; \text{Write}^n(\text{Target}) = \text{Write}^1(\text{Target})$$

$$\text{Confirm}: \to \begin{cases} \text{reject} & \to \text{abort} \\ \text{confirm} & \to \text{Write} \to \text{gitignore-clean} \end{cases}$$

Managed section format:

```gitignore
# --- BEGIN AI-CORE MANAGED (gitignore-sync) ---
{template content}
# --- END AI-CORE MANAGED ---
```

## Confirm

```
✅ gitignore-sync done

Template: .claude/skills/gitignore-sync/references/gitignore.template
Target:   {target}
Mode:     {MergeMode | ReplaceMode | PurgeAppendMode}
Changes:  {N} rules changed

→ running gitignore-clean...
```

$$\delta(\text{gitignore-sync}) = \text{TemplateLoad} \to \text{SectionDetect} \to \text{DiffCompute}(\Delta) \to \text{DryRun} \to \text{Confirm} \to \begin{cases} \text{MergeMode (default)} & \to \text{append missing rules, keep local} \\ \text{ReplaceMode} & \to \text{replace whole section in place} \\ \text{PurgeAppendMode} & \to \text{Purge} \to \text{Append at end} \end{cases} \to \text{gitignore-clean};\; \texttt{--all} = \text{repos already carrying the section}，\text{skip main/master/prod + dirty .gitignore}$$
