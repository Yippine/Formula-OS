#!/usr/bin/env bash
# account-route-setup：裝路由表範本＋acct-route＋bashrc route 區塊，再依序跑 cc → agy → gh → gws → codex 五個工具 setup
# 用法：setup.sh [--apply] [--multi] [--accounts "名1 名2"] [--only-route]（預設 dry-run）
# 單人機預設不裝：路由表沒有規則時要明確加 --multi 才開啟；已有規則的多人機照舊，不必加
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS="$(cd "$HERE/../.." && pwd)"

ONLY_ROUTE=0; PASS=()
for a in "$@"; do
  if [ "$a" = --only-route ]; then ONLY_ROUTE=1; else PASS+=("$a"); fi
done
# shellcheck source=lib.sh
. "$HERE/lib.sh"
ar_parse_args "${PASS[@]+"${PASS[@]}"}"

echo "▶ account-route-setup（路由表＋acct-route＋route 區塊）"
if [ "$AR_MULTI" = 0 ] && ! ar_has_rules; then
  echo "  單人機（$AR_ROUTES 沒有任何規則）→ 不裝帳號路由，各工具直接用本人登入。"
  echo "  這台要給多人共用才加 --multi。"
  [ "$AR_APPLY" = 1 ] && exit 2
  exit 0
fi
if [ -f "$AR_ROUTES" ]; then
  echo "  ✅ $AR_ROUTES 已存在（不改內容）"
else
  ar_do "建立路由表範本 $AR_ROUTES（只有註解，請自行加「<目錄前綴> <帳號>」行）" \
    sh -c 'cp "$1" "$2" && chmod 600 "$2"' _ "$HERE/account-routes.template" "$AR_ROUTES"
fi
if [ -f "$AR_ROUTES" ] && [ "$(( 0$(ar_perm "$AR_ROUTES") & 022 ))" != 0 ]; then
  ar_do "chmod go-w $AR_ROUTES（原 $(ar_perm "$AR_ROUTES")，他人可寫＝可改路由偷用帳號）" chmod go-w "$AR_ROUTES"
fi
ar_install_file "$HERE/acct-route" "$AR_ACCT_ROUTE" 755
ar_install_block route "$HERE/bashrc-route.sh"

[ "$ONLY_ROUTE" = 1 ] && exit 0
rc=0
for t in cc agy gh gws codex; do
  echo
  bash "$SKILLS/account-$t-setup/scripts/setup.sh" "${PASS[@]+"${PASS[@]}"}" || rc=$?
done
echo
[ "$AR_APPLY" = 1 ] && echo "完成。開新終端（或 source ~/.bashrc）生效；稽核：bash $SKILLS/account-route-audit/scripts/audit.sh" \
  || echo "以上為 dry-run；確認後加 --apply。"
exit $rc
