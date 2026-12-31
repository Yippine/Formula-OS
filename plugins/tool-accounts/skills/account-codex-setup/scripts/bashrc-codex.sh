# >>> account-route:codex >>>
# Codex CLI 多人帳號（SSOT＝account-codex-setup，勿手改）：wrapper ~/.local/acct-bin/codex → CODEX_HOME=~/.codex-accounts/<名>
# 無後綴 codex 依目錄選帳號；目錄外、該帳號未登入都拒跑（不落 ~/.codex）；明指：codex-<名>、CODEX_ACCOUNT=<名>、ACCT=<名>
# Claude 窗不載本區塊 → 由各 ~/.claude-accounts/<名>/settings.json 的 env.CODEX_HOME 接手（setup.sh 寫入）
# 帳號名單＝路由表帳號 ∪ ~/.codex-accounts 子目錄 ∪ $CODEX_ACCOUNTS
# acct-bin 恆移到 PATH 最前（之前若有 npm 全域 bin 等被前置到它前面，wrapper 會被繞過）
_ab="$HOME/.local/acct-bin"; _p=":$PATH:"; while [[ "$_p" == *":$_ab:"* ]]; do _p="${_p//:$_ab:/:}"; done
_p="${_p#:}"; _p="${_p%:}"; PATH="$_ab${_p:+:$_p}"; unset _ab _p
export PATH
mapfile -t _codex_accounts < <(_acct_names "$HOME/.codex-accounts" "${CODEX_ACCOUNTS:-}")
for _n in "${_codex_accounts[@]}"; do
  eval "codex-$_n() { env -u CODEX_HOME CODEX_ACCOUNT=$_n \"\$HOME/.local/acct-bin/codex\" \"\$@\"; }"
done
unset _n

# 互動捷徑沿用 codex 的帳號路由，與 cc 共用使用者層 spawn.permission_flag。
unalias cdx cdxl cdxs cdxa cdxah cdxt 2>/dev/null || true
_codex_perm=""
for _f in "$HOME"/.ai-core/{personas/fos/secrets,config}/session.local.json "$HOME"/.ai-core/{personas/fos/ledgers,config}/session.json; do
  grep -qs '"permission_flag"' "$_f" || continue
  grep -qE '"permission_flag"[[:space:]]*:[[:space:]]*"--dangerously-skip-permissions"' "$_f" && _codex_perm=--dangerously-bypass-approvals-and-sandbox
  break
done
unset _f
cdx()   { clear && command codex ${_codex_perm:+"$_codex_perm"} "$@"; }
cdxl()  { cdx -m gpt-6-luna -c 'model_reasoning_effort="high"' "$@"; }
cdxs()  { cdx -m gpt-6.2-sol -c 'model_reasoning_effort="medium"' "$@"; }
cdxa()  { cdx -m gpt-6.3-astra -c 'model_reasoning_effort="medium"' "$@"; }
cdxah() { cdx -m gpt-6.3-astra -c 'model_reasoning_effort="xhigh"' "$@"; }
cdxt()  { cdx -m gpt-6.1-terra -c 'model_reasoning_effort="medium"' "$@"; }

codex-accounts-doctor() {
  echo "accounts: ${_codex_accounts[*]}"; accounts-here
  local n d
  for n in "${_codex_accounts[@]}"; do
    d="$HOME/.codex-accounts/$n"
    if [ -e "$d/auth.json" ]; then echo "  $n: logged in$([ -L "$d" ] && echo "（連結 → $(readlink "$d")）")"
    else echo "  $n: not logged in yet → codex-$n login"; fi
  done
}
# <<< account-route:codex <<<
