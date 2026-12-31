#!/usr/bin/env python3
"""gitignore-sync helper (i65 261028): replace / purge-append the AI-CORE MANAGED section from the template.

  gitignore_sync.py [repo ...]            dry-run preview for given repos (default: cwd git root)
  gitignore_sync.py --all                 dry-run for every repo under the repos root that already
                                          carries the managed section (prior opt-in)
  ... --rules 'r1,r2'                     MergeMode only adds these template rules (e.g. a newly added rule)
  ... --replace                           ReplaceMode: overwrite the whole section (drops local lines in it)
  ... --apply                             write; skips repos on --skip-branches (default main,master,prod)
                                          and repos whose .gitignore already has uncommitted changes
Modes: section present -> MergeMode (default; append template rules missing from the section before
END, keep every local line) | --replace -> ReplaceMode | no section -> PurgeAppendMode (only when the
repo is named explicitly; --all never adds a section to a repo that has none, since third-party /
colleague repos would inherit *.png, /references/ etc.).
Never stages or commits. Exit 0 = ok / in sync, 1 = error.
"""
import argparse, difflib, os, subprocess, sys
from pathlib import Path

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "references" / "gitignore.template"
BEGIN = "# --- BEGIN AI-CORE MANAGED (gitignore-sync) ---"
END = "# --- END AI-CORE MANAGED ---"


def repos_root():
    env = PP.secret_env_path(Path.home() / ".ai-core")
    for key in ("AI_CORE_REPOS_DIR", "FOS_DEPLOY_ROOT"):
        v = os.environ.get(key)
        if v:
            return v
        try:
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip()
        except OSError:
            pass
    top = git(Path.cwd(), "rev-parse", "--show-toplevel")  # fallback: parent of the current repo
    return str(Path(top).parent) if top else str(Path.cwd())


def git(repo, *a):
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def groups(tpl):
    """template -> [(header, [rules])]; header = first '# ──' comment line of the group."""
    out, header, rules = [], "", []
    for line in tpl.splitlines():
        t = line.strip()
        if t.startswith("# ──"):
            if rules:
                out.append((header, rules))
            header, rules = t, []
        elif t and not t.startswith("#"):
            rules.append(t)
    if rules:
        out.append((header, rules))
    return out


def render(text, tpl, replace=False, only=None):
    """-> (new_text, mode). mode: merge | replace | purge-append | in-sync"""
    section = BEGIN + "\n" + tpl.rstrip("\n") + "\n" + END + "\n"
    if BEGIN in text and END in text:
        head, rest = text.split(BEGIN, 1)
        body, tail = rest.split(END, 1)
        if replace:
            new = head + section + (tail[1:] if tail.startswith("\n") else tail)
            return new, ("in-sync" if new == text else "replace")
        have = {l.strip() for l in body.splitlines()}
        add = []
        for header, rules in groups(tpl):
            miss = [r for r in rules if r not in have and (only is None or r in only)]
            if miss:
                add += [""] + ([header] if header and header not in have else []) + miss
        if not add:
            return text, "in-sync"
        body = body.rstrip("\n") + "\n" + "\n".join(add) + "\n"
        return head + BEGIN + body + END + tail, "merge"
    rules = {l.strip() for l in tpl.splitlines() if l.strip() and not l.lstrip().startswith("#")}
    kept = [l for l in text.splitlines() if l.strip() not in rules]
    body = "\n".join(kept).rstrip("\n")
    return (body + "\n\n" if body else "") + section, "purge-append"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--skip-branches", default="main,master,prod")
    ap.add_argument("--quiet-diff", action="store_true")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--rules", help="comma-separated template rules; MergeMode adds only these")
    a = ap.parse_args()
    tpl = TEMPLATE.read_text(encoding="utf-8")
    skip_br = {b for b in a.skip_branches.split(",") if b}
    targets = [Path(r).resolve() for r in a.repo]
    if a.all:
        root = Path(repos_root())
        for d in sorted(root.iterdir()):
            gi = d / ".gitignore"
            if (d / ".git").exists() and gi.is_file() and BEGIN in gi.read_text(encoding="utf-8", errors="replace"):
                targets.append(d.resolve())
    if not targets:
        targets = [Path(git(Path.cwd(), "rev-parse", "--show-toplevel") or Path.cwd())]
    seen, rc = set(), 0
    for repo in targets:
        if repo in seen:
            continue
        seen.add(repo)
        gi = repo / ".gitignore"
        old = gi.read_text(encoding="utf-8") if gi.is_file() else ""
        only = {r.strip() for r in a.rules.split(",") if r.strip()} if a.rules else None
        if BEGIN not in old and a.all and repo not in [Path(r).resolve() for r in a.repo]:
            continue
        new, mode = render(old, tpl, a.replace, only)
        br = git(repo, "branch", "--show-current")
        dirty = bool(git(repo, "status", "--porcelain", "--", ".gitignore"))
        status = mode
        if mode != "in-sync" and a.apply:
            if br in skip_br:
                status += f" SKIP(branch={br})"
            elif dirty:
                status += " SKIP(.gitignore has uncommitted changes)"
            else:
                gi.write_text(new, encoding="utf-8")
                status += " WRITTEN"
        print(f"{repo.name}\tbranch={br}\t{status}")
        if mode != "in-sync" and not a.quiet_diff:
            d = difflib.unified_diff(old.splitlines(), new.splitlines(), ".gitignore", ".gitignore", lineterm="", n=1)
            for line in d:
                print("    " + line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
