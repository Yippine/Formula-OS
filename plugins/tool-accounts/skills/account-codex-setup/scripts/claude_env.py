#!/usr/bin/env python3
"""Claude 窗的 codex 帳號（account-codex-setup R₃）：~/.claude-accounts/<名>/settings.json 的 env.CODEX_HOME＝~/.codex-accounts/<名>。

Claude Code 的 Bash 工具不載 ~/.bashrc 互動段 → acct-bin wrapper 不在 PATH，codex 會直落 ~/.codex（別人的登入）。
Claude 帳號本身已依目錄選定（cc 在 ray 目錄＝ray），所以 settings env 綁同名 codex 帳號即與目錄一致。

用法：claude_env.py check|apply   （以 $HOME 起算；只讀寫 settings.json，不碰任何憑證檔）
輸出每行：<狀態>\t<帳號>\t<說明>；狀態 ok｜set｜fix｜skip
check：有 fix 列 → exit 1；apply：先備份 settings.json.bak.account-route.<ts> 再寫
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

NAME = re.compile(r"^[A-Za-z0-9_-]+$")


def main(mode):
    home = Path(os.environ["HOME"])
    root = home / ".claude-accounts"
    bad = 0
    if not root.is_dir():
        print("skip\t-\t~/.claude-accounts 不存在（尚無 Claude 帳號）")
        return 0
    ts = time.strftime("%Y%m%d_%H%M%S")
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        n = d.name
        if not NAME.match(n):
            continue
        want = str(home / ".codex-accounts" / n)
        f = d / "settings.json"
        try:
            data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        except (OSError, ValueError) as e:
            print(f"skip\t{n}\tsettings.json 無法解析（{e.__class__.__name__}），不動")
            bad += 1
            continue
        if not isinstance(data, dict):
            print(f"skip\t{n}\tsettings.json 不是物件，不動")
            bad += 1
            continue
        env = data.get("env") if isinstance(data.get("env"), dict) else {}
        cur = env.get("CODEX_HOME")
        if cur == want:
            print(f"ok\t{n}\tenv.CODEX_HOME＝~/.codex-accounts/{n}")
            continue
        what = "未設" if cur is None else f"現為 {cur}"
        if mode == "check":
            print(f"fix\t{n}\tenv.CODEX_HOME {what}（應為 ~/.codex-accounts/{n}）")
            bad += 1
            continue
        if f.exists():
            shutil.copy2(f, f.with_name(f"settings.json.bak.account-route.{ts}"))
        env["CODEX_HOME"] = want
        data["env"] = env
        tmp = f.with_name(f".settings.json.tmp.{os.getpid()}")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, f)
        print(f"set\t{n}\tenv.CODEX_HOME {what} → ~/.codex-accounts/{n}")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("check", "apply"):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
