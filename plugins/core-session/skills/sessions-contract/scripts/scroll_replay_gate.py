#!/usr/bin/env python3
"""scroll_replay_gate.py — ReplayLaw 機械閘（i28 S13-B）：develop ai turn（T1）寫「卷軸修好」必附重放結果，否則拒寫。

接入點：sv_autodecide._turn_write_core（kind=ai、role=develop，與 t1_lint／carryover_guard 同一條檢查鏈；turn-write 與 develop-close 共走）。
判定：草稿同時含 ①卷軸脈絡（scroll／卷軸／scroll_*.py）②宣稱修好（已修／修好／修正完成／fixed）→ 須引用一個存在、
  JSON 內 pass=true 且 real_untouched=true 的 scroll_replay 結果檔（草稿內出現其路徑）；否則 RuntimeError（非零 exit＋理由）。
逃生口：草稿有一行「不涉可見集合：{理由}」（理由須非空）→ 放行（誤判用；理由留在 turn 供事後稽核）。
python3 scroll_replay_gate.py {草稿檔}   → exit 0 通過／1 拒寫"""
import json
import re
import sys
from pathlib import Path

SCROLL_RE = re.compile(r"scroll|卷軸|\bhub[ -]?scroll", re.I)
FIXED_RE = re.compile(r"已修|修好|修正完成|已修正|已修復|修復完成|\bfixed\b|\bresolved\b", re.I)
PATH_RE = re.compile(r"(?:[\w.~/\\:-]*[/\\])?[\w.-]+\.json")
ESCAPE_RE = re.compile(r"^\s*(?:[-*>]\s*)?不涉可見集合[：:]\s*(\S.*)$", re.M)


def _good(p):
    try:
        d = json.loads(Path(p).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and d.get("pass") is True and d.get("real_untouched") is True


def problems(content):
    """→ 違規說明（空 list＝通過）。"""
    text = content or ""
    if not (SCROLL_RE.search(text) and FIXED_RE.search(text)):
        return []
    if ESCAPE_RE.search(text):
        return []
    paths = [m.group(0) for m in PATH_RE.finditer(text)]
    if any(_good(p) for p in paths):
        return []
    seen = [p for p in paths if Path(p).expanduser().is_file()]
    why = "引用的 json 不是 pass=true 且 real_untouched=true 的重放結果" if seen else "沒有引用存在的重放結果檔路徑"
    return [why]


def gate(content):
    bad = problems(content)
    if bad:
        raise RuntimeError("卷軸修好回報缺重放結果（ReplayLaw）：%s。先跑 scroll_replay.py（兩中心真帳本副本重放），"
                           "把結果 json 路徑寫進草稿（須 pass=true、real_untouched=true）；確不涉可見集合則加一行"
                           "「不涉可見集合：{理由}」" % "；".join(bad))


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    src = sys.stdin.read() if not a or a[0] == "-" else Path(a[0]).read_text(encoding="utf-8")
    try:
        gate(src)
    except RuntimeError as e:
        print("✖ %s" % e, file=sys.stderr)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
