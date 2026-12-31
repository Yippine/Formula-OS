#!/usr/bin/env python3
"""長文收件檔（notes/_user/User.md）確認全文已進 writer 回合後清空。

用法：user_inbox.py clear --file <User.md> --turns <ACS turns 目錄> [--apply] [--backup-dir D]
只印行號不印內容（收件檔可能含私事或機敏值）。
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path


def norm(line):
    s = line.strip()
    if s.startswith(">"):
        s = s[1:]
    return s.strip()


def lines_of(text):
    """(行號, 正規化內容)；空白行略過。兩邊同一套，原文自帶 '>' 也對得上。"""
    for no, raw in enumerate(text.split("\n"), 1):
        if raw.strip():
            yield no, norm(raw)


def turn_lines(path):
    """writer 回合的引用行剝掉一層 '>' 後再走同一套正規化。"""
    out = Counter()
    for raw in path.read_text(encoding="utf-8").split("\n"):
        s = raw.strip()
        if s.startswith(">"):
            s = s[1:].strip()
        if s:
            out[norm(s)] += 1
    return out


def check(source_text, turns_dir):
    """回傳 (完整涵蓋的回合檔或 None, 缺漏行號)。只認單一回合，不跨檔拼湊。"""
    need = list(lines_of(source_text))
    best = [no for no, _ in need]
    for path in sorted(Path(turns_dir).rglob("*-writer-*.md")):
        have = turn_lines(path)
        missing = []
        for no, s in need:
            if have[s] > 0:
                have[s] -= 1
            else:
                missing.append(no)
        if not missing:
            return path, []
        if len(missing) < len(best):
            best = missing
    return None, best


def clear(file, turns, apply=False, backup_dir=None):
    file = Path(file)
    if not file.is_file() or not Path(turns).is_dir():
        return 2, {"result": "not_found"}
    data = file.read_bytes()
    text = data.decode("utf-8-sig")
    if not text.strip():
        return 0, {"result": "empty"}
    turn, missing = check(text, turns)
    if turn is None:
        return 1, {"result": "missing", "missing": missing[:10], "missing_count": len(missing)}
    report = {"result": "would_clear", "lines": len(list(lines_of(text))), "turn": turn.name}
    if not apply:
        return 0, report
    bdir = Path(backup_dir or Path.home() / ".ai-core" / "tmp" / "user-inbox")
    bdir.mkdir(parents=True, exist_ok=True)
    backup = bdir / f"{file.stem}-{time.strftime('%y%m%d-%H%M%S')}-{os.getpid()}{file.suffix}"
    fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    with open(file, "r+b") as fh:  # 原地截斷：保留 symlink 與 inode
        if fh.read() != data:
            return 1, {"result": "changed", "backup": str(backup)}
        fh.truncate(0)
    return 0, {**report, "result": "cleared", "backup": str(backup)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["clear"])
    ap.add_argument("--file", required=True)
    ap.add_argument("--turns", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup-dir")
    a = ap.parse_args(argv)
    code, out = clear(a.file, a.turns, a.apply, a.backup_dir)
    print(json.dumps(out, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
