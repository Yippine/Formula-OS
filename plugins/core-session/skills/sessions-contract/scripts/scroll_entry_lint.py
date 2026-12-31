#!/usr/bin/env python3
"""scroll_entry_lint.py — 卷軸三個唯一入口 lint（i28 P1；scroll_gate 呼叫）。

E1 選擇器（ResolveUnitLaw）：除 scroll_model.py 外，禁止 ①SEL_RE.match( 自行解析選擇器 ②同一行把 _sel_hit／uid_hit 跟 ["acs"]／.get("acs") 等值比對綁在一起
   （舊寫法 `e.get("acs") == x["acs"] and _sel_hit(x, e)` 只認單位本體 acs，中心轉寫單位的 alias／顯示值點不到）。點名一律 scroll_model.unit_hit／resolve_unit。
E2 去留（scroll-query-invariants.md 單位去留單一判定）：直接呼叫 st.hide(／st.expire( 的次數只准減不准增（BASE＝i28 S2 盤點；v1 鏈刪除時同步調降）；
   新規則一律加進 scroll_visible.unit_fate，不得在別處自己貼隱藏／過期標籤。
E3 等答（AskGuard）：「等答中」標籤只准經 scroll_ask.ask_hide 貼（禁 hide(e, ASK_TAG)／hide(e, "等答中") 散落）。
用法：python3 scroll_entry_lint.py [--scripts DIR]；有違規 exit 1。"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = {"hub_once.py": 3, "scroll_ask.py": 1, "hub_autohide.py": 1, "hub_body.py": 1, "scroll_idgate.py": 2,
        "hub_seen.py": 2, "scroll_ingest.py": 1, "scroll_lead.py": 1,
        "scroll_query.py": 2, "scroll_flush.py": 7, "scroll_visible.py": 3}
HIDE_RE = re.compile(r"\b_?st\.(hide|expire)\(")
ACS_EQ = re.compile(r"""(\[["']acs["']\]|\.get\(["']acs["']\))\s*[!=]=|[!=]=\s*\S*(\[["']acs["']\]|\.get\(["']acs["']\))""")
ASK_RE = re.compile(r"""\bhide\(\s*\w+\s*,\s*(ASK_TAG|["']等答中["'])""")


def scan(scripts=HERE):
    bad = []
    for p in sorted(Path(scripts).glob("*.py")):
        if p.name == Path(__file__).name:
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        if p.name not in ("scroll_model.py", "scroll_resolve.py"):
            for i, l in enumerate(lines, 1):
                code = l.split("#", 1)[0]
                if "SEL_RE.match(" in code:
                    bad.append("E1 %s:%d 自行解析選擇器（改用 scroll_model.sel_specs／resolve_unit）" % (p.name, i))
                if re.search(r"\b(_sel_hit|uid_hit)\(", code) and ACS_EQ.search(code):
                    bad.append("E1 %s:%d 選擇器另比 acs（改用 scroll_model.unit_hit）" % (p.name, i))
        n = sum(1 for l in lines if HIDE_RE.search(l.split("#", 1)[0]))
        if n > BASE.get(p.name, 0):
            bad.append("E2 %s 直接 hide／expire %d 次 > 基準 %d（規則加進 scroll_visible.unit_fate）" % (p.name, n, BASE.get(p.name, 0)))
        for i, l in enumerate(lines, 1):
            if ASK_RE.search(l.split("#", 1)[0]) and p.name != "scroll_ask.py":
                bad.append("E3 %s:%d 等答中標籤要經 scroll_ask.ask_hide" % (p.name, i))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", default=str(HERE))
    bad = scan(ap.parse_args(argv).scripts)
    for b in bad:
        print("✖", b)
    print("[scroll-entry-lint] %s" % ("全綠" if not bad else "%d 筆違規" % len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
