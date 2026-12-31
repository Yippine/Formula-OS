---
name: ai-core-update
description: "Layer 0 修復（需確認門）：desc精煉/trigger衝突解決/封存/contract補丁。"
argument-hint: |
  fix desc [--all-critical]
  fix triggers
  archive [--zombie|--dead|--orphan]
  patch contracts
user-invocable: true
layer: 0
blocked-by: []
blocks: []
references: [ai-core-audit, ai-core-contract, skills-contract]
related: [ai-core-audit, skill-audit, skill-archive]
type: crud
context-cost: heavy
destructive: true
scope: core
---

# AI Core Update
## 定義
$$\text{UpdateMission} = \text{AuditInput} \to \text{ConfirmGate} \to \text{FixExec} \to \text{NextAction}$$
## 規則
$$R_1\;(\text{ConfirmGate}):\;\forall\,\text{SubCmd with side-effects}\xrightarrow{\text{MUST}}\text{列出擬修改清單}\to\text{使用者確認}\to\text{執行}；\;\text{輸入取自 }\texttt{ai-core-audit}\text{ 報告（它讀、本 skill 寫）}；\;∵\;\text{讀寫分離，寫入須使用者同意}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{NextAction 於每個 SubCmd }\text{末尾輸出}；\;∵\;\text{使用者須知下一步}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；契約 skills-contract、ai-core-contract；上游 ai-core-audit
## Step 1: SubCmdResolve
$$\text{SubCmd} = \begin{cases}
\texttt{fix desc [--all-critical]} & \to \text{DescRewrite}(\text{desc\_chars} > \text{CharLimit}(\text{Type}(s))) \\
\texttt{fix triggers} & \to \text{ConflictResolve} \to \textbf{[confirm]} \\
\texttt{archive [--zombie|--dead|--orphan]} & \to \text{LifecycleClean} \\
\texttt{patch contracts} & \to \text{ContractEnforce} \to \textbf{[confirm]}
\end{cases}$$

## Step 2: FixExec
$$\text{DescRewrite}(s): \text{Compress}(\text{觸發詞保留},\;\text{說明壓縮},\;\text{範例} \to \text{body}) \to \text{desc\_chars}(s) \leq \text{CharLimit}(\text{Type}(s))$$

$$\text{CharLimit SSOT}: \texttt{skills-contract}\;\text{Law 14}$$

$$\text{ConflictResolve}: \forall (s,s') \in \text{TriggerConflicts} \to \text{Propose}(\text{唯一化觸發詞}) \to \textbf{[confirm]} \to \text{skill-update}$$

$$\text{LifecycleClean}: \textbf{[confirm: MUST]} \to \begin{cases} \texttt{--zombie} & \text{git\_days} > 90 \wedge \text{ref\_count} = 0 \\ \texttt{--dead} & \text{body\_empty} \wedge \text{ref\_count} = 0 \\ \texttt{--orphan} & \text{ref\_count} = 0 \end{cases} \to \text{skill-archive}$$

$$\text{ContractEnforce}: \text{Read}(HL_{1..6}) \to \text{Scan(所有 skills)} \to \text{Propose}(\text{缺失欄位清單}) \to \textbf{[confirm]} \to \text{BatchUpdate}$$
## Step 3: NextAction（每個 SubCmd 末尾必須輸出）
| SubCmd 完成 | → Next Action |
|------------|---------------|
| `fix desc` | `/ai-core-update fix triggers`（衝突解決）|
| `fix triggers` | `/ai-core-update archive --orphan` |
| `archive` | `/ai-core-update patch contracts` |
| `patch contracts` | `/ai-core-audit report`（before/after 驗證）|

---

$$\delta(\text{ai-core-update}) = \text{AuditInput} \to \text{ConfirmGate}(\text{MUST}) \to \text{FixExec}(\text{desc/triggers/archive/patch}) \to \text{NextAction}(\text{ai-core-audit report})$$
