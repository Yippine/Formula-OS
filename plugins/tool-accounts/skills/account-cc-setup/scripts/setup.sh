#!/usr/bin/env bash
# account-cc-setup：~/.bashrc 裝 Claude Code 多人帳號區塊＋帳號目錄 0700（預設 dry-run；--apply 才寫）
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
ar_parse_args "$@"

echo "▶ account-cc-setup（Claude Code）"
ar_require_route_block
ar_install_block cc "$HERE/bashrc-cc.sh"
ar_ensure_account_dirs "$HOME/.claude-accounts"
# 換目錄後原生 ~/.claude 的登入、設定、外掛、對話紀錄都看不到；只提示、不代搬
if [ -d "$HOME/.claude" ] && [ -n "$(ls -A "$HOME/.claude" 2>/dev/null)" ]; then
  _linked=""
  for _d in "$HOME/.claude-accounts"/*; do [ "$(readlink -f "$_d")" = "$(readlink -f "$HOME/.claude")" ] && _linked=1; done
  if [ -z "$_linked" ]; then
    echo "  ⚠ 既有 ~/.claude 不會自動帶過來：套用後 claude／cc 改用 ~/.claude-accounts/<名>，看不到原本的登入、設定、外掛與對話紀錄"
    echo "    要讓某帳號沿用（該帳號目錄還不存在時）：ln -s ~/.claude ~/.claude-accounts/<名>；~/.claude.json（MCP 等）另複製：cp ~/.claude.json ~/.claude/.claude.json"
    echo "    要臨時用回原本的：command claude"
  fi
fi
# 不放 ~/.local/bin/claude wrapper：自動更新會覆蓋，且 Claude 子行程本就繼承 CLAUDE_CONFIG_DIR
if [ -f "$HOME/.local/bin/claude" ] && [ ! -L "$HOME/.local/bin/claude" ] && ! ar_is_elf "$HOME/.local/bin/claude"; then
  echo "  ⚠ ~/.local/bin/claude 是文字腳本（疑似自製 wrapper）；本 skill 只用互動 shell 函式，建議移除後重裝原生 claude"
fi
echo "  新帳號登入：cd 進該帳號目錄跑 claude（或 claude-<名>），憑證落在 ~/.claude-accounts/<名>/"
