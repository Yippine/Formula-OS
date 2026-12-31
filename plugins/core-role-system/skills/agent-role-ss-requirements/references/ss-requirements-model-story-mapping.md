---
title: "ss-requirements model ref：User Story Mapping（排序層 F3）"
role: agent-role-ss-requirements
related: [agent-role-ss-requirements, ss-requirements-model-iso29148, ss-requirements-model-ears-bdd]
---

# F3：User Story Mapping（Jeff Patton）

$$F_3 = \text{elicit/analyze 前段之可視化優先序排列}\quad\text{（偏問題空間排序，非規格化語法本身）}$$

## 核心主張

以使用者旅程為軸，將候選需求沿旅程步驟橫向排列、依價值/優先級縱向分層，是 elicit/analyze 層的排序與可視化工具，而非 specify 層的語法規範——不可與 EARS/BDD（F2）混淆用途。

## L2/L3 存活層

$L_2$ 廣採：Agile 產品團隊主流實務。代表工具：Miro/Jira roadmap、Story Map 工具。

## 與骨架四步的對應

Story Mapping 本身不覆蓋 specify/validate 兩步，需搭配 EARS/BDD（F2）才能完整覆蓋 σ(p₁,·) 四步骨架——單獨使用 Story Mapping 而未銜接 F1/F2，即落入 SKILL.md D5「局部優化」風險（排序完成但規格未落地、品質判準未落地）。

## 與 F1/F3 的正交關係（DataFlow 起點）

Story Mapping 的排序輸出（使用者旅程 + 候選需求優先級）是 F1（29148 分析）的輸入清單來源——無 F3 則 analyze 對象無先後次序，衝突偵測易失焦於低價值項。三者正交可疊加，見 SKILL.md DataFlow。

## 無框架律不觸發之判定

三家框架（29148/EARS+BDD/Story Mapping）皆有 $L_2$-$L_3$ 存活證據，元素屬既有工程實務範疇而非需創新任務，故 system-sphere-contract 無框架律不觸發。
