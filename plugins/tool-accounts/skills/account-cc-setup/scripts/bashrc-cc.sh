# >>> account-route:cc >>>
# Claude Code 多人帳號（SSOT＝account-cc-setup，勿手改）：CLAUDE_CONFIG_DIR=~/.claude-accounts/<名>
# 無後綴 claude／cc／cca／cco／ccs／cch／ccf 依目錄選帳號，目錄外拒跑（不落 ~/.claude）；明指：cc-<名> 等；原生：command claude
# 帳號名單＝路由表帳號 ∪ ~/.claude-accounts 子目錄 ∪ $CLAUDE_ACCOUNTS
# 同名別名會讓下面的函式定義變語法錯誤（別名在讀入時就展開），先移除
unalias claude cc cca cco ccs cch ccf 2>/dev/null || true
mapfile -t _claude_accounts < <(_acct_names "$HOME/.claude-accounts" "${CLAUDE_ACCOUNTS:-}")
declare -A _claude_models=([cco]=opus [ccs]=sonnet [cch]=haiku [ccf]=fable)

# 跳過權限確認：預設不跳；使用者層 session.json 的 spawn.permission_flag 寫了才帶（與自動開窗同一設定；第一個有寫這個鍵的檔為準）
_claude_perm=""
for _f in "$HOME"/.ai-core/{personas/fos/secrets,config}/session.local.json "$HOME"/.ai-core/{personas/fos/ledgers,config}/session.json; do
  grep -qs '"permission_flag"' "$_f" || continue
  grep -qE '"permission_flag"[[:space:]]*:[[:space:]]*"--dangerously-skip-permissions"' "$_f" && _claude_perm=--dangerously-skip-permissions
  break
done

_cc_dir() { local n; n=$(_acct_need "$1") || return 1; shift; CLAUDE_CONFIG_DIR="$HOME/.claude-accounts/$n" command claude "$@"; }
claude() { _cc_dir claude "$@"; }
cc()  { _acct_need cc >/dev/null && clear && _cc_dir cc $_claude_perm "$@"; }
cca() { _acct_need cca >/dev/null && clear && _cc_dir cca $_claude_perm agents "$@"; }

for _p in "${!_claude_models[@]}"; do
  eval "$_p() { _acct_need $_p >/dev/null && clear && _cc_dir $_p $_claude_perm --model ${_claude_models[$_p]} \"\$@\"; }"
done

for _n in "${_claude_accounts[@]}"; do
  eval "claude-$_n() { CLAUDE_CONFIG_DIR=\"\$HOME/.claude-accounts/$_n\" command claude \"\$@\"; }"
  eval "cc-$_n() { clear && CLAUDE_CONFIG_DIR=\"\$HOME/.claude-accounts/$_n\" command claude $_claude_perm \"\$@\"; }"
  eval "cca-$_n() { clear && CLAUDE_CONFIG_DIR=\"\$HOME/.claude-accounts/$_n\" command claude $_claude_perm agents \"\$@\"; }"
  for _p in "${!_claude_models[@]}"; do
    eval "$_p-$_n() { clear && CLAUDE_CONFIG_DIR=\"\$HOME/.claude-accounts/$_n\" command claude $_claude_perm --model ${_claude_models[$_p]} \"\$@\"; }"
  done
done
unset _p _n _f

claude-accounts-doctor() {
  echo "accounts: ${_claude_accounts[*]}"; accounts-here
  local n p miss=0 total=0
  for n in "${_claude_accounts[@]}"; do
    for p in claude cc cca "${!_claude_models[@]}"; do
      total=$((total+1))
      declare -F "$p-$n" >/dev/null || { echo "missing: $p-$n"; miss=$((miss+1)); }
    done
    [ -f "$HOME/.claude-accounts/$n/.credentials.json" ] && echo "  $n: logged in" || echo "  $n: not logged in yet"
  done
  echo "$((total-miss))/$total commands ready"
}
# <<< account-route:cc <<<
