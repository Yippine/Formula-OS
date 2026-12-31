#!/usr/bin/env bash
# account-gh-setup 稽核（唯讀）：wrapper 同版且非 ELF、bashrc gh 區塊、帳號目錄 0700、git helper、目錄外實跑
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
FIX="bash $HERE/setup.sh --apply"
WRAP="$HOME/.local/bin/gh"

echo "▶ account-gh（GitHub CLI）"
ar_check_wrapper "$WRAP" "$HERE/gh-wrapper" "$FIX"
ar_check_block gh "$HERE/bashrc-gh.sh" "$FIX"
ar_check_account_dirs "$HOME/.gh-accounts" "gh"
for host in github.com gist.github.com; do
  cur=$(git config --global --get-all "credential.https://$host.helper" 2>/dev/null | grep 'gh auth git-credential' || true)
  if [ -z "$cur" ]; then ar_warn "git 憑證 helper（$host）未設 gh" "gh 登入後跑 device-setup（會寫 helper）"
  elif grep -qvF '$HOME/.local/bin/gh auth git-credential' <<< "$cur"; then ar_fail "git 憑證 helper（$host）繞過 wrapper：$cur" "$FIX"
  else ar_pass "git 憑證 helper（$host）走 wrapper"; fi
done
if [ -f "$WRAP" ] && ! ar_is_elf "$WRAP"; then
  ar_try_refuse "gh 實跑 gh" "'$WRAP' --version"
  if [ "$(ar_sha "$WRAP")" != "$(ar_sha "$HERE/gh-wrapper")" ]; then
    ar_fail "gh wrapper 非本版，略過 git-credential 實跑（舊版可能退回預設帳號吐出憑證）" "$FIX"
  else
  stub=$(ar_stub_dir); out=$(ar_outside_dir)
  res=$(cd "$out" && env -u ACCT -u GH_ACCOUNT -u GH_CONFIG_DIR PATH="$stub:$PATH" timeout 20 "$WRAP" auth git-credential get </dev/null 2>&1); rc=$?
  if [ "$rc" = 1 ] && [ -z "$res" ]; then ar_pass "gh auth git-credential 目錄外安靜 exit 1（不弄壞 git）"
  else ar_fail "gh auth git-credential 目錄外應安靜 exit 1，實得 exit $rc（輸出 ${#res} 字元，不印內容）" "$FIX"; fi
  rm -rf "$stub" "$out"
  fi
else
  ar_fail "gh wrapper 不存在或是 ELF，無法實跑" "$FIX"
fi
ar_audit_end "account-gh"
