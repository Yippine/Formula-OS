---
name: skills-context-budget
description: "計算並更新 SLASH_COMMAND_TOOL_CHAR_BUDGET：執行 calc-budget.py 實測 Σ真實字元 × 1.2，免對話期估算。"
argument-hint: "[--apply?] [--global?]"
user-invocable: true
layer: 5
type: tool
context-cost: light
blocked-by: []
blocks: []
references: [scripts/calc-budget.py]
related: [skills-sync]
scope: core
---
# Skills Context Budget
## 定義
$$\text{SkillsContextBudget}:\;[\texttt{--apply}][\texttt{--global}]\to\texttt{calc-budget.py}\;\text{實測}\to\texttt{SLASH\_COMMAND\_TOOL\_CHAR\_BUDGET}$$
## 規則
$$R_1:\;\text{Apply}\;\text{僅在使用者 [confirm] 後寫入 settings}；\;∵\;\text{預算影響所有 skill 描述載入}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{scripts/calc-budget.py}\;(\text{SSOT，}\Sigma\text{real\_chars}\times1.2)\to\texttt{settings}\;env；\;\text{related}\;\texttt{skills-sync}；\;\text{無 hook}$$
## 流程
$$\text{SkillsContextBudget} = \text{RunScript} \to \text{ConfirmGate} \to \text{Apply} \to \text{Confirm}$$

> **實測式（SSOT = `scripts/calc-budget.py`）**，取代舊「count × 146 × 1.2」估算式。
> 空 desc（GrammarDerivable）自然計 0，無需特判；不消耗對話 token 重掃。

$$R_2: n = \lceil \big(\textstyle\sum_i \text{len}(\text{desc}_i) + \sum_i \text{len}(\text{name}_i) + 4\,n_{\text{skill}}\big) \times 1.2 \rceil$$
## Step 1: RunScript（dry-run 取得建議值）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/calc-budget.py
```

輸出 skill 數 / desc·name 字元 / rendered / budget。掃描 `.claude/skills/*/SKILL.md`（排除 `archived/` 與不進清單的 `disable-model-invocation: true`）。
## Step 2: ConfirmGate
顯示 `current（settings 現值）→ new（腳本建議值）`，等 **[confirm]**。現值低於建議值可能是刻意壓低（把省下的 context 留給工作），先查該行的 git 紀錄再決定，不直接調高。
## Step 3: Apply

```bash
# project（預設）
python3 ${CLAUDE_SKILL_DIR}/scripts/calc-budget.py --apply
# 全域
python3 ${CLAUDE_SKILL_DIR}/scripts/calc-budget.py --apply --global
```

寫入 `env.SLASH_COMMAND_TOOL_CHAR_BUDGET`（缺 env 區塊則自動建立）。

## Step 4: Confirm

回報 `{old} → {new}` + Target 檔 + 提示 `restart claude` reload。

> `--json` 旗標供其他 skill/腳本機器讀取。

---

$$\delta(\text{skills-context-budget}) = \text{RunScript}(\texttt{calc-budget.py}：\Sigma\text{real\_chars}\times1.2) \to \textbf{[confirm]} \to \text{Apply}(\texttt{--apply[ --global]}) \to \text{Confirm}$$
