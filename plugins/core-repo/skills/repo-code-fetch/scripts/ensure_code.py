#!/usr/bin/env python3
"""
ensure_code.py — repos-contract EnsureCodeLaw + CodePresentGate 的機械實作（repo-create/repo-update --deep 與 research --scan-code 共用）。
用法: python3 ensure_code.py <slug> [url] [--depth N] [--check-only]
行為: .ai-core/repos/<slug>/.cache/code/.git 存在 → git fetch --prune origin＋ff-only 當前分支（失敗印 FETCH=WARN，不 ABORT）；不存在且有 url（或 REPO.md frontmatter url）→ git clone 到該路徑；
      非 git 目錄 → ABORT 警告。最後印出單行機器可讀結果：
      CODE_PRESENT=OK path=<abs> sha=<short> files=<n>   | CODE_PRESENT=ABORT reason=<...>
退出碼: 0=OK, 3=ABORT（呼叫端見 ABORT 必停止 REPO.md body 填充）。
"""
import os, re, subprocess, sys
from pathlib import Path

def root():
    p = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    while p != p.parent and not (p / ".ai-core").is_dir():
        p = p.parent
    return p

def fm_field(repo_md: Path, key: str):
    if not repo_md.exists(): return ""
    m = re.search(rf"^{key}:\s*[\"']?(\S+?)[\"']?\s*(#.*)?$", repo_md.read_text(encoding="utf-8", errors="ignore"), re.M)
    return m.group(1) if m else ""

def parse(argv):
    rest = [a for i, a in enumerate(argv) if i > 1 and not a.startswith("--") and argv[i - 1] != "--depth"]  # 深度值不是 url
    depth = None
    if "--depth" in argv[:-1]: depth = argv[argv.index("--depth") + 1]
    return (rest[0] if rest else ""), depth

def main(argv):
    if len(argv) < 2:
        print("CODE_PRESENT=ABORT reason=usage"); return 3
    slug = argv[1]; check_only = "--check-only" in argv
    url, depth = parse(argv)
    base = root() / ".ai-core" / "repos" / slug
    code = base / ".cache" / "code"
    if not url: url = fm_field(base / "REPO.md", "url")
    if fm_field(base / "REPO.md", "sync_scope") == "all": depth = None  # 全分支追蹤需完整歷史（repos-contract BranchSyncLaw）
    try:
        if (code / ".git").exists():
            if not check_only:
                f = subprocess.run(["git", "-C", str(code), "fetch", "--prune", "-q", "origin"], check=False, timeout=600)
                m = subprocess.run(["git", "-C", str(code), "merge", "--ff-only", "-q", "@{u}"], check=False, timeout=300, capture_output=True)
                if f.returncode or m.returncode: print("FETCH=WARN reason=" + ("fetch-failed" if f.returncode else "ff-only-failed"))
        elif code.exists() and any(code.iterdir()):
            print(f"CODE_PRESENT=ABORT reason=non-git-dir path={code}"); return 3
        else:
            if check_only or not url:
                print(f"CODE_PRESENT=ABORT reason={'missing' if check_only else 'no-url'} path={code}"); return 3
            code.parent.mkdir(parents=True, exist_ok=True)
            cmd = ["git", "clone", "-q"] + (["--depth", str(depth)] if depth else []) + [url, str(code)]
            r = subprocess.run(cmd, check=False, timeout=900)
            if r.returncode != 0:
                print(f"CODE_PRESENT=ABORT reason=clone-failed url={url}"); return 3
        sha = subprocess.run(["git", "-C", str(code), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        n = sum(1 for _ in code.rglob("*") if _.is_file() and ".git" not in _.parts)
        if n < 1:
            print(f"CODE_PRESENT=ABORT reason=empty path={code}"); return 3
        print(f"CODE_PRESENT=OK path={code} sha={sha} files={n}"); return 0
    except Exception as e:
        print(f"CODE_PRESENT=ABORT reason=exception:{type(e).__name__}"); return 3

if __name__ == "__main__":
    sys.exit(main(sys.argv))
