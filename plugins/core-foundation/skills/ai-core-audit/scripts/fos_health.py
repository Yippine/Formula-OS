#!/usr/bin/env python3
"""fos_health — FOS 生態健康總分（越低越好，0＝所有檢查全綠）。

定義：同時跑各稽核工具，把紅黃項目加總；SCORE = 紅 ＋ 0.25×黃 ＋ 25×壞掉的檢查。
  完備（斷鏈、測試覆蓋）歸 complete_score、精煉（長度）歸 refine_score／hook_score，本檔不重算。
規則：
  R1 檢查找不到、逾時、當掉、輸出讀不懂 → 記「壞掉」扣 25 分，不當作沒問題（沒檢查≠通過）
  R2 紅項逐筆計、不設上限；同一問題只由一支檢查負責
  R3 本檔只讀不寫；各檢查也須唯讀
  R4 分數含使用者層資料（帳本、中心設定），所以不同機器分數可以不同；同一台前後比較才有意義
架構：CHECKS 登記表（代號 → 腳本、參數、解析器）；goal_ledger check-set 讀最後一行 SCORE；test=tests/test_fos_health.py
流程：δ = 並行跑 CHECKS → 解析成（紅, 黃, 明細）→ 印表 → SCORE
用法：fos_health.py [--only 代號 …] [--list [N]] [--json] [--log FILE] [--skills DIR] [--timeout 秒]
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
BROKEN_COST = 25
YELLOW_COST = 0.25


def _json(out):
    if "{" not in out:
        raise ValueError("沒有 JSON 輸出")
    return json.loads(out[out.index("{"):])


def p_findings(out, rc):
    """{findings:[{light, check, target, msg}]}：ledger_audit 與四支結構檢查共用。"""
    fs = _json(out)["findings"]
    pick = lambda light: ["%s %s：%s" % (f["check"], f["target"], f["msg"]) for f in fs if f["light"] == light]  # noqa: E731
    return pick("red"), pick("yellow")


def p_ledger(out, rc):
    red, yellow = [], []
    for k, (v, light, det) in _json(out)["gates"].items():
        if light == "R":
            red += ["%s %s" % (k, x) for x in det] if isinstance(det, list) and det else ["%s＝%s" % (k, v)]
        elif light == "Y":
            yellow.append("%s＝%s" % (k, v))
    return red, yellow


def p_scope(out, rc):
    d = _json(out)
    return ["%s %s" % (k, x) for k in sorted(d) if re.fullmatch(r"S\d+", k) for x in d[k]], []


def p_foslint(out, rc):
    d = _json(out)
    if d["new"] and not d.get("items"):
        return ["新增 %d 筆" % d["new"]], []
    return [json.dumps(x, ensure_ascii=False)[:200] for x in d.get("items", [])][:d["new"]], []


def p_exit(out, rc):
    """只有離開碼的檢查：0＝過，1＝有問題（逐行算），其他＝壞掉。"""
    if rc not in (0, 1):
        raise ValueError("離開碼 %s" % rc)
    return ([x for x in out.splitlines() if x.strip()] or ["未通過"]) if rc else [], []


# 代號 → (說明, 腳本相對 skills 的路徑, 參數, 解析器)；{kc}＝repo 根
CHECKS = {
    "ledger-gate": ("帳本登記觀察閘", "self-management-contract/scripts/ledger_lint.py", ["--json"], p_ledger),
    "scope": ("兩個中心的設定對稱", "self-management-contract/scripts/scope_lint.py", ["--json"], p_scope),
    "ledgers": ("帳本內容格式", "ledgers-contract/scripts/ledger_audit.py", ["ledgers", "--json"], p_findings),
    "templates": ("模板格式", "ledgers-contract/scripts/ledger_audit.py", ["templates", "--json"], p_findings),
    "plugin-path": ("外掛路徑寫法", "formula-os-release/scripts/fos_lint.py", ["--kc", "{kc}", "--json"], p_foslint),
    "template-lint": ("模板檔結構", "templates-contract/scripts/template_lint.py", [], p_exit),
    "scroll-dual": ("兩中心卷軸規則一致", "sessions-contract/scripts/dual_lint.py", [], p_exit),
    "scroll-rules": ("卷軸規則都有實作與測試", "sessions-contract/scripts/scroll_rule_map_lint.py", [], p_exit),
    "agent-role": ("代理角色六律", "agent-audit/scripts/agent_role_lint.py", ["--json"], p_findings),
    "workflow-role": ("工作流角色七律", "workflow-audit/scripts/workflow_role_lint.py", ["--json"], p_findings),
    "peer": ("同族 skill 對稱", "skills-consistency/scripts/peer_lint.py", ["--json"], p_findings),
    "plugin": ("套件收錄對得上", "plugin-audit/scripts/plugin_lint.py", ["--json"], p_findings),
}


def run(name, skills, timeout=60):
    """→ {name, title, red:[], yellow:[], broken: 原因|None}"""
    title, rel, args, parse = CHECKS[name]
    r = {"name": name, "title": title, "red": [], "yellow": [], "broken": None}
    f = Path(skills) / rel
    if not f.is_file():
        r["broken"] = "找不到 %s" % rel
        return r
    kc = str(Path(skills).resolve().parents[1])
    p = None
    try:
        p = subprocess.run([sys.executable, str(f)] + [a.replace("{kc}", kc) for a in args],
                           capture_output=True, text=True, timeout=timeout, cwd=kc)
        r["red"], r["yellow"] = parse(p.stdout, p.returncode)
    except subprocess.TimeoutExpired:
        r["broken"] = "超過 %d 秒" % timeout
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        err = (p.stderr.strip().splitlines() or [""])[-1] if p else ""   # 附子腳本自己的錯誤，才查得到原因
        r["broken"] = "%s：%s%s" % (type(e).__name__, str(e)[:160], "（離開碼 %d：%s）" % (p.returncode, err[:160]) if p else "")
    return r


def score(rows):
    return round(sum(BROKEN_COST if r["broken"] else len(r["red"]) + YELLOW_COST * len(r["yellow"]) for r in rows), 2)


def main(argv=None):
    ap = argparse.ArgumentParser(description="FOS 生態健康總分（唯讀，越低越好）")
    ap.add_argument("--only", nargs="+", choices=sorted(CHECKS))
    ap.add_argument("--list", nargs="?", type=int, const=10 ** 6, default=0, metavar="N", help="每支檢查列出前 N 筆問題")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--log", help="追加一行得分紀錄（ndjson）")
    ap.add_argument("--skills", default=str(SKILLS))
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args(argv)
    names = a.only or list(CHECKS)
    with ThreadPoolExecutor(max_workers=4) as ex:   # 4：記憶體吃緊的機器也撐得住
        rows = list(ex.map(lambda n: run(n, a.skills, a.timeout), names))
    s = score(rows)
    if a.json:
        print(json.dumps({"score": s, "checks": rows}, ensure_ascii=False))
    else:
        for r in rows:
            if r["broken"]:
                print("壞 %s（%s）：%s" % (r["name"], r["title"], r["broken"]))
                continue
            print("%s %s（%s）：紅 %d、黃 %d" % ("紅" if r["red"] else "黃" if r["yellow"] else "綠", r["name"], r["title"],
                                             len(r["red"]), len(r["yellow"])))
            for x in (r["red"] + r["yellow"])[:a.list]:
                print("    - %s" % x)
    if a.log:
        with open(a.log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "score": s,
                                 "checks": {r["name"]: "broken" if r["broken"] else [len(r["red"]), len(r["yellow"])] for r in rows}},
                                ensure_ascii=False) + "\n")
    print("SCORE: %s" % s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
