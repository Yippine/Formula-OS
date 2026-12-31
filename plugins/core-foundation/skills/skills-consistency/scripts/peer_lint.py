#!/usr/bin/env python3
"""peer_lint — 同族 skill 對稱性檢查（skills-consistency 的 Symmetry 類；唯讀）。

定義：同一實體的六原子（{實體}-create／read／update／archive／link／sort）是一族；一族裡只有一支缺某個 frontmatter 欄位＝疑似漏寫。
規則：
  P1 黃  同族至少 5 支，其餘都有、只有這支沒有的欄位（該不該補由人判，所以是黃不是紅）
  P2 紅  frontmatter 的 name 與目錄名不同（用名字呼叫會找不到）
  EXEMPT 欄位只對特定動作有意義，不比：desc-omitted、disable-model-invocation、blocked-by、blocks、allowed-tools
架構：純函式 lint(skills)；test=tests/test_peer_lint.py
流程：δ = 讀全部 frontmatter → P2 逐支 → 依實體分族 → P1 → 印清單｜--json；有紅 exit 1
用法：peer_lint.py [--skills DIR] [--json]
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
ATOMS = "create|read|update|archive|link|sort"
EXEMPT = {"desc-omitted", "disable-model-invocation", "blocked-by", "blocks", "allowed-tools"}


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    for ln in (m.group(1).splitlines() if m else []):
        k = re.match(r"([\w-]+):\s*(.*)$", ln)
        if k:
            out[k.group(1)] = k.group(2).split(" #")[0].strip().strip("\"'")
    return out


def lint(skills):
    """→ (掃到幾支, [{check, light, target, msg}])"""
    fms = {p.parent.name: frontmatter(p.read_text(encoding="utf-8")) for p in sorted(Path(skills).glob("*/SKILL.md"))}
    rows, fam = [], collections.defaultdict(dict)
    for s, fm in fms.items():
        if fm.get("name") != s:
            rows.append({"check": "P2", "light": "red", "target": s, "msg": "name 寫成「%s」，與目錄名不同" % fm.get("name", "（空）")})
        m = re.match(r"(.+)-(%s)$" % ATOMS, s)
        if m:
            fam[m.group(1)][s] = set(fm) - EXEMPT
    for peers in fam.values():
        if len(peers) < 5:
            continue
        cnt = collections.Counter(k for ks in peers.values() for k in ks)
        for s, ks in peers.items():
            miss = sorted(k for k, n in cnt.items() if n == len(peers) - 1 and k not in ks)
            if miss:
                rows.append({"check": "P1", "light": "yellow", "target": s, "msg": "同族都有、只有它缺：" + "、".join(miss)})
    return len(fms), rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="同族 skill 對稱性檢查（唯讀）")
    ap.add_argument("--skills", default=str(SKILLS))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    seen, rows = lint(a.skills)
    if not seen:
        print("找不到任何 SKILL.md：%s" % a.skills, file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({"scanned": seen, "findings": rows}, ensure_ascii=False))
    else:
        for r in rows:
            print("%s %s %s：%s" % ("紅" if r["light"] == "red" else "黃", r["check"], r["target"], r["msg"]))
        print("掃 %d 支；紅 %d、黃 %d" % (seen, sum(r["light"] == "red" for r in rows), sum(r["light"] == "yellow" for r in rows)))
    return 1 if any(r["light"] == "red" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
