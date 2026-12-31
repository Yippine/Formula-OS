---
name: task-run
description: 使用者在提示開頭明示 $task-run 時，在 Codex CLI 前景唯讀執行 research、audit、chain、complete 或 strategy-tree。
---

# Codex CLI 前景唯讀 Task Run

只接受使用者在本輪提示開頭輸入的獨立首詞 `$task-run`。自然語句、引文和前輪的啟用均不構成本輪授權。需要本輪 `UserPromptSubmit` 注入的啟用訊息，以及在 `/hooks` 確認已信任 `UserPromptSubmit` 和 `PreToolUse`。缺少這些條件就停下並說明。

## 解析與前置

1. 讀 `.claude/skills/task-run/SKILL.md`，再讀 hook 指定的角色 `SKILL.md` 及該角色適用的前置參考。以原技能實際路徑解讀其相對引用。角色須明示，可用名稱、`-r`、`-w`，chain 也可用 `-a`。例如 `$task-run -w research --source code,fos "說明本機 hook 的分流"`。
2. `-t` 只讀既有 task 作為輸入。讀 `.claude/skills/task-read/SKILL.md`，以已存在的資料滿足前置；缺少 task 或必要資料就回報。沒有 `-t` 時採 ad-hoc，strategy-tree 須指定既有 task。可用 `-i` 指定既有輸入。若 `--sphere` 影響角色所需的分析軸，先讀本體指向的文法參考。
3. 全程由本窗依順序執行分析節點。遇到可在記憶體中串接的節點，直接把前段結果用於下段。保留 PhaseReady、驗證條件及人工閘。若必要節點只能靠寫檔、背景、委派或缺少的資料完成，就停下並交代哪個條件未滿足。

## 角色對應

| 角色 | 在本窗執行 |
| --- | --- |
| research | 先讀角色的 `references/source-modes.formula.md`，依題意判斷原料，列出實際採用來源。可用 `code`、`fos`、`aicore` 或純推理，依相關格分析，有 `--exhaustive` 則執行全 16 格。若 AutoMode 需要 web 隔離或外部 repo 取材，回報該前置受限。 |
| audit | 依序讀並執行 SESE、Steelman、Critic 角色。先做 Steelman 再讓 Critic 檢視強化後的假設，合併兩臂證據。 |
| chain | 拆出前提依存鏈、驗證 Hold／Weak／Fail，以 Critic 檢查 Weak，必要時讀 `references/lift-operator.md` 升維重構，交付驗證紀錄與收斂結果。 |
| complete | 依序執行 MECE、SESE、Pareto，整理缺口、冗餘和槓桿排序，保留彼此衝突的結論。Climb 涉及寫入，屬 ReadOnlyTurn 停點。 |
| strategy-tree | 依角色的雙環與狀態軸參考，檢查 MECE、DualCycle、Branch、LayerClosure 與 LiftVerify。以既有 task 為上下文，在對話中保留層次、休眠枝與潛伏債。到達 depth human-gate 就交代停點，等待使用者裁決。讀不到必要規格時回報缺件。 |

## 執行與交付

- 以本機前景指令唯讀蒐證。使用單一字面命令，如 `cat -- PATH`、`sed -n '1,40p' PATH`、`rg --no-config -n PATTERN PATH` 或 `git --no-optional-locks -c core.fsmonitor=false status --short`。
- $$ReadOnlyTurn: \text{執行} \iff \text{步驟只靠本窗前景唯讀即可完成}；\text{否則停下並指出缺哪個前置}（寫入、派工、迭代與自訂 DSL 皆屬此類，以自然語句要求亦同）$$
- 保留各角色的分析步驟與證據閘，把報告、翻案和人審停點交付在對話。跳過建卡、`def.md`、輪次檔、`note-create`、`agent-update`、`workflow-update`、`task-next` 及所有寫入型追蹤。完成欄須交代各需求的實際證據與五態。依賴落盤或狀態更新的原始完成條件仍須標為未滿足。
