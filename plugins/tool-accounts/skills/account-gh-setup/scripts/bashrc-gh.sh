# >>> account-route:gh >>>
# GitHub CLI 多人帳號（SSOT＝account-gh-setup，勿手改）：GH_CONFIG_DIR=~/.gh-accounts/<名>
# 無後綴 gh 由 ~/.local/bin/gh wrapper 依目錄路由（git 憑證也走它），目錄外拒跑；明指：gh-<名>、GH_ACCOUNT=<名>
# 帳號名單＝路由表帳號 ∪ ~/.gh-accounts 子目錄 ∪ $GH_ACCOUNTS
mapfile -t _gh_accounts < <(_acct_names "$HOME/.gh-accounts" "${GH_ACCOUNTS:-}")

for _n in "${_gh_accounts[@]}"; do
  eval "gh-$_n() { GH_CONFIG_DIR=\"\$HOME/.gh-accounts/$_n\" command gh \"\$@\"; }"
  eval "gh-$_n-login() { mkdir -p \"\$HOME/.gh-accounts/$_n\" && chmod 700 \"\$HOME/.gh-accounts/$_n\" && GH_CONFIG_DIR=\"\$HOME/.gh-accounts/$_n\" command gh auth login -h github.com -p https --insecure-storage \"\$@\"; }"
done
unset _n

gh-accounts-doctor() {
  echo "accounts: ${_gh_accounts[*]}"; accounts-here
  local n u
  for n in "${_gh_accounts[@]}"; do
    u=$(GH_CONFIG_DIR="$HOME/.gh-accounts/$n" command gh api user -q .login 2>/dev/null) \
      && echo "  $n: logged in as $u" || echo "  $n: not logged in / token invalid  →  gh-$n-login -w"
  done
}
# <<< account-route:gh <<<
