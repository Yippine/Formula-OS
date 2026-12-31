#!/usr/bin/env python3
"""distill-audit（DistillLaw 校準器）：全域唯讀排查 FOS 內部 md 的精煉／模板化／formula 化趨勢。
子命令：
  scan [--json] [--days 30]        四維報告：formula 佔比／模板符合率／唯一律與總數／模板候選＋封存候選
  lossless OLD NEW [--json]        LosslessGate 硬事實比對（路徑、數字日期、編號、代碼、使用者原話）→ 缺漏清單
全部唯讀；零套用的模板只列候選，封存走 skill-archive。
"""
import argparse, json, os, re, sys, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[4]
FC = REPO / ".claude" / "skills" / "templates-contract"   # 261112 P5：template_lint 自 formula-contract 搬來
sys.path.insert(0, str(FC / "scripts"))
import template_lint as TL  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))   # PersonaPorts：core-foundation 同包 hooks/persona_paths.py
import persona_paths as PP  # noqa: E402

AICORE = Path(os.path.expanduser("~/.ai-core"))
CAP = 50
STALE_DAYS = 30
SAMPLE = 200


def formula_ratio():
    areas = {"skills/references": REPO.glob(".claude/skills/*/references/**/*.md"),
             "tasks/references": AICORE.glob("tasks/*/references/**/*.md")}
    out = {}
    for name, it in areas.items():
        files = [p for p in it if "/archived/" not in str(p) and not p.name.endswith(".plain.md")]
        f = [p for p in files if p.name.endswith(".formula.md")]
        nl_dirs = Counter(p.parent.parent.name for p in files if not p.name.endswith(".formula.md"))
        out[name] = {"md": len(files), "formula": len(f),
                     "ratio": round(len(f) / len(files), 3) if files else None,
                     "nl_heavy_top5": nl_dirs.most_common(5)}
    return out


def _managed(reg):
    """{模板 id: [Path，新到舊]}；與寫檔檢查同一套比對（template_files GlobParityLaw）。"""
    found = TL.managed_files(reg, [AICORE, REPO / ".claude"], TL._glob_hit, TL.when_ok)
    return {k: [Path(p) for p in v] for k, v in found.items()}


def _tpl_bad(t, recent, reg, multi):
    bad = []
    for p in recent:
        if t.get("exempt_mirror") and TL.lint_file(p, reg) == (t["id"], []):
            continue
        ids = [x["id"] for x in TL.match_templates(p, reg)]
        if len(ids) > 1:
            multi[tuple(ids)] += 1
        v = TL.check(p.read_text(encoding="utf-8", errors="ignore"), t.get("rules") or {})
        if v:
            bad.append({"file": str(p), "violations": v})
    return bad


def _stale(t, idle):
    """*-template skill（origin: skill）由 skill-archive 退場，不自動封存。"""
    return (not t.get("pinned")) and t.get("origin") != "skill" and (idle is None or idle > STALE_DAYS)


def template_report(days):
    reg = TL.load_registry()
    now, rows, multi, managed = time.time(), [], Counter(), _managed(reg)
    for t in [t for t in reg.get("templates") or [] if t.get("status", "active") == "active"]:
        files = managed.get(t["id"], [])
        recent = [p for p in files if now - p.stat().st_mtime <= days * 86400][:SAMPLE]
        bad = _tpl_bad(t, recent, reg, multi)
        idle = round((now - files[0].stat().st_mtime) / 86400, 1) if files else None
        rows.append({"id": t["id"], "pinned": bool(t.get("pinned")), "matched": len(files),
                     "checked": len(recent), "conform": round(1 - len(bad) / len(recent), 3) if recent else None,
                     "idle_days": idle, "violations_top5": bad[:5], "stale": _stale(t, idle)})
    n = len(reg.get("templates") or [])
    return {"count": n, "cap_alert": n > CAP, "uniqueness_conflicts": [list(k) for k in multi], "templates": rows,
            "archived": [a.get("id") for a in reg.get("archived") or []]}


