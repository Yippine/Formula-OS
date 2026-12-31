#!/usr/bin/env bash
# account-gws-setup 稽核（唯讀）：acct-bin wrapper 同版且非 ELF、bashrc 區塊與 PATH 順序、帳號目錄 0700、目錄外實跑
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../account-route-setup/scripts/lib.sh
. "$HERE/../../account-route-setup/scripts/lib.sh"
FIX="bash $HERE/setup.sh --apply"

echo "▶ account-gws（gws／gwscli）"
ar_check_wrapper "$AR_ACCT_BIN/gws" "$HERE/gws-wrapper" "$FIX"
ar_check_wrapper "$AR_ACCT_BIN/gwscli" "$HERE/gwscli-wrapper" "$FIX"
ar_check_block gws "$HERE/bashrc-gws.sh" "$FIX"
if ar_has_block "$AR_RC" gws; then
  # 區塊之後若又有行把 ~/.local/bin 前置到 PATH，真 gws 會搶在 wrapper 前面
  bl=$(grep -nxF -- "$(ar_block_end gws)" "$AR_RC" | head -1 | cut -d: -f1)
  later=$(awk -v n="$bl" 'NR>n && /^[[:space:]]*(export[[:space:]]+)?PATH=/ && /\.local\/bin/ && !/acct-bin/' "$AR_RC" | head -1)
  if [ -n "$later" ]; then ar_fail "~/.bashrc 在 gws 區塊之後又前置 ~/.local/bin（wrapper 被蓋過）：$later" "把該行移到 account-route 區塊之前"
  else ar_pass "PATH 順序：~/.local/acct-bin 在 ~/.local/bin 之前"; fi
fi
ar_check_first_in_path gws "$FIX"
ar_check_account_dirs "$HOME/.gws-accounts" "gws"
ar_check_account_dirs "$HOME/.gwscli-accounts" "gwscli"
for old in gws gws-company gwscli gwscli-company; do
  p="$HOME/.config/$old"
  # gwscli 系讀 $XDG_CONFIG_HOME/gwscli：舊 XDG 目錄只剩 gwscli 一個連結＝同為相容連結
  [ ! -L "$p" ] && [ -d "$p" ] && [ -L "$p/gwscli" ] && [ "$(ls -A "$p")" = gwscli ] && p="$p/gwscli"
  if [ -L "$p" ]; then
    tgt=$(readlink -f -- "$p")
    case "$tgt" in
      "$HOME/.gws-accounts/"*|"$HOME/.gwscli-accounts/"*)
        ar_pass "~/.config/$old 已遷移，留相容連結 → ${tgt/#$HOME/\~}（不經 wrapper 的腳本照用此帳號）" ;;
      *) ar_warn "~/.config/$old 是連結但不指向帳號目錄（→ $tgt）" "改指 ~/.gws-accounts/<名>（gwscli → ~/.gwscli-accounts/<名>/gwscli）或移除" ;;
    esac
  elif [ -e "$p" ]; then
    ar_warn "舊設定 ~/.config/$old 仍在（wrapper 不會用它）" "自行決定歸屬後 mv 到 ~/.gws-accounts/<名>（gwscli → ~/.gwscli-accounts/<名>/gwscli）；要讓不經 wrapper 的腳本照舊，原處留 ln -s 連結"
  fi
done
for t in gws gwscli; do
  if [ -f "$AR_ACCT_BIN/$t" ] && ! ar_is_elf "$AR_ACCT_BIN/$t"; then
    ar_try_refuse "$t 實跑 $t" "'$AR_ACCT_BIN/$t' --version"
  else
    ar_fail "$t wrapper 不存在或是 ELF，無法實跑" "$FIX"
  fi
done
ar_audit_end "account-gws"
