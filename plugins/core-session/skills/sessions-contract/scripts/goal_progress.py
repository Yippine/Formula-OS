#!/usr/bin/env python3
"""goal_progress.py — 執行目標的客觀進展（ClimbLaw 的分數來源；監督端 monitor-contract/climb.py 跨包呼叫）。

用法：goal_progress.py {[repo:]acs} [--since ISO]  → {result, done, total, commits, marks, failed}
規則：
  R1 分數只認兩件：TASKLIST 完成數（只數 completed；skipped 不算）、本卡自己的 commit 數；多寫 turn、多花 token＝有活動，不算進展
  R2 commit 來源＝T1 點名（relay_claimed_shas）∪ 本卡開發端對話紀錄裡 git 印出的 `[分支 sha]`；須查得到且提交時間 ≥ since
  R3 只動帳務檔（sessions／personas／self／memory／TASKLIST／交接包）的 commit 不算：交棒收尾每次都會產生，算了就永遠有進展
  R4 同一作者時間＋同標題只算一次（rebase／amend 換雜湊不重複加分）
  R5 marks＝T1 的「+ climb: 排除 …｜換做法 …」行數（有新證據但還沒產出＝橫移）；failed＝這些行的原文，交接時帶走
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session_views as sv  # noqa: E402

COMMIT_OUT_RE = re.compile(r"\[[\w./-]+(?: \([\w -]+\))? ([0-9a-f]{7,40})\]")
CLIMB_RE = re.compile(r"^\s*\+\s*climb\s*[:：]\s*(.+?)\s*$", re.M)
HOUSEKEEPING_RE = re.compile(r"^(?:\.ai-core/)?(?:sessions|personas|self|memory|state)/|(?:^|/)(?:TASKLIST\.json|TASK\.md|handoff(?:-history)?_[^/]*)$")
FAILED_MAX = 12


def _ts(s):
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except (TypeError, ValueError):
        return 0.0


def transcripts(ccs):
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return list(base.glob("*/%s.jsonl" % ccs)) if ccs and base.is_dir() else []


def printed_shas(ccs_list, since):
    """開發端窗的對話紀錄（since 後有寫入者）→ git commit 印出的雜湊。"""
    out = set()
    for c in ccs_list:
        for f in transcripts(c):
            try:
                if f.stat().st_mtime < since:
                    continue
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    for ln in fh:
                        if '"tool_result"' in ln:
                            out.update(COMMIT_OUT_RE.findall(ln))
            except OSError:
                continue
    return out


def develop_windows(acs_dir):
    md = (Path(acs_dir) / "SESSION.md").read_text(encoding="utf-8")
    out = []
    for k in ("claude_session_ids", "develop_ccs"):
        m = re.search(r"(?m)^%s:(.*)$" % k, md)
        out += re.findall(r"[0-9a-f]{8}-[0-9a-f-]{20,}", m.group(1)) if m else []
    return list(dict.fromkeys(out))


def count_commits(shas, repos, since):
    seen = set()
    for r in dict.fromkeys(str(Path(x).resolve()) for x in repos):
        for s in shas:
            try:
                p = subprocess.run(["git", "-C", r, "show", "--no-renames", "--name-only", "--format=%ct%x09%at|%s", s, "--"],
                                   capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                continue
            lines = p.stdout.splitlines()
            if p.returncode or not lines or "\t" not in lines[0]:
                continue
            ct, ident = lines[0].split("\t", 1)
            files = [x for x in lines[1:] if x.strip()]
            if ct.isdigit() and int(ct) >= since and any(not HOUSEKEEPING_RE.search(x) for x in files):
                seen.add(ident)
    return len(seen)


def climb_marks(acs_dir, since):
    d = Path(acs_dir) / "turns"
    out = []
    files = [f for f in d.rglob("*-ai.md") if f.parent.name.startswith("discuss") is False] if d.is_dir() else []
    for f in sorted(files, key=lambda p: p.name):
        try:
            if f.stat().st_mtime >= since:
                out += CLIMB_RE.findall(f.read_text(encoding="utf-8"))
        except OSError:
            continue
    return list(dict.fromkeys(out))


def progress(acs, since=None):
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    if not (Path(acs_dir) / "SESSION.md").is_file():
        raise RuntimeError("查無 ACS：%s" % acs)
    t0 = _ts(since)
    tp = sv.task_progress(acs_dir) or {}
    shas = sv.relay_claimed_shas(acs_dir) | printed_shas(develop_windows(acs_dir), t0)
    repos = [Path(root).parent, Path(root).resolve(), sv._project_root()]
    marks = climb_marks(acs_dir, t0)
    return {"result": "ok", "acs": Path(acs_dir).name, "done": (tp.get("done") or 0) - (tp.get("skipped") or 0), "total": tp.get("total") or 0,
            "commits": count_commits(shas, repos, t0), "marks": len(marks), "failed": marks[-FAILED_MAX:]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("acs")
    ap.add_argument("--since")
    a = ap.parse_args(argv)
    try:
        out, rc = progress(a.acs, a.since), 0
    except (RuntimeError, ValueError, KeyError, OSError) as e:
        out, rc = {"result": "錯誤", "why": str(e)}, 2
    print(json.dumps(out, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
