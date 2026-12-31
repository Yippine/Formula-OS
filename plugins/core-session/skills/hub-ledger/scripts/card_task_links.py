#!/usr/bin/env python3
"""card_task_links.py — CardTaskLinkLaw（261129 中心交辦 4699；SSOT＝sessions-contract/references/card-task-law.formula.md）

卡 Task 欄 ⟷ SESSION.md task 雙向一致檢查（hub_ledger.py lint 消費）＋修復（hub_ledger.py link-fix）。
自 hub_ledger.py 拆出（SizeLaw）；入口仍是 hub_ledger.py。
"""
import json
import re
from pathlib import Path

import hub_ledger as H  # noqa: E402


_FM_TASK_RE = re.compile(r"(?m)^task:[ \t]*[\"']?([^\"'\n#]*)")
_FM_WAIVER_RE = re.compile(r"(?m)^task_waiver:[ \t]*[\"']?([^\"'\n#]*)")


def _task_exists(ai_root, task):
    t = str(task).rsplit(":", 1)[-1].strip()
    return any((Path(ai_root) / "tasks" / sub / t / "TASK.md").is_file() for sub in ("", "archived"))


def _main_task(root, tasks):
    """卡內主 task＝parent 不在本卡者（CardNameLaw）；多個／成環 → 取第一個。"""
    ts = list(dict.fromkeys(str(t).rsplit(":", 1)[-1].strip() for t in tasks))
    roots = [t for t in ts if H.task_parent(root, t) not in ts]
    return (roots or ts or [None])[0]


def card_task_links(root, scope=None):
    """→ [issue]；issue={kind, level, hub, repo, card, acs, session, sess_task, card_tasks, fix}。
    L1 SESSION_EMPTY：卡有 Task、SESSION.md task 空 → fix＝寫 SESSION.md task＝主 task（error）
    L2 CARD_MISSING：SESSION.md task 有值、卡上沒有 → fix＝卡 Task 欄 append（error；該 task 已掛他卡＝warning、不自修）
    L3 UNDECIDED：卡只有 ACS、SESSION.md task 空且無 task_waiver → 未判定要不要建 Task（warning）"""
    root = Path(root)
    d, _ = H.ledger(root)
    owner, rows = {}, []
    for e in d.get("hubs", []):
        p = H.cards_file(root, e)
        if not p.is_file():
            continue
        for repo, name, body, arch in H.iter_cards(H._load_yaml(p)):
            if arch:
                continue
            t, a = H.card_refs(body)
            for x in t:
                owner.setdefault(x.rsplit(":", 1)[-1].strip(), "%s:%s/%s" % (e.get("id"), repo, name))
            if a:
                rows.append((e, p, repo, name, [x.rsplit(":", 1)[-1].strip() for x in t], a[0]))
    out = []
    for e, p, repo, name, ts, acs in rows:
        if scope:   # card_open 只修指定卡；跨 repo 同 ID 不可寫到另一份 SESSION。
            if (e.get("id"), repo, name) != scope[:3]:
                continue
            sm = scope[3] / "sessions" / acs.rsplit(":", 1)[-1] / "SESSION.md"
        else:
            sm = H._session_md(root, acs.rsplit(":", 1)[-1])
        if sm is None:
            continue
        text = sm.read_text(encoding="utf-8")
        m = _FM_TASK_RE.search(text.split("\n---", 1)[0])
        st = (m.group(1).strip() if m else "")
        st = "" if st in ("null", "~", "None") else st
        where = "%s:%s/%s" % (e.get("id"), repo, name)
        base = {"hub": e.get("id"), "file": str(p), "repo": repo, "card": name, "acs": acs, "session": str(sm),
                "sess_task": st, "card_tasks": ts, "where": where}
        if ts and not st:
            mt = _main_task(scope[3] if scope else root, ts)
            ok = _task_exists(sm.parent.parent.parent, mt)
            out.append(dict(base, kind="SESSION_EMPTY", level="error", fix=("session", mt) if ok else None,
                            msg="卡有 Task 但 SESSION.md task 空：%s（%s）→ 應寫 %s%s"
                                % (where, acs, mt, "" if ok else "（task 查無，需人工）")))
        elif st and st not in ts:
            other = owner.get(st)
            if other and other != where:
                out.append(dict(base, kind="CARD_MISSING", level="warning", fix=None,
                                msg="SESSION.md task=%s 已掛在他卡 %s，本卡 %s 未列（ACS 借用他卡 task？人工判斷改 SESSION.md 或合卡）"
                                    % (st, other, where)))
            else:
                out.append(dict(base, kind="CARD_MISSING", level="error", fix=("card", st),
                                msg="SESSION.md task=%s 但卡上沒有 Task：%s → 卡 Task 欄補 %s" % (st, where, st)))
        elif not ts and not st and not _FM_WAIVER_RE.search(text.split("\n---", 1)[0]):
            out.append(dict(base, kind="UNDECIDED", level="warning", fix=None,
                            msg="CardTaskLaw 未判定：%s 只有 ACS（SESSION.md 無 task 也無 task_waiver）→ 符合判準就建 task 並 link-fix，否則寫 task_waiver 理由"
                                % where))
    return out


def link_fix(root, apply, acs=None, scope=None):
    """CardTaskLinkLaw 修復：只修 fix 非空者（卡 Task 欄 append｜SESSION.md task 寫值）；冪等。→ {fixed, skipped}"""
    issues = [i for i in card_task_links(root, scope) if not acs or i["acs"].rsplit(":", 1)[-1] == acs]
    fixed, skipped = [], []
    for i in issues:
        if not i["fix"]:
            skipped.append(i)
            continue
        kind, val = i["fix"]
        if apply:
            if kind == "card":
                f = Path(i["file"])
                H.write_atomic(f, H.cw.set_field(f.read_text(encoding="utf-8"), i["repo"], i["card"], "Task", [val], append=True))
            else:
                with H.sv.session_lock(Path(i["session"]).parent):
                    mp, md, m = H.sv._fm_split(Path(i["session"]).parent)
                    H.sv._atomic_write(mp, H.sv._fm_set_scalar(m.group(0), "task", val) + md[m.end():])
        fixed.append(i)
    return {"fixed": fixed, "skipped": skipped, "apply": apply}


def cli(root, a):
    r = link_fix(root, a.apply, a.acs)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        return 0
    for i in r["fixed"]:
        print("%s %s" % ("✔" if a.apply else "→", i["msg"]))
    for i in r["skipped"]:
        print("… 不自修：%s" % i["msg"])
    print("link-fix：修 %d、不自修 %d%s" % (len(r["fixed"]), len(r["skipped"]), "" if a.apply else "（乾跑，加 --apply 寫入）"))
    return 0
