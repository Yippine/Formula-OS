---
name: web-ade-handoff
persona: fos
description: "Claude 額度用完改由 Gemini 網頁版統籌 Codex：產交接快照、回來後把 Drive 進度回灌、回灌完才清雲端"
argument-hint: "snapshot [--upload] | collect | mark KEY --run R --state S --evidence 文字 | status --run R | cleanup --run R [--apply]"
user-invocable: true
layer: 5
type: tool
context-cost: low
destructive: true
blocked-by: []
blocks: []
references: [skills-contract, ai-core-contract]
related: [drive-upload, session-hub-develop, agy-delegate, worktree-ledger]
scope: tool
---

# Web ADE Handoff

## 定義

$$WebADE = snapshot(FOS→Drive)→[Gemini 網頁版×orca Codex 窗]→collect(Drive→AI Core)→mark→cleanup$$

## 規則

$$R_1 (Fresh): Claude 週均額度將達標⇒`snapshot --upload`；有效快照=max_{time}；執行者=中心開發端$$

$$R_2 (BackFill): Claude 額度恢復⇒`collect`→∀ k: 回灌(併入｜退回｜登記 item｜記錄)→`mark`；執行者=中心開發端$$

$$R_3 (Clean): Trash(f)⇔resolved(∀ k)∧md5_{local}(f)=md5_{drive}(f)=md5_{archive}(f)∧listing_{now}=listing_{collect}∧`--apply`∧f≠root；通道=`drive_guard`；執行者=`web_ade.py`$$

$$R_4 (Secret): snapshot∩機敏值=∅；執行者=`web_ade.py mask`$$

## 架構

$$web\_ade.py ⊂ \{drive\_account, drive\_guard\}_{drive-upload}；\; cfg=`~/.ai-core/config/web-ade.json`\{root\_folder\_id, archive\_parent\_id, gws\_config\_dir, repo, branch\_glob, hub\_tasks\}；\; out=`.ai-core/web-ade/{run}/`\{files, manifest.json, report.md\}$$

## 流程

$$CLI=`python3 ${CLAUDE_SKILL_DIR}/scripts/web_ade.py`$$

$$δ = `snapshot --upload` → [外部開發] → `collect` → ∀k: `mark KEY --run R --state {merged|rejected|tracked|recorded} --evidence E` → `cleanup --run R` → `cleanup --run R --apply`$$
