"""ledger_match — 實檔對登記簿與帳本型別（ledger_lint G1 用，唯讀）。

登記簿條目先比；查無再對帳本型別（{aicore}/personas/ledgers ≻ ledgers-contract catalog，含 archived/）的 naming：
在用型別命中＝已登記；退役型別只認退役日（updated）以前的檔，之後還在長＝有人又在寫，照報未登記。
"""
import fnmatch
import os
import re
from pathlib import Path

ROT_RE = re.compile(r"\.\d+$")


def expand(path, roots):
    out = str(path)
    for k, v in roots.items():
        if "{%s}" % k in out:
            if not v:
                return None
            out = out.replace("{%s}" % k, str(v))
    return out


def match(f, entries, roots):
    hits = []
    for e in entries:
        if e.get("status", "active") != "active":
            continue
        g = expand(e.get("path", ""), roots)
        if g and (fnmatch.fnmatch(f, g) or fnmatch.fnmatch(ROT_RE.sub("", f), g)):
            hits.append(e)
    return hits


def type_globs(aicore, roots, active=None):
    """帳本型別 naming → [(glob, 退役時間戳|None)]；在用型別排前面。"""
    import datetime as dt
    import scope_entities as se
    base = {"{persona}": "%s/personas/*" % roots["aicore"], "{repo}/.claude/state": roots.get("state") or ""}
    out, seen = [], set()
    dirs = [Path(aicore) / "personas" / "ledgers", se.CATALOG_DIR]
    for d in dirs + [x / "archived" for x in dirs]:
        for p in sorted(d.glob("*.yaml")) if d.is_dir() else []:
            try:
                t = se._yaml_load(p.read_text(encoding="utf-8")) or {}
            except Exception:   # 壞型別檔由 ledger_audit A1 報，這裡只略過
                continue
            tid, n = t.get("id"), str(t.get("naming") or "")
            if active is not None and tid and d.name != "archived" and t.get("status", "active") == "active":
                active.setdefault(tid, t)
            if not tid or tid in seen or not n:
                continue
            seen.add(tid)
            for k, v in base.items():
                if n.startswith(k):
                    n = v + n[len(k):] if v else ""
                    break
            else:
                n = n if n.startswith("/") else "%s/%s" % (roots["aicore"], n)
            if not n:
                continue
            n = n.replace("{id}", str(tid)).replace("{ext}", str(t.get("format") or "ndjson"))
            retired = None
            if t.get("status") == "archived" or d.name == "archived":
                try:
                    retired = dt.datetime.fromisoformat(str(t.get("updated"))).timestamp()
                except ValueError:
                    continue
            pattern = re.sub(r"\{[^}]*\}", "*", n)
            if active is not None and active.get(tid) is t:
                t["_pattern"] = pattern
            out.append((pattern, retired))
    return sorted(out, key=lambda x: x[1] is not None)


def typed(f, globs):
    names = (f, ROT_RE.sub("", f))
    for g, retired in globs:
        if any(fnmatch.fnmatch(x, g) for x in names) and (retired is None or os.path.getmtime(f) <= retired):
            return True
    return False


def classify(files, entries, roots, globs):
    """→ (未登記, {登記 id: [檔]})。"""
    unreg, matched = [], {}
    for f in files:
        h = match(f, entries, roots)
        if h:
            matched.setdefault(h[0]["id"], []).append(f)
        elif not typed(f, globs):
            unreg.append(f)
    return unreg, matched
