---
note_type: formula
source: agent-role-space-lean
tool: MDL / BIC / AIC
related: [agent-role-space-lean, space-lean-model-feynman.formula.md]
---

# 操作指南：MDL / BIC / AIC（最小描述長度族）

$$\text{核心公式（MDL）}: \mathcal{M}^* = \arg\min_{\mathcal{M}} \left[ L(\mathcal{M}) + L(\text{Data} \mid \mathcal{M}) \right]$$

$$\begin{cases}
L(\mathcal{M}) & \text{模型複雜度成本（參數數量 + 結構長度）} \\
L(\text{Data} \mid \mathcal{M}) & \text{殘餘描述成本（擬合誤差 / 資訊損失）}
\end{cases}$$

$$\text{工程化變體}: \begin{cases}
\text{AIC} = 2k - 2\ln(\hat{L}) & \text{輕懲罰，偏好中等複雜度模型} \\
\text{BIC} = k\ln(n) - 2\ln(\hat{L}) & \text{重懲罰，更嚴格執行奧卡姆剃刀}
\end{cases}$$

---

## 操作步驟

$$\text{Step 1（候選集）}: \text{列出所有候選模型集合} \{\mathcal{M}_1, \mathcal{M}_2, \ldots, \mathcal{M}_k\}$$

$$\text{Step 2（計算分數）}: \forall \mathcal{M}_i \to \text{計算 MDL/BIC/AIC 分數}$$

$$\text{Step 3（比較）}: \mathcal{M}^* = \arg\min_i \text{Score}(\mathcal{M}_i)$$

$$\text{Step 4（驗證無損）}: \text{確認 } \mathcal{M}^* \text{ 可還原全部本質資訊（Coverage 測試）}$$

$$\text{Step 5（移除測試）}: \forall \text{元素} e \in \mathcal{M}^*: \text{移除 } e \to \text{分數上升或覆蓋下降 → 確認為必要元素}$$

---

## 輸入 / 輸出

$$\text{Input}: \text{候選模型集} \{\mathcal{M}_i\} + \text{數據集 Data}$$

$$\text{Output}: \mathcal{M}^* \text{（最小充分描述集）} + \text{分數表} + \text{Coverage 驗證結果}$$

---

## 適用場景

$$\text{ToolChoice}_{\text{MDL}}: \begin{cases}
\checkmark & \text{數據建模 / 機器學習：模型選擇（特徵數量 vs 擬合品質）} \\
\checkmark & \text{統計 / 計量分析：有 p-value 支撐的正式比較} \\
\checkmark & \text{已有完整版本，需量化驗證哪個版本「更精簡且無損」} \\
\triangle & \text{質化概念（無量化 L 可算）→ 改用費曼技術}
\end{cases}$$

---

## 與 space-lean 的映射

$$\text{MDL} \equiv \varphi(S,簡) \text{ 的資訊論數學化}：\text{分數最小} = \text{精簡度最高} \wedge \text{Coverage 最完整}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{scikit-learn + WEKA + R MDL 套件 + Google 搜索排名 + Apple Siri NLP 壓縮}$$
