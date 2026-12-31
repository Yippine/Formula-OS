---
note_type: formula
source: agent-role-space-lean
tool: 費曼技術（Feynman Technique）
related: [agent-role-space-lean, space-lean-model-mdl.formula.md]
---

# 操作指南：費曼技術（Feynman Technique）

$$\text{核心律}: \text{「若你無法用最簡語言解釋，代表理解尚未達到 } \varphi(S,簡) \text{ 的最小完整模型」}$$

$$\text{操作公式}: \text{Select} \to \text{Simplify} \to \text{Gap（卡點）} \to \text{Compress（迭代）} \to \mathcal{M}^*$$

---

## 四步操作

$$\text{Step 1（Select）}: \text{選擇一個概念，寫下當前完整版本描述}$$

$$\text{Step 2（Simplify）}: \text{強制用「小學生能懂」語言重述 → 最小化詞彙 + 最小化前提}$$

$$\text{Step 3（Gap 偵測）}: \text{標記卡住 / 繞圈 / 詞彙膨脹的地方} \to \text{識別冗餘元素或覆蓋缺口}$$

$$\text{Step 4（Compress）}: \text{回頭精簡說明} \to \text{移除冗餘，補全缺口} \to \text{反覆迭代至「移除任一詞則意思損失」}$$

$$\text{終止判準}: \text{最終描述中移除任意一個詞語或概念 → 覆蓋能力下降（Lean 驗證通過）}$$

---

## 輸入 / 輸出

$$\text{Input}: \text{任意概念或知識單元（文字形式）}$$

$$\text{Output}: \mathcal{M}^*_{\text{feynman}} = \text{最小完整表達}（\text{語言壓縮至最低詞彙量仍完整覆蓋}）$$

---

## 適用場景

$$\text{ToolChoice}_{\text{Feynman}}: \begin{cases}
\checkmark & \text{質化概念 / 知識傳授 / 文件撰寫（無量化數據）} \\
\checkmark & \text{簡報 / 決策溝通：壓縮到目標受眾能接收的最小集} \\
\checkmark & \text{不知道從哪裡開始壓縮 → 費曼先找卡點，再用 MDL 驗證} \\
\triangle & \text{量化模型選擇場景 → 改用 MDL/BIC/AIC}
\end{cases}$$

---

## 與 space-lean 的映射

$$\text{費曼技術} \equiv \varphi(S,簡) \text{ 的人類認知操作化}：\text{強制「最少詞彙+最小前提」= 認知層面的 MDL}$$

$$\text{費曼 vs space-精 邊界}: \begin{cases}
\varphi(S,簡)\text{（費曼）} & \text{移除一詞則意思損失 → 仍保留完整覆蓋結構} \\
\varphi(S,精) & \text{繼續剝除非本質，找唯一根公理（允許有損覆蓋）}
\end{cases}$$

$$\text{商業存活}: L_3 \checkmark \quad \text{Khan Academy 核心教學法 + Coursera + Anki + 麥肯錫電梯測試}$$

---

## 組合用法（DataFlow）

$$\text{費曼技術.out（卡點清單 + 壓縮版本）} \xrightarrow{\text{定位冗餘}} \text{MDL.in（量化驗證壓縮是否無損）}$$
