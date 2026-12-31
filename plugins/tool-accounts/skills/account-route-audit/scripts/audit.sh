#!/usr/bin/env bash
# account-route-audit：唯讀彙總稽核（route＋cc／agy／gh／gws／codex 各自 audit.sh＋跨工具項）
# 用法：audit.sh [--only route,cc,agy,gh,gws,codex,cross]；exit 0＝無 FAIL，1＝有 FAIL
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS="$(cd "$HERE/../.." && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$SKILLS/account-route-setup/scripts/lib.sh"

ONLY="route,cc,agy,gh,gws,codex,cross"
case "${1:-}" in --only) ONLY="${2:-$ONLY}" ;; --only=*) ONLY="${1#--only=}" ;; "") ;; *) echo "用法：audit.sh [--only route,cc,agy,gh,gws,codex,cross]" >&2; exit 2 ;; esac
want() { [[ ",$ONLY," == *",$1,"* ]]; }

echo "account-route-audit（HOME=$HOME，唯讀；不讀任何憑證內容）"
if ! ar_has_rules && ! grep -qs '^# >>> account-route:' "$AR_RC" && [ ! -e "$AR_ACCT_ROUTE" ]; then
  echo "單人機：沒有開啟多人帳號路由，各工具用本人登入 → route／cc／agy／gh／gws／codex 不適用"
  want cross && ONLY=cross || exit 0
fi
fails=0; summary=()
run_part() {   # run_part <名> <腳本>
  local out rc
  out=$(bash "$2" 2>&1); rc=$?
  echo "$out"; echo
  summary+=("$(tail -1 <<< "$out")")
  [ "$rc" = 0 ] || fails=$((fails+1))
}
want route && run_part route "$SKILLS/account-route-setup/scripts/audit.sh"
for t in cc agy gh gws codex; do want "$t" && run_part "$t" "$SKILLS/account-$t-setup/scripts/audit.sh"; done

if want cross; then
  echo "▶ 跨工具"
  # 1. shell rc 不得 export 帳號目錄變數（會把全 shell 釘死在某人帳號，路由失效）
  hit=""
  for f in .bashrc .bash_profile .bash_login .profile .bash_aliases .zshrc .zprofile .zshenv; do
    [ -f "$HOME/$f" ] || continue
    h=$(grep -nE '^[[:space:]]*export[[:space:]]+(CLAUDE_CONFIG_DIR|GH_CONFIG_DIR|GOOGLE_WORKSPACE_CLI_CONFIG_DIR|CODEX_HOME)=' "$HOME/$f" | cut -d: -f1 | tr '\n' ',' || true)
    [ -n "$h" ] && hit+=" ~/$f:${h%,}"
  done
  if [ -n "$hit" ]; then ar_fail "shell rc 有 export CLAUDE_CONFIG_DIR／GH_CONFIG_DIR／GOOGLE_WORKSPACE_CLI_CONFIG_DIR／CODEX_HOME：$hit" "刪掉這些 export（帳號只看目錄，明指用 ACCT=<名> 或 <指令>-<名>）"
  else ar_pass "shell rc 無 export 帳號目錄變數"; fi

  # 2. agy-delegate 的家目錄 deny 清單要涵蓋新帳號目錄
  core="${AGY_CORE_PY:-$SKILLS/agy-delegate/scripts/agy_core.py}"
  if [ ! -f "$core" ]; then
    ar_warn "找不到 agy-delegate（$core），無法核對 deny 清單" "裝 agy-delegate 後重跑；或設 AGY_CORE_PY"
  else
    miss=$(python3 -I - "$(dirname "$core")" <<'PY'
import sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import agy_core as C
with tempfile.TemporaryDirectory() as h:
    got = {str(p) for p in C.home_secret_paths(Path(h) / ".agy-accounts" / "x", home=h)}
    need = [".gws-accounts", ".gwscli-accounts", ".gh-accounts", ".config/gwscli", ".codex-accounts"]
    print(" ".join(n for n in need if str(Path(h) / n) not in got))
PY
    ) || miss="（匯入失敗）"
    if [ -z "$miss" ]; then ar_pass "agy-delegate deny 清單涵蓋 ~/.gws-accounts、~/.gwscli-accounts、~/.gh-accounts、~/.config/gwscli、~/.codex-accounts"
    else ar_fail "agy-delegate deny 清單缺：$miss" "加進 agy-delegate/scripts/agy_core.py 的 HOME_SECRETS（home_secret_paths）並補測試"; fi
  fi
  echo
fi

echo "═══ 彙總 ═══"
for s in "${summary[@]+"${summary[@]}"}"; do echo "$s"; done
want cross && echo "── 跨工具：PASS $AR_N_PASS／WARN $AR_N_WARN／FAIL $AR_N_FAIL"
[ "$AR_N_FAIL" = 0 ] || fails=$((fails+1))
[ "$fails" = 0 ] && { echo "結果：無 FAIL"; exit 0; }
echo "結果：有 FAIL（依各項 → 修正，或跑 account-route-setup/scripts/setup.sh 先 dry-run 再 --apply）"
exit 1
