# >>> account-route:agy >>>
# Antigravity CLI 多人帳號（SSOT＝account-agy-setup，勿手改）：HOME=~/.agy-accounts/<名>＋斷 D-Bus Secret Service → 檔案式 token（各帳號一份）
# 無後綴 agy／agyh／agyn／agyc／agyu 依目錄選帳號，目錄外拒跑（不落全機 keyring 帳號）；明指：agy-<名> 等；原生：command agy
# 帳號名單＝路由表帳號 ∪ ~/.agy-accounts 子目錄 ∪ $AGY_ACCOUNTS；模型 id 以 `agy models` 為準
# 同名別名會讓下面的函式定義變語法錯誤（別名在讀入時就展開），先移除
unalias agy agyh agyn agyc agyu 2>/dev/null || true
mapfile -t _agy_accounts < <(_acct_names "$HOME/.agy-accounts" "${AGY_ACCOUNTS:-}")
declare -A _agy_models=([agyh]=gemini-4-hydrogen-high [agyn]=gemini-4-neon-high [agyc]=gemini-4-carbon-high)

_agy_dir() { local n; n=$(_acct_need "$1") || return 1; shift; _agy_run "$n" "$@"; }
agy()  { _agy_dir agy "$@"; }
agyu() { _agy_dir agyu usage "$@"; }
for _p in "${!_agy_models[@]}"; do
  eval "$_p() { _agy_dir $_p --model ${_agy_models[$_p]} \"\$@\"; }"
done

_agy_run() {   # _agy_run <帳號> [agy 參數...]
  local n="$1"; shift
  local h="$HOME/.agy-accounts/$n"
  mkdir -p "$h/rt" && chmod 700 "$h" "$h/rt"
  [ -e "$h/.gitconfig" ] || { [ -f "$HOME/.gitconfig" ] && ln -s "$HOME/.gitconfig" "$h/.gitconfig"; }
  [ -e "$h/.ssh" ]       || { [ -d "$HOME/.ssh" ]       && ln -s "$HOME/.ssh" "$h/.ssh"; }
  env -u DBUS_SESSION_BUS_ADDRESS XDG_RUNTIME_DIR="$h/rt" HOME="$h" "$(type -P agy)" "$@"
}

for _n in "${_agy_accounts[@]}"; do
  eval "agy-$_n()  { _agy_run $_n \"\$@\"; }"
  eval "agyu-$_n() { _agy_run $_n usage \"\$@\"; }"
  for _p in "${!_agy_models[@]}"; do
    eval "$_p-$_n() { _agy_run $_n --model ${_agy_models[$_p]} \"\$@\"; }"
  done
done
unset _n _p

agy-accounts-doctor() {
  echo "accounts: ${_agy_accounts[*]}"; accounts-here
  local n out
  for n in "${_agy_accounts[@]}"; do
    out=$(_agy_run "$n" usage 2>&1 | head -1)
    case "$out" in
      *"sign in"*|*"Sign in"*) echo "  $n: not logged in yet → 執行 agy-$n 進 TUI 登入" ;;
      *Remaining*) echo "  $n: logged in（$out）" ;;
      *) echo "  $n: ? $out" ;;
    esac
  done
}
# <<< account-route:agy <<<
