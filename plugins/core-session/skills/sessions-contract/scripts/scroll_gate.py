#!/usr/bin/env python3
"""scroll_gate.py — 卷軸守門單一入口（i17 綜述⑤；U12）：pre-commit（hooks/pre-commit-scroll.sh）與 formula-os-release ExitGate 共用。

跑：全部卷軸測試 tests/test_scroll*.py ∪ tests/test_hub*.py（i28 P5 GateFullLaw：舊版只跑 test_scroll_invariants.py＋test_scroll_visible.py＝2/70 檔，
使用者案例測試 test_scroll_query 紅 5 天未被擋）＋ dual_lint.py（NoDualCloseLaw L1–L6）。逐檔各起一個 pytest（部分檔合併收集會 SystemExit），
同時最多 WORKERS 個；輸出照檔名順序。
任一失敗 → exit 1（release 端 raise RuntimeError）。測試跑在 tmp 夾具，不碰真 ACS。
用法：python3 scroll_gate.py [--scripts {sessions-contract/scripts 目錄}]"""
import argparse
import concurrent.futures
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLOBS = ("tests/test_scroll*.py", "tests/test_hub*.py")
WORKERS = max(1, min(6, (os.cpu_count() or 2) // 4))   # 一次發布串行跑約 8 分鐘；留大半核心給別的視窗
CORE = ("tests/test_scroll_invariants.py", "tests/test_scroll_visible.py")   # 必在清單內（U12）


def tests(scripts=HERE):
    """→ 閘門要跑的測試檔（相對 scripts）；glob 全收，新加的卷軸測試自動入閘。"""
    scripts = Path(scripts)
    got = sorted({str(p.relative_to(scripts)) for g in GLOBS for p in scripts.glob(g) if p.is_file()})
    return got


def run(scripts=HERE):
    """→ (ok, 輸出摘要)。"""
    scripts = Path(scripts)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("CLAUDE_CODE_SESSION_ID", None)
    out, ok = [], True
    files = tests(scripts)
    missing = [c for c in CORE if c not in files]
    if missing:
        return False, "✖ 閘門清單缺核心測試：%s" % ", ".join(missing)
    cmds = [[sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f] for f in files]
    cmds += [[sys.executable, "dual_lint.py"], [sys.executable, "scroll_entry_lint.py"],
             [sys.executable, "scroll_rule_map_lint.py"]]   # i28 P1：三個唯一入口 lint；P2 RuleMapLaw 對照表 lint

    def one(cmd):
        return subprocess.run(cmd, cwd=str(scripts), env=env, capture_output=True, text=True, timeout=900)
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(one, cmds))
    for cmd, r in zip(cmds, results):
        ok = ok and r.returncode == 0
        txt = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode == 0:   # 綠：只留最後一行，避免輸出淹沒紅燈
            txt = txt.splitlines()[-1] if txt else ""
        out.append("$ %s → %d\n%s" % (" ".join(cmd[-1:] if cmd[1] == "-m" else cmd[1:]), r.returncode, txt[-3000:]))
    out.append("[scroll-gate] %d 個測試檔＋dual_lint＋entry_lint＋rule_map_lint；%s" % (len(files), "全綠" if ok else "有紅燈"))
    return ok, "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", default=str(HERE))
    a = ap.parse_args(argv)
    ok, out = run(a.scripts)
    print(out)
    if not ok:
        print("✖ [scroll-gate] 卷軸不變式／NoDualCloseLaw lint 失敗（見上）。禁 --no-verify 繞過。", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
