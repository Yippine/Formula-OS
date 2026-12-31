#!/usr/bin/env python3
"""nf_cite — CiteGate 機械段：引用 turn 存在性＋已裁決條目無來源＋機敏樣式＋歷史堆疊段（只回行號與類別，不印值）。由 nf_entity.py cite 呼叫。"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nf_core import Ctx, find_root, read_fm  # noqa: E402

LANE_RE = re.compile(r"(?:(\d{6}(?:-\d{6})?)\S*\s*ACS\s*)?(?<![A-Za-z])(develop|discuss(?:-[a-z0-9]+)?|solo)\s*(\d{3,})"
                     r"(?:-(?:user|ai|writer-main|plain))?((?:\s*[、，,]\s*\d{3,})*)(?:\s*[～~–]\s*(\d{3,}))?")   # TurnNumLaw：破千不截成前 3 位
FILE_RE = re.compile(r"`([^`\n]+?\.(?:md|json|yaml|yml|py|log|pdf|ndjson|csv))`")
SECRET_PATS = [
    ("kv-secret", re.compile(r"(?i)(api[_ -]?key|secret|token|password|passwd|密碼|帳密)\s*[:=：]\s*[^\s<*`「]{6,}")),
    ("bot-token", re.compile(r"(?<!\d)\d{8,10}:[A-Za-z0-9_-]{30,}")),
    ("long-token", re.compile(r"(?<![\w/.-])(?=\w*\d)(?=\w*[A-Za-z])[A-Za-z0-9_]{32,}(?![\w/.-])")),
    ("acme_key", re.compile(r"acme_key_\S+")),
    ("mobile", re.compile(r"(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)")),
    ("landline", re.compile(r"(?<![\d-])\(?0[2-8]\)?[- ]\d{3,4}[- ]?\d{4}(?!\d)")),
    ("address", re.compile(r"[路街道巷弄][^\n，。；、]{0,10}?\d+\s*號")),
]
HISTORY_RE = re.compile(r"^#{1,6}\s.*(更新紀錄|更新記錄|變更紀錄|變更記錄|修訂紀錄|修訂記錄|版本紀錄|改版紀錄|本次更新|更新摘要|"
                        r"歷次更新|已更新事項|changelog|change log|revision history)", re.I)
CITE_HINT = ("TASKLIST", "TASK.md", "SCROLL", "handoff", "PROJECT.md", "SESSION.md", "未查到")


def turn_exists(sdir, lane, idx):
    for d in [sdir / "turns" / lane, sdir / "turns"]:
        if d.is_dir() and (list(d.glob("%03d-*.md" % idx)) or list(d.glob("%03d.*.md" % idx))):
            return True
    return False


def default_acs(a, fm):
    if a.acs:
        return a.acs
    if fm.get("source_kind") == "session":
        return fm.get("source_id")
    return Path(str(fm["source_acs"]).rstrip("/")).name if fm.get("source_acs") else None


def check_turns(ctx, m, ln, default, res):
    pre, lane, n0, more, rng = m.groups()
    sid = default
    if pre:
        sid = next((k for k in ctx.sessions() if k.startswith(pre)), None)
    if not sid:
        res["no_acs_refs"].append({"line": ln, "ref": m.group(0)})
        return
    sdir = ctx.sessions()[sid]["dir"] if sid in ctx.sessions() else None
    for i in [int(n0)] + [int(x) for x in re.findall(r"\d{3,}", more or "")]:
        res["turn_refs"] += 1
        if not sdir or not turn_exists(sdir, lane, i):
            res["missing_turns"].append({"line": ln, "acs": sid, "lane": lane, "idx": i})
    if rng and sdir and not any(turn_exists(sdir, lane, i) for i in range(int(n0), int(rng) + 1)):
        res["missing_turns"].append({"line": ln, "acs": sid, "lane": lane, "range": "%s～%s" % (n0, rng)})


def file_found(ctx, bases, name):
    """bases＝草稿所在目錄與其上層＋--base（草稿在暫存區時指向落點容器）＋來源 ACS 目錄；另試 repo 根相對。"""
    pat = name.replace("…", "*")
    return any(list(b.glob(pat)) or list(b.glob("**/" + pat)) for b in bases) or bool(list(ctx.root.glob(pat)))


def uncited_verdicts(lines):
    out, in_v = [], False
    for ln, line in enumerate(lines, 1):
        if line.startswith("## "):
            in_v = "已裁決" in line
        elif in_v and re.match(r"^\s*(\d+\.|[-*])\s+\S", line) and not (
                LANE_RE.search(line) or FILE_RE.search(line) or any(h in line for h in CITE_HINT)):
            out.append({"line": ln})
    return out


def cmd_cite(a):
    ctx = Ctx(find_root(a.root))
    md = Path(a.md)
    text = md.read_text(encoding="utf-8")
    fm = read_fm(md)
    default = default_acs(a, fm)
    res = {"turn_refs": 0, "missing_turns": [], "no_acs_refs": [], "unresolved_files": [], "secrets": []}
    bases = [md.parent, md.parent.parent] + [ctx.root / b for b in (a.base or [])]
    if default in ctx.sessions():
        bases.append(ctx.sessions()[default]["dir"])
    lines = text.splitlines()
    fm_end = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0) if text.startswith("---") else 0
    for ln, line in enumerate(lines, 1):
        for m in LANE_RE.finditer(line):
            check_turns(ctx, m, ln, default, res)
        res["unresolved_files"] += [{"line": ln, "file": m.group(1)} for m in FILE_RE.finditer(line)
                                    if not file_found(ctx, bases, m.group(1))]
        if ln > fm_end:
            res["secrets"] += [{"line": ln, "kind": k} for k, rx in SECRET_PATS if rx.search(line)]
    res["uncited_verdicts"] = uncited_verdicts(lines)
    res["history_sections"] = [{"line": ln} for ln, line in enumerate(lines, 1) if HISTORY_RE.match(line)]  # NoHistoryLaw
    res["fm_missing"] = [k for k in ("source_kind", "source_id", "source_snapshot")
                         if k not in fm and not (k != "source_snapshot" and fm.get("source_acs"))]
    ok = not (res["missing_turns"] or res["secrets"] or res["uncited_verdicts"] or res["history_sections"])
    print(json.dumps(dict(ok=ok, **res), ensure_ascii=False, indent=1))
    print(("✅" if ok else "❌") + " cite：引用 %d、缺 turn %d、裁決無來源 %d、機敏 %d、歷史堆疊段 %d、檔名未解析 %d" % (
        res["turn_refs"], len(res["missing_turns"]), len(res["uncited_verdicts"]), len(res["secrets"]),
        len(res["history_sections"]), len(res["unresolved_files"])), file=sys.stderr)
    return 0 if ok else 4
