---
title: "Assumption Mapping — 操作律"
tool: "Assumption Mapping（David J. Bland / Strategyzer）"
usage: "多假設並存時確定驗證優先順序；val-lean Step 3 前置排序工具"
related: [agent-role-val-lean, val-lean-model-test-card, val-lean-model-lean-startup]
---

# Assumption Mapping 操作律

$$\text{AM} = \text{枚舉假設} \xrightarrow{\text{重要性} \times \text{確定性}} \text{2×2 矩陣} \xrightarrow{\text{Leap-of-Faith 識別}} \text{驗證優先序}$$

## 矩陣象限律

$$\text{象限} = \begin{cases}
\text{重要性高} \times \text{確定性低} & \to \text{Leap-of-Faith（立即驗證，最高優先）} \\
\text{重要性高} \times \text{確定性高} & \to \text{已知事實（記錄，持續監控）} \\
\text{重要性低} \times \text{確定性高} & \to \text{監控觀察（低優先）} \\
\text{重要性低} \times \text{確定性低} & \to \text{暫時忽略}
\end{cases}$$

## 評分律

$$\text{重要性} = \begin{cases}
\text{高} & \text{假設若為假 → 整個商業模式崩潰} \\
\text{中} & \text{假設若為假 → 需要重大調整} \\
\text{低} & \text{假設若為假 → 小修即可繼續}
\end{cases}$$

$$\text{確定性} = \begin{cases}
\text{高} & \text{有行為數據 / 已付費客戶 / 可重複觀察} \\
\text{中} & \text{有訪談質性資料 / 類比市場數據} \\
\text{低} & \text{僅憑直覺 / 無任何數據 / 純邏輯推斷}
\end{cases}$$

## 假設類型

$$\text{類型} = \begin{cases}
\text{Value（價值）} & \text{問題存在假設 + 解法有效假設 + 支付意願假設} \\
\text{Growth（成長）} & \text{渠道觸達假設 + 病毒係數假設 + 留存假設} \\
\text{Feasibility（可行性）} & \text{技術假設 + 資源假設 + 合規假設}
\end{cases}$$

## 優先驗證律

$$\text{Rule}_1: \text{Leap-of-Faith 優先律} \to \text{重要性高} \times \text{確定性低}，即使實驗困難不可跳過$$

$$\text{Rule}_2: \text{成本最小化律} \to \text{同等重要性：選成本最低先驗（落地頁 > 訪談 > MVP）}$$

$$\text{Rule}_3: \text{串聯假設律} \to \text{假設 A 的驗證影響假設 B 成立} \Rightarrow \text{先驗 A}$$

$$\text{Rule}_4: \text{閉環更新律} \to \text{每次 Learning Card 完成} \Rightarrow \text{重新評估確定性分數，動態更新矩陣}$$

## Leap-of-Faith 識別問

$$\text{LoF 識別} = \text{「如果此假設被推翻，整個計畫會崩潰嗎？」} \;\Rightarrow\; \text{Yes} = \text{Leap-of-Faith}$$

## 輸出格式

$$\text{Output} = \text{Leap-of-Faith 清單}_{[\text{優先序}]} + \text{矩陣分布快照} + \text{各象限假設計數}$$

$$\text{禁止}: \text{靜態一次性建立不更新} \mid \text{跳過重要性評分憑感覺排序} \mid \text{把「容易驗證」誤為「重要性高」（D5 陷阱）}$$
