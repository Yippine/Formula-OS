#!/bin/bash
SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOCAL_ZIP="$SKILL_DIR/resources/JetBrainsMono.zip"

fc-list | grep -qi "JetBrains Mono" && echo "✅ font already installed" && exit 0

if [ -f "$LOCAL_ZIP" ]; then
    FONT_DIR="$HOME/.local/share/fonts/JetBrainsMono"
    mkdir -p "$FONT_DIR"
    unzip -o "$LOCAL_ZIP" -d "$FONT_DIR"
    fc-cache -fv
else
    sudo apt install -y fonts-jetbrains-mono && fc-cache -fv
fi
