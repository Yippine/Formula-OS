"""CoachRepeatGuard（使用者回饋）：
ai turn 的「教練提醒：…」若與本 ACS 最近兩次教練提醒一字不差 → 拒絕落檔（第三次擋）；連續兩次照放。"""
import re
from pathlib import Path

COACH_MARK = "教練提醒"
_NUM = re.compile(r"^(\d+)-")


COACH_RE = re.compile(COACH_MARK + r"\s*(?:：|→)\s*(.+)")   # 「教練提醒：…」（舊）｜「Q1 教練提醒 → …」（coach_note.py 卷軸塊）


def coach_lines(text):
    out = []
    for ln in (text or "").splitlines():
        m = COACH_RE.search(ln)
        if m:
            out.append(m.group(1).strip(" `*>").strip())
    return [x for x in out if x]


def recent_coach(acs_dir, k=2):
    """本 ACS 最近 k 句教練提醒（新→舊），只看 ai 原檔、不看 plain。"""
    d = Path(acs_dir) / "turns"
    fs = []
    for f in list(d.glob("*-ai.md")) + list(d.glob("*/*-ai.md")):
        m = _NUM.match(f.name)
        if m:
            fs.append((int(m.group(1)), f))
    got = []
    for _, f in sorted(fs, key=lambda x: -x[0]):
        try:
            lines = coach_lines(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        for ln in reversed(lines):
            got.append(ln)
            if len(got) >= k:
                return got
    return got


def third_repeat(acs_dir, content):
    """→ 會成為連續第三次的教練提醒句｜None。"""
    new = coach_lines(content)
    if not new:
        return None
    prev = recent_coach(acs_dir, 2)
    if len(prev) == 2 and prev[0] == prev[1] == new[0]:
        return new[0]
    return None


def guard(acs_dir, content):
    """turn-write 呼叫：會成為連續第三次 → RuntimeError（拒絕落檔）。"""
    rep = third_repeat(acs_dir, content)
    if rep:
        raise RuntimeError("教練提醒與前兩次一字不差，第三次拒絕落檔：「%s」。同情境一再發生請換語氣或說法，或判斷這次不必再提醒" % rep[:80])
