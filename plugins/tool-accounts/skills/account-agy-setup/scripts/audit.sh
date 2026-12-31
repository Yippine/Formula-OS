#!/usr/bin/env bash
# account-agy-setup 稽核（唯讀）：bashrc agy 區塊同版、帳號 HOME 0700、目錄外實跑拒跑
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
FIX="bash $HERE/setup.sh --apply"

echo "▶ account-agy（Antigravity CLI）"
ar_check_block agy "$HERE/bashrc-agy.sh" "$FIX"
ar_check_account_dirs "$HOME/.agy-accounts" "agy"
blk=$(mktemp); ar_rc_blocks_file "$blk" route agy
if [ -s "$blk" ]; then
  for cmd in agy agyu agyh agyn agyc; do
    ar_try_refuse "agy 實跑 $cmd" "source '$blk' >/dev/null 2>&1; $cmd --version"
  done
else
  ar_fail "~/.bashrc 無 route／agy 區塊，無法實跑" "$FIX"
fi
rm -f "$blk"
ar_audit_end "account-agy"
