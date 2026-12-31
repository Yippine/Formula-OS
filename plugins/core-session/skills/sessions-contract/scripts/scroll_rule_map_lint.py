#!/usr/bin/env python3
"""scroll_rule_map_lint.py — RuleMapLaw（i28 P2／S12）：卷軸規則 ↔ 實作 ↔ 測試對照表 lint（scroll_gate 呼叫）。

$$\\text{RuleMapLaw}=\\forall r\\in\\text{map}:\\;r.mode{=}mechanical\\Rightarrow\\exists\\,impl\\wedge\\exists\\,test\\in\\text{Gate}；\\;|\\{r:self\\_discipline\\}|\\le\\text{SELF\\_DISCIPLINE\\_MAX}（\\text{只減不增}）；\\;\\text{REQUIRED}\\subseteq ids$$

表＝sessions-contract/references/scroll-rule-map.yaml。impl 寫 `file` 或 `file:func`（func 須有 def／class）；test 寫 `tests/x.py` 或 `tests/x.py::Name`。
沒寫 gate＝卷軸類：路徑相對 scripts、test 須在 scroll_gate 清單。`gate: merge`＝靠合併前測試（merge_gate_tests.select_tests 按改到的 skill 整包跑）：
路徑相對 .claude（`skills/{名}/…`、`hooks/…`），test 須是 test_*.py 且在該 skill 的測試目錄；每個 impl 所屬的 skill（或 hooks）都要有 test，否則改了實作不會跑到測試。
用法：python3 scroll_rule_map_lint.py [--map PATH] [--scripts DIR]；exit 1＝擋。"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = HERE.parent / "references" / "scroll-rule-map.yaml"
SELF_DISCIPLINE_MAX = 6   # 7→6（work.L14＝TodayOff）；8→7（HandoverLaw 已實作）；S13：15→8（work.L18、DiscussDigestLaw、personal.L13、work.L13、LocateLaw、BindLaw、ScopeLaw 機械化）；S12 基線 15（只准往下改：機械化一條就把這裡減一）
REQUIRED = {"%s.%s" % (h, l) for h in ("personal", "work") for l in ("L5", "L9", "L10", "L12", "L13", "L18")}
MODES = ("mechanical", "self_discipline")
GATES = (None, "merge")
MERGE_TEST = re.compile(r"(skills/[^/]+)/(?:scripts/)?tests/test_[^/]+\.py|(hooks)/tests/test_[^/]+\.py")   # 同 merge_gate_tests.select_tests 的取檔範圍
MERGE_IMPL = re.compile(r"(skills/[^/]+)/.+\.py|(hooks)/.+\.py")


def _load(p):
    import yaml
    return (yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}).get("rows") or []


def _has_def(path, name):
    return bool(re.search(r"^\s*(?:def|class)\s+%s\b" % re.escape(name), path.read_text(encoding="utf-8"), re.M))


def _owner(rx, f):
    """→ 該檔所屬的 `skills/{名}` 或 `hooks`；不在合併前測試範圍內（含 `..`）→ None。"""
    m = None if ".." in Path(f).parts else rx.fullmatch(f)
    return m and (m.group(1) or m.group(2))


def lint(map_path=MAP, scripts=HERE, cap=SELF_DISCIPLINE_MAX):
    """→ 問題清單（空＝綠）。"""
    import scroll_gate
    scripts = Path(scripts)
    gate = set(scroll_gate.tests(scripts))
    rows, bad, ids, selfd = _load(map_path), [], set(), 0
    for r in rows:
        rid, mode = r.get("id"), r.get("mode")
        if rid in ids:
            bad.append("%s：重複列" % rid)
        ids.add(rid)
        if mode not in MODES:
            bad.append("%s：mode 須為 %s" % (rid, "/".join(MODES)))
            continue
        if mode == "self_discipline":
            selfd += 1
            continue
        if not r.get("impl") or not r.get("test"):
            bad.append("%s：mechanical 列缺 impl 或 test（只靠自律請標 self_discipline）" % rid)
            continue
        if r.get("gate") not in GATES:
            bad.append("%s：gate 只能不寫或寫 merge" % rid)
            continue
        merge = r.get("gate") == "merge"
        base = scripts.parents[2] if merge else scripts
        tested = {_owner(MERGE_TEST, str(x).partition("::")[0]) for x in r["test"]}
        for x in r["impl"]:
            f, _, fn = str(x).partition(":")
            p = base / f
            if merge and _owner(MERGE_IMPL, f) not in tested - {None}:
                bad.append("%s：改 %s 時合併前測試跑不到這列的 test（要有同一個 skill 或 hooks 的測試）" % (rid, f))
            if not p.is_file():
                bad.append("%s：impl 檔不存在 %s" % (rid, f))
            elif fn and not _has_def(p, fn):
                bad.append("%s：impl 找不到 def %s（%s）" % (rid, fn, f))
        for x in r["test"]:
            f, _, name = str(x).partition("::")
            p = base / f
            if not p.is_file():
                bad.append("%s：test 檔不存在 %s" % (rid, f))
                continue
            if merge and not _owner(MERGE_TEST, f):
                bad.append("%s：test 不在合併前測試會跑的位置 %s" % (rid, f))
            if not merge and f not in gate:
                bad.append("%s：test 不在 scroll_gate 閘門清單 %s" % (rid, f))
            if name and not _has_def(p, name):
                bad.append("%s：test 找不到 %s（%s）" % (rid, name, f))
    for m in sorted(REQUIRED - ids):
        bad.append("%s：必列 lesson 缺列" % m)
    if selfd > cap:
        bad.append("self_discipline %d 條 > 基線 %d（只減不增；要新增請先機械化）" % (selfd, cap))
    return bad


def stats(map_path=MAP):
    rows = _load(map_path)
    return {m: sum(1 for r in rows if r.get("mode") == m) for m in MODES}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default=str(MAP))
    ap.add_argument("--scripts", default=str(HERE))
    a = ap.parse_args(argv)
    sys.path.insert(0, a.scripts)
    bad = lint(a.map, a.scripts)
    s = stats(a.map)
    for b in bad:
        print("✖ [rule-map] " + b)
    print("[rule-map] mechanical %d／self_discipline %d（基線 %d）；%s" % (
        s["mechanical"], s["self_discipline"], SELF_DISCIPLINE_MAX, "綠" if not bad else "%d 項擋下" % len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
