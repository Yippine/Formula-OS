#!/usr/bin/env python3
"""id_migrate_guard — 回溯改名的中心守門（261115 hub-system-unify；中心交辦 009 第 1、2 點）。

用法：
  id_migrate_guard.py snapshot --out SNAP.json          # 改名前：兩中心卷軸單位（uid＋state）與卡序
  id_migrate_guard.py compare SNAP.json --plan PLAN.json # 改名後：依對照表換算舊 id 再比對；少一個即 exit 3
  id_migrate_guard.py run [--force-quiet]               # snapshot → id_migrate apply → compare；失敗自動 rollback

比對規則（活卡逐卡跳過 261116 放寬：中心窗改名期間仍活著）：舊 uid 換算後一個都不能少、待裁塊不可消失、卡片不可消失且相對順序不變；狀態分布變化只記錄；
另驗證 hub-ledger 的中心 ACS 已換成新 id 且目錄存在、callbacks 回報目標的中心 ACS 目錄存在。
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
AI = Path(os.environ.get("ID_MIGRATE_AI_CORE") or (Path.home() / ".ai-core"))
SESS = AI / "sessions"


def _hubs():
    import yaml
    led = yaml.safe_load((SESS / "hub-ledger.yaml").read_text()) or {}
    rows = led.get("hubs", led) if isinstance(led, dict) else led
    out = []
    for r in (rows if isinstance(rows, list) else [dict(v, id=k) for k, v in rows.items()]):
        if isinstance(r, dict) and r.get("acs"):
            out.append((r.get("id"), r.get("acs"), r.get("cards")))
    return out


def _cards_order(name):
    import yaml
    p = SESS / name
    if not p.is_file():
        return []
    d = yaml.safe_load(p.read_text()) or {}
    return ["%s/%s" % (repo, c) for repo, cards in d.items() if isinstance(cards, dict) and not repo.startswith("_")
            for c in cards]


def snapshot():
    snap = {}
    for hid, acs, cards in _hubs():
        sj = SESS / acs / "SCROLL.json"
        ents = json.loads(sj.read_text()).get("entries", []) if sj.is_file() else []
        snap[hid] = {"acs": acs, "uids": sorted(e["uid"] for e in ents if isinstance(e, dict) and e.get("uid")),
                     "states": dict(Counter(e.get("state") for e in ents if isinstance(e, dict))),
                     "asked": sorted(e["uid"] for e in ents if isinstance(e, dict) and e.get("state") == "asked"),
                     "lines": sum(1 for _ in open(SESS / acs / "SCROLL.md", encoding="utf-8", errors="replace"))
                              if (SESS / acs / "SCROLL.md").is_file() else 0,
                     "visible": sorted(e["uid"] for e in ents if isinstance(e, dict) and e.get("uid")
                                       and e.get("state") in ("shown", "pending", "asked", "edited")),
                     "cards": _cards_order(cards) if cards else []}
    return snap


def _mapper(plan):
    # 與 apply 共用 ACS 最長前綴、task 邊界及 carry 規則。
    from id_migrate import Replacer
    rep = Replacer(plan)
    return lambda s: rep.sub(s.encode()).decode()


def compare(before, plan, strict=False):
    """strict（IdleAutoLaw 自動補改，中心窗閒置）：可見單位一個都不能少、SCROLL.md 不得暴增 >200 行。"""
    # applied 紀錄才有本輪實際跳過的活卡帳本，亦接受單純 plan。
    skipped = {Path(p).resolve() for p in plan.get("skipped_live_ledgers", [])}
    f = _mapper(plan.get("plan", plan))
    after = snapshot()
    errs = []
    by_acs = {f(v["acs"]): (k, v) for k, v in before.items()}
    for hid, v in after.items():
        if v["acs"] not in by_acs:
            continue
        _, b = by_acs.pop(v["acs"])
        ledger = (SESS / b["acs"] / "SCROLL.json").resolve()
        uid_map = str if ledger in skipped else f
        exp = sorted(uid_map(u) for u in b["uids"])
        lost = sorted(set(exp) - set(v["uids"]))
        if lost:
            errs.append("%s：單位遺失 %d：%s" % (hid, len(lost), lost[:5]))
        vis_b = {uid_map(u) for u in b.get("visible", [])}
        vis_a = set(v.get("visible", []))
        if len(vis_a - vis_b) > 20:                       # 中心教訓 L9：改名觸發舊輪整批浮上＝暴增，停手還原
            errs.append("%s：可見單位暴增 +%d（%s…）" % (hid, len(vis_a - vis_b), sorted(vis_a - vis_b)[:3]))
        # 活卡逐卡跳過：中心窗在改名期間仍活著，新增單位／狀態流轉（答覆、顯示）屬正常；只擋「少了」與「亂序」
        if b["states"] != v["states"]:
            print("ℹ %s：狀態分布 %s → %s（中心窗活動，僅記錄）" % (hid, b["states"], v["states"]))
        gone = sorted(set(uid_map(u) for u in b["asked"]) - set(v["uids"]))
        if gone:
            errs.append("%s：待裁塊消失 %s" % (hid, gone[:5]))
        # repo 與卡名在 YAML 是獨立鍵，斜線只由快照加入。
        bc = ["/".join(map(f, c.split("/", 1))) for c in b["cards"]]
        if [c for c in bc if c in v["cards"]] != [c for c in v["cards"] if c in bc]:
            errs.append("%s：卡序不一致" % hid)
        if set(bc) - set(v["cards"]):
            errs.append("%s：卡片消失 %s" % (hid, sorted(set(bc) - set(v["cards"]))[:5]))
        if strict:
            gone = sorted(vis_b - vis_a)
            if gone:
                errs.append("%s：可見單位減少 %d：%s" % (hid, len(gone), gone[:5]))
            if v.get("lines", 0) - b.get("lines", 0) > 200:
                errs.append("%s：SCROLL.md 暴增 %d → %d 行" % (hid, b.get("lines", 0), v.get("lines", 0)))
        if not (SESS / v["acs"]).is_dir():
            errs.append("%s：中心 ACS 目錄不存在 %s" % (hid, v["acs"]))
    for acs, (hid, _) in by_acs.items():
        errs.append("%s：改名後在 hub-ledger 找不到中心 ACS %s" % (hid, acs))
    return errs


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("snapshot"); p.add_argument("--out", required=True)
    p = sp.add_parser("compare"); p.add_argument("snap"); p.add_argument("--plan", required=True)
    p = sp.add_parser("run"); p.add_argument("--force-quiet", action="store_true"); p.add_argument("--plan")
    p.add_argument("--no-skip-live", action="store_true")
    sp.add_parser("auto")
    a = ap.parse_args()
    if a.cmd == "auto":
        return auto()
    if a.cmd == "snapshot":
        Path(a.out).write_text(json.dumps(snapshot(), ensure_ascii=False, indent=1))
        print("snapshot → %s" % a.out)
        return 0
    if a.cmd == "compare":
        errs = compare(json.loads(Path(a.snap).read_text()), json.loads(Path(a.plan).read_text()))
        print("\n".join(errs) or "✓ 兩中心卷軸單位、待裁塊、卡序、中心 ACS 全數一致")
        return 3 if errs else 0
    plan = Path(a.plan or AI / "tasks/260101-demo-ef35c4/references/id-migrate-map.json")
    extra = (["--force-quiet"] if a.force_quiet else []) + (["--no-skip-live"] if a.no_skip_live else [])
    return guarded_apply(plan, extra)[0]


CACHE = Path(os.environ.get("ID_MIGRATE_CACHE") or (Path.home() / ".cache" / "id-migrate"))


def guarded_apply(plan, extra, strict=False, log=print):
    """snapshot → apply → compare；失敗自動 rollback（不 --force）。回 (rc, errs, applied 紀錄路徑, before, after)。"""
    plan = Path(plan)
    before = snapshot()
    CACHE.mkdir(parents=True, exist_ok=True)
    snap = CACHE / "id-migrate-guard-before.json"                     # 禁進 repo
    snap.write_text(json.dumps(before, ensure_ascii=False, indent=1))
    cmd = [sys.executable, str(HERE / "id_migrate.py"), "apply", "--plan", str(plan)] + list(extra)
    r = subprocess.run(cmd, capture_output=True, text=True)
    log(r.stdout[-3000:], r.stderr[-2000:])
    if r.returncode != 0:
        log("apply 未完成（rc=%d），不比對" % r.returncode)
        return r.returncode, ["apply rc=%d" % r.returncode], None, before, None
    m = re.search(r"(\S*id-migrate-applied-\S+\.json)", r.stdout + r.stderr)
    rec = m.group(1) if m and Path(m.group(1)).is_file() else None
    applied = json.loads(Path(rec).read_text() if rec else plan.read_text())
    errs = compare(before, applied, strict=strict)
    after = snapshot()
    if errs:
        log("✖ 比對失敗，自動 rollback：\n" + "\n".join(errs))
        if rec:
            subprocess.run([sys.executable, str(HERE / "id_migrate.py"), "rollback", rec])   # 不 --force：活窗續寫檔走定點反向替換
        return 3, errs, rec, before, after
    log("✓ 兩中心卷軸單位、待裁塊、卡序、中心 ACS 全數一致")
    return 0, [], rec, before, after


REPORT_FROM = "261115-182004-hub-system-unify"


def _hub_summary(snap):
    return "；".join("%s 可見 %d 個單位、SCROLL.md %d 行" % (k, len(v.get("visible", [])), v.get("lines", 0))
                    for k, v in sorted(snap.items()))


def auto(log=print):
    """IdleAutoLaw：剩餘活卡等其視窗閒置／關閉時自動補改；pulse 每小時呼叫，冪等。"""
    import fcntl
    sys.path.insert(0, str(HERE))
    import id_migrate as im
    CACHE.mkdir(parents=True, exist_ok=True)
    lk = open(CACHE / "auto.lock", "w")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0
    st_path = CACHE / "auto-state.json"
    try:
        state = json.loads(st_path.read_text())
    except (OSError, ValueError):
        state = {}
    if state.get("status") == "done":
        return 0
    now = __import__("datetime").datetime.now().isoformat(timespec="seconds")
    kc = im.default_kc_root()
    plan = im.build_plan(AI.resolve(), kc)
    total = len(plan["acs"]) + len(plan["tasks"])
    busy = im.quiet_check(plan, per_card=True)
    if busy:
        state.update(last=now, status="waiting", why="全域鎖：%s" % busy[:3])
        st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
        return 0
    try:
        live = im.detect_live(plan, busy_only=True)
    except SystemExit as e:
        state.update(last=now, status="waiting", why=str(e))
        st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
        return 0
    eff, deferred = im.split_live(plan, live)
    todo = len(eff["acs"]) + len(eff["tasks"])
    if todo == 0:
        residue = im.verify(dict(plan, acs=[], tasks=[]))
        left = residue["files_with_old_ids"] + residue["filenames_with_old_ids"]
        if total == 0 and left == 0:
            state.update(last=now, status="done", why="全部改完、無殘留")
            st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
            _report("回溯改名自動補改已全部完成，舊 id 無殘留。", None, None)
            return 0
        if total or not left:
            state.update(last=now, status="waiting", why="剩 %d 個活卡未閒置" % total,
                         deferred=[d["old"] for d in deferred])
            st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
            return 0
    # FailThrottle：同一批、同一版腳本已失敗還原過 → 不重跑，免每小時重複失敗洗通知；改了腳本或批次變了才放行
    import hashlib
    code = b"".join((HERE / n).read_bytes() for n in ("id_migrate.py", "id_migrate_guard.py"))
    sig = hashlib.sha1(code + json.dumps(sorted(e["old"] for e in eff["acs"] + eff["tasks"])).encode()).hexdigest()
    if state.get("status") == "rolled_back" and state.get("sig") == sig:
        state.update(last=now, why="同批同版已失敗還原，等修正")
        st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
        return 0
    pp = CACHE / "auto-plan.json"
    pp.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    rc, errs, rec, before, after = guarded_apply(pp, ["--idle-ok"], strict=True, log=log)
    done_ids = [e["old"] + " → " + e["new"] for e in eff["acs"] + eff["tasks"]]
    state.update(last=now, status="ran" if rc == 0 else "rolled_back", errs=errs, record=rec, sig=sig,
                 renamed=len(done_ids), deferred=[d["old"] for d in deferred])
    st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    head = ("回溯改名自動補改完成（%d 個）。" % len(done_ids)) if rc == 0 else \
        ("回溯改名自動補改失敗，已自動還原：%s" % "；".join(errs[:5]))
    _report(head + "\n\n- 改名：%s\n- 仍延後：%s" % ("、".join(done_ids[:40]) or "無（只清殘留引用）",
                                                     "、".join(d["old"] for d in deferred) or "無"), before, after)
    return rc


def _report(text, before, after):
    """投遞回報給本卡的擁有中心（systemd 環境無法響鈴，只投遞；中心下次 session-check 讀到）。"""
    hubs = {hid: acs for hid, acs, _ in _hubs()}
    target = hubs.get("personal")
    if not target:
        return
    body = "【IdleAutoLaw 自動回報｜回溯改名】\n\n" + text
    if before is not None:
        body += "\n- 跑前：%s\n- 跑後：%s" % (_hub_summary(before), _hub_summary(after or {}))
    f = CACHE / "auto-report.md"
    f.write_text(body + "\n", encoding="utf-8")
    sv = HERE / "session_views.py"
    me = next((d.name for d in SESS.iterdir() if d.name.endswith("hub-system-unify")), REPORT_FROM)
    subprocess.run([sys.executable, str(sv), "send", target, "--from-file", str(f), "--writer", me,
                    "--role", "develop", "--to", "develop", "--no-notify", "--apply"], capture_output=True, text=True, env={**os.environ, "RELAY_ROLE_GATE": "machine"})


if __name__ == "__main__":
    sys.exit(main())
