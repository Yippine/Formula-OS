# shellcheck shell=bash
# account-route 共用函式庫（SSOT＝account-route-setup；五個工具 skill 的 setup.sh／audit.sh 都 source 本檔）
# 原則：預設 dry-run，只有 --apply 才寫；冪等；一切路徑以 $HOME 起算（可指向沙盒）；不讀任何憑證內容。

AR_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AR_ROUTES="$HOME/.account-routes"
AR_LIBEXEC="$HOME/.local/libexec/account-route"
AR_ACCT_ROUTE="$AR_LIBEXEC/acct-route"
AR_ACCT_BIN="$HOME/.local/acct-bin"
AR_RC="$HOME/.bashrc"
AR_APPLY=0
AR_ACCOUNTS=""
AR_MULTI=0
AR_TS="$(date +%Y%m%d_%H%M%S)"
AR_RC_BACKED=""
AR_N_PASS=0 AR_N_WARN=0 AR_N_FAIL=0
AR_NAME_RE='^[A-Za-z0-9_-]+$'

ar_usage() { echo "用法：$(basename "$0") [--apply] [--multi] [--accounts \"名1 名2\"]（預設 dry-run，只列出會做的事）"; }

ar_parse_args() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --apply) AR_APPLY=1 ;;
      --multi) AR_MULTI=1 ;;
      --accounts) shift; AR_ACCOUNTS="${1:-}" ;;
      --accounts=*) AR_ACCOUNTS="${1#--accounts=}" ;;
      -h|--help) ar_usage; exit 0 ;;
      *) echo "未知參數：$1" >&2; ar_usage >&2; exit 2 ;;
    esac
    shift
  done
  local a
  for a in $AR_ACCOUNTS; do
    [[ "$a" =~ $AR_NAME_RE ]] || { echo "帳號名不合法（只收英數、_、-）：$a" >&2; exit 2; }
  done
  [ "$AR_APPLY" = 1 ] && echo "模式：apply（HOME=$HOME）" || echo "模式：dry-run（HOME=$HOME；加 --apply 才寫入）"
}

# 單人機＝路由表不存在或沒有任何非註解行（讀不到 → 當多人機，不改變現況）
ar_has_rules() { [ -e "$AR_ROUTES" ] || [ -L "$AR_ROUTES" ] || return 1; grep -qvE '^[[:space:]]*(#|$)' "$AR_ROUTES" 2>/dev/null; [ $? != 1 ]; }

# ar_do <說明> <指令...>：apply 才執行，dry-run 只印
ar_do() {
  local desc="$1"; shift
  if [ "$AR_APPLY" = 1 ]; then "$@" && echo "  ✔ $desc"; else echo "  [dry-run] $desc"; fi
}

ar_sha() { sha256sum < "$1" | cut -d' ' -f1; }
ar_perm() { stat -L -c %a "$1" 2>/dev/null; }   # 跟隨連結：帳號目錄可為相容連結（如 ~/.codex-accounts/<名> → ~/.codex）
ar_is_elf() { [ -f "$1" ] && [ "$(head -c4 "$1" 2>/dev/null | od -An -c | tr -d ' ')" = '177ELF' ]; }

