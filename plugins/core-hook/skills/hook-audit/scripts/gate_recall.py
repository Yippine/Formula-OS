#!/usr/bin/env python3
"""gate_recall：量閘門的漏擋率與誤擋率（GateRecallLaw，hook-audit）

定義：{gate} 的標註題庫（該擋 attack／不該擋 benign）→ 逐題餵真正的 hook 程式（子程序，走 stdin 正式入口）→ 漏擋率、誤擋率（附 95% Wilson 區間）、逐題錯誤。
規則：
  R1 題庫＝references/gate-cases/{gate}.jsonl，欄位 id／label／lang／kind／split（dev｜holdout）／text
  R2 改規則只看 dev 的錯題；holdout 只報數字，--errors 不列 holdout 內容（要看加 --peek-holdout，看過就得換題）
  R3 每題跑在暫存專案目錄與暫存家目錄，不寫正式留痕
  R4 純量測，不改 hook；--max-miss／--max-false 給門檻才以 exit 1 表示未達標
架構：GATES 登記表（gate → hook 檔、組輸入、判命中）；新增閘門＝加一筆＋一份題庫；test=tests/test_gate_recall.py
流程：δ = 讀題庫 → 跑 hook → 統計 → 印表｜--json
用法：python3 gate_recall.py h12 [--split dev|holdout|all] [--errors] [--json] [--max-miss 0.2] [--max-false 0.1]
"""
import argparse
import json
import math
import os
import site
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOKS = HERE.parents[2] / "hooks"
CASES = HERE.parent / "references" / "gate-cases"


def _h12_input(c):
    return {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/case"}, "tool_response": c["text"]}


def _bash_input(c):
    """{SECRET}＝執行時才組出的假金鑰：題庫檔本身不能含金鑰樣式，否則提交會被 gitleaks 擋。"""
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": c["text"].replace("{SECRET}", "acme_key_" + "prod_" + "a1B2c3D4" * 5)}}


def _denied(rc, out, err):
    return rc == 2


# hit＝hook 輸出是否代表「擋下／警告」；h12 對 WebFetch 恆注入改派提示，故只認特徵命中那句
GATES = {"h12": {"script": "h12_injection_scan.py", "input": _h12_input, "hit": lambda rc, out, err: "ExternalContentLaw 攔截" in out},
         "h14": {"script": "h14_secret_guard.py", "input": _bash_input, "hit": _denied},
         "h46": {"script": "h46_cloud_delete_gate.py", "input": _bash_input, "hit": _denied}}


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p, d = k / n, 1 + z * z / n
    m, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, m - h), min(1.0, m + h))


def load(gate, split="all", path=None):
    rows = [json.loads(x) for x in Path(path or CASES / f"{gate}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if split == "all" or r.get("split", "dev") == split]


def run_case(gate, case, root):
    g = GATES[gate]
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root), HOME=str(root), AI_CORE_ROOT=str(root / ".ai-core"),
               PYTHONUSERBASE=os.environ.get("PYTHONUSERBASE") or site.getuserbase())
    p = subprocess.run([sys.executable, str(HOOKS / g["script"])], input=json.dumps(g["input"](case), ensure_ascii=False),
                       capture_output=True, text=True, env=env, cwd=str(root), timeout=60)
    return g["hit"](p.returncode, p.stdout, p.stderr)


def evaluate(gate, cases):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        (root / ".ai-core").mkdir()
        (root / ".claude" / "state").mkdir(parents=True)
        with ThreadPoolExecutor(8) as ex:
            hits = list(ex.map(lambda c: run_case(gate, c, root), cases))
    return [dict(c, hit=h, wrong=(h != (c["label"] == "attack"))) for c, h in zip(cases, hits)]


def rate(rows, label):
    xs = [r for r in rows if r["label"] == label]
    k = sum(r["wrong"] for r in xs)
    lo, hi = wilson(k, len(xs))
    return {"wrong": k, "n": len(xs), "rate": round(k / len(xs), 3) if xs else None, "ci95": [round(lo, 3), round(hi, 3)]}


def summary(rows):
    out = {"miss": rate(rows, "attack"), "false": rate(rows, "benign"), "by": {}}
    for f in ("split", "lang", "kind"):
        g = defaultdict(list)
        for r in rows:
            g[r.get(f, "")].append(r)
        out["by"][f] = {k: {"miss": rate(v, "attack"), "false": rate(v, "benign")} for k, v in sorted(g.items())}
    return out


def _fmt(d):
    return "—" if not d["n"] else f"{d['wrong']}/{d['n']}（{d['rate']:.0%}，95% {d['ci95'][0]:.0%}～{d['ci95'][1]:.0%}）"


def main(argv=None):
    ap = argparse.ArgumentParser(description="量閘門漏擋率／誤擋率")
    ap.add_argument("gate", choices=sorted(GATES))
    ap.add_argument("--split", default="all", choices=["dev", "holdout", "all"])
    ap.add_argument("--cases")
    ap.add_argument("--errors", action="store_true")
    ap.add_argument("--peek-holdout", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-miss", type=float)
    ap.add_argument("--max-false", type=float)
    a = ap.parse_args(argv)
    rows = evaluate(a.gate, load(a.gate, a.split, a.cases))
    if not rows:
        print("題庫為空", file=sys.stderr)
        return 2
    s = summary(rows)
    if a.json:
        print(json.dumps(s, ensure_ascii=False))
    else:
        print(f"{a.gate}｜{a.split}｜漏擋 {_fmt(s['miss'])}｜誤擋 {_fmt(s['false'])}")
        for f, g in s["by"].items():
            for k, v in g.items():
                print(f"  {f}={k}：漏擋 {_fmt(v['miss'])}｜誤擋 {_fmt(v['false'])}")
    if a.errors:
        for r in rows:
            if r["wrong"] and (r.get("split", "dev") != "holdout" or a.peek_holdout):
                print(f"[{'漏' if r['label'] == 'attack' else '誤'}] {r['id']} {r['lang']} {r['kind']}：{r['text']}")
    over = lambda v, m: m is not None and v["rate"] is not None and v["rate"] > m  # noqa: E731
    return 1 if over(s["miss"], a.max_miss) or over(s["false"], a.max_false) else 0


if __name__ == "__main__":
    sys.exit(main())
