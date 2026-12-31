#!/usr/bin/env python3
"""hook-score（hook 與設定檔的精煉分數；refine_score 的姊妹檔，分開出分，越低越好）。

定義：debt(檔) = 說明與註解的流水帳行數 ＋ 5×缺格數 ＋ 字數/2000；SCORE = Σ debt。範圍＝.claude/hooks/ 根目錄 .py ＋ CONFIGS。
規則：
  R1 行為不變是硬閘：相對 base（預設 dev 的 merge-base）改過的檔須全過，否則以「原債與現債取大＋10」計
     code   語法樹（去掉 docstring）相同＝已證明；不同 → base 版 docstring 的 test= 所列測試須存在、沒改過、全過
     drap   四格與 test= 不比原本少
     facts  舊說明的硬事實（路徑、數字、代號、引文）在新檔或 hooks-contract 案例帳找得到
     config 設定檔解析後內容相同
     gone   刪掉的檔，hooks 與 settings 不得還有引用
  R2 程式改動只靠測試不夠：併入 dev 前仍須過 h45 的測試與複審，本檔不取代
  R3 程式讀 __doc__ 時，模組 docstring 也算行為
架構：git／base／硬事實沿用 refine_score、distill_audit；四格沿用 hook_drap；流水帳判準沿用 refine_lint；test=test_hook_score.py
流程：hook_score.py score [--base REF] [--json]｜rank [--top N]｜check 檔名… [--base REF]（不過 exit 2）
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distill_audit as DA  # noqa: E402
import refine_lint as RL  # noqa: E402
import refine_score as RS  # noqa: E402

sys.path.insert(0, str(RL.REPO / ".claude" / "hooks"))
import hook_drap as HD  # noqa: E402
import merge_gate_tests as MT  # noqa: E402

DIR = ".claude/hooks/"
CONFIGS = (".claude/settings.json", ".claude/hooks/hook-index.json",
           ".claude/skills/hooks-contract/references/config-registry.yaml")
CASES = ".claude/skills/hooks-contract/resources/ledgers/cases.ndjson"
CH = 2000
DEFS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def in_scope(f: str) -> bool:
    return f in CONFIGS or bool(HD.FILE_RX.search(f))


def now() -> dict:
    fs = RS.git("ls-files", "--cached", "--others", "--exclude-standard", "--", DIR, *CONFIGS).splitlines()
    return {f: (RS.REPO / f).read_text(encoding="utf-8") for f in dict.fromkeys(fs)
            if in_scope(f) and (RS.REPO / f).is_file()}


def before(base: str) -> dict:
    fs = RS.git("ls-tree", "-r", "--name-only", base, "--", DIR, *CONFIGS).splitlines()
    return {f: RS.git("show", "%s:%s" % (base, f)) for f in fs if in_scope(f)}


def notes(text: str) -> str:
    """全部 docstring＋註解。"""
    out = [ast.get_docstring(n) or "" for n in ast.walk(ast.parse(text)) if isinstance(n, DEFS)]
    out += [t.string for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT]
    return "\n".join(out)


def debt(f: str, text: str) -> float:
    d = len(text) / CH
    if f.endswith(".py"):
        d += sum(bool(RL.LOG.search(x)) for x in notes(text).splitlines()) + RS.MISS_W * len(HD.parse(text)["missing"])
    return round(d, 2)


def shape(text: str) -> str:
    """去掉 docstring 的語法樹；讀 __doc__ 的檔保留模組 docstring（R3）。"""
    t = ast.parse(text)
    keep = any(isinstance(n, ast.Name) and n.id == "__doc__" or isinstance(n, ast.Attribute) and n.attr == "__doc__"
               for n in ast.walk(t))
    for n in ast.walk(t):
        if isinstance(n, DEFS) and not keep and ast.get_docstring(n, clean=False) is not None:
            n.body = n.body[1:]
    return text.split("\n", 1)[0] * text.startswith("#!") + ast.dump(t)


def tests_bad(old: str, base: str) -> str:
    """→ 不過的原因；空＝base 版列的測試都在、沒改過、全過。"""
    names = [n for n in re.findall(r"test_\w+\.py", HD.docstring(old))]
    if not names:
        return "程式有變，但原本沒有列測試，無法證明行為不變"
    py = MT.pick_python()
    if not py:
        return "找不到 pytest，測試沒跑"
    for n in dict.fromkeys(names):
        hit = [x for x in RS.git("ls-tree", "-r", "--name-only", base, "--", ".claude").splitlines() if x.endswith("/" + n)]
        if not hit:
            return "測試不存在：%s" % n
        for f in hit:
            p = RS.REPO / f
            if not p.is_file() or p.read_text(encoding="utf-8") != RS.git("show", "%s:%s" % (base, f)):
                return "測試被改過：%s" % n
            rc, out = MT.run_cmd([py, "-m", "pytest", "-q", f], str(RS.REPO))
            if rc:
                return "測試沒過：%s（%s）" % (n, (out.strip().splitlines() or ["無輸出"])[-1][:120])
    return ""


def load(f: str, text: str):
    if f.endswith(".json"):
        return json.loads(text)
    import yaml
    return yaml.safe_load(text)


def gates(f: str, old: str, new, files: dict, base: str) -> dict:
    """→ {閘名: 原因}，空＝全過。new=None 表示檔已刪。"""
    if new is None:
        stem = re.compile(r"\b%s\b" % re.escape(Path(f).stem))
        use = [k for k, t in files.items() if stem.search(t if not k.endswith(".py") else shape(t))]
        return {"gone": "仍被引用：" + "、".join(use)} if use else {}
    if not f.endswith(".py"):
        return {} if load(f, old) == load(f, new) else {"config": "設定內容有變（屬行為改動，不是精煉）"}
    bad = {}
    if shape(old) != shape(new):
        why = tests_bad(old, base)
        if why:
            bad["code"] = why
    a, b = HD.parse(old), HD.parse(new)
    more = sorted(set(b["missing"]) - set(a["missing"])) + (["test="] if a["test"] and not b["test"] else [])
    if more:
        bad["drap"] = "新缺 " + "、".join(more)
    cs = RS.REPO / CASES
    have = DA.facts(new + "\n" + (DA._cases_text(cs) if cs.is_file() else ""))
    was = DA.facts(notes(old))
    lost = [x for k in was for x in sorted(was[k] - have[k])]
    if lost:
        bad["facts"] = "少 %d 項：%s" % (len(lost), "、".join(lost[:12]))
    return bad


def evaluate(ref: str) -> dict:
    base = RS.base_of(ref)
    new, old = now(), before(base)
    total, rows, fails = 0.0, {}, {}
    for f in sorted(set(new) | set(old)):
        d = debt(f, new[f]) if f in new else 0.0
        if f in old and old[f] != new.get(f):
            was, bad = debt(f, old[f]), gates(f, old[f], new.get(f), new, base)
            if bad:
                d, fails[f] = max(d, was) + RS.PENALTY, bad
            rows[f] = {"before": was, "after": d}
        total += d
    return {"score": round(total, 2), "base": base[:12], "files": len(new), "changed": rows, "fails": fails}


def main() -> int:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("score", "rank", "check"):
        p = sp.add_parser(c)
        p.add_argument("--base", default="dev")
        if c == "score":
            p.add_argument("--json", action="store_true")
        elif c == "rank":
            p.add_argument("--top", type=int, default=20)
        else:
            p.add_argument("file", nargs="+")
    a = ap.parse_args()
    try:
        if a.cmd == "rank":
            for f, d in sorted(((f, debt(f, t)) for f, t in now().items()), key=lambda r: -r[1])[:a.top]:
                print("%8.2f  %s" % (d, f))
            return 0
        if a.cmd == "check":
            base, rc = RS.base_of(a.base), 0
            new, old = now(), before(base)
            for x in a.file:
                f = x if "/" in x else DIR + x
                if f not in old:
                    print("錯誤：base 沒有這個檔：%s" % f, file=sys.stderr)
                    return 1
                bad = gates(f, old[f], new.get(f), new, base)
                print("%s %s  %.2f→%.2f %s" % ("✗" if bad else "✓", f, debt(f, old[f]), debt(f, new[f]) if f in new else 0,
                                               "｜".join("%s：%s" % y for y in bad.items())))
                rc = 2 if bad else rc
            return rc
        r = evaluate(a.base)
    except (RuntimeError, OSError, ValueError, SyntaxError) as e:
        print("錯誤：%s" % e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    for f, bad in r["fails"].items():
        print("✗ %s %s" % (f, "｜".join("%s：%s" % y for y in bad.items())))
    print("SCORE: %.2f" % r["score"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
