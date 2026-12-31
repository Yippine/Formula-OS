---
name: stack-pack-create
description: "指名技術棧→依 StackPackLaw 生 stack.yaml／掛格表／checks.yaml 骨架，AI 依 skill 描述落格，系統球自動掛載。"
layer: 2
type: tool
context-cost: light
user-invocable: true
argument-hint: "{stack} [--apply]"
blocked-by: []
blocks: []
references: [system-sphere-contract, frappe-contract/references/stack.yaml, frappe-contract/references/ss-mount-table.md, frappe-contract/references/checks.yaml]
related: [stack-pack-audit, skill-create, task-run]
scope: core
---
# Stack Pack Create（技術棧接入系統球）
## 定義
$$\text{StackPackCreate}(x) = \text{Guard}(\exists\,x\text{-contract}) \to \text{Scaffold} \to \text{Mount}(\text{AI 落格}) \to \text{Checks} \to \text{stack-pack-audit}(x) \to \text{Confirm}$$
$$\text{SSOT}：\text{system-sphere-contract §五 StackPackLaw（六件）}；\;\text{範本}=\texttt{frappe-contract/references/\{stack.yaml, ss-mount-table.md, checks.yaml\}}$$
## 規則
$$R_1:\;\neg\exists\,x\text{-contract}\to\textbf{ABORT}；\;\text{既有檔不覆寫}；\;∵\;\text{scaffold 只補骨架，不毀人工內容}；\;\texttt{stack\_pack\_scaffold.py}$$
$$R_2:\;\forall\,s\in x\text{-*}\to\sigma(p,c)\;\text{唯一主格}；\;∵\;\text{一 skill 兩格＝兩個真相}；\;\text{AI 落格（自律）}$$
$$R_3:\;\text{完成}\iff\texttt{stack-pack-audit}\;6/6\wedge\text{未掛格}=\emptyset；\;∵\;\text{只有稽核器看得到缺件}；\;\texttt{stack-pack-audit}$$
## 架構
`scripts/stack_pack_scaffold.py`（dry-run → `--apply`）→ `stack.yaml`／掛格表／`checks.yaml`；驗收＝`stack-pack-audit`；範本＝`frappe-contract/references/`；SSOT＝system-sphere-contract §五。
## Step 1–2：Guard · Scaffold
$$\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/stack\_pack\_scaffold.py" \{x\}}\;(\text{dry-run}) \to \texttt{--apply}；\;\neg\exists\,x\text{-contract} \to \textbf{ABORT}\;\text{並建議先 skill-create 該 contract}；\;\text{既有檔不覆寫}$$
## Step 3：Mount（AI 落格）
$$\forall\,s \in x\text{-*}: \text{Read}(s.\text{description}) \to \sigma(p,c)\;\text{唯一主格} \to \text{填 §1 表}；\;\text{空格}\to\text{註明交 }\texttt{agent-role-ss-\{階段\}}；\;\text{填畢刪「待落格」節}$$
## Step 4：Checks · detect
$$\text{entry audit skill 的檢查項} \to \texttt{checks.yaml}\{id,\,level,\,fix[],\,fix\_class\in\{safe,needs\text{-}review\},\,cell\}；\;\text{stack.yaml.detect} \leftarrow \text{專案特徵檔（依賴名／設定檔）}；\;\neg\exists\;\text{audit skill} \to \text{提示 skill-create }x\text{-…-audit}$$
## Step 5：Verify · Confirm
$$\texttt{stack-pack-audit}\;\text{該列 6/6 且未掛格}=\emptyset \to \text{完成}；\;\text{否則列缺件}$$
```
✅ StackPack: {x}  {score}/6
寫入: {路徑逐行}
未掛格: {skills | —}
```
$$\delta(\text{stack-pack-create}) = \text{Guard}(x\text{-contract}) \to \text{scaffold.py}(\text{dry-run}\to\text{apply，不覆寫}) \to \text{AI 落格}(\sigma(p,c)\;\text{唯一主格}) \to \text{checks.yaml}+\text{detect} \to \text{stack-pack-audit}(6/6)$$