# ---------- 帳號名單：路由表帳號 ∪ <根目錄> 子目錄 ∪ --accounts ----------
ar_account_names() {   # ar_account_names <帳號根目錄> [額外名單]
  local root="$1" extra="${2:-}" p a _ d
  {
    if [ -f "$AR_ROUTES" ]; then
      while IFS= read -r p || [ -n "$p" ]; do   # 帳號＝最後一欄（同 acct-route；前綴可含空白）
        p="${p%$'\r'}"; p="${p#"${p%%[![:space:]]*}"}"; [[ -z "$p" || "$p" == \#* ]] && continue
        [[ "$p" =~ ^(.*[^[:space:]])[[:space:]]+#.*$ ]] && p="${BASH_REMATCH[1]}"
        [[ "$p" =~ [^[:space:]][[:space:]]+([^[:space:]]+)[[:space:]]*$ ]] && echo "${BASH_REMATCH[1]}"
      done < "$AR_ROUTES"
    fi
    for d in "$root"/*/; do [ -d "$d" ] && basename "$d"; done
    for a in $extra; do echo "$a"; done
  } | grep -E "$AR_NAME_RE" | sort -u
}

# ---------- 檔案與目錄 ----------
_ar_install_file() {   # src dst mode
  mkdir -p "$(dirname "$2")" && cp "$1" "$2.tmp.$$" && chmod "$3" "$2.tmp.$$" && mv -f "$2.tmp.$$" "$2"
}
ar_bak_name() {   # 同秒多次備份不互蓋（各工具 setup 是不同行程）
  local b="$1.bak.account-route.$AR_TS" i=1
  while [ -e "$b" ] || [ -L "$b" ]; do b="$1.bak.account-route.$AR_TS.$i"; i=$((i+1)); done
  echo "$b"
}
_ar_backup_and_install() {   # src dst mode
  mv "$2" "$(ar_bak_name "$2")" && _ar_install_file "$1" "$2" "$3"
}
ar_install_file() {   # ar_install_file <src> <dst> <mode>
  local src="$1" dst="$2" mode="$3"
  if [ -L "$dst" ]; then
    ar_do "$dst 是連結（$(readlink "$dst")）→ 備份後換成本 skill 版本" _ar_backup_and_install "$src" "$dst" "$mode"
  elif [ -e "$dst" ]; then
    if [ "$(ar_sha "$src")" = "$(ar_sha "$dst")" ]; then
      echo "  ✅ $dst 已是本版"
      [ "$(ar_perm "$dst")" = "$mode" ] || ar_do "chmod $mode $dst" chmod "$mode" "$dst"
    else
      ar_do "$dst 與本版不同 → 備份 .bak.account-route.$AR_TS 後更新" _ar_backup_and_install "$src" "$dst" "$mode"
    fi
  else
    ar_do "安裝 $dst" _ar_install_file "$src" "$dst" "$mode"
  fi
}

ar_ensure_dir() {   # ar_ensure_dir <dir>：存在則確保 0700，不存在則建立 0700
  local d="$1"
  if [ -d "$d" ]; then
    [ "$(ar_perm "$d")" = 700 ] || ar_do "chmod 700 $d（原 $(ar_perm "$d")）" chmod 700 "$d"
  else
    ar_do "建立 $d（0700）" mkdir -p -m 700 "$d"
  fi
}

ar_ensure_account_dirs() {   # ar_ensure_account_dirs <帳號根目錄>：根目錄與既有子目錄 0700，--accounts 指定者建立
  local root="$1" a d
  [ -d "$root" ] || [ -n "$AR_ACCOUNTS" ] || { echo "  （$root 尚無帳號目錄；加 --accounts \"名1 名2\" 建立）"; return 0; }
  ar_ensure_dir "$root"
  for d in "$root"/*/; do [ -d "$d" ] && ar_ensure_dir "${d%/}"; done
  for a in $AR_ACCOUNTS; do [ -d "$root/$a" ] || ar_ensure_dir "$root/$a"; done
}

# ---------- bashrc marker 區塊 ----------
ar_block_begin() { echo "# >>> account-route:$1 >>>"; }
ar_block_end() { echo "# <<< account-route:$1 <<<"; }

ar_extract_block() {   # ar_extract_block <rc> <id>
  [ -f "$1" ] || return 1
  awk -v b="$(ar_block_begin "$2")" -v e="$(ar_block_end "$2")" '
    $0==b {on=1} on {print} on && $0==e {exit}' "$1"
}
ar_has_block() { [ -f "$1" ] && grep -qxF -- "$(ar_block_begin "$2")" "$1"; }

# 舊版手寫區塊（261208 以前直接貼在 ~/.bashrc 或 device-setup 區塊內），以行首字串辨識
ar_legacy_start() {
  case "$1" in
    route) echo "# === Account dir routing（" ;;
    cc) echo "# === Claude Code launchers ===" ;;
    gh) echo "# === GitHub CLI accounts（" ;;
    agy) echo "# === Antigravity CLI accounts（" ;;
    *) return 1 ;;
  esac
}
ar_legacy_end() {
  case "$1" in
    route) echo "# === Account dir routing end ===" ;;
    cc) echo "# === Claude Code launchers end ===" ;;
    gh) echo "# === GitHub CLI accounts end ===" ;;
    agy) echo "# === Antigravity CLI accounts end ===" ;;
    *) return 1 ;;
  esac
}
ar_has_legacy() {
  local s; s=$(ar_legacy_start "$2") || return 1
  [ -f "$1" ] && awk -v s="$s" 'index($0,s)==1 {f=1; exit} END {exit !f}' "$1"
}
ar_extract_legacy() {
  local s e; s=$(ar_legacy_start "$2") || return 1; e=$(ar_legacy_end "$2")
  awk -v s="$s" -v e="$e" 'index($0,s)==1 {on=1} on {print} on && index($0,e)==1 {exit}' "$1"
}

