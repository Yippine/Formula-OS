---
name: text-punctuate
description: text-punctuate
desc-omitted: grammar
type: tool
context-cost: light
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: []
scope: tool
---
# Text Punctuate
## 定義
$$\text{TextPunctuate} = \text{SourceResolve} \to \text{Punctuate}(\text{zh-TW}) \to \text{Output}$$
## 規則
$$R_1: \text{原文字詞} \to \text{完整保留，不增刪文字}$$
$$R_2: \text{標點集合} = P_{\text{zh}}，\text{不使用西式標點（不用 , . ! ?）}$$
$$R_3: \text{優先級} = \text{流暢度} \geq \text{語意清晰} \geq \text{韻味}$$
$$R_4: \text{段落} \to \text{依語意自然分段，長句優先斷句}$$
## 架構
無腳本／hook；純流程 skill
## Step 1: SourceResolve
$$\text{Source} = \text{args（直接貼上）} \mid \text{Ask}$$

## Step 2: Punctuate（zh-TW）
$$\text{Punctuate}(t) = t \oplus P_{\text{zh}},\quad P_{\text{zh}} = \{。，、；：「」！？…—\}$$

> 保留原文字詞，僅添加中文標點符號，使語意清晰、閱讀流暢、兼顧韻味。不增刪任何文字。

## Step 3: Output
$$\text{Output} = \text{直接回覆含標點原文，無多餘說明}$$

---

$$\delta(\text{text-punctuate}) = \text{Source}(\text{paste}) \to \text{Punctuate}(t \oplus P_{\text{zh}},\; R_{1..4}) \to \text{Output}(\text{直接回覆})$$

