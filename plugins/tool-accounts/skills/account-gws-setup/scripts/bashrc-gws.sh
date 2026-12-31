# >>> account-route:gws >>>
# gws／gwscli 多人帳號（SSOT＝account-gws-setup，勿手改）：wrapper 在 ~/.local/acct-bin（不占 ~/.local/bin，免被 npm／curl 更新覆蓋）
# gws → GOOGLE_WORKSPACE_CLI_CONFIG_DIR=~/.gws-accounts/<名>＋KEYRING_BACKEND=file；gwscli → 單一行程 XDG_CONFIG_HOME=~/.gwscli-accounts/<名>
# 目錄外拒跑；明指：gws-<名>／gwscli-<名>、ACCT=<名>；帳號名單＝路由表帳號 ∪ ~/.gws-accounts 子目錄 ∪ $GWS_ACCOUNTS
# gws-<名>／gwscli-<名> 直呼 acct-bin wrapper（同 codex-<名>，不靠 PATH；明指名字蓋過外層設定目錄）
# acct-bin 恆移到 PATH 最前（之前若有 npm 全域 bin 等被前置到它前面，wrapper 會被繞過）
_ab="$HOME/.local/acct-bin"; _p=":$PATH:"; while [[ "$_p" == *":$_ab:"* ]]; do _p="${_p//:$_ab:/:}"; done
_p="${_p#:}"; _p="${_p%:}"; PATH="$_ab${_p:+:$_p}"; unset _ab _p
export PATH
mapfile -t _gws_accounts < <(_acct_names "$HOME/.gws-accounts" "${GWS_ACCOUNTS:-}")
for _n in "${_gws_accounts[@]}"; do
  eval "gws-$_n() { env -u GOOGLE_WORKSPACE_CLI_CONFIG_DIR GWS_ACCOUNT=$_n \"\$HOME/.local/acct-bin/gws\" \"\$@\"; }"
  eval "gwscli-$_n() { env -u XDG_CONFIG_HOME GWSCLI_ACCOUNT=$_n \"\$HOME/.local/acct-bin/gwscli\" \"\$@\"; }"
done
unset _n
# <<< account-route:gws <<<
