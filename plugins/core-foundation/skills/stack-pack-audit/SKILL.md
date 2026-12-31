---
name: stack-pack-audit
description: "一次排查 FOS 全部技術棧 skill 家族的 StackPack 六件與掛格覆蓋，列缺件與候選家族。唯讀。"
layer: 4
type: tool
context-cost: light
user-invocable: true
argument-hint: "[--json]"
blocked-by: []
blocks: []
references: [system-sphere-contract]
related: [stack-pack-create, ai-core-audit]
scope: core
---
# Stack Pack Audit（技術棧接入完整度）
## 定義
$$\text{StackPackAudit} = \text{Scan}(\{x \mid \exists\,x\text{-contract} \wedge x \notin \text{核心契約}\}) \times \text{六件}(\texttt{stack.yaml},\,\text{掛格表},\,\texttt{checks.yaml},\,\text{入口 audit},\,\text{遙測},\,\text{退場}) + \text{未掛格}(x\text{-*}) + \text{候選家族}(\geq 4\;\text{同前綴無 contract})$$
$$\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/stack\_pack\_audit.py" [--json]} \to \text{表}；\;\text{唯讀，不改檔}$$
$$\text{後續}: score<6 \vee \text{未掛格}\neq\emptyset \to \text{建議 }\texttt{/stack-pack-create \{x\}}；\;\text{候選家族是否屬技術棧} \to \text{列給使用者判，不自動接入}$$
$$\delta(\text{stack-pack-audit}) = \text{Scan}(x\text{-contract} \setminus \text{核心}) \to \text{六件}\times\text{未掛格} \to \text{候選家族} \to \text{建議 stack-pack-create}$$
## 規則
$$R_1:\;\text{StackPackAudit}=\text{唯讀}（\text{不改檔}）；\;∵\;\text{稽核與修復分離，修復走 stack-pack-create}；\;\text{stack\_pack\_audit.py（無寫入）}$$
$$R_2:\;\text{候選家族是否屬技術棧}\to\text{列給使用者判}，\neg\text{自動接入}；\;∵\;\text{≥4 同前綴只是啟發式}；\;\text{自律}$$
## 架構
`scripts/stack_pack_audit.py` → 表；score<6 或未掛格 → `stack-pack-create`；references＝system-sphere-contract；related＝ai-core-audit。
## 流程
$$P:\;\text{Scan}\to\text{六件}\times\text{未掛格}\to\text{候選家族}\to\text{建議 stack-pack-create}\;(R_1,R_2)$$
