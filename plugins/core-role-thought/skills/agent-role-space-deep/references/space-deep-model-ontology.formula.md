---
title: "Ontology Taxonomy — 操作律"
tool: "Taxonomy（W3C SKOS / PoolParty）"
usage: "知識概念/術語體系層次分解；space-deep 只用 Taxonomy 層，不處理 Relations 層"
related: [agent-role-space-deep, space-deep-model-issue-tree, space-deep-model-wbs, space-deep-model-usm]
---

# Ontology Taxonomy 操作律

$$\text{Taxonomy} = \text{Top Concept} \xrightarrow{\text{skos:narrower（is-a）}} \text{子類} \to \text{Leaf}_{[\text{最底層概念節點}]}$$

$$\text{domain 切割}: \text{space-deep（Taxonomy 層：is-a 關係）} \;\cap\; \text{rel-broad（Relations 層：has/causes/uses）} = \varnothing$$

## SKOS 核心關係律（只用 Taxonomy 層）

$$\text{允許} = \begin{cases}
\texttt{skos:broader} & \text{上位詞（父類）：「犬科 broader 食肉目」} \\
\texttt{skos:narrower} & \text{下位詞（子類）：「食肉目 narrower 犬科」} \\
\texttt{skos:prefLabel} & \text{首選標籤（每語言一個）} \\
\texttt{skos:altLabel} & \text{別名/同義詞}
\end{cases}$$

$$\text{禁止（屬 Relations 層 → rel-broad）} = \texttt{skos:related} \mid \texttt{OWL ObjectProperty} \mid \texttt{RDF subPropertyOf}$$

## 構建步驟律

$$\text{Step 1}: \text{確定 Top Concept（最高抽象層次的根節點）}$$

$$\text{Step 2}: \text{逐層展開 Narrower Term（問「是什麼的子類」，非「有什麼關係」）}$$

$$\text{Step 3}: \text{Taxonomy 純粹性驗證} \to \forall\;\text{節點}:\; \text{只有「is-a」關係} \mid \text{其他關係 ABORT + 移交 rel-broad}$$

## MECE 驗證律

$$\text{ME}: \text{同一父節點的所有子節點概念範疇不得相互包含（不得混用切割維度）}$$

$$\text{CE}: \text{父節點所有子類被子節點覆蓋，或加入「其他/不明」兜底節點}$$

## 邊界律

$$\text{境界判斷} = \begin{cases}
\text{「A 是 B 的子類」} & \to \text{Taxonomy → space-deep 繼續} \\
\text{「A 包含多個 B」} & \to \text{Taxonomy → space-deep 繼續} \\
\text{「A 與 B 相關/導致/使用」} & \to \text{Relation → rel-broad STOP + 移交} \\
\text{「A 是 B 的一部分」} & \to \text{分類用途 → space-deep；物理組成 → rel-broad}
\end{cases}$$

## 輸出格式

$$\text{Output} = \text{縮排樹狀結構} + \text{節點標注} = \begin{cases}
\texttt{[TC]} & \text{Top Concept（頂層概念）} \\
\texttt{[Leaf]} & \text{葉節點（最底層）} \\
\texttt{[待澄清]} & \text{FuzzyDeliver 標記}
\end{cases}$$
