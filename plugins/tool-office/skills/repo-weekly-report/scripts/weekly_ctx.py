#!/usr/bin/env python3
"""repo-weekly-report 機械段：算週區間、判落檔位置、取不覆蓋檔名、收本週 commit／TASKLIST 進度。
用法：python3 weekly_ctx.py [--repo .] [--week YYYY-MM-DD] [--task slug] [--project slug]
輸出 JSON：{week:{start,end}, out_dir, md, pdf, images_dir, where, commits[], tasks{}, prod_card}
"""
import argparse, datetime as dt, json, re, subprocess
from pathlib import Path


def sh(cmd, cwd):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ""


def week_range(day):
    start = day - dt.timedelta(days=day.weekday())
    return start, start + dt.timedelta(days=6)


def bound_task(repo):
    """優先：Prod Card／ACS SESSION.md 的 task: 欄；取最近修改的 active session。"""
    sess = sorted((repo / ".ai-core" / "sessions").glob("*/SESSION.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    prod_first = sorted(sess, key=lambda p: "prod" not in p.parent.name)
    for s in prod_first:
        t = s.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"^status:\s*(archived|concluded)", t, re.M):
            continue
        m = re.search(r"^task:\s*['\"]?([\w.-]+)", t, re.M)
        if m and (repo / ".ai-core" / "tasks" / m.group(1)).is_dir():
            return m.group(1), s.parent.name
    return None, None


def free_name(d, base, ext):
    p = d / f"{base}{ext}"
    n = 2
    while p.exists():
        p = d / f"{base}-{n}{ext}"
        n += 1
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--week")
    ap.add_argument("--task")
    ap.add_argument("--project")
    a = ap.parse_args()
    repo = Path(sh(["git", "rev-parse", "--show-toplevel"], a.repo).strip() or a.repo).resolve()
    day = dt.date.fromisoformat(a.week) if a.week else dt.date.today()
    ws, we = week_range(day)
    card = None
    task = a.task
    if not task and not a.project:
        task, card = bound_task(repo)
    if task:
        base = repo / ".ai-core" / "tasks" / task
        where = f"task:{task}"
    elif a.project:
        base = repo / ".ai-core" / "projects" / a.project
        where = f"project:{a.project}"
    elif (repo / ".ai-core" / "notes" / "work").is_dir():
        base = repo / ".ai-core" / "notes" / "work"
        where = "notes:work"
    else:
        base = repo / "docs"
        where = "repo:docs"
    out = base / "references" / "weekly-report" if where.split(":")[0] in ("task", "project") else base / "weekly-report"
    out.mkdir(parents=True, exist_ok=True)
    stamp = ws.strftime("%y%m%d")
    md = free_name(out, f"{stamp}_週進度報告", ".md")
    pdf = md.with_name(md.stem + "（簡報手冊版）.pdf")
    images = out / f"{md.stem}_images"
    log = sh(["git", "log", "--all", f"--since={ws} 00:00", f"--until={we} 23:59", "--no-merges",
              "--pretty=%h|%ad|%s", "--date=short"], repo).strip().splitlines()
    tasks = {}
    if task:
        tl = repo / ".ai-core" / "tasks" / task / "TASKLIST.json"
        if tl.exists():
            try:
                items = json.loads(tl.read_text(encoding="utf-8")).get("items", [])
                for it in items:
                    st = it.get("status", "?")
                    tasks[st] = tasks.get(st, 0) + 1
                tasks["_open"] = [f"{it.get('id','')} {it.get('title','')}" for it in items
                                  if it.get("status") not in ("completed", "skipped", "archived", "deferred")][:30]
            except Exception as e:
                tasks["_error"] = str(e)
    print(json.dumps({"repo": str(repo), "week": {"start": str(ws), "end": str(we)}, "where": where,
                      "prod_card": card, "out_dir": str(out), "md": str(md), "pdf": str(pdf),
                      "images_dir": str(images), "commits": log[:200], "tasks": tasks}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
