---
name: gitignore-clean
description: "移除 git cache 中應被 .gitignore 的已追蹤檔案：DryRun → Confirm → git rm --cached。"
layer: 5
blocked-by: []
blocks: []
references: []
related: [gitignore-sync]
type: tool
context-cost: medium
destructive: true
disable-model-invocation: true
user-invocable: true
scope: tool
---
# gitignore-clean
## 定義
$$\text{gitignore-clean} = \text{DryRun} \to \text{Review} \to \text{Confirm} \to \text{Execute} \to \text{Status}$$
## 規則
$$R_1: \text{Execute 前必經 DryRun 與使用者 Confirm，只移出 cache 不刪工作樹檔案} \;\because\; \text{移除追蹤為破壞性操作}（\text{自律；destructive: true}）$$
## 架構
無腳本／hook；純流程 skill，呼叫 git 指令；related gitignore-sync
## 流程
## Steps
$$\text{DryRun}: \texttt{git ls-files --ignored --exclude-standard} \to F_{pending}$$

$$\text{Review}: F_{pending} = \emptyset \to \text{結束（cache 已同步）} \mid F_{pending} \neq \emptyset \to \text{展示清單}$$

$$\text{Confirm}: \text{詢問確認} \to \begin{cases} \text{拒絕} & \to \text{中止} \\ \text{確認} & \to \text{Execute} \end{cases}$$

$$\text{Execute}: \texttt{git ls-files --ignored --exclude-standard -z | xargs -0 git rm --cached}$$

$$\text{Status}: \texttt{git status} \to \text{摘要（N 個檔案已移除自 cache）}$$
## Confirm
```
✅ gitignore-clean 完成
已清除 N 個 tracked 但應被 ignore 的檔案
→ 建議執行 git add . 重新整理 staging area
```

---

$$\delta(\text{gitignore-clean}) = \text{DryRun}(F_{pending}) \to \text{Review}(\emptyset \mid \text{list}) \to \text{Confirm} \to \text{Execute}(\texttt{git rm --cached}) \to \text{Status}$$
