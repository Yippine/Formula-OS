#!/usr/bin/env bash
# account-route-setup 稽核（唯讀）：路由表、acct-route、route 區塊
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$HERE/lib.sh"
FIX="bash $HERE/setup.sh --multi --apply --only-route"

echo "▶ account-route（路由表／acct-route／route 區塊）"
if [ ! -f "$AR_ROUTES" ]; then
  ar_fail "路由表 ~/.account-routes 不存在（所有無後綴指令都會拒跑）" "$FIX，再自行加「<目錄前綴> <帳號>」行"
else
  p=$(ar_perm "$AR_ROUTES")
  if [ -L "$AR_ROUTES" ]; then ar_warn "路由表是連結（→ $(readlink "$AR_ROUTES")），權限以實體檔為準" "改成實體檔較易稽核"; fi
  if [ "$(( 0$p & 022 ))" != 0 ]; then ar_fail "路由表權限 $p：群組或他人可寫（可改路由偷用帳號）" "chmod go-w ~/.account-routes"
  else ar_pass "路由表存在，權限 $p（他人不可寫）"; fi
  [ "$(stat -Lc %u "$AR_ROUTES")" = "$(id -u)" ] && ar_pass "路由表屬本人" || ar_fail "路由表不屬本人" "chown $(id -un) ~/.account-routes"
  n=$(grep -cvE '^[[:space:]]*(#|$)' "$AR_ROUTES" || true)
  [ "$n" -gt 0 ] && ar_pass "路由表 $n 條規則" || ar_warn "路由表沒有任何規則（全部指令都會拒跑）" "編輯 ~/.account-routes 加「<目錄前綴> <帳號>」"
fi
ar_check_wrapper "$AR_ACCT_ROUTE" "$HERE/acct-route" "$FIX"
ar_check_block route "$HERE/bashrc-route.sh" "$FIX"
if [ -x "$AR_ACCT_ROUTE" ]; then
  ar_try_refuse "acct-route" "\"$AR_ACCT_ROUTE\""
fi
ar_audit_end "account-route"
