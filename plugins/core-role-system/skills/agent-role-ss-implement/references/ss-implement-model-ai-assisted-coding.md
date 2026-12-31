---
title: "F3 — AI-Assisted Coding Maturity Model（automation 標定）"
parent: agent-role-ss-implement
related: [ss-implement-model-swebok-construction, ss-implement-model-tdd-cohesion]
---

# F3：AI-Assisted Coding Maturity Model（AI-SDLC / ACMM 系列）

$$\text{起源核心主張}: \text{以「回饋迴圈拓撲」而非「AI 能力強度」定義成熟度分級（借鏡 CMMI）}$$

$$\text{業界存活層} = L_2\;\text{廣採（2025-2026 快速湧現多套模型，尚未收斂單一標準} \to \text{未達}\,L_3)$$

## Automation 四級標定（對照 SKILL.md §Automation 標定）

$$\{\text{手動}: \text{人工逐行寫碼+人工 review}\} \prec \{\text{輔助}: \text{AI 生成候選+人審 gate}\} \prec \{\text{自動化}: \text{AI 生成+自動化測試/lint gate}\} \prec \{\text{自主}: \text{AI 自迭代閉環}\}$$

## TMMi 對照（跨 role 一致標尺，呼應 agent-role-ss-quality F3）

$$\text{Level 1-2} \approx \text{手動};\;\text{Level 3} \approx \text{輔助};\;\text{Level 4} \approx \text{自動化};\;\text{Level 5} \approx \text{自主}$$

## human-gate 密度律

$$\text{手動/輔助等級} \to \text{self-check 節點強制人工簽核（顯式保留）}$$
$$\text{自動化/自主等級} \to \text{human-gate 下沉為抽查（契約 L3 週期抽查律：密度隨 automation 等級遞增，權責對等）}$$

## Q3 判斷序（automation 目標決定）

$$\text{手動: 人工 review 為主} \prec \text{輔助: AI 生成+人審} \prec \text{自動化: AI 生成+自動測試 gate} \prec \text{自主: AI 自迭代至 integration-ready}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- AI coding agent：GitHub Copilot、Cursor、Claude Code
- 自動化測試覆蓋率門檻：CI pipeline coverage gate（如 GitHub Actions + codecov）
- 人審 gate（human-in-loop 節點）：PR required-review、AI-generated code 標記制度

## 組合可能性

$$\text{不替代 F1/F2，而是為實作格疊加 automation 屬性維度（做的深度，非做的判準或節奏）}$$

$$\delta(F_3) = \text{回饋迴圈拓撲} \to \text{automation}_{4級} \leftrightarrow \text{TMMi 對照} \to \text{human-gate 密度反向決定 F1/F2 投入深度} \mid L_2\text{廣採（未收斂}L_3)$$
