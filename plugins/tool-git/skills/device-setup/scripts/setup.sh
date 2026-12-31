#!/bin/bash
set -e
SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# ── EnvDetect ────────────────────────────────────────────
if grep -qi "microsoft" /proc/version 2>/dev/null; then
    ENV=wsl
    WIN_USER="$(cmd.exe /c "echo %USERNAME%" 2>/dev/null | tr -d '\r\n')"
    CURSOR_ROOT="/mnt/c/Users/${WIN_USER:-$USER}/AppData/Roaming/Cursor/User"
else
    ENV=ubuntu
    CURSOR_ROOT="$HOME/.config/Cursor/User"
fi
echo "Env: $ENV"

# ── PreCheck ─────────────────────────────────────────────
gh --version > /dev/null 2>&1 && gh auth status > /dev/null 2>&1 && GH_OK=1 || GH_OK=0
[ "$GH_OK" = "0" ] && echo "⚠️  gh not auth — run \`gh auth login\` to enable credential setup"

# ── FontSetup ────────────────────────────────────────────
if [ "$ENV" = "wsl" ]; then
    LOCAL_ZIP="$SKILL_DIR/resources/JetBrainsMono.zip"
    if [ -f "$LOCAL_ZIP" ]; then
        WIN_ZIP=$(wslpath -w "$LOCAL_ZIP")
        WIN_PS1=$(wslpath -w "$SKILL_DIR/scripts/font-install-win.ps1")
        powershell.exe -ExecutionPolicy Bypass -File "$WIN_PS1" -ZipPath "$WIN_ZIP"
    else
        winget.exe install --id JetBrains.JetBrainsMono --silent 2>/dev/null \
            || echo "⚠️  winget unavailable — install JetBrains Mono manually"
    fi
else
    bash "$SKILL_DIR/scripts/font-install-linux.sh"
fi

# ── GitSetup ─────────────────────────────────────────────
# 憑證來源：~/.ai-core/config/.env（GIT_USER_EMAIL/GIT_USER_NAME），未設定則互動詢問
[ -f "$HOME/.ai-core/config/.env" ] && set -a && source "$HOME/.ai-core/config/.env" && set +a
if [ -z "$GIT_USER_EMAIL" ]; then
    read -rp "Git user.email: " GIT_USER_EMAIL
fi
if [ -z "$GIT_USER_NAME" ]; then
    read -rp "Git user.name: " GIT_USER_NAME
fi
git config --global user.email "$GIT_USER_EMAIL"
git config --global user.name  "$GIT_USER_NAME"
git config --global alias.ck  "checkout"
git config --global alias.br  "branch"
git config --global alias.cm  "commit"
git config --global alias.st  "status"
git config --global alias.lg  "log --graph --pretty=format:'%Cred%h%Creset -%C(yellow)%d%Creset %s %Cgreen(%cr) %C(bold blue)<%an>%Creset' --abbrev-commit"
git config --global alias.ov  '!clear && git br && git st && git lg -5'
git config --global alias.ss  "show --name-status"
git config --global alias.pc  "!sh -c 'git push origin main && git br -D \"\${1:-dev}\" && git ov' -"
git config --global alias.wip "!git-wip"
if [ "$GH_OK" = "1" ]; then
    # 裝了 account-gh-setup 的路由 wrapper 就走它（寫死 /usr/bin/gh 會繞過帳號路由）
    GH_HELPER='!/usr/bin/gh auth git-credential'
    grep -q 'account-gh-setup' "$HOME/.local/bin/gh" 2>/dev/null && GH_HELPER='!$HOME/.local/bin/gh auth git-credential'
    git config --global --replace-all "credential.https://github.com.helper"      "$GH_HELPER"
    git config --global --replace-all "credential.https://gist.github.com.helper" "$GH_HELPER"
fi

# ── VersionCheck helper ──────────────────────────────────
# usage: version_check <src> <dst>  → exits non-zero if src is a symlink
version_check() {
    local src="$1" dst="$2"
    [ -L "$src" ] && { echo "⚠️  $src is symlink — skip"; return 2; }
    local src_h dst_h
    src_h=$(sha256sum "$src" | cut -d' ' -f1)
    dst_h=$(sha256sum "$dst" 2>/dev/null | cut -d' ' -f1)
    [ "$src_h" = "$dst_h" ] && return 1  # identical → skip
    return 0  # differs → caller should install
}

# ── GitWipSetup ──────────────────────────────────────────
mkdir -p ~/.local/bin
CANONICAL="$SKILL_DIR/scripts/git-wip"
INSTALLED="$HOME/.local/bin/git-wip"
if version_check "$CANONICAL" "$INSTALLED"; then
    [ -f "$INSTALLED" ] && cp "$INSTALLED" "$INSTALLED.bak.$(date +%Y%m%d_%H%M%S)"
    cp "$CANONICAL" "$INSTALLED"
    echo "↺ git-wip updated"