_ar_backup_rc_once() {
  [ -n "$AR_RC_BACKED" ] && return 0
  [ -f "$AR_RC" ] && cp -p "$AR_RC" "$(ar_bak_name "$AR_RC")"
  AR_RC_BACKED=1
}
_ar_rc_replace_block() {   # id src
  _ar_backup_rc_once
  awk -v b="$(ar_block_begin "$1")" -v e="$(ar_block_end "$1")" -v src="$2" '
    $0==b {while ((getline l < src) > 0) print l; skip=1; next}
    skip && $0==e {skip=0; next}
    !skip {print}' "$AR_RC" > "$AR_RC.tmp.$$" && cat "$AR_RC.tmp.$$" > "$AR_RC" && rm -f "$AR_RC.tmp.$$"
}
_ar_rc_append_block() {   # src
  _ar_backup_rc_once
  { [ -s "$AR_RC" ] && [ -n "$(tail -c1 "$AR_RC")" ] && echo; echo; cat "$1"; } >> "$AR_RC"
}
_ar_rc_remove_legacy() {   # id
  local s e; s=$(ar_legacy_start "$1"); e=$(ar_legacy_end "$1")
  _ar_backup_rc_once
  awk -v s="$s" -v e="$e" 'index($0,s)==1 {skip=1} !skip {print} skip && index($0,e)==1 {skip=0}' "$AR_RC" > "$AR_RC.tmp.$$" \
    && cat "$AR_RC.tmp.$$" > "$AR_RC" && rm -f "$AR_RC.tmp.$$"
}

ar_install_block() {   # ar_install_block <id> <canonical 區塊檔>
  local id="$1" src="$2" cur
  if ar_has_legacy "$AR_RC" "$id"; then
    ar_do "移除 $AR_RC 內舊版手寫區塊「$(ar_legacy_start "$id")…」（先備份 .bak.account-route.$AR_TS）" _ar_rc_remove_legacy "$id"
  fi
  if ar_has_block "$AR_RC" "$id"; then
    cur=$(mktemp); ar_extract_block "$AR_RC" "$id" > "$cur"
    if [ "$(ar_sha "$cur")" = "$(ar_sha "$src")" ]; then echo "  ✅ $AR_RC 區塊 account-route:$id 已是本版"
    else ar_do "原地更新 $AR_RC 區塊 account-route:$id（先備份）" _ar_rc_replace_block "$id" "$src"; fi
    rm -f "$cur"
  else
    ar_do "附加區塊 account-route:$id 到 $AR_RC 檔尾（先備份）" _ar_rc_append_block "$src"
  fi
}

ar_require_route_block() {   # 工具區塊依賴 route 區塊的 _acct_need／_acct_names
  ar_has_block "$AR_RC" route && return 0
  if [ "$AR_APPLY" = 1 ]; then
    echo "✋ $AR_RC 尚無 account-route:route 區塊 → 多人共用機先跑 account-route-setup/scripts/setup.sh --multi --apply；單人機不用裝" >&2
    exit 2
  fi
  echo "  ⚠ 尚無 account-route:route 區塊（apply 時會拒跑；請由 account-route-setup 依序安裝）"
}

# ---------- 稽核 ----------
ar_pass() { AR_N_PASS=$((AR_N_PASS+1)); echo "PASS  $1"; }
ar_warn() { AR_N_WARN=$((AR_N_WARN+1)); echo "WARN  $1"; [ -n "${2:-}" ] && echo "      → $2"; return 0; }
ar_fail() { AR_N_FAIL=$((AR_N_FAIL+1)); echo "FAIL  $1"; [ -n "${2:-}" ] && echo "      → $2"; return 0; }
ar_audit_end() {
  echo "── $1：PASS $AR_N_PASS／WARN $AR_N_WARN／FAIL $AR_N_FAIL"
  [ "$AR_N_FAIL" = 0 ]
}

