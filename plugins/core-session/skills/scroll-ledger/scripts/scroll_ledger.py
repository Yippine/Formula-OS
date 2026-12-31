#!/usr/bin/env python3
"""scroll_ledger.py — 一般卡卷軸帳本（scroll-ledger skill）：讀帳本現況＋接管交接（HandoverLaw）＋接管稽核。

一般卡卷軸帳本＝SCROLL.json（scroll-units）＋SCROLL-{events,edits,sent,writes,gaps}.ndjson＋SCROLL-sent-index.json（型別清單＝scroll_home.LEDGER_FILES）；
SCROLL.md 是顯示層、SCROLL-queue.json 是待執行佇列，都不算帳本、不隨交接搬動。日常寫入由卷軸引擎負責，本檔只做：

  scroll_ledger.py read {[repo:]acs}                                     帳本現況（檔案、單位數、是否凍結、中心副本、歷史）
  scroll_ledger.py handover --to-hub {[repo:]acs} (--hub 名|--center 中心ACS) [--apply]
                                                                         接管：寫卡檔 Takeover → 帳本複製進中心 → 本卡凍結、閱讀面清空
  scroll_ledger.py handover --from-hub {[repo:]acs} [--keep-takeover] [--discard-missing] [--apply]
                                                                         退出：中心最新貼回本卡（凍結版留歷史）→ 解凍 → 清中心副本 → 撤管
                                                                         --keep-takeover＝只搬回帳本、不撤管；--discard-missing＝中心副本已遺失，改用本卡凍結版
  scroll_ledger.py audit [--hub 名]                                      「被接管」與「已凍結」雙向核對、副本對得上

切換點只有一個：凍結標記（SCROLL.frozen.json）。接管時最後才寫、退出時貼回後才拿掉 → 中途當掉，引擎仍讀寫完整的那一份。
全程持本卡 .scroll.lock（引擎寫這張卡也用同一把）。SwitchGate：--apply 須環境變數 SCROLL_LEDGER_SWITCH=1。
輸出單一 JSON；result∈{dry-run, ok, refused, missing, drift}；exit 0｜1 稽核有不一致｜2 參數｜3 找不到｜4 拒絕。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path


def _engine_dir():
    """卷軸引擎（sessions-contract/scripts）：同 skills 根優先，否則走 hooks 的跨包定位。"""
    skills = Path(__file__).resolve().parents[2]
    d = skills / "sessions-contract" / "scripts"
    if d.is_dir():
        return d
    for hooks in (skills.parent / "hooks", Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / ".claude" / "hooks"):
        if (hooks / "aicore_paths.py").is_file():
            sys.path.insert(0, str(hooks))
            import aicore_paths
            return aicore_paths.sessions_script("scroll_home.py").parent
    raise SystemExit("找不到 sessions-contract/scripts（core-session 未安裝）")


sys.path.insert(0, str(_engine_dir()))   # 引擎目錄也有同名 scroll_ledger.py：插在最前，引擎內部 import 才會拿到自己那支
import fsio  # noqa: E402
import scroll as sc  # noqa: E402
import scroll_home as home  # noqa: E402
import scroll_queue  # noqa: E402
import scroll_store as store  # noqa: E402
import scroll_unsent  # noqa: E402
import session_views as sv  # noqa: E402

HIST_DIR = "scroll-history"


def aicore_root():
    for c in (os.environ.get("AI_CORE_ROOT"), (os.environ.get("CLAUDE_PROJECT_DIR") or "") + "/.ai-core"):
        if c and Path(c).is_dir():
            return Path(c)
    return Path("~/.ai-core").expanduser()


def card_dir(acs):
    """[repo:]acs → 目錄（跨 repo、已封存皆可，同引擎 acs_dir_of）；查無 → None。"""
    try:
        d = Path(sv.acs_dir_of(acs)[0])
    except Exception:  # noqa: BLE001
        return None
    return d if (d / "SESSION.md").is_file() else None


def ledger_files(d):
    return [Path(d) / n for n in home.LEDGER_FILES if (Path(d) / n).is_file()]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def units(d):
    try:
        return len(json.loads((Path(d) / "SCROLL.json").read_text(encoding="utf-8")).get("entries") or [])
    except (OSError, ValueError, AttributeError):
        return None


def hub_center(root, hub):
    """中心名 → 中心 ACS（人格 PERSONA.md binds {kind: hub, hub: 名, acs: X}）；查無 → None。"""
    for f in sorted((Path(root) / "personas").glob("*/PERSONA.md")):
        head = f.read_text(encoding="utf-8", errors="ignore")[:6000]
        m = re.search(r"(?m)^binds:\s*\{([^}]*)\}", head)
        kv = dict((a.strip(), b.strip().strip("\"'")) for a, b in
                  (x.split(":", 1) for x in (m.group(1).split(",") if m else []) if ":" in x))
        if kv.get("kind") == "hub" and kv.get("acs") and (kv.get("hub") or f.parent.name[4:]) == hub:
            return kv["acs"]
    return None


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="microseconds")


def _dump(d):
    return json.dumps(d, ensure_ascii=False, indent=1)


def unsent(card, data):
    """你還沒送出的東西 → 原因｜None。機器重排時會保留你的字並記成機器版本，所以不能只比檔案雜湊，要逐單位看。"""
    if store.editing(card):
        return "使用者正在編輯本卡卷軸，稍後再交接"
    text = store.read_md(card) or ""
    if text.strip():
        top, mine = scroll_unsent.mine(card, data, text)   # 舊版排版留下的 AI 原文不算
        if mine or top:
            return "本卡卷軸有還沒送出的字（%s）：先 /session-reply 送出再交接" % "、".join((["總回覆"] if top else []) + mine)
    n = len(scroll_queue._load(card)["items"])
    if n:
        return "本卡有 %d 筆待執行的卷軸寫入（SCROLL-queue.json）：等佇列跑完再交接" % n
    return None


def history(card, tag):
    return Path(card) / HIST_DIR / ("%s-%s" % (datetime.datetime.now().strftime("%y%m%d-%H%M%S-%f"), tag))


def note_history(card, row):
    p = Path(card) / HIST_DIR / "HISTORY.ndjson"
    p.parent.mkdir(exist_ok=True)
    store.append_lines(p, [json.dumps(dict({"at": now_iso()}, **row), ensure_ascii=False) + "\n"])


def fill(files, dst):
    """整組複製到 dst（先寫旁邊的暫存目錄再改名：dst 要嘛完整、要嘛不存在）。"""
    tmp = dst.with_name(".%s.tmp%d" % (dst.name, os.getpid()))
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for f in files:
        shutil.copy2(f, tmp / f.name)
    return tmp


def cmd_read(acs):
    card = card_dir(acs)
    if card is None:
        return {"result": "missing", "acs": acs}, 3
    meta = home.marker(card)
    hub_copy = None
    if meta is not None:
        c = home.copy_dir(card, meta)
        hub_copy = {"path": str(c) if c else None, "exists": c is not None, "units": units(c) if c else None}
    hd = card / HIST_DIR
    hist = sorted(p.name for p in hd.iterdir() if p.is_dir()) if hd.is_dir() else []
    return {"result": "ok", "acs": card.name, "units": units(home.home(card)), "files": [f.name for f in ledger_files(home.home(card))],
            "frozen": meta, "hub_copy": hub_copy, "history": hist}, 0


def plan_to_hub(card, center):
    acs, files = card.name, ledger_files(card)
    if not (card / "SCROLL.json").is_file():
        return {"result": "missing", "acs": acs, "why": "本卡沒有卷軸帳本（SCROLL.json）"}, 3
    cdir = home.center_dir(card, center)
    if cdir is None:
        return {"result": "missing", "acs": acs, "why": "中心 ACS 不存在：%s" % center}, 3
    if home.frozen(card):
        return {"result": "refused", "acs": acs, "why": "本卡帳本已凍結（已被接管）；要重新接管先 --from-hub 退出"}, 4
    if home.frozen(cdir) or cdir == card:
        return {"result": "refused", "acs": acs, "why": "中心不能是自己或已被接管的卡"}, 4
    why = unsent(card, store.load(card))
    if why:
        return {"result": "refused", "acs": acs, "why": why}, 4
    try:
        cards = sv.takeover_cmd(acs, center, False, False)[0]
    except Exception as e:  # noqa: BLE001 — 卡不在該中心卡檔、卡檔寫法不符等：接管不成立就不搬帳本
        return {"result": "refused", "acs": acs, "why": str(e)}, 4
    dst = cdir / home.HUB_DIR / acs
    return {"result": "dry-run", "direction": "to-hub", "acs": acs, "center": center, "card": str(card), "dst": str(dst), "cards": cards,
            "copy": [f.name for f in files], "units": units(card), "leftover": dst.exists(),
            "freeze": [str(card / home.FROZEN)], "clear": [str(card / "SCROLL.md")]}, 0


def apply_to_hub(card, plan, hub):
    sc.set_target(card, plan["center"], apply=True)   # 先寫卡檔：之後才當掉＝被接管但未凍結，就是現行的正常狀態
    with store.scroll_lock(card, True):
        seen = store._read_disk(card)   # 先讀再判：清空前比對仍是這一份
        again, rc = plan_to_hub(card, plan["center"])   # 持鎖後重判：規劃到取鎖之間你可能又打了字
        if rc:
            return dict(again, note="卡檔已標接管、帳本未搬（沿用中心讀本卡帳本的做法），可稍後重跑"), rc
        files, dst = ledger_files(card), Path(plan["dst"])
        meta = {"acs": card.name, "hub": hub, "center": plan["center"], "at": now_iso(), "files": {f.name: sha(f) for f in files}}
        tmp = fill(files, dst)
        fsio._atomic_write(tmp / home.HANDOVER, _dump(meta))
        if not store.blank_md(card, seen):
            shutil.rmtree(tmp, ignore_errors=True)
            return {"result": "refused", "acs": card.name, "why": "交接途中你又存了卷軸，字都還在；稍後重跑"}, 4
        if dst.exists():   # 上次沒清乾淨的副本：可能有沒貼回的更新 → 移進本卡歷史，不刪
            left = history(card, "leftover")
            left.parent.mkdir(exist_ok=True)
            shutil.move(str(dst), str(left))
            note_history(card, {"event": "leftover", "center": plan["center"], "kept": left.name})
        os.rename(tmp, dst)
        fsio._atomic_write(card / home.FROZEN, _dump(meta))   # 切換點
        note_history(card, {"event": "handover", "center": plan["center"]})
    return dict(plan, result="ok"), 0


def plan_from_hub(card, keep_takeover, discard_missing):
    acs, meta = card.name, home.marker(card)
    if meta is None:
        return {"result": "refused", "acs": acs, "why": "本卡沒有凍結標記（未被接管），無可退出"}, 4
    src = home.copy_dir(card, meta)
    if src is None and not discard_missing:
        return {"result": "missing", "acs": acs, "why": "找不到中心 %s 的本卡帳本副本；確定已遺失才加 --discard-missing（改用本卡凍結版，期間更新會不見）"
                % meta.get("center")}, 3
    return {"result": "dry-run", "direction": "from-hub", "acs": acs, "center": meta.get("center"), "card": str(card),
            "src": str(src) if src else None, "archive_frozen_to": str(card / HIST_DIR / "{時間}-frozen"),
            "frozen": [f.name for f in ledger_files(card)], "restore": [f.name for f in ledger_files(src)] if src else [],
            "units": units(src or card), "remove": [str(src)] if src else [], "clear_takeover": not keep_takeover,
            "next": "session_views.py scroll render %s --apply" % acs}, 0


def apply_from_hub(card, plan):
    with store.scroll_lock(card, True):
        meta = home.marker(card)
        src = home.copy_dir(card, meta) if meta is not None else None
        if meta is None or (src is None and plan["src"]):
            return dict(plan, result="refused", why="規劃後狀態已變，請重跑"), 4
        hist = history(card, "frozen")
        tmp = fill(ledger_files(card), hist)
        shutil.copy2(card / home.FROZEN, tmp / home.FROZEN)
        os.rename(tmp, hist)   # 凍結版先留歷史（不刪）
        if src is not None:
            new = {f.name: f.read_bytes() for f in ledger_files(src)}
            for n, body in new.items():
                part = card / (".%s.back" % n)
                part.write_bytes(body)
                os.replace(part, card / n)
            for f in ledger_files(card):   # 中心那邊已不存在的帳本檔：本卡舊版不留（歷史已有）
                if f.name not in new:
                    f.unlink()
        (card / home.FROZEN).unlink()   # 切換點
        note_history(card, {"event": "return", "center": plan["center"], "frozen": hist.name, "restored": plan["restore"]})
        if src is not None:
            shutil.rmtree(src)
    if plan["clear_takeover"]:
        sc.set_target(card, clear=True, apply=True)
    return dict(plan, result="ok", archive_frozen_to=str(hist)), 0


def cmd_handover(root, a):
    acs = a.to_hub or a.from_hub
    card = card_dir(acs)
    if card is None:
        return {"result": "missing", "acs": acs, "why": "查無此卡"}, 3
    if a.to_hub:
        center = a.center or (hub_center(root, a.hub) if a.hub else None)
        if not center:
            return {"result": "missing", "acs": acs, "why": "需 --center 中心ACS 或可解析的 --hub 名"}, 3
        res, rc = plan_to_hub(card, center)
    else:
        res, rc = plan_from_hub(card, a.keep_takeover, a.discard_missing)
    if rc or not a.apply:
        return res, rc
    if os.environ.get("SCROLL_LEDGER_SWITCH") != "1":
        return dict(res, result="refused", why="SwitchGate：接管交接尚未切換（切換條件見 scroll-ledger SKILL.md），--apply 需 SCROLL_LEDGER_SWITCH=1"), 4
    return apply_to_hub(card, res, a.hub) if a.to_hub else apply_from_hub(card, res)


def cmd_audit(hub=None):
    """雙向核對。被接管但未凍結只計數（切換前的正常狀態）；其餘不一致列 problems。"""
    problems, waiting, ok, seen = [], [], 0, set()
    roots = [Path(r) / "sessions" for r in sv.cards_roots()]
    hubs = {h: accs for h, accs in sv.formal_hubs().items() if hub in (None, h)}
    import hub_collect
    for h in hubs:
        for c in hub_collect.taken_cards(h):
            for acs in (c["acs"] if c["taken"] else ()):
                d = hub_collect._child_dir(c["repo"], acs)
                if d is None or d in seen or acs in hubs[h]:
                    continue
                seen.add(d)
                if not home.frozen(d):
                    waiting.append(acs)
    cdirs = [d for d in (card_dir(a) for accs in hubs.values() for a in accs) if d]
    cards = {p.parent for r in roots for p in list(r.glob("*/" + home.FROZEN)) + list(r.glob("archived/*/" + home.FROZEN))}
    for d in sorted(cards | {x for x in seen if home.frozen(x)}):
        meta = home.marker(d)
        if hub and meta.get("center") not in hubs[hub]:
            continue
        real = sv.taken_center(d.name)
        if real != meta.get("center"):
            problems.append({"acs": d.name, "kind": "frozen_not_taken", "frozen_for": meta.get("center"), "taken_by": real})
        elif home.copy_dir(d, meta) is None:
            problems.append({"acs": d.name, "kind": "copy_missing", "center": meta.get("center")})
        else:
            ok += 1
    for c in cdirs:
        for x in sorted((c / home.HUB_DIR).glob("*")) if (c / home.HUB_DIR).is_dir() else ():
            d = card_dir(x.name)
            if x.is_dir() and not x.name.startswith(".") and (d is None or (home.copy_dir(d) or d).resolve() != x.resolve()):
                problems.append({"acs": x.name, "kind": "orphan_copy", "path": str(x)})
    return {"result": "drift" if problems else "ok", "frozen_ok": ok, "taken_not_frozen": len(waiting), "problems": problems}, 1 if problems else 0


def main(argv):
    ap = argparse.ArgumentParser(prog="scroll_ledger.py", description="一般卡卷軸帳本（預設 dry-run；輸出恆為 JSON）")
    ap.add_argument("--json", action="store_true", help="相容旗標：輸出本就是單一 JSON")
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("read")
    r.add_argument("acs")
    au = sp.add_parser("audit")
    au.add_argument("--hub")
    h = sp.add_parser("handover")
    g = h.add_mutually_exclusive_group(required=True)
    g.add_argument("--to-hub", metavar="ACS")
    g.add_argument("--from-hub", metavar="ACS")
    h.add_argument("--hub")
    h.add_argument("--center")
    h.add_argument("--keep-takeover", action="store_true")
    h.add_argument("--discard-missing", action="store_true")
    h.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    res, rc = cmd_read(a.acs) if a.cmd == "read" else cmd_audit(a.hub) if a.cmd == "audit" else cmd_handover(aicore_root(), a)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
