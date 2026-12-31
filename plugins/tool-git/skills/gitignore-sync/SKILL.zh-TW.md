---
name: gitignore-sync
description: "同步 AI Core .gitignore 模板至單一 repo 或全部已納管 repo（--all）：補缺規則、先 dry-run，再跑 gitignore-clean。"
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
i18n-lang: zh-TW
i18n-source: SKILL.md
i18n-source-sha: ff1a428a7503
i18n-self-sha: 2608dd65c7f7
---

# gitignore-sync

$$\text{gitignore-sync} = \text{TemplateLoad} \to \text{TargetRead} \to \text{SectionDetect} \to \text{DiffCompute} \to \text{DryRun} \to \text{Confirm} \to \text{Write} \to \text{gitignore-clean}$$

## Steps

$$\text{Template} = \texttt{.claude/skills/gitignore-sync/references/gitignore.template}$$

$$\text{Target} = \text{args}[0] \mid \texttt{.gitignore} \quad \text{（預設：當前 repo 根目錄）}$$

$$\text{TargetRead}: \sim\exists\;\text{Target} \to \text{Create(empty)} \mid \exists \to \text{Read}$$

$$\text{SectionDetect}: \exists\;\texttt{BEGIN AI-CORE} \in \text{Target} \to (\texttt{--replace} \to \text{ReplaceMode} \mid \text{MergeMode}) \mid \sim\exists \to \text{PurgeAppendMode}$$

$$\text{MergeMode（預設，i65 261028）}: \text{模板有、section 缺的規則補在 END 前（附模板分組標題）};\; \text{section 內本地行一律保留};\; \texttt{--rules}\;\text{只補點名規則（推一條新規則而不重同步漂移）}$$

$$\text{AllRepos}\;(\texttt{--all}): \text{目標} = \{repo \in \texttt{AI\_CORE\_REPOS\_DIR}.\text{子目錄} \mid .gitignore \ni \texttt{BEGIN AI-CORE MANAGED}\}\;(\text{已納管});\; \text{無 section 的 repo 恆不新增（同事／第三方 repo 會被套上 *.png、/references/ 等）— 改用}\;\texttt{.git/info/exclude}$$

$$\text{ApplyGuard}: \texttt{--apply}\;\text{略過分支} \in \{main, master, prod\}\;\vee\;\text{.gitignore 已有未提交異動};\; \text{腳本不 stage、不 commit（逐 repo 明確路徑提交）}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/gitignore_sync.py [repo...] [--all] [--rules 'r1,r2'] [--replace] [--apply] [--quiet-diff]
```

$$\text{DiffCompute}: \Delta = \text{Template} \ominus \text{CurrentSection} \quad \text{（}\Delta = \emptyset \to \text{已同步，結束）}$$

$$\text{DryRun}: \text{展示預覽（MergeMode：待補規則 | ReplaceMode：新舊 section diff | PurgeAppendMode：待刪規則 + 新增 section）};\; \text{腳本預設＝dry-run}$$

$$\text{Write} = \begin{cases}
\text{MergeMode} & \to \text{缺規則補在 END 前，本地行保留} \\
\text{ReplaceMode} & \to \text{原位整段替換（in-place）：section 內容} \Leftarrow \text{Template 完整內容（section 內本地行會被刪）} \\
\text{PurgeAppendMode} & \to \text{Purge（刪除所有散落 AI Core 規則）} \to \text{末尾 Append（完整 managed section）}
\end{cases}$$

$$\text{Purge}: \text{比對 Template rules，刪除 Target 中所有匹配行（含其上方相鄰注釋行）}$$

$$\text{冪等律}: \forall n \geq 1,\; \text{Write}^n(\text{Target}) = \text{Write}^1(\text{Target})$$

$$\text{Confirm}: \to \begin{cases} \text{拒絕} & \to \text{中止} \\ \text{確認} & \to \text{Write} \to \text{gitignore-clean} \end{cases}$$

Managed section 格式：

```gitignore
# --- BEGIN AI-CORE MANAGED (gitignore-sync) ---
{template content}
# --- END AI-CORE MANAGED ---
```

## Confirm

```
✅ gitignore-sync 完成

Template: .claude/skills/gitignore-sync/references/gitignore.template
Target:   {target}
Mode:     {MergeMode | ReplaceMode | PurgeAppendMode}
Changes:  {N} 條規則異動

→ 自動執行 gitignore-clean...
```

---

$$\delta(\text{gitignore-sync}) = \text{TemplateLoad} \to \text{SectionDetect} \to \text{DiffCompute}(\Delta) \to \text{DryRun} \to \text{Confirm} \to \begin{cases} \text{MergeMode（預設）} & \to \text{補缺規則、保留本地} \\ \text{ReplaceMode} & \to \text{in-place 整段替換} \\ \text{PurgeAppendMode} & \to \text{Purge} \to \text{末尾 Append} \end{cases} \to \text{gitignore-clean};\; \texttt{--all} = \text{已帶 section 的 repo}，\text{略過 main/master/prod 與 .gitignore 已髒者}$$
