#!/usr/bin/env python3
"""template_files — 模板納管檔列舉（GlobParityLaw：稽核端與寫檔端同一套比對）。

template_lint --all 與 distill_audit scan 都從這裡取檔。比對沿用 template_lint 的 fnmatch 語意（`*` 可跨目錄），
不用 pathlib／glob（`*` 不跨目錄）：兩種解讀並存時，寫檔會檢查、稽核卻報零命中。
"""
import fnmatch
import json
import os
import re
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "__pycache__", "archived", "worktrees", "state", ".venv"}


def _name_re(templates):
    """先用檔名段粗篩，免得每個檔都跑完整路徑比對。"""
    names = {g.rsplit("/", 1)[-1] for t in templates for g in t.get("applies_to") or []}
    return re.compile("|".join(fnmatch.translate(n) for n in sorted(names))) if names else None


def _walk(roots, name_re):
    seen = set()
    for root in roots:
        for d, subs, files in os.walk(root):
            subs[:] = [s for s in subs if s not in SKIP_DIRS]
            for f in files:
                if name_re.match(f):
                    p = os.path.realpath(os.path.join(d, f))   # 相容捷徑指向同一檔 → 只算一次
                    if p not in seen and os.path.isfile(p):
                        seen.add(p)
                        yield p.replace("\\", "/")


def managed_files(reg, roots, glob_hit, when_ok):
    """→ {模板 id: [檔，新到舊]}；roots＝要走訪的根（.ai-core、{repo}/.claude），archived 等目錄不計。"""
    active = [t for t in reg.get("templates") or [] if t.get("status", "active") == "active"]
    out, memo, name_re = {t["id"]: [] for t in active}, {}, _name_re(active)
    if not name_re:
        return out

    def when(p, w):   # when 只看所屬 SESSION.md → 同目錄同答案
        if not w:
            return True
        k = (os.path.dirname(p), json.dumps(w, sort_keys=True))
        if k not in memo:
            memo[k] = when_ok(p, w)
        return memo[k]

    for p in _walk([str(r) for r in roots if Path(r).is_dir()], name_re):
        for t in active:
            if glob_hit(p, t.get("applies_to")) and not glob_hit(p, t.get("exclude")) and when(p, t.get("when")):
                out[t["id"]].append(p)
    for fs in out.values():
        fs.sort(key=os.path.getmtime, reverse=True)
    return out
