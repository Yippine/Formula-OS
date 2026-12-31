#!/usr/bin/env bash
# 安裝卷軸守門 pre-commit 到本 repo。全域 ~/.githooks/pre-commit（core.hooksPath）跑完 gitleaks 會 exec "$(git rev-parse --git-dir)/hooks/pre-commit"。
# 不用 `git rev-parse --git-path hooks`：core.hooksPath 已設時它解到全域目錄（誤判「已有他人 hook」）。
# worktree 下 git-dir（.git/worktrees/X）≠ common-dir（.git）→ 兩處都裝，主樹與各 worktree 都 exec 得到。
# 用法：bash "${CLAUDE_SKILL_DIR}/scripts/hooks/install-scroll-hook.sh"（於 repo 根內執行）
# 已有他人寫的 pre-commit（非本檔連結）→ 不覆蓋，印出要手動串接的一行（exit 2）。
set -eu
ROOT="$(git rev-parse --show-toplevel)"
SRC="$ROOT/.claude/skills/sessions-contract/scripts/hooks/pre-commit-scroll.sh"
chmod +x "$SRC"
rc=0
for GD in "$(git rev-parse --absolute-git-dir)" "$(cd "$(git rev-parse --git-common-dir)" && pwd)"; do
  DST="$GD/hooks/pre-commit"
  if [ -e "$DST" ] && [ "$(readlink -f "$DST")" != "$(readlink -f "$SRC")" ]; then
    echo "已有 $DST（非卷軸守門）。請在其中加一行：bash \"$SRC\" || exit 1" >&2
    rc=2
    continue
  fi
  mkdir -p "$GD/hooks"
  ln -sf "$SRC" "$DST"
  echo "已安裝：$DST → $SRC"
done
exit $rc
