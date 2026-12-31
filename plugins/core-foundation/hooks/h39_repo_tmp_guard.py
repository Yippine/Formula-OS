#!/usr/bin/env python3
"""h39 RepoTmpGuard（PreToolUse：Write｜Edit｜MultiEdit｜NotebookEdit｜Bash；TmpPlacementLaw）

定義：AI 不再往 repo 根 `tmp/` 放東西（只留本人自放的輸入檔）→ 窄擋新建，給替代路徑。
規則：
  R1 Write／Edit／MultiEdit／NotebookEdit 的 file_path 落在 {repo 根}/tmp/** 且檔案不存在 → deny（exit 2）並給替代路徑
  R2 既有檔可編輯；只認 repo 根層 tmp/，不擋 x/tmp/ 與 ~/.ai-core 的 tmp/
  R3 Bash 重導（> tmp/x、>> tmp/x、tee tmp/x）只注入提醒（additionalContext），不 deny
  R4 不用 ask（背景窗會卡住）；未掛 .ai-core 的 repo → ManagedGate no-op；出錯放行
架構：PreToolUse（Write｜Edit｜MultiEdit｜NotebookEdit｜Bash）；無 state／log；import fos_gate；test=test_h39_repo_tmp_guard.py
流程：δ = Write 類：路徑在 repo 根 tmp/ 且不存在 → exit 2 ⊕ 替代路徑｜Bash：重導向到 tmp/ → 提醒｜其餘 exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json
import os
import re
import sys
from pathlib import Path

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
REDIR_RE = re.compile(r"(?<![0-9&<>=])>>?\s*['\"]?((?:\./)?tmp/[^\s;&|>'\"]+)")
TEE_RE = re.compile(r"\btee\s+(?:-\w+\s+)*['\"]?((?:\./)?tmp/[^\s;&|>'\"]+)")
HEREDOC_RE = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", re.S)

ALT = ("改用：AI 自用中間檔 → $CLAUDE_JOB_DIR/tmp/{用途}/（無則 /tmp/aicore-{用途}-{唯一後綴}）；"
       "給本人看且屬 AI Core／FOS → ~/.ai-core/tmp/（KC 內寫 .ai-core/tmp/…）；給本人複製的長指令 → /tmp/cmd-{用途}-{唯一後綴}.sh（回報絕對路徑）")
DENY_MSG = ("✖ [h39 repo-tmp-guard] 不再於 repo 根 tmp/ 新建檔（TmpPlacementLaw 261119）：@@\n"
            + ALT + "\n（逃生口：本人明說要放 repo tmp/ 時，請他先自建該空檔，既有檔可編輯。）\n")
BASH_NOTE = ("⚠ [h39 repo-tmp-guard] 指令把輸出重導到 repo 根 tmp/（@@）。TmpPlacementLaw：AI 不再寫 repo tmp/；"
             + ALT + "。若此 tmp/ 是該專案正式目錄（非 AI 暫存）可忽略。")


def _real(p: Path) -> Path:
    try:
        return p.resolve()
    except OSError:
        return p


def _repo_root(start: Path):
    """由 start 往上找含 .git（目錄或 worktree 檔）的最近祖先。"""
    cur = start
    while True:
        if (cur / ".git").exists():
            return cur
        if cur.parent == cur:
            return None
        cur = cur.parent


def _aicore_home() -> Path:
    return _real(Path(os.path.expanduser("~/.ai-core")))


def blocked_path(file_path: str, cwd: str = "") -> str:
    """file_path 是否為「repo 根 tmp/ 下尚不存在的檔」；是 → 回解析後路徑，否 → ''。"""
    if not file_path:
        return ""
    base = Path(cwd or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    p = Path(os.path.expanduser(file_path))
    p = p if p.is_absolute() else base / p
    parent = _real(p.parent)
    full = parent / p.name
    root = _repo_root(parent)
    if root is None or root == _aicore_home():
        return ""
    try:
        rel = full.relative_to(root)
    except ValueError:
        return ""
    if not rel.parts or rel.parts[0] != "tmp" or len(rel.parts) < 2:
        return ""
    if full.exists():
        return ""
    return str(full)


def bash_target(cmd: str) -> str:
    stripped = HEREDOC_RE.sub(" ", cmd)
    for rx in (REDIR_RE, TEE_RE):
        m = rx.search(stripped)
        if m:
            return m.group(1)
    return ""


def check(payload):
    """回 (deny_msg, note)；其一為空字串。"""
    tool = payload.get("tool_name", "")
    ti = payload.get("tool_input") or {}
    cwd = str(payload.get("cwd") or "")
    if tool in WRITE_TOOLS:
        hit = blocked_path(str(ti.get("file_path") or ti.get("notebook_path") or ""), cwd)
        return (DENY_MSG.replace("@@", hit), "") if hit else ("", "")
    if tool == "Bash":
        t = bash_target(str(ti.get("command") or ""))
        return ("", BASH_NOTE.replace("@@", t)) if t else ("", "")
    return ("", "")


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    deny, note = check(payload)
    if deny:
        sys.stderr.write(deny)
        return 2
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": note}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
