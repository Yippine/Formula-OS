#!/usr/bin/env bash
# account-cc-setup 稽核（唯讀）：bashrc cc 區塊同版、帳號目錄 0700、無 wrapper、目錄外實跑拒跑
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
FIX="bash $HERE/setup.sh --apply"

echo "▶ account-cc（Claude Code）"
ar_check_block cc "$HERE/bashrc-cc.sh" "$FIX"
ar_check_account_dirs "$HOME/.claude-accounts" "Claude"
c="$HOME/.local/bin/claude"
if [ -f "$c" ] && [ ! -L "$c" ] && ! ar_is_elf "$c"; then
  ar_warn "~/.local/bin/claude 是文字腳本（自製 wrapper 會被自動更新覆蓋）" "移除該腳本，改用 bashrc 函式（本 skill）"
else
  ar_pass "~/.local/bin/claude 未被 wrapper 取代"
fi
blk=$(mktemp); ar_rc_blocks_file "$blk" route cc
if [ -s "$blk" ]; then
  ar_check_interactive "cc 指令" claude cc cca cco ccs cch ccf claude-accounts-doctor
  for cmd in claude cc cca cco ccs cch ccf; do
    ar_try_refuse "cc 實跑 $cmd" "source '$blk' >/dev/null 2>&1; $cmd --version"
  done
else
  ar_fail "~/.bashrc 無 route／cc 區塊，無法實跑" "$FIX"
fi
rm -f "$blk"
ar_audit_end "account-cc"
