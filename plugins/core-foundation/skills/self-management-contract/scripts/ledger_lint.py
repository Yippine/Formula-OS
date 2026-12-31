#!/usr/bin/env python3
"""LedgerLint（LedgerLaw 檢查器，唯讀；261109 D12.1）：比對兩層帳本登記簿與實檔 → 觀察閘 G1–G14 紅黃綠燈。

登記簿：FOS 預設＝ledgers-contract/references/catalog/*.yaml 的 legacy_* 欄；使用者層＝帳本實體 {aicore}/ledgers/*.yaml（同 id／路徑命中時優先；per-hub 依中心卡展開）。
掃描範圍：{aicore}/self｜config｜sessions（頂層與各 ACS 頂層，含 archived）｜plugins/*/references｜personas/*（ledgers／CHANGELOG／PACK）｜{state}｜{home_state}；
  登記簿查無者再對帳本型別的 naming（ledger_match.py）。
  只看副檔名 .ndjson／.jsonl 或檔名含 ledger 者（含 .1 輪替代）。實體資源（tasks／videos／notes）屬實體，不掃。
用法：ledger_lint.py [--json] [--aicore DIR] [--state DIR] [--home-state DIR] [--quiet]（--quiet：只印一行燈號摘要，供 h13／ai-core-audit 呼叫）。exit 1＝有紅燈；0＝無紅燈。
"""
import argparse, json, os, sys, time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[3] / "hooks"), str(Path(__file__).resolve().parent)]   # PersonaPorts（同包 hooks）＋本目錄
import persona_paths as PP  # noqa: E402
import scope_entities as se  # noqa: E402
from ledger_drift import drift_gates
from ledger_scan import scan, inspect_ledgers  # noqa: E402

HERE = Path(__file__).resolve().parent
FOS_REG = None   # None＝包內 catalog；測試可指定登記檔
SKILLS = HERE.parent.parent
REQUIRED = ("id", "path", "format", "owner", "writer", "readers")
def _yaml(p):
    try:
        import yaml
        return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def default_aicore():
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c).resolve()
    return Path("~/.ai-core").expanduser().resolve()


def default_state():
    d = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / ".claude" / "state"
    return d if d.is_dir() else None


def load_registry(aicore, fos_reg=FOS_REG):
    """→ (entries, planned)；使用者層帳本實體 {aicore}/ledgers/*.yaml 在前（同 id 覆寫 FOS 預設；路徑命中優先），
    per-hub 帳本依中心卡展開（ScopeLaw 261109；引擎＝scope_entities.py）。ledgers/ 不存在才退讀舊 config/ledger-registry.yaml。"""
    allv = se.all_ledgers(Path(aicore), fos_reg)
    planned = [e for e in allv if e.get("status") == "planned"]
    return [e for e in allv if e.get("status") != "planned"], planned


def light(v, green, yellow):
    """green／yellow：上限（含）；超過 yellow＝紅。"""
    return "G" if v <= green else ("Y" if v <= yellow else "R")


def hub_seats(aicore):
    return {h: c["seats"] for h, c in se.hub_cards(Path(aicore)).items() if isinstance(c.get("seats"), dict)}


def persona_templates(aicore):
    """人格自建模板：{aicore}/personas/{slug}/templates/*.md（frontmatter 自宣告；G5 自宣告＋掃描）。"""
    out = {}
    for p in Path(aicore).glob("personas/*/templates/*.md"):
        out.setdefault(p.parent.parent.name, []).append(str(p))
    return out


def gap_repeats(aicore, days=30):
    n, cut = {}, time.time() - days * 86400
    try:
        for ln in (PP.self_path(Path(aicore), "capability-gaps.jsonl")).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except Exception:
                continue
            k = str(r.get("key") or "")
            if k.startswith("ledger:"):
                ts = r.get("ts")
                try:
                    import datetime as dt
                    t = dt.datetime.fromisoformat(str(ts)).timestamp()
                except Exception:
                    t = time.time()
                if t >= cut:
                    n[k] = n.get(k, 0) + 1
    except OSError:
        pass
    return max(n.values()) if n else 0


def kind_of(e, hubs):
    if e.get("_kind"):
        return e["_kind"]
    k = str(e.get("id"))
    for h in hubs:
        k = k.replace("-" + h, "").replace(h + "-", "")
    return k


