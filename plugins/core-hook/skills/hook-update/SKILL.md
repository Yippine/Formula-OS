---
name: hook-update
description: hook-update
desc-omitted: grammar
argument-hint: "[hN] [--event {event}] [--if {glob}] [--matcher {pattern}] [--purpose {desc}]"
user-invocable: true
layer: 4
type: crud
context-cost: medium
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-read, hook-archive, hook-link, hook-audit]
scope: core
---

# Hook Update
## 定義
$$\text{HookUpdate} = \text{TargetResolve} \to \text{CurrentLoad} \to \text{DeltaApply} \to \text{AuditCheck} \to \text{AutoRepair} \to \text{SettingsWrite} \to \text{IndexSync} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{New = Current ⊕ Δ，未指定欄位保持不變}\;\text{∵ 最小變更｜執 自律}$$
$$R_2:\;\text{改 event 會根本改變行為，必過 hook-audit Mode B（衝突／死結／過度設計）}\;\text{∵ 事前稽核勝過事後追查｜執 hook-audit}$$
$$R_3:\;\text{自動修復至多 3 輪，仍有 Issues 即中止並列殘餘交使用者；archive 不自動決策}\;\text{∵ 無界迭代不收斂｜執 自律}$$
$$R_4:\;\text{settings.json 以讀→改→整體寫回，非 patch}\;\text{∵ 避免部分寫壞｜執 自律}$$
$$R_5:\;\text{hN 以 script 命名前綴定位；索引缺則先 hook-link --init}\;\text{∵ 定位規則單一｜執 自律}$$
## 架構
`settings.json` hooks[] ←→ `.claude/hooks/{script}`（--purpose 改名）→ hook-audit Mode B → `hook-index.json`（缺則 hook-link --init）
## Step 1: TargetResolve
$$\text{Target} = \text{args}[hN] \mid \text{Ask}(\text{/hook-sort 查看清單})$$

$$\sim\!\exists\;\text{hN in settings.json} \to \text{Abort} + \text{"hook 不存在"}$$
## Step 2: CurrentLoad
$$\text{Current} = \texttt{settings.json}[\text{hooks}][hN] = \{event,\; matcher?,\; if?,\; script\}$$

> 定位方式：掃描 hooks[]，找到 script 命名前綴 = hN 的 entry（如 `h1_post_verify.py` → hN = h1）
## Step 3: DeltaApply
$$\Delta = \begin{cases}
\texttt{--event} & \to \text{更新 event 類型（⚠️ 會根本改變 hook 行為，自動觸發 hook-audit Mode B）} \\
\texttt{--if} & \to \text{更新 if\_glob（監控路徑）} \\
\texttt{--matcher} & \to \text{更新 matcher（PostToolUse 工具名稱過濾器）} \\
\texttt{--purpose} & \to \text{重命名 script（h\{N\}\_\{event\}\_\{new-purpose\}.py）+ 更新 settings.json}
\end{cases}$$

$$\text{New} = \text{Current} \oplus \Delta \quad \text{（∆ 中未指定的欄位保持不變）}$$

> `Replace(hN → New)` = 在 settings.json hooks[] 中找到 hN 對應 entry，整體替換為 New 的欄位值，其餘 hooks 不動
## Step 4: AuditCheck（呼叫 hook-audit Mode B）
$$\text{AuditCheck} = \text{hook-audit Mode B}(\text{scope} = hN) \to \{A_1(\text{Conflict}),\; A_2(\text{Deadlock}),\; A_3(\text{OverDesign})\}$$

$$\text{Issues} = A_1 \cup A_2 \cup A_3$$

## Step 5: AutoRepair（自動鏈修復，max\_iter = 3）

$$\text{AutoRepair} = \begin{cases}
\text{Issues} = \emptyset & \to \text{繼續 SettingsWrite} \\
\text{Issues} \neq \emptyset & \to \text{AI 推薦修復方案} \to \text{應用修復} \to \text{重新 AuditCheck} \to \text{迭代}
\end{cases}$$

$$\text{MaxIter}: \text{最多 3 次自動修復迭代} \to \text{第 3 次後若仍有 Issues} \to \text{中止 + 輸出殘餘問題清單（使用者決策）}$$

> 自動修復邊界：AI 可自動解決路徑不重疊 → 縮小 if\_glob；不可自動決策 archive 操作（需使用者確認）

## Step 6: SettingsWrite

$$\text{SettingsWrite} = \text{Read}(\texttt{settings.json}) \to \text{Replace}(\text{hooks}[hN] \to \text{New}) \to \text{Write}(\texttt{settings.json})$$

> Write = 將修改後的完整 settings.json 回寫（非 patch，讀→改→整體寫回）

## Step 7: IndexSync

$$\exists\;\texttt{hook-index.json} \to \text{Update}(hN \text{ entry：New 的欄位})$$

$$\sim\!\exists \to \text{hook-link --init} \to \text{Update}(hN \text{ entry：New 的欄位})$$

## Step 8: Confirm

```
✅ Hook Updated: {hN}

Field    Before          After
event    {old}           {new | unchanged}
if       {old | —}       {new | unchanged}
matcher  {old | —}       {new | unchanged}
purpose  {old}           {new | unchanged}

Audit:   {✅ 無問題 | ⚠️ 已自動修復 N 次 | ❌ 殘餘問題 M 個（列出）}
```

---

$$\delta(\text{hook-update}) = \text{TargetResolve} \to \text{CurrentLoad}(\text{by hN prefix}) \to \text{DeltaApply}(\text{--event/if/matcher/purpose}) \to \text{AuditCheck}(\text{Mode B}) \to \text{AutoRepair}(\text{max 3}) \to \text{SettingsWrite}(\text{讀→改→整體寫回}) \to \text{IndexSync}(\sim\!\exists \Rightarrow \text{--init first}) \to \text{Confirm}$$
