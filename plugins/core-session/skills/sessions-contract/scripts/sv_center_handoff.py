"""sv_center_handoff.py — 中心開發端進場的唯讀交接彙整：全中心未完成的 goal／派工／額度暫停。

由 sv_develop._goal_enter 呼叫。
"""
import json
import sys
import time
from pathlib import Path

TOP = 10


def _dispatch_items(root, key):
    """以派工登記或交辦來源篩選，不在進場執行資格檢查或派送。"""
    import session_views as sv
    from sv_intake import item_intake_sources

    child = root / "sessions" / key.rpartition(":")[2]
    if not (child / "SESSION.md").is_file():
        child = Path(sv.acs_dir_of(key)[0])
    if child.parent.name != "sessions" or not (child / "SESSION.md").is_file():
        return
    meta = sv.read_session_fm(child)
    task = meta.get("task")
    if not task or meta.get("status") in ("archived", "concluded"):
        return
    tl = child.parent.parent / "tasks" / task / "TASKLIST.json"
    if not tl.is_file():
        return
    for item in json.loads(tl.read_text(encoding="utf-8"))["items"]:
        status = item.get("status", "pending")
        if status not in ("pending", "created", "in_progress", "blocked", "ui_pause", "patched"):
            continue
        if item.get("offline_ok") is True or item_intake_sources(item):
            yield dict(key=key, task=task, item=item["id"], status=status, title=str(item.get("title") or "")[:80])


def center_handoff(directory, out):
    """正式中心開發端唯讀交接。卡檔也要掃，無 goal 的派工或暫停仍須接手。"""
    import goal_ledger as gl
    import session_views as sv
    import sv_quota_book
    from sv_config import card_field_values, formal_cards, load_cards

    root = directory.parent.parent
    fm = sv.read_session_fm(directory)
    hub = sv.PP.hub_of_fm_root(fm, root)
    if not hub or fm.get("status") in ("archived", "concluded") or directory.parent.name != "sessions":
        return
    report = dict(hub=hub, goals=[], dispatch=[], quota=[])
    path = Path(sv.hub_cards_paths().get(hub) or sv.PP.hub_cards_path(root, hub))
    keys = set()
    try:
        entries = gl.load(gl.ledger_path(hub, cards_path=path))["entries"]
        for key, row in entries.items():
            if row.get("state") in gl.STATES and row["state"] not in gl.ARCHIVE_STATES:
                keys.add(key)
                report["goals"].append(dict(key=key, **{k: row[k] for k in ("card", "goal", "state", "budget") if k in row}))
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        report.setdefault("errors", []).append(f"goal：{exc}")
    try:
        cards = load_cards(path) if path.is_file() else {}
        refs = {ref if ":" in ref else f"{repo}:{ref}"
                for repo, names in formal_cards(cards).items() for name in names
                for ref in card_field_values(cards[repo][name], "ACS")}
    except Exception as exc:
        report.setdefault("errors", []).append(f"卡檔：{exc}")
        refs = set()
    keys.update(refs)
    for key in sorted(refs):
        try:
            report["dispatch"].extend(_dispatch_items(root, key))
        except Exception as exc:  # 單卡讀取失敗不影響其餘卡交接
            report.setdefault("errors", []).append(f"{key}：{exc}")
    now = time.time()
    for ident, row in sv_quota_book.book().items():
        key = ident.removeprefix("pause:")
        if ident.startswith("pause:") and (key in keys or (":" not in key and any(k.endswith(":" + key) for k in keys))):
            try:
                until = float(row["until"])
            except (KeyError, TypeError, ValueError):
                report.setdefault("errors", []).append(f"{key}：暫停期限無效")
                continue
            report["quota"].append(dict(key=key, until=until, resume_due=until <= now))
    brief = out["center_handoff"] = _digest(report, root / "tmp" / f"center-handoff-{hub}.json")
    try:
        evolve = _evolve_tickets(root)
    except Exception as exc:  # 出題讀不到不影響交接
        brief["evolve_error"] = str(exc)[:200]
    else:
        if evolve:
            brief["evolve"] = evolve


def _evolve_tickets(root):
    """未結的演進出題（lessons_ladder mode=evolve）；只帶題目與做法，不在進場派送。"""
    from sv_config import xpkg_path

    script = xpkg_path("lessons-ledger", "scripts/lessons_ladder.py")
    if script is None:   # 找不到要講出來：當成沒工單會讓未結的那張永遠沒人接
        raise FileNotFoundError("XPKG_MISSING lessons-ledger/scripts/lessons_ladder.py")
    if str(script.parent) not in sys.path:
        sys.path.append(str(script.parent))
    import lessons_ladder as ladder

    return [dict(tid=t["tid"], target=t.get("target_skill"), run_mode=t.get("run_mode"), text=str(t.get("text") or "")[:160],
                 how=f"派工跑 /task-run（不寫 -w，照 ModeLaw 重判）；新增 skill／hook／設定只提案；做完 python3 {script} done {t['tid']}")
            for t in ladder.ticket_state(root).values() if t.get("mode") == "evolve" and t["status"] == "pending"]


def _digest(report, path):
    """完整清單落檔，進場輸出只帶件數與前 TOP 筆：清單隨卡數成長，整份印出會擠掉下一步指示。"""
    errors = report.get("errors", [])
    cards = {}
    for row in report["dispatch"]:
        cards[row["key"]] = cards.get(row["key"], 0) + 1
    due = [row["key"] for row in report["quota"] if row["resume_due"]]
    brief = dict(hub=report["hub"],
                 counts=dict(goals=len(report["goals"]), dispatch=len(report["dispatch"]), dispatch_cards=len(cards),
                             quota=len(report["quota"]), resume_due=len(due)),
                 goals=[dict(key=g["key"], state=g.get("state")) for g in report["goals"][:TOP]],
                 dispatch_top=dict(sorted(cards.items(), key=lambda kv: -kv[1])[:TOP]),
                 resume_due=due[:TOP])
    if errors:
        brief.update(errors=[e[:200] for e in errors[:TOP]], errors_n=len(errors))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        brief["path"] = str(path)
    except OSError as exc:
        brief["path_error"] = str(exc)[:200]
    return brief
