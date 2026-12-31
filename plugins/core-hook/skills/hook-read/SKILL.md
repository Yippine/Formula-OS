---
name: hook-read
description: hook-read
desc-omitted: grammar
argument-hint: "[hN | --all] [--summary]"
user-invocable: true
layer: 4
type: crud
context-cost: light
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-update, hook-archive, hook-link, hook-sort]
scope: core
---

# Hook Read
## 定義
$$\text{HookRead} = \text{TargetResolve} \to \text{SettingsLoad} \to \text{IndexLoad} \to \text{DetailRender}$$
## 規則
$$R_1:\;\text{唯讀，不改 settings.json 與索引}\;\text{∵ 檢視不得有副作用｜執 自律}$$
$$R_2:\;\text{預設不讀 script 內文，僅 --summary 才取 3 行摘要}\;\text{∵ 避免浪費 token｜執 自律}$$
$$R_3:\;\text{索引缺則先 hook-link --init，欄位留空不阻斷}\;\text{∵ 檢視不應因索引缺而失敗｜執 自律}$$
$$R_4:\;\text{hN 不存在即 Abort 並導向 /hook-sort}\;\text{∵ 不猜測目標｜執 自律}$$
## 架構
`settings.json` hooks[]（以 script 前綴 hN 比對）＋ `hook-index.json`（skill\_links／obligations）→ 顯示；缺索引呼叫 hook-link --init，清單入口為 hook-sort
## Step 1: TargetResolve
$$\text{Target} = \begin{cases}
hN & \text{args}[0] \sim \texttt{h\{N\}} \to \text{單一 hook} \\
\texttt{--all} & \to \text{全量（依 hN 升序）} \\
\sim & \to \text{Ask（或 /hook-sort 先看清單）}
\end{cases}$$
## Step 2: SettingsLoad
$$\text{HookRecord} = \texttt{settings.json}[\text{hooks}] \to \text{Filter}(hN \mid \text{all}) \to \text{Match by script prefix hN}$$

$$\sim\!\exists\;\text{Target} \to \text{Abort} + \text{"hook 不存在，/hook-sort 查看清單"}$$
## Step 3: IndexLoad
$$\exists\;\texttt{hook-index.json} \to \text{Read skill\_links, obligations, archived?}$$

$$\sim\!\exists \to \text{hook-link --init} \to \text{Read}(\text{skill\_links/obligations 留空；可後續 --rebuild 補全})$$
## Step 4: DetailRender

$$\text{ScriptSummary}(H_i) = \text{Read}(H_i.\text{script}) \to \text{Extract}(\text{docstring 首行} + \text{觸發路徑} + \text{覆蓋義務}) \to \text{3行摘要}$$

> `--summary` flag → 顯示 ScriptSummary（3 行摘要），預設省略腳本內容（避免浪費 token）

```
🔍 Hook Detail: {hN}

Event:    {event}
Matcher:  {matcher | "—"}
If:       {if_glob | "—"}
Script:   .claude/hooks/{script_name}
EG:       {High | Med | Low | unknown}
Covers:   {[O2, O3, O4] | —}  ← hook-index.json
Skills:   {[session-update, ...] | —}

{--summary 時附加：}
Summary:  {script 用途一行} · Trigger: {路徑 pattern} · Covers: {義務縮寫}
```

$$\texttt{--all} \to \text{依 hN 升序逐一展示（接受 --summary，各自顯示摘要）}$$

---

$$\delta(\text{hook-read}) = \text{TargetResolve}(hN \mid \text{all}) \to \text{SettingsLoad} \to \text{IndexLoad}(\sim\!\exists \Rightarrow \text{--init first}) \to \text{DetailRender}(\text{event/matcher/if/script} + \text{ScriptSummary}[\texttt{--summary}])$$
