---
title: "F2 — Quality Gate 工具鏈（閾值化卡關・執行機制層）"
related: [agent-role-ss-quality, ss-quality-model-iso25010, ss-quality-model-tmmi]
type: model-ref
---

# F2：Quality Gate — define-criteria→measure 兩段的自動化具身

$$\text{核心主張} = \text{閾值化準則}(\text{複雜度},\text{重複率},\text{覆蓋率},\text{新增債務}) \to \text{CI pipeline 卡關} \to \text{PR 阻斷/放行}$$

## 執行機制

$$\text{Gate} = \begin{cases}
\text{閾值來源} & F_1\text{ 子特性} \mapsto \text{數值門檻（如 maintainability} \mapsto \text{新增債務} \leq \theta\text{）} \\
\text{觸發點} & \text{PR/merge 前置檢查（實作/整合/驗證三格為主戰場）} \\
\text{判定} & \text{pass} \to \text{放行};\;\text{fail} \to \text{阻斷 + 量測數據回饋開發者} \\
\text{New Code 原則} & \text{只卡新增代碼，存量債務走演進格 improve，避免全量閾值癱瘓交付}
\end{cases}$$

## 反模式（對應 SKILL.md Diagnose D2/D5）

$$\text{閾值終局化}: \text{gate pass} \neq \text{系統品質高——coverage 可被無斷言測試灌水；gate 是\textbf{格內}機制，量測須貫穿部署後（維運端失效率）才閉環}$$

$$\text{任意閾值}: \text{無 } F_1 \text{ 語意來源的閾值 = 數字迷信；每一門檻應可回答「對應哪個品質子特性」}$$

## 銜接（DataFlow 位置）

$$F_1\text{.out}(\text{閾值化子特性}) \to F_2\text{.in} \quad;\quad F_2\text{.out} = \text{卡關判定} + \text{阻斷率/覆蓋率時序數據} \xrightarrow{\text{執行證據}} F_3\text{.in}\quad\text{（F2 數據是 F3 定級的證據基礎）}$$

## Automation 對位

$$F_2 = \text{「自動化」級的代表具身（quality gate 自動阻斷）};\;\text{加上 AI review 可信度路由} \to \text{「自主」級}$$

## L3 商業存活（具體工具/案例）

- **存活層 L₂（廣採）**：SonarQube（quality gate 概念的商業原型，Sonar way 預設 gate）、Qodana（JetBrains）、CodeQL（GitHub Advanced Security）、ESLint/Checkstyle（語言層 linter 生態）。
- **流程案例**：PR 階段 AI code review（1-3 分鐘）與 SAST 掃描（3-5 分鐘）並行，gate 綜合判定後阻斷 merge；GitHub branch protection required checks = gate 的平台化落點。
- **New Code 案例**：SonarQube「Clean as You Code」策略——gate 只針對 new code 期間指標，存量債務另冊管理。
- **失效邊界**：gate 工具同時掃品質規則與安全規則（SAST）屬物理工具重疊，**非 lens 重疊**——安全規則的方法族（threat-model→harden）仍歸安全 role，本 role 只消費其品質面規則。