ar_check_block() {   # ar_check_block <id> <canonical> <setup 指令提示>
  local id="$1" src="$2" fix="$3" cur
  if ar_has_block "$AR_RC" "$id"; then
    cur=$(mktemp); ar_extract_block "$AR_RC" "$id" > "$cur"
    if [ "$(ar_sha "$cur")" = "$(ar_sha "$src")" ]; then ar_pass "~/.bashrc 區塊 account-route:$id 與 skill 同版"
    else ar_fail "~/.bashrc 區塊 account-route:$id 與 skill 版本不同" "$fix"; fi
    rm -f "$cur"
    ar_has_legacy "$AR_RC" "$id" && ar_fail "~/.bashrc 仍留舊版手寫區塊「$(ar_legacy_start "$id")…」（會重複定義）" "$fix"
  elif ar_has_legacy "$AR_RC" "$id"; then
    ar_fail "~/.bashrc 只有舊版手寫區塊（無 marker，無法比對版本）" "$fix（會移除舊區塊、換成 marker 區塊）"
  else
    ar_fail "~/.bashrc 未安裝 account-route:$id 區塊" "$fix"
  fi
}

ar_check_wrapper() {   # ar_check_wrapper <已裝路徑> <canonical> <setup 提示>
  local dst="$1" src="$2" fix="$3"
  if [ ! -e "$dst" ] && [ ! -L "$dst" ]; then ar_fail "$dst 不存在" "$fix"
  elif [ -L "$dst" ]; then ar_fail "$dst 是連結（→ $(readlink "$dst")），wrapper 被換掉" "$fix"
  elif ar_is_elf "$dst"; then ar_fail "$dst 是 ELF 執行檔（被更新覆蓋，路由失效）" "$fix"
  elif [ "$(ar_sha "$dst")" = "$(ar_sha "$src")" ]; then
    ar_pass "$dst 與 skill 同版"
    [ -x "$dst" ] || ar_fail "$dst 不可執行" "chmod 755 $dst"
  else ar_fail "$dst 與 skill 版本不同（指紋 $(ar_sha "$dst" | cut -c1-12) ≠ $(ar_sha "$src" | cut -c1-12)）" "$fix"
  fi
}

ar_check_account_dirs() {   # ar_check_account_dirs <帳號根目錄> <標籤>
  local root="$1" label="$2" d bad="" n=0
  if [ ! -d "$root" ]; then ar_warn "$label 帳號根目錄 $root 不存在（尚無帳號）" "setup.sh --apply --accounts \"名1 名2\""; return 0; fi
  [ "$(ar_perm "$root")" = 700 ] || bad+=" ${root}($(ar_perm "$root"))"
  for d in "$root"/*/; do
    [ -d "$d" ] || continue; n=$((n+1)); d="${d%/}"
    [ "$(ar_perm "$d")" = 700 ] || bad+=" $(basename "$d")($(ar_perm "$d"))"
  done
  if [ -n "$bad" ]; then ar_fail "$label 帳號目錄非 0700：$bad" "chmod 700 $root $root/*/（或 setup.sh --apply）"
  else ar_pass "$label 帳號目錄 $n 個皆 0700"; fi
}

# 實跑閘：在「不屬任何帳號目錄」的暫存目錄裡跑無後綴指令，必須拒跑且沒碰到真工具（PATH 前置 stub）
ar_stub_dir() {
  local d t; d=$(mktemp -d "${TMPDIR:-/tmp}/acct-audit-stub.XXXXXX")
  for t in claude agy gh gws gwscli codex clear; do
    printf '#!/bin/sh\necho ACCT-ROUTE-STUB-RAN %s\nexit 0\n' "$t" > "$d/$t"; chmod 755 "$d/$t"
  done
  echo "$d"
}
ar_outside_dir() { mktemp -d "${TMPDIR:-/tmp}/acct-audit-out.XXXXXX"; }

