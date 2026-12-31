---
name: hook-audit
description: "雙模式 hooks 稽核：Mode A（∄ coverage）義務分析+建議清單；Mode B（∃ hooks）品質稽核（衝突/死鎖/過設計）。"
argument-hint: "[skill-name | --all | --config | --recall {gate}]"
user-invocable: true
layer: 4
type: tool
context-cost: heavy
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-update, hook-archive, hook-sort, hook-link]
scope: core
---

# Hook Audit
## 定義
$$\text{HookAudit} = \text{ScopeResolve} \to \text{ModeDetect} \to \begin{cases}
\text{Mode A}: & \text{ObligationMap} \to \text{EGGrade} \to \text{HookCreateList} \to R_A \\
\text{Mode B}: & \text{QualityAudit}(A_1 + A_2 + A_3) \to R_B
\end{cases}$$
## 規則
$$R_1:\;\text{無 coverage 走義務分析（Mode A），已有 hooks 走品質稽核（Mode B），過度設計以 EG 判準標記}；\;∵\;\text{義務與品質兩種輸入需不同判準，混用會誤報}；\;\text{執行者：自律}$$
## 架構
`scripts/gate_recall.py`（漏擋率量測）、`references/gate-cases/{gate}.jsonl`（標註題庫）；關聯 hook-create、GlobalHooksLaw。

$$R_2\;(\text{GateRecallLaw}):\;\text{重要閘門改規則前後各量一次}\{\text{漏擋率},\text{誤擋率}\}；\;\text{題庫由未讀規則者出題，分 dev／holdout：改規則只看 dev 錯題，對外只報 holdout}\;(\text{看過內容}\Rightarrow\text{換題})；\;\neg\text{以 dev 數字宣稱變好}；\;\because\text{照題補句型}\Rightarrow\text{dev 必歸零，不代表擋得住沒看過的}；\;\text{執 }\texttt{gate\_recall.py}$$

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases}
skill\text{-name} & \to \text{Read}(\texttt{.claude/skills/\{name\}/SKILL.md}) \\
\texttt{--all} & \to \text{全量 skills，逐一 ModeDetect} \\
\texttt{--config} & \to \text{強制 Mode B（全量 hooks 品質稽核）} \\
\sim & \to \text{Ask}
\end{cases}$$

$$\texttt{--recall \{gate\}}\to\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/gate\_recall.py" \{gate\} --split holdout}\;(\text{除錯：}\texttt{--split dev --errors})\to\text{回報兩率＋95\% 區間，不進 Mode A／B}；\;\text{新增閘門}=\texttt{GATES}\text{ 加一筆＋一份題庫}$$

## Step 2: ModeDetect
$$\text{Coverage}(skill) = \{H_i \in \texttt{settings.json}[\text{hooks}] \mid H_i.\text{if\_glob} \cap \text{WritePaths}(skill) \neq \emptyset\}$$

$$\text{Mode} = \begin{cases}
\text{Mode A（義務分析）} & \text{Coverage}(skill) = \emptyset \quad \text{（∄ hooks 覆蓋此 skill）} \\
\text{Mode B（品質稽核）} & \text{Coverage}(skill) > 0 \vee \texttt{--config}
\end{cases}$$

## Mode A：義務分析（∄ coverage）
### A.1: ObligationMap
$$\text{Parse}(\text{SKILL.md steps}) \to \text{Classify}(T_{1..5}) \to \text{PositionTag}(\text{early} \mid \text{late})$$

$$T1(\text{Write 新檔}),\; T2(\text{FmUpdate}),\; T3(\text{*.json 索引}),\; T4(\text{*.log append}),\; T5(\text{status: completed|failed})$$

### A.2: EGGrade
$$\text{EG-High}(o) \Leftrightarrow o.type \in \{T1, T2, T3\} \wedge o.position = late \wedge o.failure \in \{\text{資料遺失},\; \text{索引不一致}\}$$

$$\text{Priority}(o) = \begin{cases}
P1 & \text{EG-High} \wedge coverage = none \\
P2 & \text{EG-High} \wedge coverage = partial \\
P3+ & \text{otherwise（不輸出建議）}
\end{cases}$$

### A.3: HookCreateList
$$R_A = \{o \mid \text{Priority}(o) \in \{P1, P2\}\} \to \text{/hook-create 參數清單（event + if + purpose）}$$

```
## Mode A — 義務分析: {skill}
| # | 義務操作 | Type | 位置 | EG | P |
|---|---------|------|------|----|---|

建議 hook-create 指令：
/hook-create --event {event} --if "{glob}" --purpose {purpose}
```