def template_candidates():
    path = PP.self_path(AICORE, "capability-gaps.jsonl")
    cnt, settled = Counter(), set()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            k = str(e.get("key", ""))
            if not k.startswith("template:"):
                continue
            if e.get("settle") or e.get("op") == "settle":
                settled.add(k)
            else:
                cnt[k] += 1
    except OSError:
        pass
    return [{"key": k, "count": c} for k, c in cnt.most_common() if c >= 3 and k not in settled]


FACT_RES = {
    "path": r"(?:~|/)[\w.\-/]+\.[\w]+|(?:\.claude|\.ai-core)/[\w.\-/]+",
    "number_date": r"\b\d{2,}(?:[.:\-/]\d+)*%?",
    "id": r"\b(?:D\d{3,}\.\d+|i\d{2}|[A-Z]\d{1,3})\b",
    "code": r"`[^`\n]+`",
    "verbatim": r"^> .+$",
}


def facts(text):
    return {k: set(re.findall(r, text, re.M)) for k, r in FACT_RES.items()}


def _cases_text(path):
    """cases.ndjson → 每欄一行（quote 欄還原成 `> ` 引文），供 lossless 合併比對。"""
    import json
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        for k, v in (o.items() if isinstance(o, dict) else []):
            for s in (v if isinstance(v, list) else [v]):
                s = str(s)
                out.append(("> " + s.lstrip("> ").lstrip() if k == "quote" else s))  # 原行已帶 > 不重複加前綴
    return "\n".join(out)


def lossless(old, new, cases=()):
    nt = "\n".join(Path(n).read_text(encoding="utf-8") for n in (new if isinstance(new, (list, tuple)) else [new]))
    nt += "\n" + "\n".join(_cases_text(c) for c in cases)
    a, b = facts(Path(old).read_text(encoding="utf-8")), facts(nt)
    missing = {k: sorted(a[k] - b[k]) for k in a if a[k] - b[k]}
    return {"pass": not missing, "missing": missing,
            "semantic_checklist": ["裁決（Y／否決／改案）是否全在", "條件與例外是否全在", "因果理由（為何）是否全在"]}


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("scan"); s.add_argument("--json", action="store_true"); s.add_argument("--days", type=int, default=STALE_DAYS)
    l = sp.add_parser("lossless"); l.add_argument("old"); l.add_argument("new", nargs="+"); l.add_argument("--cases", action="append", default=[]); l.add_argument("--json", action="store_true")
    x = ap.parse_args()
    if x.cmd == "scan":
        out = {"formula_ratio": formula_ratio(), "templates": template_report(x.days), "template_candidates": template_candidates()}
        if x.json:
            print(json.dumps(out, ensure_ascii=False, indent=2)); return 0
        for k, v in out["formula_ratio"].items():
            print("formula 佔比｜%s：%s/%s＝%s；NL 偏多：%s" % (k, v["formula"], v["md"], v["ratio"], v["nl_heavy_top5"]))
        t = out["templates"]
        print("模板｜%d 份（上限提示 %d：%s）；唯一律衝突：%s；已封存：%s" % (t["count"], CAP, "超過" if t["cap_alert"] else "未超", t["uniqueness_conflicts"] or "無", t["archived"] or "無"))
        for r_ in t["templates"]:
            print("  %s｜pinned=%s｜命中 %d、近 %d 天抽 %d、符合率 %s、閒置 %s 天%s" % (r_["id"], r_["pinned"], r_["matched"], x.days, r_["checked"], r_["conform"], r_["idle_days"], "｜封存候選" if r_["stale"] else ""))
            for b in r_["violations_top5"][:3]:
                print("    ✗ %s：%s" % (b["file"], "；".join(b["violations"])))
        print("模板候選（同形回應≥3）：%s" % (out["template_candidates"] or "無"))
    elif x.cmd == "lossless":
        out = lossless(x.old, x.new, x.cases)
        print(json.dumps(out, ensure_ascii=False, indent=None if not x.json else 2))
        return 0 if out["pass"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
