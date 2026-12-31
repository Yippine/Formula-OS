---
name: skill-def-template
description: "FOS skill 骨架模板：SKILL.md＝定義／規則／架構／流程四段，規則≤7 條不變式，案例進 cases.ndjson；create／update／audit 共用。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, formula-contract, skills-contract]
related: [skill-create, skill-update, skill-audit, rule-ledger-template, distill-audit]
type: template
context-cost: light
iteration: converge
scope: core
---

# skill-def-template（skill＝FormulaDef⟨D,R,A,P⟩）

## 定義

$$\text{Skill}(s)=\langle D_s,R_s,A_s,P_s\rangle；\;\text{SSOT}=\texttt{formula-contract}\;\text{RefineLaw}；\;\text{案例}=\texttt{\{s\}/resources/ledgers/cases.ndjson}\notin s$$

## 規則

$$R_1:\;D_s=\text{一行式：}s\;\text{是什麼（輸入}\to\text{輸出）}；\;\text{說不出一行}\Rightarrow\text{職責不單一，先拆}$$

$$R_2:\;R_s=\{\phi_1..\phi_k\},\;k\le7；\;\phi_i=\text{不變量（數學式）}\oplus\text{∵ 一句}\oplus\text{執行者（hook id｜自律）}；\;\phi_i\not\ni\{\text{日期},\text{原話},\text{逐案 ❌}\}（\texttt{formula-contract}\;R_2,R_4；\text{量測}=rs\;\text{含 log 分項}）$$

$$R_3:\;A_s=\{\text{scripts},\text{hooks},\text{references},\text{ledgers}\}\times\text{關係}；\;\text{只列名與連線，細節進 references}$$

$$R_4:\;P_s=\text{Step}_1\to\cdots\to\text{Step}_n；\;\text{每步引用}\;\phi_i\;\text{而非重述}$$

$$R_5\;(\text{Update}):\;c_{new}\in S(\phi_i)\Rightarrow\text{只記 cases}；\;c_{new}\notin\textstyle\bigcup S(\phi_i)\Rightarrow\text{先 review }\langle D,R,A,P\rangle\text{ 哪一格錯}\to\text{改該格}（\text{重切 MECE}），\neg\text{加條}；\;k>7\Rightarrow\texttt{/task-run -w refine}\;\text{合併}$$

$$R_6\;(\text{Migrate 驗收}):\;\Delta rs<0\;\wedge\;\Delta\text{lines}\le0\;\wedge\;P_s\;\text{只引用}\;\phi_i（\text{與 }R_s\text{ 不重述}）\;\wedge\;\neg\text{為壓分改標點／換字}；\;∵\;rs\text{ 只量規則海症狀，搬走補丁卻不併律＝分數歸零、檔反變長}；\;\text{執行者＝refine\_lint drap＋派工驗收}$$

## 架構

| 格 | 位置 | 守門 |
|---|---|---|
| D | `# 標題` 下 `## 定義` 一行式＋frontmatter `description` | h43 DRAP（Write／Edit＋commit）＋A13 |
| R | `## 規則` φ₁..φₖ | h43 RefineGate（rs 只降不升）＋A13 |
| A | `## 架構` 表 | h43 DRAP＋A13 |
| P | `## 流程`（或既有 `## Step n`） | h43 DRAP＋A13 |
| 案例 | `resources/ledgers/cases.ndjson` `{law,date,src,quote,why}` | distill-audit CasesLaw |

```skeleton
# {名稱}
## 定義
## 規則
## 架構
## 流程
```

## 流程

$$\texttt{skill-create}\to\text{套本骨架}\;|\;\texttt{skill-update}\to R_5\;|\;\texttt{skill-audit}\to A_{13}=\texttt{refine\_lint.py drap}\;\wedge\;rs\to\texttt{git commit}\to\texttt{h43}$$