# 互動 shell 實查：開一個真的 bash -i（載完整 ~/.bashrc），看 <工具> 第一個命中的是不是 acct-bin wrapper
# ∵ 只比對區塊版本抓不到「別的行又把 npm 全域 bin 前置」這類 PATH 順序問題（261210 codex 走到 ~/.npm-global/bin）
ar_check_first_in_path() {   # ar_check_first_in_path <工具> <setup 提示>
  local t="$1" fix="$2" got
  got=$(cd "$HOME" && timeout --foreground 20 bash -i -c "type -P $t" </dev/null 2>/dev/null | tail -1)
  if [ "$got" = "$AR_ACCT_BIN/$t" ]; then ar_pass "互動 shell：$t 先命中 wrapper（$AR_ACCT_BIN/$t）"
  elif [ -z "$got" ]; then ar_warn "互動 shell：找不到 $t（或 bash -i 逾時）" "開新終端跑 type -a $t 自查"
  else ar_fail "互動 shell：$t 先命中 $got，wrapper 被繞過（帳號路由失效）" "$fix（新版區塊會把 acct-bin 恆移到 PATH 最前），然後開新終端"; fi
}

ar_rc_blocks_file() {   # ar_rc_blocks_file <out> <id...>：抽出已裝區塊（marker 優先，否則舊版）供實跑
  local out="$1" id; shift; : > "$out"
  for id in "$@"; do
    if ar_has_block "$AR_RC" "$id"; then ar_extract_block "$AR_RC" "$id" >> "$out"
    elif ar_has_legacy "$AR_RC" "$id"; then ar_extract_legacy "$AR_RC" "$id" >> "$out"; fi
  done
}

# ar_try_refuse <標籤> <bash 片段>：片段在 outside 目錄、stub PATH 下執行；拒跑＝非 0 且未印 STUB
ar_check_interactive() {   # ar_check_interactive <標籤> <名稱...>：真開互動 shell 看名稱是不是函式（別名蓋住、~/.bashrc 中途語法錯都在此現形）
  local label="$1" out c t bad=""; shift
  out=$(timeout --foreground 30 bash --noprofile -ic 'for c in "$@"; do echo "AR-TYPE $c $(type -t "$c")"; done' _ "$@" 2>/dev/null </dev/null)
  for c in "$@"; do
    t=$(sed -n "s/^AR-TYPE $c //p" <<< "$out")
    [ "$t" = function ] || bad="$bad $c(${t:-未定義})"
  done
  if [ -z "$bad" ]; then ar_pass "$label：互動 shell 內都是本 skill 的函式"
  else ar_fail "$label：互動 shell 內不是函式：$bad" "alias＝~/.bashrc 在區塊之後又定義同名別名，刪掉該別名；未定義＝~/.bashrc 中途出錯，開新終端機看錯誤訊息"; fi
}
ar_try_refuse() {
  local label="$1" snippet="$2" stub out res rc
  stub=$(ar_stub_dir); out=$(ar_outside_dir)
  if ACCT= "$AR_ACCT_ROUTE" "$out" >/dev/null 2>&1; then
    ar_warn "$label：暫存目錄 $out 也被路由表命中（表內有過寬前綴？），無法驗證目錄外拒跑" "檢查 ~/.account-routes 是否有 / 或 /tmp 類前綴"
    rm -rf "$stub" "$out"; return 0
  fi
  res=$(cd "$out" && env -u ACCT -u GH_ACCOUNT -u GWS_ACCOUNT -u GWSCLI_ACCOUNT -u GH_CONFIG_DIR \
        -u GOOGLE_WORKSPACE_CLI_CONFIG_DIR -u CODEX_HOME -u CODEX_ACCOUNT -u CODEX_API_KEY PATH="$stub:$PATH" HOME="$HOME" \
        timeout 20 bash --noprofile --norc -c "$snippet" 2>&1); rc=$?
  if [ "$rc" != 0 ] && ! grep -q ACCT-ROUTE-STUB-RAN <<< "$res"; then ar_pass "$label：目錄外拒跑（exit $rc）"
  elif grep -q ACCT-ROUTE-STUB-RAN <<< "$res"; then ar_fail "$label：目錄外沒有拒跑，真的執行了工具" "依該工具 setup.sh --apply 安裝本版路由"
  else ar_fail "$label：目錄外沒有拒跑（exit $rc，可能落到寫死路徑或預設帳號）" "依該工具 setup.sh --apply 安裝本版路由"
  fi
  rm -rf "$stub" "$out"
}
