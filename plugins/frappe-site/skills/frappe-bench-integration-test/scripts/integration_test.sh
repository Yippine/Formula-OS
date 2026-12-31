#!/usr/bin/env bash
# 多 App 整合測試台（G5）：空白測試站 → developer_mode=0 → 依序安裝 → migrate 兩次 → 稽核＋測試
# → 逐一解除安裝（裝 N 個卸 1 個）→ 殘留檢查＋其餘 App 測試 → 報告。介面截圖交 browser-verify。
#
# 用法（在 bench 根目錄或容器內執行）：
#   integration_test.sh --site it-{日期}.localhost --apps marketplace_core,app_a,app_b \
#       [--uninstall app_a,app_b] [--slugs app_a=a,app_b=b] [--prefixes app_a=A,app_b=B] \
#       [--bench /home/frappe/frappe-bench] [--skip-tests] [--keep-site] [--out DIR]
# 只會建立與刪除 --site 指定的測試站；站名必須以 it- 開頭，避免誤動正式站。
# 退出碼：0 全過｜1 有步驟失敗｜2 參數錯誤
set -uo pipefail

SITE="" APPS="" UNINSTALL="" SLUGS="" PREFIXES="" BENCH="$PWD" SKIP_TESTS=0 KEEP=0 OUT=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUDIT="$HERE/../../frappe-app-audit/scripts/marketplace_audit.py"

while [ $# -gt 0 ]; do
  case "$1" in
    --site) SITE="$2"; shift 2;;
    --apps) APPS="$2"; shift 2;;
    --uninstall) UNINSTALL="$2"; shift 2;;
    --slugs) SLUGS="$2"; shift 2;;
    --prefixes) PREFIXES="$2"; shift 2;;
    --bench) BENCH="$2"; shift 2;;
    --skip-tests) SKIP_TESTS=1; shift;;
    --keep-site) KEEP=1; shift;;
    --out) OUT="$2"; shift 2;;
    *) echo "未知參數：$1" >&2; exit 2;;
  esac
done
[ -n "$SITE" ] && [ -n "$APPS" ] || { echo "需要 --site 與 --apps" >&2; exit 2; }
case "$SITE" in it-*) ;; *) echo "測試站名必須以 it- 開頭（避免誤動正式站）：$SITE" >&2; exit 2;; esac
[ -n "${IT_DB_ROOT_PASSWORD:-}" ] || { echo "請先 export IT_DB_ROOT_PASSWORD（資料庫 root 密碼，不寫進指令列）" >&2; exit 2; }
[ -n "${IT_ADMIN_PASSWORD:-}" ] || { echo "請先 export IT_ADMIN_PASSWORD（測試站 Administrator 密碼）" >&2; exit 2; }
cd "$BENCH" || exit 2; BENCH="$(pwd)"
[ -d "sites/$SITE" ] && { echo "站台已存在：$SITE（先刪除或換名）" >&2; exit 2; }
OUT="${OUT:-$BENCH/it-reports/$SITE}"; mkdir -p "$OUT"
REPORT="$OUT/integration-report.md"; LOG="$OUT/integration.log"
IFS=',' read -ra APP_LIST <<< "$APPS"
IFS=',' read -ra UN_LIST <<< "${UNINSTALL:-}"
FAIL=0

lookup() { # lookup "a=x,b=y" a 預設值
  local kv; IFS=',' read -ra kv <<< "$1"
  for p in "${kv[@]}"; do [ "${p%%=*}" = "$2" ] && { echo "${p#*=}"; return; }; done; echo "$3"
}
step() { # step "名稱" 指令...
  local name="$1"; shift
  echo "### $name" >> "$LOG"; echo "\$ $*" >> "$LOG"
  if "$@" >> "$LOG" 2>&1; then echo "| $name | PASS |" >> "$REPORT"; return 0
  else echo "| $name | **FAIL** |" >> "$REPORT"; FAIL=1; return 1; fi
}

{ echo "# 多 App 整合測試報告"; echo; echo "- 站台：$SITE"; echo "- App 安裝順序：${APPS//,/ → }";
  echo "- 時間：$(date '+%F %T')"; echo; echo "| 步驟 | 結果 |"; echo "|---|---|"; } > "$REPORT"
: > "$LOG"

# 1. 空白站＋developer_mode=0（模擬客戶正式站）
step "建立空白測試站" bench new-site "$SITE" --db-root-password "$IT_DB_ROOT_PASSWORD" --admin-password "$IT_ADMIN_PASSWORD" || exit 1
step "developer_mode=0" bench --site "$SITE" set-config developer_mode 0

# 2. 依序安裝、migrate 兩次（第二次驗初始資料冪等）
for app in "${APP_LIST[@]}"; do step "安裝 $app" bench --site "$SITE" install-app "$app"; done
step "migrate（第一次）" bench --site "$SITE" migrate
step "migrate（第二次，驗冪等）" bench --site "$SITE" migrate

# 3. 每個 App 規範稽核（G3）與測試（G4）
for app in "${APP_LIST[@]}"; do
  [ "$app" = "frappe" ] && continue
  step "稽核 $app" python3 "$AUDIT" "apps/$app" --strict
  if [ "$SKIP_TESTS" -eq 0 ]; then
    bench --site "$SITE" set-config allow_tests true >> "$LOG" 2>&1
    step "測試 $app" bench --site "$SITE" run-tests --app "$app"
  fi
done

# 4. 解除安裝驗收：每次只卸一個，卸完查殘留、其餘 App 重跑測試
for app in "${UN_LIST[@]}"; do
  [ -z "$app" ] && continue
  slug="$(lookup "$SLUGS" "$app" "$app")"; prefix="$(lookup "$PREFIXES" "$app" "")"
  step "解除安裝 $app" bench --site "$SITE" uninstall-app "$app" --yes --no-backup
  step "殘留檢查 $app" env -C sites "$BENCH/env/bin/python" "$HERE/residue_check.py" --site "$SITE" --app "$app" --slug "$slug" ${prefix:+--prefix "$prefix"}
  step "卸載後 migrate" bench --site "$SITE" migrate
  if [ "$SKIP_TESTS" -eq 0 ]; then
    for other in "${APP_LIST[@]}"; do
      [ "$other" = "$app" ] || [ "$other" = "frappe" ] && continue
      printf '%s\n' "${UN_LIST[@]}" | grep -qx "$other" && continue
      step "卸載 $app 後測試 $other" bench --site "$SITE" run-tests --app "$other"
    done
  fi
done

{ echo; echo "## 介面驗收（交 browser-verify，附截圖）";
  echo "1. 兩種登入順序：使用者 A（只有 app_a 入場角色）先登入、再換 B；反過來再一次。每次截首頁與 App 選單。";
  echo "2. 停用：收回某使用者的入場角色，重新登入確認該 App 卡片與 Workspace 消失、其他 App 正常。";
  echo "3. 解除安裝後：其餘 App 首頁、選單、主要表單可開。"; echo;
  echo "結論：$([ $FAIL -eq 0 ] && echo '指令層全過，待介面驗收' || echo '有失敗步驟，見 integration.log')"; } >> "$REPORT"

if [ "$KEEP" -eq 0 ] && [ $FAIL -eq 0 ]; then
  echo "（測試站保留給介面驗收；驗完執行：bench drop-site $SITE --db-root-password \"\$IT_DB_ROOT_PASSWORD\" --no-backup）" >> "$REPORT"
fi
echo "報告：$REPORT"
exit $FAIL
