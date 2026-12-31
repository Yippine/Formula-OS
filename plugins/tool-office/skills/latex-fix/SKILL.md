---
name: latex-fix
description: latex-fix
desc-omitted: grammar
layer: 5
blocked-by: []
blocks: []
references: []
related: []
type: tool
context-cost: light
user-invocable: true
scope: tool
---
# LaTeX Fix
## 定義
$$\text{LatexFix} = \text{SourceResolve} \to \text{ErrorLocate} \to \text{Fix} \to \text{Write}(\texttt{\{CWD\}/latex-fixed.md}) \to \text{Confirm}$$
## 規則
$$R_1: \text{Fix}=\arg\min|\Delta|\;\text{s.t.}\;\text{語意等價}\wedge\text{KaTeX-valid}\;\because\;\text{只修錯誤點才不改數學原意}\;[\text{自律}]$$
$$R_2: \text{輸出 latex-fixed.md 僅含修正後 LaTeX，無說明文字}\;\because\;\text{可直接貼回使用}\;[\text{自律}]$$
## 架構
無腳本／hook；純流程 skill，輸出 `{CWD}/latex-fixed.md`。
## Step 1: SourceResolve
$$\text{Input} = \underbrace{\text{broken LaTeX block}}_{\text{含 \$\$ \ldots \$\$ 原文}} \oplus \underbrace{\text{KaTeX error message}}_{\texttt{ParseError: KaTeX parse error\ldots}}$$

> 若 Input 為空 → Ask：「請貼入 LaTeX 內容 + 錯誤訊息」
## Step 2: ErrorLocate
$$\text{ErrorLocate}(e) = \text{position}(e) \to \text{Span}(\text{ctx}_{-5..+5\text{chars}}) \to \text{SemanticClass}(e)$$

$$\text{SemanticClass} \in \{\text{UnsupportedCmd},\; \text{IllegalChar},\; \text{MissingBrace},\; \text{EnvMismatch},\; \text{UnexpectedToken}\}$$

> SemanticClass 僅引導推理方向，不作為規則枚舉表。
## Step 3: Fix
$$\text{Fix}(\text{block},\; e) = \underset{\text{MinimalEdit}}{\operatorname{argmin}}\;|\Delta(\text{block})|\quad \text{s.t.}\quad \text{SemanticEquiv} \wedge \text{KaTex-valid}$$

$$\text{約束}: \begin{cases}
\text{語意等價} & \text{數學 / 文字表達不變} \\
\text{最小改動} & \text{只修錯誤點，不重寫無關部分} \\
\text{無上下文} & \text{輸出內容不含解釋說明，只有修好的 LaTeX}
\end{cases}$$
## Step 4: Write
$$\text{Write}(\texttt{\{CWD\}/latex-fixed.md}) = \text{完整修正後內容（無前言・無後記・無說明文字）}$$

> 路徑錨定於 primary working directory（非 skill 目錄）
> `latex-fixed.md` 已存在 → 直接覆寫（每次執行視為獨立任務）
## Confirm
```
✅ LaTeX Fix 完成
Path: {CWD}/latex-fixed.md
Fixed: {一行錯誤摘要}
```
---
$$\delta(\text{latex-fix}) = \text{Input}(\text{broken LaTeX} \oplus \text{KaTeX error}) \to \text{ErrorLocate}(\text{SemanticClass}) \to \text{MinimalFix} \to \text{Write}(\texttt{\{CWD\}/latex-fixed.md})$$