$$\sim\{P1 \cup P2\} \to R_A = \text{"義務覆蓋充足，無需新增 hook"}$$

## Mode B：品質稽核（∃ hooks）
$$\text{Mode B} = A_1(\text{Conflict}) + A_2(\text{Deadlock}) + A_3(\text{OverDesign}) + A_4(\text{GlobalHooksLaw}) \to R_B$$

$$A_1(\text{Conflict}) = \{(H_i, H_j) \mid H_i.event = H_j.event \wedge \text{PathOverlap}(H_i.\text{if},\; H_j.\text{if}) \wedge H_i.script \neq H_j.script\}$$

$$A_2(\text{Deadlock}) = \begin{cases}
\exists H_i: H_i.event = Stop \wedge \sim\!\text{Grep}(H_i.script,\; stop\_hook\_active) & \to \text{❌ 缺防死鎖 guard} \\
\exists H_i: \text{Write}(H_i.script,\; p) \wedge p \subseteq H_i.\text{if} & \to \text{❌ 無限循環}
\end{cases}$$

$$A_3(\text{OverDesign}) = \{H_i \mid \neg\text{EG-High}(H_i.\text{if\_glob})\} \quad \text{（Cost > Benefit 風險）}$$

### A4：GlobalHooksLaw 稽核（僅 `~/.claude/settings.json` 全域範疇）
$$\text{CommandFormat(scope)} = \begin{cases}
\text{專案層}\;(\texttt{.claude/settings.json}) & \to \texttt{python3 "\$CLAUDE\_PROJECT\_DIR/.claude/hooks/\{script\}"}\;\text{（變數展開，本節 A4 不適用，實例見本 repo settings.json）} \\
\text{全域層}\;(\texttt{\textasciitilde/.claude/settings.json}) & \to \texttt{python3 "\textasciitilde/.claude/hooks/\{script\}"}\;\text{（絕對路徑，以下 A4 判準強制）} \\
\text{plugin 層} & \to \texttt{python3 "\$\{CLAUDE\_PLUGIN\_ROOT\}/hooks/\{script\}"}
\end{cases}$$

$$\text{GlobalHooksLaw} = \begin{cases}
1. & \text{command 恆絕對路徑 } \texttt{~/.claude/hooks/…} \\
2. & \text{禁 } \texttt{\$\{CLAUDE\_PROJECT\_DIR\}}\text{（實測 = launch cwd 非專案根）} \\
3. & \text{禁相對路徑（基準 = cwd 且失敗靜默）} \\
4. & \text{statusLine：user-level CLI 實證生效；IDE/desktop 目視驗收留使用者（非阻塞）} \\
5. & \text{agents 可全域部署；skills 全域部署前恆過撞名掃描 Gate（Phase A/B 恆空）}
\end{cases}$$

$$A_4(\text{GlobalHooksLaw}) = \bigcup_{H_i \in \text{全域 hooks}} \begin{cases}
H_i.\text{script} \not\subseteq \texttt{~/.claude/hooks/…} & \to \text{❌ 違 \#1（非絕對路徑）} \\
\texttt{\$\{CLAUDE\_PROJECT\_DIR\}} \in H_i.\text{command} & \to \text{❌ 違 \#2（禁用變數）} \\
H_i.\text{command 含相對路徑片段} & \to \text{❌ 違 \#3（cwd 基準靜默失敗）} \\
\text{Grep}(H_i.\text{script},\; \texttt{\$\{CLAUDE\_PROJECT\_DIR\}}) & \to \text{❌ 腳本內殘留}
\end{cases}$$

```
## Mode B — 品質稽核: {scope}
A1 Conflicts:      {✅ 無 | ⚠️ N 個}  {說明 + /hook-update 建議}
A2 Deadlock:       {✅ 無 | ❌ N 個}  {script + 問題 + /hook-update 建議}
A3 OverDesign:     {✅ 無 | ⚠️ N 個}  {hN + SESE 依據 + /hook-archive 建議}
A4 GlobalHooksLaw: {✅ 無 | ❌ N 個}  {hN + 違反條號 + /hook-update 建議}
```

$$\delta(\text{hook-audit}) = \text{ScopeResolve} \to \text{ModeDetect}(\text{Coverage}=\emptyset \to A,\; >0 \to B) \to \begin{cases} A: \text{ObligationMap} \to \text{EGGrade} \to \text{HookCreateList}(P1/P2) \\ B: A_1[\text{Conflict}] + A_2[\text{Deadlock}] + A_3[\text{OverDesign}] + A_4[\text{GlobalHooksLaw}] \end{cases} \to R_{A|B}$$
