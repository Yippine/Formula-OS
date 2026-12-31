---
title: "F1 — SWEBOK Construction Fundamentals（恆定判準）"
parent: agent-role-ss-implement
related: [ss-implement-model-tdd-cohesion, ss-implement-model-ai-assisted-coding]
---

# F1：SWEBOK Construction Fundamentals

$$\text{起源核心主張}: \text{IEEE 標準化知識體系，將「寫碼」拆解為五條不變原則，非流程步驟而是貫穿寫碼決策的判準}$$

$$\text{業界存活層} = L_3\;\text{標準化（IEEE 官方文件，被 SFIA/ISO 交叉引用）}$$

## 五原則（判準集）

$$\{\text{Minimizing Complexity},\;\text{Anticipating Change},\;\text{Constructing for Verification},\;\text{Reuse},\;\text{Standards}\}$$

- **Minimizing Complexity**：控制單一構件之認知負荷（cyclomatic complexity、巢狀深度）——複雜度是返工與缺陷的先行指標，非事後補救項。
- **Anticipating Change**：構件邊界預留變異空間（配置外部化、介面穩定核心可變），使需求變動不必推倒重寫。
- **Constructing for Verification**：寫碼時即為「可被驗證」而設計（可測試性、可觀測性內建），非事後補測試。
- **Reuse**：優先辨識既有可複用構件（呼應 research-first 動作），避免重複造輪。
- **Standards**：命名/格式/結構遵循團隊或產業慣例，使記錄可被追蹤（銜接紀錄 lens）。

## 定義（Construction 範疇）

$$\text{Construction} = \text{coding} + \text{verification（局部）} + \text{unit testing} + \text{integration testing（局部）} + \text{debugging}$$

此定義證實設計/實作/整合三者天然交疊——邊界律（見 SKILL.md Axiom）之判別依據正是此交疊必然存在，非否認交疊，而是提供操作定義使歸屬唯一格。

## Q1 判斷樹銜接

$$\text{Reuse 原則} \Leftrightarrow \text{research-first 動作}: \text{是否存在既有模式可查？是→前置強制；否→標記工程創新，補設計反饋弧}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- coding standard linter：ESLint、Checkstyle、Pylint
- code review checklist：GitHub PR template、Gerrit review rule
- static complexity analyzer：SonarQube cyclomatic complexity gate、CodeClimate

## 組合可能性

$$\text{與 F2（TDD-lite）正交組合}: \text{F1 定判準（what makes code good）}\times\text{F2 定驗證節奏（when to verify）}$$

$$\delta(F_1) = \text{五原則}(\text{恆定判準}) \to \text{Reuse}\leftrightarrow\text{research-first} \mid \text{Verification}\leftrightarrow\text{self-check 前置} \mid L_3\text{標準化}$$