def lint(aicore, state=None, home_state=None, fos_reg=FOS_REG, skills=SKILLS, now=None):
    now = now or time.time()
    rs = lambda d: str(Path(d).expanduser().resolve()) if d else None
    roots = {"aicore": rs(aicore), "state": rs(state), "home_state": rs(home_state)}
    entries, planned = load_registry(aicore, fos_reg)
    active, patterns, files, unreg, matched = inspect_ledgers(aicore, entries, roots)
    g = {}
    g["G1"] = (len(unreg), light(len(unreg), 0, 2), unreg)
    miss = ["%s 缺 %s" % (e.get("id"), "、".join(k for k in REQUIRED if not e.get(k)))
            for e in entries if any(not e.get(k) for k in REQUIRED) or ("stale_h" not in e)]
    g["G2"] = (len(miss), "G" if not miss else "R", miss)
    multi = [e["id"] for e in entries if isinstance(e.get("writer"), (list, tuple)) and len(e["writer"]) != 1]
    g["G3"] = (len(multi), "G" if not multi else "R", multi)
    noread = [e["id"] for e in entries if not e.get("readers")]
    g["G4"] = (len(noread), light(len(noread), 0, 2), noread)
    tpls = persona_templates(aicore)
    per = {}
    for e in entries:
        o = str(e.get("owner") or "")
        if o.startswith("persona:"):
            per.setdefault(o[8:], {"ledgers": 0, "templates": 0})["ledgers"] += 1
    for slug, ts in tpls.items():
        per.setdefault(slug, {"ledgers": 0, "templates": 0})["templates"] += len(ts)
    seats = hub_seats(aicore)
    hubs = list(seats)
    users = {"persona:" + s.get("user") for s in seats.values() if s.get("user")}   # 使用者本人（user 座）沿用既有帳，不計人格自建
    # G5 與 G7 同一判法（261110 SeatMoodLaw）：user 座的帳是本人訊號帳，照列數但不計燈
    worst = max([max(v["ledgers"], v["templates"]) for k, v in per.items() if "persona:" + k not in users] or [0])
    g["G5"] = (worst, light(worst, 5, 8), per)
    asym = []
    for role in ("discuss", "develop"):
        kinds = {}
        for h, s in seats.items():
            slug = s.get(role)
            if slug:
                kinds[h] = {kind_of(e, hubs) for e in entries if e.get("owner") == "persona:" + slug}
        vals = list(kinds.values())
        if len(vals) >= 2 and any(v != vals[0] for v in vals[1:]):
            reasons = [e for e in entries if e.get("asym_reason")]
            if not reasons:
                asym.append("%s 座：%s" % (role, "；".join("%s=%s" % (h, sorted(v)) for h, v in kinds.items())))
    g["G6"] = (len(asym), "G" if not asym else "R", asym)
    own = [e["id"] for e in entries if str(e.get("owner", "")).startswith("persona:")
           and e.get("owner") not in users]
    g["G7"] = (len(own), light(len(own), 12, 20), own)
    treg = list(Path(skills).glob("*-template/template.yaml"))   # 隨包模板缺 owner 一律視為 fos（PersonaTagLaw），不算無主
    noowner = [t["id"] for t in se.all_templates(Path(aicore)) if not t.get("owner")]
    g["G8"] = (len(noowner), light(len(noowner), 3, 9), noowner)
    total_t = len(treg) + sum(len(v) for v in tpls.values())
    g["G9"] = (total_t, light(total_t, 40, 50), None)
    owners = [k for k, v in per.items() if v["ledgers"] or v["templates"]]
    g["G10"] = (len(owners), light(len(owners), 6, 8), owners)
    rep = gap_repeats(aicore)
    g["G11"] = (rep, "G" if rep < 3 else "R", None)
    g.update(drift_gates(Path(aicore), entries, active, unreg, patterns, files, roots))
    stale = []
    for e in entries:
        sh = e.get("stale_h")
        fs = matched.get(e.get("id")) or []
        if sh and fs:
            age = (now - max(os.path.getmtime(f) for f in fs)) / 3600
            if age > float(sh):
                stale.append("%s %.0fh>%sh" % (e["id"], age, sh))
    return {"gates": g, "stale": stale, "planned": [p.get("id") for p in planned],
            "registered": len(entries), "files": len(files)}


def summary_line(r):
    g = r["gates"]
    reds = [k for k, v in g.items() if v[1] == "R"]
    yel = [k for k, v in g.items() if v[1] == "Y"]
    head = "紅燈 " + "、".join(reds) if reds else ("黃燈 " + "、".join(yel) if yel else "全綠")
    return "⟪LedgerLaw⟫ %s（登記 %d 種、掃到 %d 檔、未登記 %d、stale %d）" % (
        head, r["registered"], r["files"], g["G1"][0], len(r["stale"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="LedgerLaw 觀察閘檢查（唯讀）")
    for o in ("--aicore", "--state", "--home-state", "--json", "--quiet"):
        ap.add_argument(o, **({"action": "store_true"} if o in ("--json", "--quiet") else {}))
    a = ap.parse_args(argv)
    aicore = Path(a.aicore).expanduser() if a.aicore else default_aicore()
    state = Path(a.state) if a.state else default_state()
    hs = Path(a.home_state) if a.home_state else Path("~/.claude/state").expanduser()
    r = lint(aicore, state, hs)
    red = any(v[1] == "R" for v in r["gates"].values())
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    elif a.quiet:
        print(summary_line(r))
    else:
        print(summary_line(r))
        names = {"G1": "未登記帳本", "G2": "登記缺欄", "G3": "多寫入者", "G4": "無讀者", "G5": "每人格帳本／模板最大數",
                 "G6": "同座位不對稱", "G7": "人格自建帳本總數", "G8": "無主模板", "G9": "模板總數",
                 "G10": "擁有人格數", "G11": "帳本手動 create／archive 需求（30 天最高重複）",
                 "G12": "帳本位置不符", "G13": "讀者人格已封存", "G14": "失效設定待清理"}
        for k, (v, lt, det) in r["gates"].items():
            print("%s %s｜%s＝%s" % ({"G": "綠", "Y": "黃", "R": "紅"}[lt], k, names[k], v))
            if lt != "G" and isinstance(det, list):
                for x in (det if k == "G14" else det[:15]):
                    print("    - %s" % x)
        for s in r["stale"]:
            print("stale｜%s" % s)
        if r["planned"]:
            print("planned（待建，不計燈）｜%s" % "、".join(r["planned"]))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
