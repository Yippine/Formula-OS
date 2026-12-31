---
name: skills-consistency
description: "跨 skill 設計一致性/對稱性動態診斷器。AI auto-trigger before defining schema/dir structure/process pattern。"
user-invocable: true
layer: 4
blocked-by: []
blocks: []
type: tool
context-cost: heavy
references:
  - skills-contract
related:
  - skill-audit
scope: core
---
# skills-consistency
## 定義
$$\text{SkillConsistency}:\;\text{設計觸發點（schema｜目錄｜流程）}\to\text{Classify}\to\text{Compare}\to\text{Decision}\to\text{Document}$$
## 規則
$$R_1:\;\text{Compare}=\text{具體差異（行數｜欄位名）}\wedge\text{Deviation}\Rightarrow\text{Reason 必填}；\;∵\;\text{模糊描述無法驗證差異是否合理}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{scripts/peer\_lint.py}\text{＝Symmetry 機械檢查（同族六原子缺欄、name 與目錄不同）；無 hook，Grep contracts＋skills、PeerGroup 取自}\;\texttt{skills-contract}；\;\text{姊妹}\;\texttt{skill-audit}$$
$$\text{SkillConsistency} = \text{IssueDetect} \to \text{Classify} \to \text{FindReference} \to \text{Compare} \to \text{Decision} \to \text{Document}$$
## 流程
$$\text{IssueDetect}: \text{觸發點} \in \{\text{schema 欄位定義} \mid \text{目錄結構設計} \mid \text{流程模式建立}\}$$

$$
\text{Classify}: \text{IssueType} = \begin{cases}
\text{Consistency} & \to \text{既有定義已存在，應照用 SSOT，不重定義} \\
\text{Symmetry} & \to \text{peer 不一致但非必要，應對齊 peer group} \\
\text{Justified Deviation} & \to \text{有合理差異，強制調研 + 說明}
\end{cases}
$$

$$
\text{FindReference}: \begin{cases}
\text{Consistency} & \to \text{Grep}(\text{contracts} + \text{skills},\; \text{existing definition}) \\
\text{Symmetry} & \to \text{PeerGroup}(\text{entity name from skills-contract}) \to \text{逐一比對 peer SKILL.md} \\
\text{Deviation} & \to \text{技術 + 設計原因深度調研}
\end{cases}
$$

$$\text{Compare}: \text{具體差異}(\text{行數} \mid \text{欄位名}),\quad \text{不接受模糊描述}$$

$$R_2: \text{Decision}: \text{照用} \mid \text{對齊至}\; X \mid \text{差異化（Reason 必填）}$$

$$\text{Document}: \text{Decision} \to \text{目標 SKILL.md 備註} \mid \text{contract 段落}$$
## Output
```
✅ Consistency Check: {trigger_description}

Type:       {Consistency | Symmetry | Justified Deviation}
Reference:  {skill-name:行數 | contract-name:段落}
Peer Group: {peer list}（Symmetry 才顯示）
Diff:       {具體差異說明}
Decision:   {照用 | 對齊至 X | 差異化}
Reason:     {差異化理由，必填}
Document:   {寫入位置：SKILL.md#備註 | contract}
```

---

$$\delta(\text{skills-consistency}) = \text{IssueDetect} \to \text{Classify}(\text{Consistency} \mid \text{Symmetry} \mid \text{Deviation}) \to \text{FindReference} \to \text{Compare} \to \text{Decision}(\text{Reason?}) \to \text{Document}$$