fi
chmod +x "$INSTALLED"

# ── GitHooksSetup（260924，gitleaks 全域 pre-commit/pre-push；261018 +commit-msg title gate）────
mkdir -p ~/.githooks
GH_UPDATED=0
for pair in \
    "scripts/githooks-pre-commit:$HOME/.githooks/pre-commit" \
    "scripts/githooks-pre-push:$HOME/.githooks/pre-push" \
    "scripts/githooks-commit-msg:$HOME/.githooks/commit-msg"; do
    SRC="$SKILL_DIR/${pair%%:*}"
    DST="${pair##*:}"
    if version_check "$SRC" "$DST"; then
        [ -f "$DST" ] && cp "$DST" "$DST.bak.$(date +%Y%m%d_%H%M%S)"
        cp "$SRC" "$DST"
        chmod +x "$DST"
        echo "↺ $(basename "$DST") updated"
        GH_UPDATED=1
    else
        echo "✅ $(basename "$DST") unchanged"
    fi
done
CUR_HOOKS_PATH="$(git config --global --get core.hooksPath || true)"
if [ -z "$CUR_HOOKS_PATH" ]; then
    git config --global core.hooksPath "$HOME/.githooks"
    echo "✅ core.hooksPath 設為 ~/.githooks"
elif [ "$CUR_HOOKS_PATH" = "$HOME/.githooks" ]; then
    echo "✅ core.hooksPath 已是 ~/.githooks，略過"
else
    echo "⚠️  core.hooksPath 已設為其他路徑（$CUR_HOOKS_PATH），不覆蓋"
fi
command -v gitleaks > /dev/null 2>&1 || echo "⚠️  gitleaks 未安裝，hook 會略過掃描但不擋 commit（建議安裝：https://github.com/gitleaks/gitleaks）"

# ── BashrcSetup ──────────────────────────────────────────
CANONICAL_BASHRC="$SKILL_DIR/scripts/bashrc-custom.sh"
MARKER="# === device-setup ==="
MARKER_END="# === device-setup:end ==="
if grep -q "$MARKER" ~/.bashrc; then
    # 提取 marker 區塊寫成臨時檔再 hash，確保與 canonical hash 格式一致
    TMP_BLOCK=$(mktemp)
    sed -n "/$MARKER/,/$MARKER_END/p" ~/.bashrc > "$TMP_BLOCK"
    SRC_H=$(sha256sum "$CANONICAL_BASHRC" | cut -d' ' -f1)
    DST_H=$(sha256sum "$TMP_BLOCK" | cut -d' ' -f1)
    rm -f "$TMP_BLOCK"
    if [ "$SRC_H" != "$DST_H" ]; then
        cp ~/.bashrc ~/.bashrc.bak.$(date +%Y%m%d_%H%M%S)
        sed -i "/$MARKER/,/$MARKER_END/d" ~/.bashrc
        cat "$CANONICAL_BASHRC" >> ~/.bashrc
        echo "↺ bashrc updated"
    else
        echo "✅ bashrc unchanged"
    fi
else
    cat "$CANONICAL_BASHRC" >> ~/.bashrc
    echo "✅ bashrc appended"
fi
# shellcheck disable=SC1090
source ~/.bashrc 2>/dev/null || true

# ── CursorSetup ──────────────────────────────────────────
mkdir -p "$CURSOR_ROOT"
for pair in \
    "scripts/cursor-settings.json:$CURSOR_ROOT/settings.json" \
    "scripts/cursor-keybindings.json:$CURSOR_ROOT/keybindings.json"; do
    SRC="$SKILL_DIR/${pair%%:*}"
    DST="${pair##*:}"
    if version_check "$SRC" "$DST"; then
        [ -f "$DST" ] && cp "$DST" "$DST.bak.$(date +%Y%m%d_%H%M%S)"
        cp "$SRC" "$DST"
        echo "↺ $(basename "$DST") updated"
    else
        echo "✅ $(basename "$DST") unchanged"
    fi
done

# ── ExtSetup ─────────────────────────────────────────────
INSTALLED_EXT=$(cursor --list-extensions 2>/dev/null | tr '[:upper:]' '[:lower:]')
for ext in \
    esbenp.prettier-vscode \
    catppuccin.catppuccin-vsc \
    eamodio.gitlens \
    shd101wyy.markdown-preview-enhanced \
    subframe7536.custom-ui-style; do
    if echo "$INSTALLED_EXT" | grep -qi "^${ext}$"; then
        echo "✅ $ext"
    else
        cursor --install-extension "$ext" && echo "📦 $ext"
    fi
done

echo ""
echo "✅ device-setup complete — restart Cursor to activate"
