"""LedgerLint G12–G14：已知檔名錯置、已封存讀者、失效中心設定。"""
from pathlib import Path

import persona_paths as PP
import scope_entities as se
from ledger_match import ROT_RE, expand, match, typed


def location_patterns(entries, globs, roots):
    """只用可辨識的檔名判定錯置，不把未建立的實例或 *.ndjson 當成證據。"""
    paths = [expand(e.get("path", ""), roots) for e in entries if e.get("status", "active") == "active"]
    paths.extend(g for g, retired in globs if retired is None)
    patterns = {}
    for path in filter(None, paths):
        name = Path(path).name
        if name.endswith((".jsonl*", ".ndjson*")):
            name = name[:-1]
        if name and not any(c in name for c in "*?[{"):
            patterns.setdefault(name, set()).add(path)
    return patterns


def archived_readers(ai, definitions):
    base = PP.personas_dir(ai) / "archived"
    archived = {p.name for p in base.glob("*") if p.is_dir()}
    archived.update(p.name[:-len(".formula.md")] for p in base.glob("*.formula.md"))
    problems = set()
    for e in definitions:
        if e.get("status", "active") != "active":
            continue
        for reader in e.get("readers") or []:
            slug = str(reader).removeprefix("persona:")
            if slug in archived and not se.persona_exists(ai, slug):
                problems.add(f"{e.get('id')} readers: {reader}")
    return sorted(problems)


def stale_registry(files, entries, active, roots):
    """同型別同檔名的實例若只命中 naming，仍須檢查登記簿是否漏改路徑。"""
    expected = {}
    for entry in entries:
        tid = entry.get("_kind") or entry.get("id")
        pattern = active.get(tid, {}).get("_pattern")
        path = expand(entry.get("path", ""), roots)
        if pattern and path and entry.get("status", "active") == "active":
            if Path(pattern).name == Path(path).name.rstrip("*"):
                expected.setdefault(tid, []).append(entry)
    for tid, rows in expected.items():
        pattern = active[tid]["_pattern"]
        for file in files:
            if typed(file, [(pattern, None)]) and not match(file, entries, roots):
                paths = sorted({expand(e["path"], roots) for e in rows})
                yield f"{tid} {file} 登記位置 {' 或 '.join(paths)}"


def drift_gates(ai, entries, active, unregistered, patterns, files, roots):
    wrong = list(stale_registry(files, entries, active, roots))
    for path in unregistered:
        expected = patterns.get(ROT_RE.sub("", Path(path).name))
        if expected:
            wrong.append(f"{path} 應在 {' 或 '.join(sorted(expected))}")
    readers = archived_readers(ai, [*entries, *active.values()])
    cleanup = []
    for hub, settings in se.hub_cards(ai).items():
        for key in sorted(PP.OBSOLETE_HUB_KEYS.intersection(settings)):
            cleanup.append(f"{PP.hub_card_path(ai, hub)}：{key}")
    return {"G12": (len(wrong), "R" if wrong else "G", wrong),
            "G13": (len(readers), "R" if readers else "G", readers),
            "G14": (len(cleanup), "Y" if cleanup else "G", cleanup)}
