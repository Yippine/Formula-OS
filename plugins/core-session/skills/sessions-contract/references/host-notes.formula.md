---
title: "HostNotesLaw：Codex、agy 執行席位技能時的對照"
created: 2026-12-30
ssot: true（技能文件裡 Claude Code 專屬寫法的跨工具換法）
status: active
persona: fos
---

# HostNotesLaw：Codex、agy 執行席位技能時的對照

> 技能照 Claude Code 寫，別家讀到下列寫法時照右欄做；其餘步驟、守門、模板三家相同。`compatibility` 標 Claude Code only 的技能不在本表範圍。

| 技能裡的寫法 | Codex、agy 怎麼做 |
|---|---|
| `$CLAUDE_CODE_SESSION_ID`、self、CCID | `session_views.py`、`callbacks.py`、`goal_ledger.py`、`chain_guard.py` 會自己認本窗編號（`host_seat.adopt`），不必帶。`delegate.py`、`monitor.py`、`worktree_ledger.py` 只讀這個變數 → 指令前加 `CLAUDE_CODE_SESSION_ID={本窗編號}`，否則可能記到別窗名下。本窗編號＝`$CODEX_SESSION_ID`（空則 `$CODEX_THREAD_ID`）／`$ANTIGRAVITY_CONVERSATION_ID` |
| `${CLAUDE_SKILL_DIR}` | 該 SKILL.md 所在目錄的絕對路徑 |
| 行首 `` !`awk … X/SKILL.md` `` | 不會自動展開：先完整讀 X/SKILL.md（底層全文），再套本檔差異 |
| `Skill` 工具、`/{技能名}` | 沒有這個工具：完整讀 `.claude/skills/{技能名}/SKILL.md` 照做，參數照原樣帶入 |
| `SendMessage`（`notify.result=待送鈴`） | 沒有這個工具，看 `notify.result`：`已投遞：…`＝信在信箱，對方下次進場或收件時讀到，照 `message` 說明；`已響鈴（Codex 窗）`、`已響鈴（agy 窗）`＝腳本已叫醒對方，不必再做；有 `bell_note`＝對方輸入框有未送出的字，送出或清掉後才會醒 |
| 收到 Orca 信件「FOS 收件提醒」 | 照信裡那行做（讀指定的 SKILL.md、收信箱），結果寫回合檔；不用回 Orca 信 |
| 停掉派出去的工作 | 用 `orca orchestration worker-start` 派的 → `orca orchestration worker-stop`（行程與分頁一起關）。Orca 聊天窗沒有停止指令，要能停的工作不要開成聊天窗；Codex 的中斷鍵只停對話，已啟動的指令還在跑 |
| `Monitor`、`run_in_background` | 沒有背景喚醒：在前景用有期限的等待；做不完就在 T1 寫明等什麼，交下一輪 |
| `AskUserQuestion` | 用一般文字問，一次問完 |
| `EnterWorktree`、`Agent` | 用 `git worktree add`＋`-C`；子代理沒有就自己做，需要別家做就寫進交辦 |

$$\text{HostId}: \text{三家編號皆空} \Rightarrow \textbf{ABORT}；\quad \text{HostRing}: \text{照 }\texttt{notify.result}\text{ 回報；只投遞} \Rightarrow \text{「已進信箱」，}\neg\text{「已叫醒」}$$

$$\text{SeatEntry}：\text{Claude Code、Codex、agy 按普通 Markdown 讀入口，依 }\texttt{references/seat-entry.md}\text{ 定位與檢查同包腳本及規則}；\;\text{按所選入口執行一次 }\texttt{seat-enter --apply}\text{，hub off 依退出流程}；\;\text{原樣轉交薄殼票據 }\texttt{--shell-switch}\text{，本窗編號由 }\texttt{host_seat.adopt}\text{ 採用}；\;\text{已進場時按 JSON 續做}$$

$$\text{HostSign}: \text{寫 turn 一律走 }\texttt{session\_views.py}\text{（自動記下工具名與本窗編號）}；\text{自己拼檔} \to \text{查不出誰寫的，禁}$$

$$\text{SeatShare}: \text{開發席位一張卡只有一個，後進場者經腳本認領；回 }\texttt{TurnGuard}\mid\texttt{ExclusiveGate}\mid\texttt{StateGuard} \Rightarrow \text{停下並照回傳說明回報，禁自行加 }\texttt{--force}\text{（只認使用者明示）；討論席位可多家並存；同一則交辦只由現任開發端處理}$$

$$\delta(\text{HostNotes}) = \text{讀技能} \to \text{遇左欄寫法} \to \text{換右欄} \to \text{照原流程落檔}$$
