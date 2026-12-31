#!/usr/bin/env python3
r"""lessons_ladder — 升級梯執行器（ledgers-contract Ladder 式；RepeatPromoteLaw 自動化）：列候選之外，真的升。

$$\text{Ladder}_{auto}:\;\underbrace{\text{case}\xrightarrow{|cluster|\ge3}\begin{cases}\text{單一中心}&\text{寫本人格 lessons 條目（ledger\_store，可撤）}\\\text{兩中心共用}&\text{工單 mode=iterate}\to\text{FOS 定義}\end{cases}}_{\text{段 1}}；\;
\underbrace{\text{rule}\xrightarrow{|\{ACS\}|\ge3}\begin{cases}origin=persona&\text{工單 iterate（AI 消化）}\\origin=package&\text{工單 review（使用者審）＋work\_mode obs}\end{cases}}_{\text{段 2}}$$

- 同情境分群（機械、不靠人判）：v.when 同鍵 ∪ v.same_as 指向 ∪ 案例文字寫「{cid} 第 N 次／重犯」∪ 字詞 Jaccard ≥ θ（預設 0.6；261129 實測不同情境 ≤0.10）。
- 群內任一案例已 promoted_to／rule_ref／src 帶「→」＝已升格，不回推；規則帳已有條目 ref 含群內案例 id＝已寫過（冪等）。
- 工單帳＝personas/fos/ledgers/skill-promote-tickets.ndjson；tid 決定性 → 重跑不重開。
- 演進出題（EvolveTrigger）：能力缺口帳（gap_ledger）到期的鍵 → 工單 mode=evolve；同時最多 1 張未結、距上張 ≥7 天、一鍵只出一次。
  本檔只出題，不執行、不開窗；中心開發端進場看到後派工，模式照 task-run ModeLaw 重判（run_mode 只是提示）。
用法：
  lessons_ladder.py run [--apply] [--if-due] [--persona P]… [--theta 0.6] [--json] [--quiet]   # 預設乾跑
  lessons_ladder.py tickets [--mode iterate|review] [--status pending|done] [--json]          # 列工單（消化用）
  lessons_ladder.py done TID [--note N]                                                        # 結單（/skill-update 消化後）
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "ledgers-contract" / "scripts"))
import ledger_core as C  # noqa: E402
import ledger_store as S  # noqa: E402
import ledger_view as V  # noqa: E402
import ledger_audit as A  # noqa: E402

BY = "mech:lessons_ladder.py"
CASES, RULES, TICKETS = "lesson-cases", "lessons", "skill-promote-tickets"
PROMOTE_CASES = 3
THETA = 0.6
DUE_SECONDS = 6 * 3600
EVOLVE_EVERY = 7 * 86400
SHARED_TARGET = "self-management-contract"     # 兩中心共用 → hub-invariants（RepeatPromoteLaw ②）
DEFAULT_TARGET = {"lessons": "self-management-contract"}
REPEAT_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]\d{1,4})\s*(?:第\s*\d+\s*次|重犯|再犯|同情境)")


def hub_personas(root):
    return sorted(x["persona"] for x in V.instances(root) if x["type"] == CASES and x["file"].endswith(".ndjson"))


def live_cases(root, persona):
    rows = C.read_ndjson(C.PP.persona_ledgers_dir(root, persona) / ("%s.ndjson" % CASES))
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    return [r for r in rows if r.get("op") == "add" and r.get("id") not in dead]


def promoted(v):
    return bool(v.get("promoted_to") or v.get("rule_ref") or "→" in str(v.get("src") or ""))


def is_promoted(root, persona, r, active_ids=None, covered=None):
    """案例是否已升格（與 ledger_audit A23 同口徑）：被 active 規則條 ref 涵蓋 ∨ 帶升格標記且標記指向的規則仍 active。
    標記指向已撤／已取代的規則條（失效標記）＝視為未升格，允許重新升級；指向外部 FOS 定義者不驗。"""
    v = r.get("v") or {}
    if active_ids is None:
        its = rules_doc(root, persona).get("items") or []
        active_ids = {str(i.get("id")) for i in its if (i.get("status") or "active") == "active"}
        covered = " ".join(str(i.get("ref") or "") + str(i.get("src") or "") for i in its if (i.get("status") or "active") == "active")
    if r.get("id") and str(r["id"]) in (covered or ""):
        return True
    if not promoted(v):
        return False
    for k in ("promoted_to", "rule_ref"):
        typ, _, rid = str(v.get(k) or "").partition("#")
        if rid and typ == RULES and rid not in active_ids:
            return False
    return True


def clusters(cases, theta=THETA):
    """cases：[(persona, row)] → 同情境群 [[idx…]]（union-find）。"""
    n = len(cases)
    par = list(range(n))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    def uni(i, j):
        a, b = find(i), find(j)
        if a != b:
            par[max(a, b)] = min(a, b)

    by_key, by_when = {}, {}
    for i, (p, r) in enumerate(cases):
        v = r.get("v") or {}
        for k in (r.get("id"), v.get("cid")):
            if k:
                by_key.setdefault((p, str(k)), i)
                by_key.setdefault(("*", "%s:%s" % (p, k)), i)
        w = re.sub(r"\s+", "", str(v.get("when") or ""))
        if w:
            by_when.setdefault(w, []).append(i)
    for idx in by_when.values():
        for j in idx[1:]:
            uni(idx[0], j)
    for i, (p, r) in enumerate(cases):
        v = r.get("v") or {}
        refs = [str(v["same_as"])] if v.get("same_as") else []
        refs += [m for m in REPEAT_RE.findall(str(v.get("text") or "")) if m != v.get("cid")]
        for ref in refs:
            j = by_key.get(("*", ref)) if ":" in ref else by_key.get((p, ref))
            if j is not None:
                uni(i, j)
    if theta and theta < 1:
        bg = [V.bigrams(str((r.get("v") or {}).get("text") or "")) for _, r in cases]
        for i in range(n):
            for j in range(i + 1, n):
                if V.jaccard(bg[i], bg[j]) >= theta:
                    uni(i, j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return [g for g in groups.values() if len(g) > 1]


def _ts(r):
    return str(r.get("ts") or "")


def _tid(prefix, ids):
    return "%s:%s" % (prefix, hashlib.sha1("|".join(sorted(ids)).encode()).hexdigest()[:12])


def rules_doc(root, persona):
    f = C.PP.persona_ledgers_dir(root, persona) / ("%s.yaml" % RULES)
    return (C.read_yaml(f) if f.is_file() else None) or {}


def plan_cases(root, personas, theta=THETA):
    cases = [(p, r) for p in personas for r in live_cases(root, p)]
    out = []
    for g in clusters(cases, theta):
        mem = sorted((cases[i] for i in g), key=lambda x: _ts(x[1]))
        if len(mem) < PROMOTE_CASES:
            continue
        ids = [r["id"] for _, r in mem]
        ps = sorted({p for p, _ in mem})
        base = {"cases": ids, "cids": [(r.get("v") or {}).get("cid") for _, r in mem], "personas": ps}
        if any(is_promoted(root, p_, r) for p_, r in mem):
            out.append(dict(base, action="skip", why="群內已有案例升格（promoted_to／rule_ref），不回推"))
            continue
        first, last = mem[0][1].get("v") or {}, mem[-1][1].get("v") or {}
        when = next((str((r.get("v") or {}).get("when")) for _, r in mem if (r.get("v") or {}).get("when")), None) \
            or str(first.get("text") or "")[:120]
        then = str(last.get("text") or "")
        if len(ps) > 1:
            out.append(dict(base, action="ticket", tid=_tid("case", ids), mode="iterate", target_skill=SHARED_TARGET,
                            when=when, text=then, why="兩中心共用 → FOS 定義（hub-invariants）"))
            continue
        items = rules_doc(root, ps[0]).get("items") or []
        hit = next((it for it in items if any(i in str(it.get("ref") or "") + str(it.get("src") or "") for i in ids)), None)
        if hit:
            out.append(dict(base, action="skip", why="規則帳已有 %s#%s（冪等）" % (RULES, hit.get("id"))))
            continue
        wk = re.sub(r"\s+", "", when)
        same = next((it for it in items if (it.get("status") or "active") == "active"
                     and re.sub(r"\s+", "", str(it.get("when") or "")) == wk), None)
        if same:
            out.append(dict(base, action="skip", why="規則帳已有同情境 %s#%s（when 相同＝違反既有規則，案例帶 --rule-ref 走段 2）" % (RULES, same.get("id"))))
            continue
        out.append(dict(base, action="rule", persona=ps[0], when=when, text=then, why="單一中心第 %d 案 → 本人格規則帳" % len(mem)))
    return out


def rule_origin(typedef, item, persona):
    return A.rule_origin(typedef, item, persona)


def plan_rules(root, personas):
    types = C.list_types(root)
    out = []
    for p in personas:
        for rr, acs in sorted(A.rule_ref_counts(live_cases(root, p)).items()):
            if len(acs) < A.PROMOTE_ACS:
                continue
            typ, _, rid = rr.partition("#")
            td = (types.get(typ) or (None,))[0] or {}
            f = C.PP.persona_ledgers_dir(root, p) / ("%s.yaml" % typ)
            doc = (C.read_yaml(f) if f.is_file() else None) or {}
            item = next((it for it in doc.get("items") or [] if str(it.get("id")) == rid), {}) or {}
            origin = rule_origin(td, item, p)
            mode = "review" if origin == "package" else "iterate"
            target = item.get("skill") or td.get("promote_skill") or DEFAULT_TARGET.get(typ) or "skill-create"
            out.append({"action": "ticket", "tid": "rule:%s:%s" % (p, rr), "stage": "rule", "mode": mode, "origin": origin,
                        "target_skill": target, "rule_ref": rr, "persona": p, "acs": sorted(acs),
                        "text": str(item.get("text") or "")[:500], "why": "被 %d 個 ACS 引用" % len(acs)})
    return out


def ticket_state(root):
    """tid → {add 列 v, status}（同 tid 最後一筆 checkpoint 的 status；無＝pending）。"""
    rows = C.read_ndjson(C.PP.persona_ledgers_dir(root, "fos") / ("%s.ndjson" % TICKETS))
    st = {}
    for r in rows:
        v = r.get("v") or {}
        if r.get("op") == "add" and v.get("tid") not in st:
            st[v["tid"]] = dict(v, id=r.get("id"), ts=r.get("ts"), status="pending")
        elif r.get("op") == "checkpoint" and v.get("tid") in st:
            st[v["tid"]]["status"] = v.get("status") or "done"
    return st


def evolve_candidates(root):
    """缺口帳到期的鍵（settle 過 created／rejected 者不在內）；已有同名 skill 者優先（改既有能力不必先批准），再依次數。"""
    hooks = str(HERE.parents[3] / "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    try:
        import aicore_paths as AP
        import gap_ledger as G
    except ImportError:   # 沒裝缺口帳的環境＝不出題
        return []
    rows = G._read_jsonl(C.PP.self_path(root, "capability-gaps.jsonl"))
    out = []
    for d in G._due_keys(rows, PROMOTE_CASES):
        found = AP.skill_path(d["key"], "SKILL.md")   # XpkgLocateLaw：拆包安裝時 skill 在別的包
        exists = found is not None
        has_eval = exists and (found.parent / "resources" / "ledgers" / "cases.ndjson").is_file()
        out.append(dict(d, exists=exists, run_mode="rsi" if has_eval else "iterate" if exists else "review"))
    return sorted(out, key=lambda d: (not d["exists"], -d["count"], d["key"]))


def plan_evolve(root, have, now=None):
    mine = [t for t in have.values() if t.get("mode") == "evolve"]
    now = time.time() if now is None else now
    if any(t["status"] == "pending" for t in mine) or any(now - _epoch(t.get("ts")) < EVOLVE_EVERY for t in mine):
        return []
    for d in evolve_candidates(root):
        tid = "evolve:%s" % d["key"]
        if tid in have:
            continue
        text = "缺口「%s」累計 %d 次；證據 %s" % (d["key"], d["count"], ",".join(str(e) for e in d["evidence"]))
        return [{"action": "ticket", "tid": tid, "stage": "evolve", "mode": "evolve", "run_mode": d["run_mode"],
                 "target_skill": d["key"] if d["exists"] else "skill-create", "text": text, "why": "演進出題"}]
    return []


def _epoch(ts):
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except ValueError:
        return 0.0


def write_rule(root, p, persona):
    ctx = S.Ctx(root, persona, BY)

    def fn(doc, t):
        seq = doc.setdefault("id_seq", {})
        n = int(seq.get("L") or 0) + 1
        while any(str(it.get("id")) == "L%d" % n for it in doc.get("items") or []):
            n += 1
        seq["L"] = n
        now = C.now_iso()
        iid = "L%d" % n
        doc.setdefault("items", []).append({"id": iid, "section": "lessons", "when": p["when"], "text": p["text"],
                                            "ref": "%s#%s" % (CASES, ",".join(p["cases"])),
                                            "src": "mech:lessons_ladder 同情境 %d 案（%s）" % (len(p["cases"]), "、".join(str(c) for c in p["cids"])),
                                            "since": now, "updated": now})
        p["rule_ref"] = "%s#%s" % (RULES, iid)
        return {"item": iid, "old_full": None}
    return S.mutate_state(ctx, RULES, fn)


def open_ticket(root, p):
    v = {k: p[k] for k in ("tid", "target_skill", "rule_ref", "mode", "run_mode", "persona", "personas", "cases", "acs", "text") if p.get(k)}
    v.update(stage=p.get("stage") or "case", status="pending")
    if v.get("text"):
        v["text"] = v["text"][:2000]
    rec = S.append(S.Ctx(root, "fos", BY), TICKETS, v, op="add", ref=BY)
    if p["mode"] == "review":
        wm = C.LEDGER_CONTRACT.parent / "ai-core-contract" / "scripts" / "work_mode.py"
        if wm.is_file():   # 照用既有審核登記：obs 第 3 個 uid → ⚖️ 裁決 item（ObserveLedgerLaw）
            for u in p.get("acs") or [p["tid"]]:
                env = dict(os.environ, WORK_MODE_LEDGER_ROOT=str(root))   # 觀察帳與工單同根（副本／測試不汙染真帳）
                subprocess.run([sys.executable, str(wm), "note", "obs:rule-promote:%s" % p["rule_ref"], "--uid", u, "--then", "review"],
                               capture_output=True, text=True, timeout=60, env=env)
    return rec


def due(root):
    f = C.PP.persona_ledgers_dir(root, "fos") / "lessons-ladder.state.json"   # *.state.json＝gitignore 執行期狀態
    try:
        last = json.loads(f.read_text(encoding="utf-8")).get("last_run", 0)
    except (OSError, ValueError):
        last = 0
    return time.time() - float(last) >= DUE_SECONDS, f


def run(root, personas=None, apply=False, theta=THETA):
    personas = personas or hub_personas(root)
    plan = plan_cases(root, personas, theta) + plan_rules(root, personas)
    have = ticket_state(root)
    for p in plan:
        if p["action"] == "ticket" and p["tid"] in have:
            p.update(action="skip", why="工單已開（%s，%s）" % (p["tid"], have[p["tid"]]["status"]))
    plan += plan_evolve(root, have)
    if apply:
        for p in plan:
            try:
                if p["action"] == "rule":
                    p["result"] = write_rule(root, p, p["persona"])
                elif p["action"] == "ticket":
                    p["result"] = {"record": open_ticket(root, p)["id"]}
            except C.LedgerError as e:   # 單筆失敗不擋其餘
                p.update(action="error", why=str(e))
    return {"apply": apply, "personas": personas, "theta": theta, "plan": plan}


def fmt(p):
    head = {"rule": "寫規則", "ticket": "開工單", "skip": "略過", "error": "失敗"}[p["action"]]
    who = p.get("rule_ref") if p["action"] == "rule" and p.get("rule_ref") else p.get("tid") or ",".join(str(c) for c in p.get("cids") or [])
    extra = " → %s（%s）" % (p["target_skill"], p["mode"]) if p.get("target_skill") else ""
    return "%s %s%s｜%s｜%s" % (head, who, extra, p["why"], str(p.get("text") or "")[:70])


def main(argv=None):
    ap = argparse.ArgumentParser(description="升級梯執行器（預設乾跑）")
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run")
    r.add_argument("--apply", action="store_true")
    r.add_argument("--if-due", action="store_true", help="距上次實跑 <6h 即秒退（心跳用）")
    r.add_argument("--persona", action="append")
    r.add_argument("--theta", type=float, default=THETA)
    r.add_argument("--json", action="store_true")
    r.add_argument("--quiet", action="store_true")
    t = sub.add_parser("tickets")
    t.add_argument("--mode", choices=("iterate", "review", "evolve"))
    t.add_argument("--status", choices=("pending", "done"))
    t.add_argument("--json", action="store_true")
    d = sub.add_parser("done")
    d.add_argument("tid")
    d.add_argument("--note")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve() if a.root else C.default_root()
    if a.cmd == "tickets":
        rows = [x for x in ticket_state(root).values()
                if (not a.mode or x.get("mode") == a.mode) and (not a.status or x["status"] == a.status)]
        if a.json:
            print(json.dumps(rows, ensure_ascii=False, indent=1))
        for x in [] if a.json else rows:
            print("%s [%s/%s] → %s %s｜%s｜%s" % (x["tid"], x.get("mode"), x["status"],
                                                           "/task-run（提示 %s）" % x.get("run_mode") if x.get("mode") == "evolve" else "/skill-update", x.get("target_skill"),
                                                           x.get("rule_ref") or ",".join(x.get("cases") or [])[:40], str(x.get("text") or "")[:60]))
        return 0
    if a.cmd == "done":
        st = ticket_state(root)
        if a.tid not in st:
            print("查無工單 %s" % a.tid, file=sys.stderr)
            return 3
        v = {"tid": a.tid, "status": "done"}
        if a.note:
            v["note"] = a.note[:500]
        S.append(S.Ctx(root, "fos", BY), TICKETS, v, op="checkpoint", ref=BY)
        print("結單 %s" % a.tid)
        return 0
    if a.cmd != "run":
        ap.print_help()
        return 2
    if a.if_due:
        ok, f = due(root)
        if not ok:
            return 0
    out = run(root, a.persona, a.apply, a.theta)
    if a.apply and a.if_due:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"last_run": time.time()}), encoding="utf-8")
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    elif not a.quiet:
        print("%s｜人格 %s｜θ=%.2f" % ("實跑" if a.apply else "乾跑（加 --apply 才寫）", ",".join(out["personas"]), out["theta"]))
        for p in out["plan"]:
            print(fmt(p))
        if not out["plan"]:
            print("無同情境 ≥%d 案、無被 ≥%d ACS 引用的規則：本輪無升級。" % (PROMOTE_CASES, A.PROMOTE_ACS))
    return 1 if any(p["action"] == "error" for p in out["plan"]) else 0


if __name__ == "__main__":
    sys.exit(main())
