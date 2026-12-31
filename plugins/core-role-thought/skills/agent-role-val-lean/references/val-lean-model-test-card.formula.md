---
title: "Test Card + Learning Card — 操作律"
tool: "Test Card / Learning Card（Alex Osterwalder / Strategyzer）"
usage: "單一假設的可否證驗證設計；val-lean Step 2-4 核心工具"
related: [agent-role-val-lean, val-lean-model-assumption-mapping, val-lean-model-lean-startup]
---

# Test Card + Learning Card 操作律

$$\text{TC} + \text{LC} = \underbrace{\text{Test Card（實驗設計書）}}_{\text{執行前填寫}} \xrightarrow{\text{實驗}} \underbrace{\text{Learning Card（結果書）}}_{\text{執行後填寫}} \to \text{Decide}$$

## Test Card 四欄律

$$\text{Test Card} = \begin{cases}
\text{We believe} & B_{\text{明確可否證命題（非「提升滿意度」）}} \\
\text{To verify} & \text{具體行動（非「調查一下」）} \\
\text{We measure} & \text{可量化指標（行為數據，非感想）} \\
\text{We are right if} & \text{成立標準（明確數值或行為閾值）}
\end{cases}$$

## Learning Card 三欄律

$$\text{Learning Card} = \begin{cases}
\text{We observed} & \text{現象（行為數據，非感想）} \\
\text{We learned} & \text{洞察（推論：假設是否成立）} \\
\text{Therefore we will} & \text{Persevere} \mid \text{Pivot} \mid \text{Refine} \mid \text{Zoom-in} \mid \text{Zoom-out}
\end{cases}$$

## 信號強弱律

$$\text{強信號}_{(\text{可決策})} = \text{實際付款} \mid \text{重複使用（回購/回訪）} \mid \text{自發推薦（NPS≥50）} \mid \text{取消訂閱明確理由}$$

$$\text{弱信號}_{(\text{僅生成假設})} = \text{問卷填答} \mid \text{「我覺得不錯」} \mid \text{按讚/收藏} \mid \text{「如果有這功能就用」}$$

## 實驗類型選擇律

$$\text{實驗選擇} = \begin{cases}
\text{問題是否存在} & \to \text{客戶訪談（弱信號，僅問題發現）} \\
\text{需求/支付意願} & \to \text{落地頁 + CTA（中信號）} \\
\text{購買意願（真實）} & \to \text{煙霧測試 / 預售（強信號）} \\
\text{解決方案有效性} & \to \text{門童 MVP / A/B 測試（強信號）} \\
\text{整體驗證} & \to \text{試點 Pilot（強信號，高成本）}
\end{cases}$$

## 配對使用律

$$\text{TC}_{n} \xrightarrow{\text{實驗}} \text{LC}_{n} \to \begin{cases}
\text{Pivot} & \to \text{TC}_{n+1} \\
\text{Persevere} & \to \text{進入下一假設} \\
\text{Refine} & \to \text{TC}_{n}(\text{修訂版})
\end{cases}$$

$$\text{禁止}: \text{一個 TC 同時驗證多假設} \mid \text{LC 完成前啟動下一 TC} \mid \text{實驗不如預期而放棄填寫 LC}$$

## 輸出格式

$$\text{Output} = \text{Test Card}_{[\text{四欄填寫}]} + \text{Learning Card}_{[\text{三欄填寫}]} + \text{Decide}_{[\text{Persevere|Pivot|Refine}]}$$
