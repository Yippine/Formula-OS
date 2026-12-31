#!/usr/bin/env bash
# account-codex-setup：~/.local/acct-bin/codex wrapper＋bashrc codex 區塊＋帳號目錄 0700＋各 Claude 帳號 env.CODEX_HOME（預設 dry-run）
# 既有 ~/.codex 不自動搬、不自動認領：只印提示，歸屬由使用者決定
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
ar_parse_args "$@"

echo "▶ account-codex-setup（codex）"
ar_require_route_block
ar_install_file "$HERE/codex-wrapper" "$AR_ACCT_BIN/codex" 755
ar_install_block codex "$HERE/bashrc-codex.sh"
ar_ensure_account_dirs "$HOME/.codex-accounts"

PATH="${PATH//$AR_ACCT_BIN:/}" command -v codex >/dev/null 2>&1 || echo "  ⚠ PATH 上找不到真正的 codex（npm i -g @openai/codex）"

# Claude 窗（Bash 工具不載 bashrc 互動段）→ 各 Claude 帳號 settings env.CODEX_HOME 綁同名 codex 帳號
[ "$AR_APPLY" = 1 ] && cx_mode=apply || cx_mode=check
while IFS=$'\t' read -r st n msg; do
  case "$st" in
    ok) echo "  ✅ Claude 帳號 $n：$msg" ;;
    fix) echo "  [dry-run] Claude 帳號 $n：$msg（apply 時先備份 settings.json 再寫）" ;;
    set) echo "  ✔ Claude 帳號 $n：$msg（已備份 settings.json.bak.account-route.*）" ;;
    *) echo "  ℹ Claude 帳號 $n：$msg" ;;
  esac
done < <(python3 -I "$HERE/claude_env.py" "$cx_mode" 2>&1)

# 既有全機 ~/.codex：只提示認領／遷移
if [ -d "$HOME/.codex" ] && [ ! -L "$HOME/.codex" ]; then
  owner=""
  for l in "$HOME/.codex-accounts"/*; do
    [ -L "$l" ] && [ "$(readlink -f -- "$l")" = "$(readlink -f -- "$HOME/.codex")" ] && owner=$(basename "$l")
  done
  if [ -n "$owner" ]; then
    echo "  ✅ ~/.codex 已歸 $owner（~/.codex-accounts/$owner → ~/.codex）"
  else
    echo "  ℹ ~/.codex 尚無歸屬（wrapper 不會用它；不自動搬、不自動認領）。確認是誰的登入後擇一："
    echo "     ln -s ~/.codex ~/.codex-accounts/<名>   # 原地不動，只讓 <名> 的目錄用它"
    echo "     mv ~/.codex ~/.codex-accounts/<名> && ln -s ~/.codex-accounts/<名> ~/.codex   # 搬走，原處留相容連結給 t3／systemd"
  fi
fi
exit 0
