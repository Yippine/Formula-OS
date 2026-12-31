---
title: RoleToolLaw（角色與宿主工具：開發端用得到、討論端不執行）
persona: fos
---
# RoleToolLaw（SSOT；實作 `sv_config.role_tool_args`；案例＝`resources/ledgers/cases.ndjson` law=RoleToolLaw）

| 宿主工具 | 開發端／一般窗 | 討論端 | 誰會用到 |
|---|---|---|---|
| `Workflow`（多代理流程） | 開窗即載入，直接用 | 不載入 | `[wjs]` 節點、`task-run --wjs`、`workflow-role-*` 的 Path B |
| `ReportFindings`（程式審查回報） | 開窗即載入，直接用 | 不載入 | 內建 `/code-review` |
| `mcp__claude-artifacts__*`（網頁發佈，舊稱 Artifact） | 平常關（每窗約 7,000 tokens），要用走 WebPublish | 平常關 | 要把成果變成可開網址的需求 |

DiscussForward：討論端收到上列任一需求⇒`session-send` 交開發端執行；¬改用子代理代跑、¬以本窗沒有為由拒絕；手動開的討論端窗仍看得到前兩項，同樣不執行；∵討論端只翻譯、傳遞、核對。

WebPublish（開發端；本窗已有 `mcp__claude-artifacts__*`⇒直接用，免開窗）：開一個只做發佈的暫時窗，本窗設定不動。

```bash
D=$(mktemp -d "$PWD/web-publish-tmp-XXXXXX") || exit 1; echo "$D"   # 本窗 repo 根下、每次唯一；要發佈的檔複製進來，主檔 index.html
SV={本包 scripts 目錄的絕對路徑}   # 與 session_views.py 同目錄
PERM=$(python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import session_views as v; print(*v.permission_args(v.load_config()))" "$SV")   # 使用者層 spawn.permission_flag；沒設＝空，發佈前會停下來等使用者同意
env -u CLAUDE_CODE_SESSION_ID -u CLAUDE_JOB_DIR claude --bg --model sonnet -n "發佈網頁" \
  --settings '{"env":{"CLAUDE_CODE_DISABLE_ARTIFACT":"0"}}' $PERM \
  "把 $D/index.html 用 publish_files 發佈成網頁，只限本人可見、不分享；網址寫進 $D/result.txt，最後一行寫 DONE。不改 repo 其他檔。" </dev/null
```

1. 發佈前：內容過 SecretHygiene；分享給別人＝對外送出，要有明確指示才做。
2. 背景等 `result.txt` 出現 `DONE`（逾時：`$PERM` 有值 5 分；空＝放寬到 30 分，並先請使用者到該暫時窗按同意）→讀網址回報→`claude stop {id}`、`claude rm {id}` 收窗→刪掉該資料夾（寫字面路徑，不用變數）；逾時或失敗同樣收窗＋刪，並回報卡在哪。
3. 檔案位置：repo 外的路徑讀不到；`.claude/` 等點開頭資料夾被當成放憑證處擋下；`--add-dir` 指向沒按過信任的資料夾會拒絕開窗，¬代使用者按信任、¬改信任設定。
4. 刪除已發佈的網頁要使用者本人在視窗按確認（帶跳過權限旗標也會停在那裡）⇒不自動刪，網址交使用者決定。
5. `claude -p` 不載入網頁發佈工具，不能拿來代替。

ToolOffLaw：要再關某個宿主工具省 tokens⇒先分角色（只從不執行它的角色拿掉），整個 repo 關掉者必附真窗驗過的臨時開法並登記上表；∵省 tokens 不能讓開發端做不了事。

δ(role-tools)=RoleTable(開發端有｜討論端無)→DiscussForward→WebPublish(暫時窗＋repo 內暫存資料夾)→ToolOffLaw
