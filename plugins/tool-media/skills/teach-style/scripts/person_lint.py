#!/usr/bin/env python3
"""person_lint — PersonShiftLaw（i156 W55 turn 677）：主持人的「你」從對大 UU 轉向對觀眾時，先用「我們」過渡，之後才切回「你」。

使用者回饋。

判定（逐行；行首【AI】＝大 UU，其餘＝主持人；可在行首加【@uu】【@viewer】【@self】明標對象，明標優先）：
  主持人行的對象：明標 ≻ 上一行是大 UU（＝回 UU）≻ 上一行主持人對 UU 且本行是延續（【@uu】才算）≻ 觀眾
  PERSON_SHIFT（WARN）：主持人剛對 UU 用「你／you」，下一個對觀眾的主持人行又用「你／you」，且中間沒有「我們／we」過渡
用法：person_lint.py {design/script.tts.md｜製作目錄}… [--json] [--strict]；預設只警告 exit 0，--strict 有 WARN 即 exit 1。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from humor_lint import parse, resolve  # noqa: E402

YOU = re.compile(r"\byou(r|rs|rself)?\b|你", re.I)
WE = re.compile(r"\b(we|us|our|ourselves)\b|我們|咱們", re.I)
TAG = re.compile(r"【@(uu|viewer|self)】")


def addressee(rows):
    """→ 每列對象：ai／uu／viewer／self。"""
    out, prev = [], None
    for r in rows:
        if r["role"] == "ai":
            who = "ai"
        else:
            m = TAG.search(r["raw"])
            who = m.group(1) if m else ("uu" if prev == "ai" else "viewer")
        out.append(who); prev = who
    return out


def lint(rows):
    res, armed = [], False          # armed＝主持人剛對 UU 用過「你」，尚未出現「我們」過渡
    for r, who in zip(rows, addressee(rows)):
        if who == "ai":
            continue
        text = " ".join(r["sides"])
        if who == "uu":
            armed = armed or bool(YOU.search(text))
            continue
        if WE.search(text):
            armed = False
            continue
        if who == "viewer" and armed and YOU.search(text):
            res.append({"line": r["line"], "code": "PERSON_SHIFT", "text": r["raw"][:40],
                        "fix": "前一句的「你」是對大 UU；轉向觀眾先用「我們」（例：我們一直想改變 卻改變不了），之後才慢慢切回「你」；確定仍對 UU 說請行首標【@uu】"})
            armed = False
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--json", action="store_true"); ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    total = 0
    for f in map(resolve, a.files):
        res = lint(parse(f)); total += len(res)
        if a.json:
            print(json.dumps({"file": f, "warns": res}, ensure_ascii=False))
        else:
            for x in res:
                print(f"{f}:{x['line']} {x['code']} 「{x['text']}」→ {x['fix']}")
    print(f"PERSON_WARN {total}" if total else "PERSON_OK")
    return 1 if (total and a.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
