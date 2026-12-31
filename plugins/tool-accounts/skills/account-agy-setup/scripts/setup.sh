#!/usr/bin/env bash
# account-agy-setup：~/.bashrc 裝 Antigravity CLI 多人帳號區塊＋帳號 HOME 0700（預設 dry-run；--apply 才寫）
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
ar_parse_args "$@"

echo "▶ account-agy-setup（Antigravity CLI）"
ar_require_route_block
ar_install_block agy "$HERE/bashrc-agy.sh"
ar_ensure_account_dirs "$HOME/.agy-accounts"
command -v agy >/dev/null 2>&1 || echo "  ⚠ PATH 上找不到 agy（先裝 Antigravity CLI）"
echo "  新帳號登入：agy-<名> 進 TUI 登入（同意畫面取消勾選資料收集）；agy-delegate 自行以 Python 路由（agy_core.route_account）"
