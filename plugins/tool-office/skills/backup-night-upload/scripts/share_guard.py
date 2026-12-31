#!/usr/bin/env python3
"""共用上傳目錄主責檢查（owner）與給使用者腳本的失敗可見檢查（lint）。標準庫，不碰網路。

owner PATH --by 卡 [--claim 說明] [--owners OWNERS.json]
  0＝可寫；3＝別人主責（印出主責者）；4＝檔案已存在但沒登記主責（先看內容，再用 --claim 認領）。
lint SCRIPT…
  0＝全部合格；1＝有缺（逐條印）。
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

from nu_common import atomic_write

SEP = "｜"
OK, OTHER, UNKNOWN = 0, 3, 4


def load_owners(path: Path) -> dict:
    if not path.exists():
        return {"files": {}}
    d = json.loads(path.read_text(encoding="utf-8"))
    d.setdefault("files", {})
    return d


def find_owner(files: dict, name: str) -> str | None:
    """精確檔名優先，其次「目錄/」前綴，最後萬用字元；值的「｜」前段＝主責。"""
    hit = files.get(name)
    if hit is None:
        hit = next((v for k, v in files.items() if k.endswith("/") and (name + "/").startswith(k)), None)
    if hit is None:
        hit = next((v for k, v in files.items() if any(c in k for c in "*?[") and fnmatch.fnmatchcase(name, k)), None)
    return hit.split(SEP, 1)[0].strip() if hit is not None else None


def check_owner(target: Path, by: str, owners: Path, claim: str | None = None) -> tuple:
    base = owners.resolve().parent
    try:
        name = target.resolve().relative_to(base).as_posix()
    except ValueError:
        return UNKNOWN, f"✖ {target} 不在 {base} 底下"
    data = load_owners(owners)
    who = find_owner(data["files"], name)
    if who is not None:
        if who == by:
            return OK, f"✔ {name} 主責就是 {by}"
        return OTHER, f"✖ {name} 由「{who}」主責：不要覆蓋，要改先通知主責"
    if target.exists() and claim is None:
        return UNKNOWN, f"✖ {name} 已存在但沒登記主責：先看內容，確認是自己的再加 --claim 說明"
    if claim is None:
        return OK, f"✔ {name} 不存在、可新建；寫好後加 --claim 說明 登記"
    data["files"][name] = f"{by}{SEP}{claim}"
    atomic_write(owners, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return OK, f"✔ {name} 已登記主責 {by}"


def lint_script(path: Path) -> list:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    bad = []
    if path.suffix.lower() == ".ps1":
        if not raw.startswith(b"\xef\xbb\xbf"):
            bad.append("缺 UTF-8 BOM：Windows PowerShell 會把中文讀成亂碼")
        if not re.search(r"\$ErrorActionPreference\s*=\s*['\"]?Stop", code, re.I):
            bad.append("缺 $ErrorActionPreference = 'Stop'：出錯會繼續往下跑")
        if not re.search(r"\bcatch\b|\btrap\b", code, re.I):
            bad.append("缺 try/catch 或 trap：失敗沒有訊息")
        if re.search(r"\b(rclone|robocopy|ssh|scp|wsl|git|schtasks|diskpart)(\.exe)?\s", code, re.I) and "$LASTEXITCODE" not in code:
            bad.append("呼叫外部程式卻沒查 $LASTEXITCODE：外部程式失敗不會觸發 catch")
        if not re.search(r"\bRead-Host\b|\bpause\b", code, re.I):
            bad.append("結尾沒有停住（Read-Host）：視窗一關就看不到錯誤")
    else:
        if not re.search(r"^\s*set\s+-\w*e", code, re.M):
            bad.append("缺 set -e：出錯會繼續往下跑")
        if not re.search(r"\btrap\b.*\b(ERR|EXIT)\b", code):
            bad.append("缺 trap … ERR：失敗沒有訊息")
    if not re.search(r"失敗|FAILED", code):
        bad.append("沒有「失敗」字樣的輸出：使用者分不出成功或失敗")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("owner")
    o.add_argument("path", type=Path)
    o.add_argument("--by", required=True)
    o.add_argument("--claim")
    o.add_argument("--owners", type=Path, default=Path.home() / ".night-upload/OWNERS.json")
    l = sub.add_parser("lint")
    l.add_argument("scripts", type=Path, nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "owner":
        code, msg = check_owner(a.path.expanduser(), a.by, a.owners.expanduser(), a.claim)
        print(msg)
        return code
    rc = 0
    for s in a.scripts:
        bad = lint_script(s)
        print(f"{'✖' if bad else '✔'} {s}" + "".join(f"\n  - {b}" for b in bad))
        rc = rc or int(bool(bad))
    return rc


if __name__ == "__main__":
    sys.exit(main())
