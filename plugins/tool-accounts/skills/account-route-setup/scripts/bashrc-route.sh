# >>> account-route:route >>>
# 帳號只看目前目錄（AccountDirLaw；SSOT＝account-route-setup，勿手改，重跑 setup.sh --apply 會覆蓋）
# 路由表 ~/.account-routes；查表＝~/.local/libexec/account-route/acct-route；明指帳號＝ACCT=<名> 或 <指令>-<名>
_acct_here() { "$HOME/.local/libexec/account-route/acct-route" 2>/dev/null; }
_acct_need() {   # _acct_need <指令名> → 印帳號；目錄外印說明並失敗
  local n; n=$(_acct_here) && { echo "$n"; return 0; }
  echo "✋ $1：$PWD 不在任何帳號目錄（~/.account-routes），不設預設帳號 → 不執行。請 cd 進帳號目錄、明指 $1-<名>，或 ACCT=<名> $1。" >&2
  return 1
}
_acct_names() {   # _acct_names <帳號根目錄> [額外名單] → 路由表帳號 ∪ 子目錄 ∪ 額外名單（只收英數、_、-）
  local f="$HOME/.account-routes" p a _ d
  {
    [ -f "$f" ] && while IFS= read -r p || [ -n "$p" ]; do   # 帳號＝最後一欄（前綴可含空白）
      p="${p%$'\r'}"; p="${p#"${p%%[![:space:]]*}"}"; [[ -z "$p" || "$p" == \#* ]] && continue
      [[ "$p" =~ ^(.*[^[:space:]])[[:space:]]+#.*$ ]] && p="${BASH_REMATCH[1]}"
      [[ "$p" =~ [^[:space:]][[:space:]]+([^[:space:]]+)[[:space:]]*$ ]] && echo "${BASH_REMATCH[1]}"
    done < "$f"
    for d in "$1"/*/; do [ -d "$d" ] && basename "$d"; done
    for a in ${2:-}; do echo "$a"; done
  } | grep -E '^[A-Za-z0-9_-]+$' | sort -u
}
accounts-here() { local n; n=$(_acct_here) && echo "$PWD → $n" || echo "$PWD → （無帳號：無後綴的 cc／agy／gh／gws 會拒跑）"; }
# <<< account-route:route <<<
