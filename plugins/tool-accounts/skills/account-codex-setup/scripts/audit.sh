#!/usr/bin/env bash
# account-codex-setup 稽核（唯讀）：acct-bin wrapper 同版且非 ELF、bashrc 區塊與 PATH 順序、帳號目錄 0700、
# 各 Claude 帳號 env.CODEX_HOME、~/.codex 歸屬、目錄外實跑
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
FIX="bash $HERE/setup.sh --apply"

echo "▶ account-codex（codex）"
ar_check_wrapper "$AR_ACCT_BIN/codex" "$HERE/codex-wrapper" "$FIX"
ar_check_block codex "$HERE/bashrc-codex.sh" "$FIX"
if ar_has_block "$AR_RC" codex; then
  # 區塊之後若又有行把 ~/.local/bin 或 npm 全域 bin 前置到 PATH，真 codex 會搶在 wrapper 前面
  bl=$(grep -nxF -- "$(ar_block_end codex)" "$AR_RC" | head -1 | cut -d: -f1)
  later=$(awk -v n="$bl" 'NR>n && /^[[:space:]]*(export[[:space:]]+)?PATH=/ && /(\.local\/bin|npm-global|npm\/bin)/ && !/acct-bin/' "$AR_RC" | head -1)
  if [ -n "$later" ]; then ar_fail "~/.bashrc 在 codex 區塊之後又前置 ~/.local/bin／npm 全域 bin（wrapper 被蓋過）：$later" "把該行移到 account-route 區塊之前"
  else ar_pass "PATH 順序：~/.local/acct-bin 在 ~/.local/bin／npm 全域 bin 之前"; fi
fi
ar_check_first_in_path codex "$FIX"
ar_check_account_dirs "$HOME/.codex-accounts" "codex"

# Claude 窗：Bash 工具不載 bashrc 互動段，靠 settings env.CODEX_HOME（缺＝Claude 窗裡的 codex 會落到 ~/.codex）
while IFS=$'\t' read -r st n msg; do
  case "$st" in
    ok) ar_pass "Claude 帳號 $n：$msg" ;;
    fix) ar_fail "Claude 帳號 $n：$msg → Claude 窗裡的 codex 會用到 ~/.codex（別人的登入）" "$FIX" ;;
    skip) [ "$n" = - ] && ar_warn "$msg" || ar_warn "Claude 帳號 $n：$msg" "手動修好 settings.json 後重跑 $FIX" ;;
  esac
done < <(python3 -I "$HERE/claude_env.py" check 2>&1)

# ~/.codex 歸屬：未認領＝WARN（wrapper 不用它，但不經 wrapper／未設 CODEX_HOME 的行程仍會用）
if [ -L "$HOME/.codex" ]; then
  tgt=$(readlink -f -- "$HOME/.codex")
  case "$tgt" in
    "$HOME/.codex-accounts/"*) ar_pass "~/.codex 已遷移，留相容連結 → ${tgt/#$HOME/\~}" ;;
    *) ar_warn "~/.codex 是連結但不指向帳號目錄（→ $tgt）" "改指 ~/.codex-accounts/<名> 或移除" ;;
  esac
elif [ -d "$HOME/.codex" ]; then
  owner=""
  for l in "$HOME/.codex-accounts"/*; do
    [ -L "$l" ] && [ "$(readlink -f -- "$l")" = "$(readlink -f -- "$HOME/.codex")" ] && owner=$(basename "$l")
  done
  if [ -n "$owner" ]; then ar_pass "~/.codex 已歸 $owner（~/.codex-accounts/$owner → ~/.codex）"
  else ar_warn "~/.codex 尚無歸屬（不經 wrapper 的 codex 都會用它）" "確認是誰的登入後 ln -s ~/.codex ~/.codex-accounts/<名>"; fi
fi

if [ -f "$AR_ACCT_BIN/codex" ] && ! ar_is_elf "$AR_ACCT_BIN/codex"; then
  ar_try_refuse "codex 實跑 codex" "'$AR_ACCT_BIN/codex' exec hi"
else
  ar_fail "codex wrapper 不存在或是 ELF，無法實跑" "$FIX"
fi
ar_audit_end "account-codex"
