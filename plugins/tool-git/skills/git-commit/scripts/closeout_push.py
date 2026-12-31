#!/usr/bin/env python3
"""closeout_push — 收尾提交推送範圍（git-commit CloseoutPushLaw）

定義：收尾時把本卡檔案提交進 AI Core，並把該推的 repo 推上遠端；預設 dry-run，--apply 才動。
規則：
  R1 本卡檔案：只在 FOS 正本 repo（FOS_SSOT_ROOT）收尾且有 ACS 時，`git add -f` tasks/{acs}、sessions/{acs} 的文字檔並提交
     （略過 symlink、超過 1MB、檔名像機敏者、暫存與快照目錄、ndjson 流水帳；.gitignore 不改；
     提交被閘擋下即退出暫存區）
  R2 AI Core：~/.ai-core 只推目前的 machine/*；專案自帶獨立 .ai-core 庫者推其目前分支（main／prod 不推）
  R3 專案 repo：只有 FOS 正本 repo 推 dev；其他專案不推
  R4 FOS 私庫：只回報領先筆數，推送沿用 fos_build --publish
  R5 AI Core 遠端是 GitHub 非 private、非 GitHub 網址或查不到 → 不推（本機路徑可推）；禁 --force、禁 --no-verify
架構：輸出 JSON {apply, cards?, pushes[], fos?, failed}；failed 非空時離開碼 1；test=tests/test_closeout_push.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

TEXT_EXT = {".md", ".json", ".yaml", ".yml", ".txt"}
SECRET_NAME = re.compile(r"api[ _-]?key|password|token|secret|personal key| pat\.|account|serial number|"
                         r"activation code|recoverycode|應用程式密碼|\.env", re.I)
MAX_BYTES = 1024 * 1024
SCRATCH_DIRS = {"work", "__pycache__", "quarantine"}


def git(repo, *args, timeout=900):
    try:
        return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(repo), *args],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", "timeout")


def out(repo, *args):
    r = git(repo, *args)
    return r.stdout.strip() if r.returncode == 0 else ""


def toplevel(path):
    top = out(path, "rev-parse", "--show-toplevel") if Path(path).is_dir() else ""
    return Path(top).resolve() if top else None


def env_path_value(core, name):
    try:
        for line in (core / "config" / ".env").read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == name:
                value = value.strip().strip('"').strip("'")
                return Path(value).resolve() if value else None
    except OSError:
        pass
    return None


def session_acs(project):
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        return None
    try:
        state = project / ".claude" / "state" / f"session-mode-{sid}.json"
        return json.loads(state.read_text(encoding="utf-8")).get("acs_session_id")
    except (OSError, ValueError):
        return None


def card_files(core, acs):
    found = []
    for top in ("tasks", "sessions"):
        base = core / top / acs
        if base.is_symlink() or not base.is_dir():
            continue
        for folder, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SCRATCH_DIRS and not d.startswith(".")]
            for name in names:
                path = Path(folder) / name
                if (path.suffix.lower() in TEXT_EXT and not path.is_symlink()
                        and not SECRET_NAME.search(name) and path.stat().st_size <= MAX_BYTES):
                    found.append(path.relative_to(core).as_posix())
    return sorted(found)


def commit_cards(core, acs, apply):
    files = card_files(core, acs)
    changed = []
    for i in range(0, len(files), 500):
        chunk = files[i:i + 500]
        tracked = set(out(core, "ls-files", "--", *chunk).splitlines())
        dirty = set(out(core, "diff", "HEAD", "--name-only", "--", *chunk).splitlines())
        changed += [f for f in chunk if f not in tracked or f in dirty]
    result = {"acs": acs, "files": len(changed), "committed": False}
    if not changed or not apply:
        return result
    if not out(core, "branch", "--show-current").startswith("machine/"):
        result["error"] = "AI Core 不在 machine/* 分支，本卡檔案未提交"
        return result
    r = git(core, "add", "-f", "--", *changed)
    if r.returncode == 0:
        r = git(core, "commit", "-q", "-m", f"update: card files for {acs}", "--", *changed)
    if r.returncode != 0:
        result["error"] = (r.stdout + r.stderr).strip()[-800:] or f"git 離開碼 {r.returncode}"
        git(core, "reset", "-q", "--", *changed)
    else:
        result["committed"] = True
    return result


def private_remote(url):
    if url.startswith(("/", ".", "file://")):
        return True
    m = re.match(r"^(?:git@github\.com:|ssh://git@github\.com/|https://(?:[^@/]+@)?github\.com/)(.+?)(?:\.git)?/?$", url)
    if not m:
        return False
    try:
        r = subprocess.run(["gh", "repo", "view", m.group(1), "--json", "visibility", "-q", ".visibility"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and r.stdout.strip() in ("PRIVATE", "INTERNAL")


def push(repo, label, branch, apply, need_private):
    item = {"repo": label, "branch": branch}
    url = out(repo, "remote", "get-url", "--push", "origin")
    if not url:
        return dict(item, result="skipped", why="沒有 origin")
    ref = f"refs/remotes/origin/{branch}"
    known = git(repo, "rev-parse", "--verify", "-q", ref).returncode == 0
    ahead = int(out(repo, "rev-list", "--count", branch, "--not", *([ref] if known else ["--remotes=origin"])) or 0)
    item["ahead"] = ahead
    if known and not ahead:
        return dict(item, result="up-to-date")
    if need_private and not private_remote(url):
        return dict(item, result="failed", why="遠端不是私有 repo 或查不到，不推")
    if not apply:
        return dict(item, result="would-push")
    r = git(repo, "push", "-q", "-u", "origin", f"refs/heads/{branch}:refs/heads/{branch}")
    if r.returncode != 0:
        return dict(item, result="failed", why=(r.stdout + r.stderr).strip()[-800:])
    return dict(item, result="pushed")


def run(repo, core, acs=None, apply=False):
    core = Path(core).resolve()
    project = toplevel(repo)
    ssot = env_path_value(core, "FOS_SSOT_ROOT")
    is_ssot = bool(project and ssot and project == ssot)
    report = {"apply": apply, "pushes": []}
    cores = []
    if toplevel(core) == core:
        cores.append((core, "ai-core"))
    if project and project != core:
        own = (project / ".ai-core").resolve()
        if own != core and toplevel(own) == own:
            cores.append((own, "project-ai-core"))
    if is_ssot and cores and cores[0][0] == core:
        acs = acs or session_acs(project)
        if acs and re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._-]*", acs):
            report["cards"] = commit_cards(core, acs, apply)
    for path, label in cores:
        branch = out(path, "branch", "--show-current")
        allowed = branch.startswith("machine/") if path == core else branch not in ("", "main", "prod")
        if allowed:
            report["pushes"].append(push(path, label, branch, apply, need_private=True))
        else:
            report["pushes"].append({"repo": label, "branch": branch, "result": "skipped", "why": "此分支不推"})
    if is_ssot and project != core and out(project, "branch", "--show-current") == "dev":
        report["pushes"].append(push(project, "project", "dev", apply, need_private=False))
    fos = env_path_value(core, "PLUGIN_PUBLISH_ROOT")
    if is_ssot and fos and toplevel(fos):
        report["fos"] = {b: int(out(fos, "rev-list", "--count", f"origin/{b}..{b}") or 0) for b in ("dev", "main")}
    report["failed"] = [p["repo"] for p in report["pushes"] if p["result"] == "failed"]
    if report.get("cards", {}).get("error"):
        report["failed"].append("cards")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--acs")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    core = os.environ.get("AICORE_HOME") or (Path.home() / ".ai-core")
    report = run(args.repo, core, args.acs, args.apply)
    print(json.dumps(report, ensure_ascii=False))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
