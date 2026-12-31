#!/usr/bin/env python3
"""只讀檢查與訊息產生器。--message 讀取草稿，輸出含追溯欄位的提交訊息。"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def locate(skill, rel, kind="skills"):
    for path in _xpkg_dirs(skill, Path(__file__).resolve().parents[3], kind):
        if (path / rel).is_file():
            return path / rel
    raise ValueError(f"XPKG_MISSING: {skill}/{rel}")


def git(*args):
    return subprocess.check_output(["git", *args]).decode(errors="surrogateescape").rstrip("\n")


def host():
    sys.path.insert(0, str(locate("sessions-contract", "scripts/host_seat.py").parent))
    from host_seat import resolve
    name, sid = resolve()
    if not sid or name not in {"claude", "agy", "codex"}:
        raise ValueError("無法確認工具與對話編號")
    return name, sid


def staged_fos(amend=False):
    root = git("rev-parse", "--show-toplevel")
    def query(*args):
        return git("-C", root, *args)

    flags = ("--no-relative", "--no-renames", "--name-only", "-z")
    paths = query("diff", "--cached", *flags).split("\0")[:-1]
    if amend:
        # 保守取聯集，包括根提交、搬出或還原的路徑。
        paths += query("diff-tree", "--root", "-m", "-r", "--no-commit-id",
                       *flags, "HEAD").split("\0")[:-1]
    if not paths:
        raise ValueError("無已暫存異動")
    marker = ".claude/skills/formula-os-release/SKILL.md"
    source = marker in paths or query("ls-files", "--", marker)
    if not source:
        # 先前已移除發布技能時仍按正本處理，含分支起點。
        source = query("log", "-1", "--format=%H", "--all", "--", marker)
    if not source:
        return False
    sys.path.insert(0, str(locate("h45_merge_gate.py", "", "hooks").parent))
    from h45_merge_gate import is_fos, is_high_risk
    return any(is_fos(p) or is_high_risk(p) or p.startswith((".codex/", ".agents/"))
               or p in {"AGENTS.md", "CLAUDE.md"} for p in paths)


def route(tool, amend=False):
    branch = git("branch", "--show-current")
    if not branch or branch == "main":
        raise ValueError("禁止直接提交到 main 或分離的 HEAD")
    if not staged_fos(amend):
        return "direct"
    if branch in {"dev", "prod", "master"}:
        raise ValueError("FOS 需施工分支")
    if tool == "claude":
        return "h45"
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if Path(common).resolve() == Path(git("rev-parse", "--absolute-git-dir")).resolve():
        raise ValueError("Codex／agy 修改 FOS 須在獨立 worktree")
    return "claude-pr"


def prepare(task, item, acs, amend=False):
    for value in (task, item, acs):
        if not re.fullmatch(r"[\w][\w.-]*", value):
            raise ValueError("無效的 task、item 或 ACS 編號")
    tool, sid = host()
    mode = route(tool, amend)
    claim = locate("task-update", "scripts/item_claim.py")
    result = subprocess.check_output([sys.executable, str(claim), task, item, "check"])
    current = json.loads(result)
    if not isinstance(current, dict) or (current.get("host"), current.get("session"), current.get("acs")) != (tool, sid, acs):
        raise ValueError("認領工具、對話或 ACS 不符")
    return {"AI-Tool": tool, "ACS": acs, "Task-Item": f"{task}#{item}",
            "AI-Time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "Review-Route": mode}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("task", "item", "acs"):
        ap.add_argument(key)
    ap.add_argument("--message", action="store_true")
    ap.add_argument("--amend", action="store_true")
    a = ap.parse_args()
    msg = sys.stdin.read().strip() if a.message else ""
    try:
        trailers = prepare(a.task, a.item, a.acs, a.amend)
        if not a.message:
            print(json.dumps(trailers, ensure_ascii=False))
            return 0
        if not msg or re.search(r"[\u2e80-\u9fff\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef]", msg.splitlines()[0]):
            raise ValueError("需要英文標題")
        if any(re.search(rf"^\s*{key}\s*[:=]", msg, re.I | re.M) for key in trailers):
            raise ValueError("提交訊息請勿重複指定追溯欄位")
        suffix = "\n".join(f"{key}: {val}" for key, val in trailers.items())
        prior = subprocess.check_output(["git", "interpret-trailers", "--parse"], input=msg + "\n", text=True)
        sep = "\n" if prior.strip() else "\n\n"
        print(f"{msg}{sep}{suffix}")
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"拒絕提交：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
