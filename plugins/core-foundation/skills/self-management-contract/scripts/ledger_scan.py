"""LedgerLint 共用實檔掃描，依型別及登記簿補收已知檔名。"""
import re
from pathlib import Path

import persona_paths as PP
from ledger_drift import location_patterns
from ledger_match import ROT_RE, classify, type_globs

SCAN_EXT = (".ndjson", ".jsonl")
PERSONA_GLOBS = ("personas/*/ledgers/*.md", "personas/*/CHANGELOG.ndjson", "personas/*/PACK.json")


def scan(roots, patterns=None):
    """→ 實檔帳本路徑清單（絕對路徑字串）。"""
    files = set()

    def take(p):
        n = ROT_RE.sub("", p.name)
        if p.is_file() and (n.endswith(SCAN_EXT) or "ledger" in n.lower() or n in (patterns or {})) and not n.endswith(".lock") \
                and not n.endswith((".py", ".pyc", ".md", ".req", ".stamp")) and n != "ledger-registry.yaml" and not re.search(r"\.(?:corrupt|bad)\.(?:jsonl|ndjson)$", n):
            files.add(str(p.resolve()))

    ai = roots.get("aicore")
    if ai:
        ai = Path(ai)
        for sub in (PP.self_dir(ai), ai / "config"):
            for p in sub.rglob("*") if sub.is_dir() else []:
                if "archived" not in p.relative_to(sub).parts:   # 封存快照不是現役帳本
                    take(p)
        s = ai / "sessions"
        if s.is_dir():
            for p in s.glob("*"):
                take(p)
            for p in list(s.glob("*/*")) + list(s.glob("archived/*/*")):
                take(p)
        for p in ai.glob("plugins/*/references/*"):
            take(p)
        for p in ai.glob("personas/*/ledgers/*"):
            if p.parent.parent.name not in PP.RESERVED_PERSONA_SLUGS:
                take(p)
        files.update(str(p.resolve()) for g in PERSONA_GLOBS for p in ai.glob(g) if p.is_file())  # 261111 人格帳本依樣式直收
    for k in ("state", "home_state"):
        d = roots.get(k)
        if d and Path(d).is_dir():
            for p in Path(d).iterdir():
                take(p)
    return sorted(files)


def inspect_ledgers(aicore, entries, roots):
    active = {}
    globs = type_globs(aicore, roots, active)
    patterns = location_patterns(entries, globs, roots)
    files = scan(roots, patterns)
    unreg, matched = classify(files, entries, roots, globs)
    return active, patterns, files, unreg, matched
