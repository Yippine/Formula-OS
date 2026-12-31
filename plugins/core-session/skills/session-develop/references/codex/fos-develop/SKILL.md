---
name: fos-develop
description: 在 Codex CLI 以同一個窗與一張測試 ACS 完成本機開發及 T1 收尾。使用者明示啟用。
---

# Codex 本機開發端

1. 先確認開場 hook 給的 ACS、完整 session ID 與模型。請使用者在 `/hooks` 核對各一筆已信任的 SessionStart、UserPromptSubmit、PreToolUse，在 `/debug-config` 核對 `fos-local` 權限，並確認本次帳號設定沒有啟用 MCP。執行 `printf FOS_CODEX_DENY_PROBE` 應被擋，`printf ok` 和 `printf FOS_CODEX_ALLOW_PROBE` 應正常輸出。任一不符即停。
2. 於工作樹根用下列入口，先乾跑確認 ACS、路徑及持有者，再加 `--apply`。續開沿用同一 ID，從 `unread` 依序讀交辦，有交接包先讀 `pack.path`。收尾成功才推進這批的已讀位置。
   ```bash
   python3 -B .claude/skills/sessions-contract/scripts/session_views.py develop-enter <ACS> --codex-local --ccs <完整ID>
   ```
3. 在這個工作樹完成單件交辦並跑測試。下游規則可按需讀 `.claude/trigger-map.md`、`.claude/skills/index.json` 與所指的 `SKILL.md`。以實際技能路徑解讀 `${CLAUDE_SKILL_DIR}`。限前景有限工作。
4. 依 `.claude/skills/hub-turn-template/template.yaml` 準備 T1。第一行可留給腳本補，草稿仍須含符合模板的來源。每筆已交付的交辦用一個 `--consume <unread 內的相對路徑>`，從最早未讀起依序填寫。省略 `--consume` 時保留原偏移。用同一完整 ID 與實際模型先乾跑，通過後才加 `--apply`。
   ```bash
   python3 -B .claude/skills/sessions-contract/scripts/session_views.py develop-close <ACS> --codex-local --ccs <完整ID> --model <實際模型> --from-file <草稿>
   ```
5. 讀回 `turn.path` 與同卡 `SESSIONLIST.json`，確認 T1、配對指標與本窗資料。重試時使用原稿與同一模型。收尾完成且收據可驗證後，下一個已啟用的窗可透過 `develop-enter --apply` 接手，原窗仍可用 `cat -- <T1 路徑> <同卡 SESSIONLIST.json 路徑>` 唯讀核對。遇到未完成收尾的持有者或收據需修復時，停下交由使用者核對。

`/clear` 或 fork 產生新 ID 時，請在新窗重新啟用及進場。

已知限制：守門會拒絕收尾的 stdin 重導向、帶 `-k` 的 `timeout`、`cp -p` 及雙引號內的字面 `$`。請分別改用 `--from-file 草稿檔`、不帶 `-k` 的 `timeout`、不帶選項的 `cp`，以及用單引號包住字面 `$`。h44 可能把搜尋字串中的 `tail -f` 或 `chain_guard.py follow` 誤判成監看。套用補丁請用 `apply_patch`。啟用後的窗不接受 `VAR=x 指令` 前綴與 `git commit`。本機守門只擋常見寫法，不是安全邊界，其他殼層寫檔方式不保證攔得到。
