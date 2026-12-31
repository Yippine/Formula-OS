#!/usr/bin/env bash
# account-gh-setup：~/.local/bin/gh wrapper＋bashrc gh 區塊＋帳號目錄 0700＋git 憑證 helper 指向 wrapper（預設 dry-run）
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
ar_parse_args "$@"
WRAP="$HOME/.local/bin/gh"

echo "▶ account-gh-setup（GitHub CLI）"
ar_require_route_block
ar_install_file "$HERE/gh-wrapper" "$WRAP" 755
ar_install_block gh "$HERE/bashrc-gh.sh"
ar_ensure_account_dirs "$HOME/.gh-accounts"

# git 憑證 helper：只改既有的 gh helper 行（寫死 /usr/bin/gh 會繞過 wrapper）；沒有就不新增（新增屬 device-setup，需 gh 已登入）
for host in github.com gist.github.com; do
  key="credential.https://$host.helper"
  cur=$(git config --global --get-all "$key" 2>/dev/null | grep 'gh auth git-credential' || true)
  [ -z "$cur" ] && continue
  if grep -qvF '$HOME/.local/bin/gh auth git-credential' <<< "$cur"; then
    ar_do "git $key：$cur → !\$HOME/.local/bin/gh auth git-credential" \
      git config --global --replace-all "$key" '!$HOME/.local/bin/gh auth git-credential' 'gh auth git-credential'
  else
    echo "  ✅ git $key 已走 wrapper"
  fi
done
if [ -d "$HOME/.config/gh" ]; then
  echo "  ℹ ~/.config/gh 仍在：wrapper 不再退回它（無目錄＝拒跑）。要保留成某人帳號請自行 mv ~/.config/gh ~/.gh-accounts/<名>"
fi
echo "  新帳號登入：gh-<名>-login -w"
