#!/usr/bin/env bash
# KC 本地 pre-commit：卷軸守門（i17 綜述⑤ 主閘；U12 test_gate_installed 檢查本檔）。
# 全域 ~/.githooks/pre-commit 跑完 gitleaks 後 exec 本 repo 的 .git/hooks/pre-commit（本檔由 install-scroll-hook.sh 安裝）。
# 暫存含 .claude/skills/sessions-contract/scripts/ 或 .claude/skills/hub-*-template/ → 跑
#   全部卷軸測試 tests/test_scroll*.py ∪ tests/test_hub*.py（含 test_scroll_invariants.py、test_scroll_visible.py；i28 P5）＋ dual_lint.py（經 scroll_gate.py）；失敗即擋。禁 --no-verify。
set -u
ROOT="$(git rev-parse --show-toplevel)"
if ! git diff --cached --name-only | grep -qE '^\.claude/skills/(sessions-contract/scripts/|hub-[^/]*-template/)'; then
  exit 0
fi
GATE="$ROOT/.claude/skills/sessions-contract/scripts/scroll_gate.py"
[ -f "$GATE" ] || { echo "✖ [scroll-gate] 找不到 $GATE" >&2; exit 1; }
python3 "$GATE" --scripts "$ROOT/.claude/skills/sessions-contract/scripts" >/tmp/scroll-gate.$$ 2>&1
rc=$?
if [ $rc -ne 0 ]; then
  cat /tmp/scroll-gate.$$ >&2
fi
rm -f /tmp/scroll-gate.$$
exit $rc
