"""帳本的 only_account 僅認 Claude 帳號窗，與人格、cwd、外家登入無關。"""
import os
import re
from pathlib import Path


def applies(values):
    if "only_account" not in values:
        return True
    name = values["only_account"]
    raw = os.environ.get("CLAUDE_CONFIG_DIR")
    if not raw or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        return False
    try:
        expected = Path.home() / ".claude-accounts" / name
        return expected.is_absolute() and Path(raw).expanduser() == expected
    except (OSError, RuntimeError, ValueError):
        return False
