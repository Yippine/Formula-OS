#!/usr/bin/env python3
"""item_check.py — TASKLIST item 的驗收指令（ItemAcceptLaw；SSOT＝ai-core-contract/references/human-review.formula.md）。

  item_check.py set {acs} {id} --cmd 指令 [--dir pass|max|min --target X] [--file P]… [--no-lock P]… [--timeout 秒]
                               [--res light｜auto｜class=…,mem=6G,…] [--look "要你看哪一點"] [--cwd 目錄] [--why …] [--maintain 理由] --apply
  item_check.py run {acs} {id} [--cwd 目錄] [--queue 秒] [--apply]   實跑；--apply 才寫回證據與狀態。未過 → exit 1
  item_check.py digest {acs} [--apply --items 14,19]     自動驗收過、還沒報過的項目 → 每張卡一行；通知落檔後才 --apply 記為已報（只記點名項）
  item_check.py evidence {acs}                           唯讀：收尾彙整 → passed（有證據）／pending（還要查證、修或人判）
規則：
  R1 開工前設；已有驗收指令再改必附 --why（留在 accept.history，收工回報要寫）
     --apply 先實跑一次：未達才收；維持型可用 --maintain 理由收已達的判準
  R2 過 → completed；有 --look（V2：機器先篩、剩下由使用者看）→ awaiting_acceptance；沒過 → 狀態不動、證據照寫
     只推進施工中的 item；待裁未獲回覆、已在等你看、已結束或封存者只寫證據（held 寫原因）
     退回重做（in_progress）→ 舊證據作廢，須重跑（tasklist_io.op_set）
     重活排不到資源閘 → result=queued＝還沒評分：不寫證據、不改狀態、exit 1（goal_exec.py）
  R3 有 accept 而沒過的 item，tasklist_io 拒收 completed（ItemAcceptGate）
判準格式、鎖檔、實跑全部沿用 goal_check.py（build／run），這裡只管 item 的讀寫。
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goal_check as gc  # noqa: E402
import goal_ledger as gl  # noqa: E402
import session_views as sv  # noqa: E402

HISTORY_MAX = 10


def _tasklist(acs):
    """→ (tasklist_io, TASKLIST 路徑, ACS 目錄, repo 根)。"""
    import hub_ledgers as hl
    from item_acceptance import _task_list
    acs_dir, _, _, root = sv.acs_dir_of(acs)
    tl = _task_list(root, Path(str(acs_dir)).name)[1]
    if tl is None:
        raise RuntimeError("%s 沒有綁 task 或找不到 TASKLIST.json" % acs)
    return hl._tasklist_io(), str(tl), acs_dir, root


def _open(acs, iid, cwd):
    """→ (tasklist_io, TASKLIST 路徑, 執行目錄, item)。"""
    tio, tl, acs_dir, root = _tasklist(acs)
    it = tio.find(tio.load(tl)[0].get("items") or [], iid)
    cwd = cwd or (it.get("accept") or {}).get("cwd")   # 設定時指定過執行目錄就沿用
    if not cwd:
        loc = gl.locate(acs_dir)
        if not loc:
            raise RuntimeError("找不到 %s 所屬中心，請用 --cwd 指定在哪跑" % acs)
        cwd = gc.workdir(loc, root)
    return tio, tl, Path(cwd), it


def _before_work(tio, it, iid, why):
    if it.get("status") in ("completed", "done", *tio.AWAITING):
        raise ValueError("item %s 已做完（%s），驗收指令要在做之前設" % (iid, it.get("status")))
    if it.get("accept") and not why:
        raise ValueError("item %s 已有驗收指令，重設必附 --why" % iid)


def _evidence(tio, r):
    last = {k: r[k] for k in ("id", "state", "value", "met", "head", "clean", "why") if r.get(k) is not None}
    return dict(last, ts=tio.now_iso())


def _baseline(tio, c, wd, maintain):
    r = gc.run(c, wd)
    if r["state"] != "ok":
        raise ValueError("驗收指令未能跑出有效結果（%s）：%s" % (r["state"], r.get("why") or "請確認指令"))
    if r["met"] and not maintain:
        raise ValueError("驗收指令現在已通過，請改成能驗出目前缺口的指令；維持型請附 --maintain 理由")
    return _evidence(tio, r)


def set_accept(acs, iid, cmd, direction="pass", target=None, files=(), no_lock=(), timeout=gc.TIMEOUT_DFLT, look=None, cwd=None,
               why=None, apply=False, res=None, maintain=None):
    tio, tl, wd, it = _open(acs, iid, cwd)
    _before_work(tio, it, iid, why)
    if maintain is not None:
        maintain = maintain.strip()
        if not maintain:
            raise ValueError("--maintain 必附非空理由")
    c, free = gc.build(cmd, direction, target, files, no_lock, timeout, wd, res)
    if (res or "").strip() != "auto" and (it.get("accept") or {}).get("cmd") == c["cmd"] and it["accept"].get("res"):
        c.setdefault("res", it["accept"]["res"])   # 同一條指令沒帶 --res＝沿用申報
    if maintain:
        c["maintain"] = maintain
    if look:
        c["look"] = look
    if free:
        c["no_lock"] = free
    if cwd or (it.get("accept") or {}).get("cwd"):   # 重設沿用舊目錄時也要存
        c["cwd"] = str(wd.resolve())   # 相對路徑換目錄就指錯地方

    def fn(d):
        x = tio.find(d["items"], iid)
        _before_work(tio, x, iid, why)
        old = x.get("accept")
        if old != it.get("accept"):
            raise ValueError("實跑期間項目的驗收設定或證據有變動，請重試")
        if old:
            c["history"] = (old.get("history") or [])[-HISTORY_MAX + 1:] + [{"ts": tio.now_iso(), "cmd": old["cmd"], "why": why}]
        x["accept"] = c
    if apply:
        c["baseline"] = _baseline(tio, c, wd, maintain)
        tio.update(tl, fn)
    return {"result": "ok" if apply else "dry-run", "item": iid, "accept": c, "cwd": str(wd), "load": gc.load_of(c, wd)}


def _held(tio, x):
    """通過了也不可自動推進的理由；可推進 → None。"""
    st, kind = x.get("status"), x.get("kind") or x.get("work_mode")
    if st not in tio.WORKING:
        return "狀態 %s 不是施工中，只更新證據" % st
    by_user = x.get("mode_by") == "user" and x.get("work_mode") == "iterate"   # 使用者明講先做後審＝已授權
    if kind == "review" and not by_user and st in ("pending", "created"):
        return "待裁未獲使用者回覆，只更新證據（TypeFlowLaw）"
    return None


def run_accept(acs, iid, cwd=None, apply=False, queue=None):
    tio, tl, wd, it = _open(acs, iid, cwd)
    c = it.get("accept")
    if not c:
        raise ValueError("item %s 沒有驗收指令" % iid)
    r = gc.run(c, wd, queue)
    if r["state"] == "queued":
        return {"result": "queued", "item": iid, "status": it.get("status"), "applied": False, "why": r["why"]}
    met = r["state"] == "ok" and r["met"]
    last = _evidence(tio, r)
    to = (tio.AWAIT_ACCEPT if c.get("look") else "completed") if met else None

    held = []

    def fn(d):
        x = tio.find(d["items"], iid)
        if gc.check_id(x.get("accept") or {}) != r["id"]:
            raise ValueError("實跑期間驗收指令被改過，請重跑")
        x["accept"]["last"] = last
        if to and not _held(tio, x):
            tio.op_set(d, iid, {"status": to})
        elif to:
            held.append(_held(tio, x))
    if apply:
        tio.update(tl, fn, reorder=True)
    elif to and _held(tio, it):
        held.append(_held(tio, it))
    return {"result": "pass" if met else "fail", "item": iid, "status": it.get("status") if held or not to else to, "held": held[0] if held else None, "applied": apply, "look": c.get("look"),
            "last": last, "tail": r.get("tail")}


def digest(acs, apply=False, items=()):
    """V1 自動驗收過的項目合成一行（要使用者看的走 📌、沒過的單獨通知，都不進這行）。"""
    if apply and not items:
        raise ValueError("--apply 必附 --items：只記通知裡真的寫到的項目")
    tio, tl = _tasklist(acs)[:2]
    rows, only = [], set(map(str, items))

    def fn(d):
        for x in d.get("items") or []:
            a = x.get("accept") or {}
            last = a.get("last") or {}
            if only and str(x.get("id")) not in only:
                continue
            if x.get("status") in ("completed", "done") and last.get("met") and not a.get("look") and not a.get("told"):
                rows.append({"item": x["id"], "title": x.get("title"), "cmd": a.get("cmd")})
                a["told"] = tio.now_iso()
    if apply:
        tio.update(tl, fn)
    else:
        fn(tio.load(tl)[0])
    text = "自動驗收過 %d 項：%s" % (len(rows), "、".join("%s（i%s）" % (r["title"], str(r["item"]).lstrip("i")) for r in rows)) if rows else None
    return {"result": "ok" if apply else "dry-run", "line": text, "items": rows}


def _need(x):
    """這項收尾還缺什麼；'' ＝有通過證據且已完成。"""
    a = x.get("accept")
    done = x.get("status") in ("completed", "done")
    if not a:
        from closeout_trial import item_exemption
        reason = item_exemption(x)
        return "免（%s），逐項查證" % reason if reason else "沒設驗收指令，逐項查證"
    if not a.get("last"):
        return "缺證據"
    if not a["last"].get("met"):
        return "未通過"
    if a.get("look") and not done:
        return "需人判：" + a["look"]
    return "" if done else "已通過，狀態未完成"


def evidence(acs):
    """目標收尾用：彙整既有驗收證據，不實跑、不改狀態、不代替人判。"""
    tio, tl = _tasklist(acs)[:2]
    out = {"result": "ok", "passed": [], "pending": []}
    for x in tio.load(tl)[0].get("items") or []:
        if x.get("status") in ("cancelled", "superseded"):
            continue
        row, need = {"item": x["id"], "title": x.get("title"), "status": x.get("status")}, _need(x)
        out["pending" if need else "passed"].append(dict(row, need=need) if need else row)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="op", required=True)
    for op in ("set", "run"):
        p = sub.add_parser(op); p.add_argument("acs"); p.add_argument("id"); p.add_argument("--cwd"); p.add_argument("--apply", action="store_true")
        if op == "set":
            p.add_argument("--cmd", required=True); p.add_argument("--dir", choices=gc.DIRS, default="pass")
            p.add_argument("--target", type=float); p.add_argument("--file", action="append", default=[])
            p.add_argument("--no-lock", action="append", default=[]); p.add_argument("--timeout", type=int, default=gc.TIMEOUT_DFLT)
            p.add_argument("--res", help="light＝只讀檔不排隊；auto＝改回自動判定；或 class=…,mem=6G,…")
            p.add_argument("--look"); p.add_argument("--why"); p.add_argument("--maintain", metavar="理由")
        else:
            p.add_argument("--queue", type=float)
    p = sub.add_parser("digest"); p.add_argument("acs"); p.add_argument("--apply", action="store_true")
    p.add_argument("--items", default="")
    p = sub.add_parser("evidence"); p.add_argument("acs")
    a = ap.parse_args(argv)
    try:
        out = evidence(a.acs) if a.op == "evidence" else digest(a.acs, a.apply, [i.strip() for i in a.items.split(",") if i.strip()]) if a.op == "digest" else run_accept(a.acs, a.id, a.cwd, a.apply, a.queue) if a.op == "run" else set_accept(
            a.acs, a.id, a.cmd, a.dir, a.target, a.file, a.no_lock, a.timeout, a.look, a.cwd, a.why, a.apply, a.res, a.maintain)
    except (ValueError, KeyError, RuntimeError, OSError) as e:
        out = {"result": "error", "why": str(e)}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["result"] in ("ok", "dry-run", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
