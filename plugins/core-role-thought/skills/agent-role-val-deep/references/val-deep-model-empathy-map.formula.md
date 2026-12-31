---
title: "Empathy Map — 操作律"
tool: "Empathy Map（Dave Gray / Osterwalder）"
usage: "UX/服務設計前期使用者理解；作為 Laddering 前置工具採集 Think/Feel 意義線索"
related: [agent-role-val-deep, val-deep-model-jtbd.formula.md, val-deep-model-laddering.formula.md]
---

# Empathy Map 操作律

$$\text{Empathy Map} = \text{六格使用者資訊採集} \xrightarrow{\text{Think/Feel 意義線索}} \underbrace{\text{Laddering}}_{\text{A→C→V 縱向追溯}}$$

## 六格定義律

$$\text{六格} = \begin{cases}
\text{Think \& Feel} & \text{內心世界：未說出口的想法/情感/擔憂/希望（非語言線索優先）} \\
\text{See} & \text{視覺環境：工作/生活中接觸到的人事物/競品} \\
\text{Hear} & \text{外部影響：朋友/同事/媒體/意見領袖說什麼} \\
\text{Say \& Do} & \text{外顯行為：實際說出口的話與做出的行動} \\
\text{Pain} & \text{想避免的負面狀態：挫折/恐懼/障礙} \\
\text{Gain} & \text{想達到的正面狀態：成功的樣子/願望/衡量標準}
\end{cases}$$

## 非語言線索識別律（Think & Feel 關鍵）

$$\text{線索} = \begin{cases}
\text{猶豫語氣（「應該吧…」）} & \to \text{暗示焦慮} \\
\text{加速語速} & \to \text{熟悉/興奮} \\
\text{降速語速} & \to \text{不確定/重要} \\
\text{重複提到同一主題} & \to \text{核心在乎點} \\
\text{停頓後才說的話} & \to \text{更深層想法}
\end{cases}$$

## 矛盾律（核心洞察）

$$\text{矛盾} = \text{Say \& Do} \neq \text{Think \& Feel} \;\Rightarrow\; \text{最有價值的洞察（言行不一揭示深層矛盾）}$$

## 與 Laddering DataFlow 銜接律

$$\text{Empathy Map}.\text{out}(\text{Think/Feel 意義線索}) \xrightarrow{\text{「這對你意味著什麼？」}} \text{Laddering}.\text{in}$$

$$\text{銜接時機} = \begin{cases}
\text{已識別 ≥ 1 個強烈 Think/Feel 線索} & \to \text{進入 Laddering} \\
\text{Say \& Do vs Think \& Feel 有明顯矛盾} & \to \text{進入 Laddering} \\
\text{團隊對「使用者真正在乎什麼」仍有分歧} & \to \text{進入 Laddering}
\end{cases}$$

## 工作坊流程律（90 分鐘）

$$\text{WS 流程} = \underbrace{\text{個人發散（20 min）}}_{\text{每格≥3 張便利貼}} \to \underbrace{\text{分群貼圖（15 min）}}_{\text{相似概念靠近}} \to \underbrace{\text{聚焦討論（30 min）}}_{\text{找矛盾}} \to \underbrace{\text{洞察提煉（25 min）}}_{\text{3 個意義線索}}$$

## 禁止律

$$\text{禁止} = \text{把 Say \& Do 填入 Think \& Feel} \mid \text{Pain/Gain 填入功能需求而非情感狀態} \mid \text{六格填滿但未找出矛盾}$$

## 場景律

$$\text{適用}: \text{UX/服務設計前期} \mid \text{跨團隊使用者理解對齊} \mid \text{Laddering 前置}$$

$$\text{禁用}: \text{橫向枚舉所有利害關係人（val-broad）}$$
