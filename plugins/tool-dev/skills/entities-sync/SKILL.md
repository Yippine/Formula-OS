---
name: entities-sync
description: "同步 tasks/events 於 KC ↔ dev project（>/-o: KC→dev；</-i: dev→KC）。"
argument-hint: "[> | < | -o | -i] [path | project-name] [--project <slug>] [-t [name...]] [-e [name...]] [--program <base>] [--kc <root>]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [ai-core-contract]
related: [project-sort, task-sort]
type: tool
context-cost: heavy
scope: tool
---

# Entities Sync
## 定義
$$\text{EntitiesSync} = \text{PathResolve} \to \text{ProjectResolve} \to \text{EntityScope} \to \text{EntityDiff} \to \text{SyncPlan+Gate} \to \text{Execute} \to \text{Report}$$
## 規則
$$R_1:\;\text{Execute}\Leftarrow\text{SyncPlan 經 Gate 確認 }[y/N]；∵\;\text{覆蓋為破壞性（clear+cp -r）}；\text{自律（Step 5）}$$
$$R_2:\;\text{cwd}=kc\_root\wedge\text{無方向旗標}\Rightarrow\text{Error，不猜方向}；\text{related 轉換：project ref 換端、相對→絕對、無法解析→清空並記錄}；∵\;\text{方向錯＝資料倒灌}；\text{自律（Step 1／6）}$$
## 架構
無 scripts／hooks；讀寫 `{kc_root}/.ai-core/projects/*/PROJECT.md`、`tasks/`、`events/` 與 dev 端 `.ai-core/`（cp -r）；相關 skill＝project-sort、task-sort、event-sort。
## Step 1: PathResolve

$$kc\_root = \text{args}[\texttt{--kc}] \mid \texttt{\{KC\_ROOT\}}$$

$$program\_base = \text{args}[\texttt{--program}] \mid \texttt{{PROGRAM_BASE}}$$

$$\text{direction} = \begin{cases}
(> \mid \texttt{-o} \mid \texttt{--output}) \in \text{args} & \to\; > \\
(< \mid \texttt{-i} \mid \texttt{--input}) \in \text{args} & \to\; < \\
\text{cwd} \neq kc\_root & \to\; > \quad\text{（開發端預設：KC} \to \text{dev）} \\
\text{cwd} = kc\_root & \to \text{Error：KC 端需明確指定方向}
\end{cases}$$

$$dev\_path = \begin{cases}
\text{IsAbsPath}(\text{path\_arg}) & \to \text{path\_arg} \\
\text{path\_arg} \neq null & \to program\_base\texttt{/\{path\_arg\}} \\
\text{cwd} \neq kc\_root & \to \text{cwd} \\
\text{else} & \to \text{Ask}
\end{cases}$$

$$\text{src\_root} = (>\;)\;?\; kc\_root : dev\_path, \qquad \text{src} = \text{src\_root}\texttt{/.ai-core}$$
$$\text{dst\_root} = (>\;)\;?\; dev\_path : kc\_root, \qquad \text{dst} = \text{dst\_root}\texttt{/.ai-core}$$

## Step 2: ProjectResolve

$$slug = \text{args}[\texttt{--project}] \mid \text{Grep}(kc\_root\texttt{/.ai-core/projects/*/PROJECT.md},\;\texttt{local\_path} = dev\_path) \mid \text{Ask}$$

$$kc\_proj = kc\_root\texttt{/.ai-core/projects/\{slug\}/}$$

$$kc\_proj \nexists \to \text{⚠️ 警告 + 詢問：繼續 or 先建立 project entry？}$$

## Step 3: EntityScope

$$\text{Scope}(e) = \begin{cases}
\nexists\;\text{任何 type flag} & \to \text{All}(e)\;\forall e \in \{tasks,\; event\} \\
\texttt{flag}_e\;\text{有 name 值} & \to \text{Multi}(e,\; names) \\
\texttt{flag}_e\;\text{無 name 值} & \to \text{All}(e) \\
\texttt{flag}_e \notin \text{args} & \to \text{Skip}(e)
\end{cases}$$

$$\text{EventLocate}(name) = \begin{cases}
1.\ \text{topic(kebab)} & \to \text{Glob}(\texttt{events/*/{*}-\{name\}.md}),\; |\text{hit}|>1 \to \text{列出全部} \\
2.\ yyMMdd\texttt{/}hhmmss\text{-topic} & \to \text{PathLookup}(\texttt{events/\{date\}/\{time\}-\{topic\}.md}) \\
3.\ \text{AbsPath(dir)} & \to \text{All events in dir} \\
4.\ \text{AbsPath(.md)} & \to \text{Single file}
\end{cases}$$

## Step 4: EntityDiff

$$\text{Overwrite} = \text{src} \cap \text{dst},\quad \text{Create} = \text{src} \setminus \text{dst},\quad \text{Keep} = \text{dst} \setminus \text{src}$$

tasks 以目錄名為 key；events 以 `yyMMdd/hhmmss-topic` 為 key。

## Step 5: SyncPlan + Gate

```
📋 Entities Sync Plan
direction: {>|<}  project: {slug}
src: {src_root}  →  dst: {dst_root}

[Tasks]     🔄 覆蓋: {N}  ➕ 新建: {N}  🔒 保留: {N}
[Events]    🔄 覆蓋: {N}  ➕ 新建: {N}  🔒 保留: {N}

🔀 related：project ref {from} → {to}；其餘相對路徑 → 絕對路徑（base = src_root）

確認執行？ [y/N]
```

## Step 6: Execute

$$\forall e,\; s \in \text{Overwrite}(e) \cup \text{Create}(e):\; \text{clear} \to \text{cp -r} \to \text{ApplyRelated}(s)$$

$$\text{RelatedTransform}(entry) = \begin{cases}
\text{IsKCRef}(entry) \wedge\; > & \to program\_base\texttt{/\{project-name\}} \\
\text{IsDevRef}(entry) \wedge\; < & \to kc\_root\texttt{/.ai-core/projects/\{slug\}} \\
\text{IsRelPath}(entry) & \to src\_root\texttt{/}entry \quad\text{（→ 絕對路徑，兩端均有效）} \\
\text{IsAbsPath}(entry) & \to entry \quad\text{（保留，非 project ref 不動）} \\
\text{IsKCRef} \vee \text{IsDevRef，但 slug 無法解析} & \to \text{""} + \text{⚠️ 記錄 entity + entry}
\end{cases}$$

$$\text{IsKCRef}(e) = e \ni \texttt{.ai-core/projects/\{slug\}}, \quad \text{IsDevRef}(e) = e \ni program\_base\texttt{/\{name\}}$$

## Report

```
✅ Entities Sync Complete
direction: {>|<}  project: {slug}
src: {src_root}  →  dst: {dst_root}

🔄 覆蓋: {list}  ➕ 新建: {list}  🔒 保留: {list}
🔀 related: "{from_ref}" → "{to_ref}"（相對路徑同步轉絕對）
⚠️ 無法解析（已清空）：{entity-name}: "{entry-value}", ...
```

---

$$\delta(\text{entities-sync}) = \text{PathResolve}(>\mid<,\; src\_root,\; dst\_root) \to \text{ProjectResolve}(slug) \to \text{EntityScope}(-t/-e) \to \text{EntityDiff} \to \text{SyncPlan+Gate} \to \text{Execute}(\text{clear+cp+RelatedTransform}_{5\text{-case}}) \to \text{Report}$$
