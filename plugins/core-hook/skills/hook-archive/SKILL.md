---
name: hook-archive
description: "廢棄 hook：從 settings.json 移除並移至 hooks/archived/。User-only。"
argument-hint: "[hN] [--reason {廢棄原因}]"
user-invocable: true
layer: 4
type: crud
context-cost: light
destructive: true
blocked-by: [hooks-contract]
blocks: []
references: [hooks-contract]
related: [hook-create, hook-read, hook-update, hook-link, hook-sort]
scope: core
---

# Hook Archive
## 定義
$$\text{HookArchive} = \text{TargetResolve} \to \text{ReasonCapture} \to \text{SettingsRemove} \to \text{ScriptArchive} \to \text{IndexMark} \to \text{Confirm}$$

> `disable-model-invocation: true`：廢棄 hook 為不可逆配置操作，必須由使用者顯式觸發。
## 規則
$$R_1:\;\text{封存＝移到 hooks/archived/，不刪除}\;\text{∵ Archive ≠ Delete，可由 hook-create 重掛｜執 自律}$$
$$R_2:\;\text{Reason 必填，缺則 Abort}\;\text{∵ 無理由的下架不可追溯｜執 自律}$$
$$R_3:\;\text{settings.json 以讀→移除 entry→整體寫回，非 patch}\;\text{∵ 避免部分寫壞｜執 自律}$$
$$R_4:\;\text{索引缺則先 hook-link --init 再標 archived}\;\text{∵ 索引須與 settings 同步｜執 自律}$$
$$R_5:\;\text{僅使用者觸發}\;\text{∵ 移除 hook 為不可逆配置變更｜執 自律}$$
## 架構
`settings.json` hooks[] ↔ `.claude/hooks/{script}` → `.claude/hooks/archived/`；`hook-index.json`（缺則 hook-link --init）；相關 hook-create／read／update／link／sort
## Step 1: TargetResolve
$$\text{Target} = \text{args}[hN] \mid \text{Ask}$$

$$\sim\!\exists\;\text{hN in settings.json} \to \text{Abort} + \text{"hook 不存在，/hook-sort 查看清單"}$$
## Step 2: ReasonCapture
$$\text{Reason} = \text{args}[\texttt{--reason}] \mid \text{Ask}(\text{廢棄原因是什麼？})$$

$$\sim\!\text{Reason} \to \text{Abort} + \text{"廢棄理由必填，確保可追溯"}$$
## Step 3: SettingsRemove
$$\text{SettingsRemove} = \text{Read}(\texttt{settings.json}) \to \text{Remove}(\text{hooks}[hN]) \to \text{Write}(\texttt{settings.json})$$

> Write = 將移除對應 entry 後的完整 settings.json 回寫（非 patch）
## Step 4: ScriptArchive
$$\text{ArchiveDir} = \texttt{.claude/hooks/archived/}$$

$$\text{ScriptArchive} = \text{Move}(\texttt{.claude/hooks/\{script\}},\; \texttt{.claude/hooks/archived/\{script\}})$$

> 封存至 archived/ 後腳本仍可審查，需要還原時從 archived/ 移回並呼叫 hook-create 重新掛載

## Step 5: IndexMark

$$\exists\;\texttt{hook-index.json} \to \text{Update}(hN,\; \{archived: true,\; archived\_reason: \text{Reason},\; archived\_at: today\})$$

$$\sim\!\exists \to \text{hook-link --init} \to \text{Update}(hN,\; \{archived: true,\; archived\_reason: \text{Reason},\; archived\_at: today\})$$

## Step 6: Confirm

```
🗄️ Hook Archived: {hN}

Script:   .claude/hooks/archived/{script_name}  （已封存）
Reason:   {廢棄理由}
Settings: hooks[] entry 已移除
Status:   {archived | 索引未建立}
```

---

$$\delta(\text{hook-archive}) = \text{TargetResolve} \to \text{ReasonCapture}(\text{必填}) \to \text{SettingsRemove}(\text{讀→移除→回寫}) \to \text{ScriptArchive}(\texttt{hooks/archived/}) \to \text{IndexMark}(\sim\!\exists \Rightarrow \text{--init first},\;\text{archived} + \text{reason} + \text{at}) \to \text{Confirm}$$
