#!/usr/bin/env bash
# account-gws-setup：~/.local/acct-bin/{gws,gwscli} wrapper＋bashrc gws 區塊（PATH 前置）＋帳號目錄 0700（預設 dry-run）
# 既有 ~/.config/gws、~/.config/gws-company、~/.config/gwscli 不自動搬：只印遷移提示，由使用者決定
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
ar_parse_args "$@"

echo "▶ account-gws-setup（gws／gwscli）"
ar_require_route_block
ar_install_file "$HERE/gws-wrapper" "$AR_ACCT_BIN/gws" 755
ar_install_file "$HERE/gwscli-wrapper" "$AR_ACCT_BIN/gwscli" 755
ar_install_block gws "$HERE/bashrc-gws.sh"
ar_ensure_account_dirs "$HOME/.gws-accounts"
ar_ensure_account_dirs "$HOME/.gwscli-accounts"

found=0
PATH="${PATH//$AR_ACCT_BIN:/}" command -v gws >/dev/null 2>&1 || echo "  ⚠ PATH 上找不到真正的 gws（npm i -g @googleworkspace/cli）"
PATH="${PATH//$AR_ACCT_BIN:/}" command -v gwscli >/dev/null 2>&1 || echo "  ⚠ PATH 上找不到真正的 gwscli"
for old in gws gws-company gwscli gwscli-company; do
  [ -e "$HOME/.config/$old" ] || continue
  [ -L "$HOME/.config/$old" ] && continue   # 已遷移、原處留相容連結
  [ -L "$HOME/.config/$old/gwscli" ] && [ "$(ls -A "$HOME/.config/$old")" = gwscli ] && continue   # XDG 型相容連結
  [ "$found" = 0 ] && { echo "  ℹ 遷移提示（不自動搬，請自行決定歸屬；搬前先關掉正在跑的 gws／gwscli）："; found=1; }
  case "$old" in
    gwscli-company) echo "     mv ~/.config/gwscli-company/gwscli ~/.gwscli-accounts/<名>/gwscli   # 公司帳號；搬後 ln -s 回 ~/.config/gwscli-company/gwscli，明設 XDG_CONFIG_HOME 的腳本照舊" ;;
    gwscli) echo "     mv ~/.config/gwscli ~/.gwscli-accounts/<名>/gwscli   # gwscli 讀 \$XDG_CONFIG_HOME/gwscli" ;;
    *) echo "     mv ~/.config/$old ~/.gws-accounts/<名>                # 搬後 chmod 700；KEYRING_BACKEND=file" ;;
  esac
done
[ "$found" = 1 ] && echo "     搬後可在原處留連結（ln -s ~/.gws-accounts/<名> ~/.config/gws），讓不經 wrapper 的腳本／排程照舊"
[ "$found" = 1 ] && echo "     未搬之前，目錄內的 gws／gwscli 會指向空的新帳號目錄（需重新登入或先搬）；腳本可明設 GOOGLE_WORKSPACE_CLI_CONFIG_DIR 照舊"
exit 0
