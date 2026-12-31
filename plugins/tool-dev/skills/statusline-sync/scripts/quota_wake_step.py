"""quota_wake_step — quota_wake 的純判斷：記重置時間、決定這次要不要叫、叫什麼（不讀寫檔、不送訊息）
定義：規則編號 R1–R3、R6 見 quota_wake.py 檔頭；step() 是純函式，test=tests/test_quota_wake.py
"""
import contextlib
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quota_guard as G  # noqa: E402
import quota_pace as P  # noqa: E402
import quota_status as Q  # noqa: E402

FULL_AT, GRACE, NEAR, SAME = 90, 60, 300, 120
GIVE_UP, CONFIRM, RINGS, KEEP_LOG = 6 * 3600, 360, 2, 60
HOLD = 7 * 86400                                    # 已送達的事件由排程負責多久
NAMES = {**{k: v[0] + "額度" for k, v in Q.WINDOWS.items()}, "drill": "演練", "boot": "電腦重開過", "resume": "停住"}
NAMES.update({f"{n}:{k}": f"{label} {v[0]}額度" for n, label in (("codex", "Codex"), ("agy", "agy"), ("agy-other", "agy（Claude、GPT）")) for k, v in Q.WINDOWS.items()})
NAMES["day"] = "每日額度上限"
PAUSED = "停住的卡到期："
VERB = {"resume": "到期", "day": "已更新", "drill": "時間到", "boot": "，監看斷了"}


def observe(k: str, snap: dict):
    """→ (重置時間, 這個重置時間第一次出現的時刻)；沒有資料 → None。"""
    pts = [(s[0], s[2]) for s in (snap.get("samples") or {}).get(k) or []]
    with contextlib.suppress(TypeError, KeyError, ValueError):
        pts.append((float(snap[k]["ts"]), float(snap[k]["resets_at"])))
    groups = []                                     # [重置時間, 第一次出現]；差 SAME 秒內視為同一個
    for ts, at in sorted(pts):
        if not any(abs(g[0] - at) <= SAME for g in groups):
            groups.append([at, ts])
    return max(groups, key=lambda g: g[1]) if groups else None


def ends(paused: dict) -> dict:
    """→ {卡: 到期時刻}；壞掉的登記略過，不可讓整次 tick 失敗。"""
    out = {}
    for c, p in paused.items():
        with contextlib.suppress(TypeError, KeyError, ValueError, OverflowError):
            until = float(p["until"])
            if math.isfinite(until):
                out[c] = until
    return out


def rkey(card: str, until: float) -> str:
    """與 quota_guard 的 QUOTA_RESUME 事件同一個代號，處理完用同一條 ack。"""
    return f"resume:{card}:{int(until)}"


def needs(k: str, at: float, old: dict, snap: dict, cfg: dict, now: float) -> dict:
    """→ {原因代號: 說明}；空＝這次重置不用叫。用量原因只在快照新鮮且屬於這個窗時更新，否則沿用。"""
    out = {c: t for c, t in old.items() if c == "usage"}
    e = Q.evaluate(k, snap, now, G.MAX_AGE)
    if e["state"] != "missing" and abs(e["resets_at"] - at) <= SAME:
        if e["used_percentage"] >= FULL_AT:
            out["usage"] = f"重置前已用 {e['used_percentage']:g}%"
        elif e["state"] == "ok" and e["will_exhaust"]:
            out["usage"] = f"照重置前的速度 {G.clock(e['exhaust_at'])} 會用完"
        elif e["state"] == "ok":
            out.pop("usage", None)
    if cfg.get("mode") in ("burn", "even") and cfg.get("until", 0) >= at - NEAR:
        out["burn"] = "管法是" + G.MODES[cfg["mode"]]
    return out


def log(st: dict, now: float, kind: str, **kw) -> None:
    st["log"] = (st.get("log") or [])[1 - KEEP_LOG:] + [{"t": int(now), "kind": kind, **kw}]


def hold(st: dict, keys, until: float) -> None:
    """登記排程負責到 until 的事件；quota_guard 的監看只對登記中的事件靜默。"""
    for k in keys:
        st.setdefault("held", {})[k] = int(until)


def extra_windows(rows, now):
    """三家午夜、另兩家的週窗與 5 小時窗 → (窗, 重置時間, 新增原因)。"""
    day, reasons = P.midnight(now), {}
    for r in G.groups(rows):
        if not isinstance(r, dict):
            continue
        n = r.get("provider")
        if str(n).removesuffix("-other") not in G.PROVIDERS or r.get("state") == "unknown":
            continue
        until = r.get("cap_until") if r.get("capped") or r.get("full_capped") else None
        if until == day:
            reasons[n] = ("agy（Claude、GPT）" if r.get("group") == "other" else P.NAMES[n]) + " 已到上限"
        if n == "claude":
            continue
        for k, usage, reset in (("seven_day", "used", "resets_at"), ("five_hour", "five_hour", "five_hour_resets_at")):
            at, used = r.get(reset), r.get(usage)
            if not isinstance(at, (int, float)) or not now < at < float("inf"):
                continue
            need = {}
            if isinstance(used, (int, float)) and used >= FULL_AT:
                need["usage"] = f"重置前已用 {used:g}%"
            if k == "seven_day" and until == at:
                need["cap"] = "已到上限"
            yield f"{n}:{k}", at, need
    yield "day", day, reasons


def legacy_pauses(stops: dict, at: float, why) -> dict:
    names = next((s[len(PAUSED):].split("、") for s in why if s.startswith(PAUSED)), ())
    return {c: u for c, u in nearby(stops, at).items() if c in names}


def nearby(stops: dict, at: float) -> dict:
    return {c: u for c, u in stops.items() if abs(u - at) <= NEAR}


def migrate(st: dict, stops: dict, told: dict) -> None:
    """dev 舊狀態只記卡名。以同一個窗的時間與仍在帳本上的到期記錄對應。"""
    pending = {(d["window"], d["at"]) for d in st["due"]}
    closed = {(r.get("window"), r.get("at")) for r in st.get("log") or [] if r["kind"] in ("skipped", "expired")}
    for k, w in st["win"].items():
        reason = w["need"].pop("paused", "")
        if reason:
            w["pauses"] = legacy_pauses(stops, w["at"], [reason])
            if w["done"] and (k, w["at"]) not in pending and (k, int(w["at"])) not in closed:
                told.update({rkey(c, u): u for c, u in w["pauses"].items()})


def mature(due: list, k: str, w: dict, still) -> None:
    w["done"] = True
    pauses = {c: u for c, u in (w.get("pauses") or {}).items() if still(k, c, u)}
    if w["need"] or pauses:
        due.append({"window": k, "at": w["at"], "why": list(w["need"].values()),
                    **({"pauses": pauses} if pauses else {}), **({"to": w["to"]} if w.get("to") else {})})


def track(st: dict, snap: dict, now: float, still, k: str, at: float, first: float) -> dict:
    """R1：→ 這個窗目前的登記；出現新的重置時間就換一筆。"""
    w = st["win"].get(k)
    if w and abs(at - w["at"]) <= SAME:
        return w
    if w and not w["done"]:
        if first >= w["at"]:
            mature(st["due"], k, w, still)
        elif w["need"] or w.get("pauses") or k in Q.WINDOWS:  # 閒置的另兩家 5 小時窗不記帳
            log(st, now, "moved", window=k, old=int(w["at"]), new=int(at))
    w = st["win"][k] = {"at": at, "need": {}, "done": False}
    if k in Q.WINDOWS and at <= now:             # 第一次看到就已過期：只認最後已知用量
        w["need"] = needs(k, at, {}, snap, {}, now)
    return w


def update_windows(st: dict, snap: dict, cfg: dict, now: float, rows, stops: dict, still) -> None:
    """R1–R3：更新各窗目標與需求，過寬限期的排進到期清單。"""
    for k in Q.WINDOWS:
        seen = observe(k, snap)
        w = track(st, snap, now, still, k, seen[0], seen[1] + SAME) if seen else st["win"].get(k)   # 容許睡醒後時鐘略慢
        if w and now < w["at"]:
            w["need"] = needs(k, w["at"], w["need"], snap, cfg, now)
    for k, at, need in extra_windows(rows, now):
        track(st, snap, now, still, k, at, now)["need"].update(need)
    for k, w in st["win"].items():
        if w["done"]:
            continue
        if now < w["at"] and (k in Q.WINDOWS or k == "day" or (":" in k and w["need"])):
            pauses = dict(w.get("pauses") or {}) if k == "day" else {}
            pauses.update(nearby(stops, w["at"]))
            w["pauses"] = {c: u for c, u in pauses.items() if still(k, c, u)}
        if now >= w["at"] + GRACE:
            mature(st["due"], k, w, still)


def filter_due(st: dict, now: float, week_full: bool, stops: dict, still):
    """→ (還要送的到期項目, 已涵蓋的停卡)。"""
    keep, covered = [], set()
    for d in st["due"]:
        if now - d["at"] > GIVE_UP:
            log(st, now, "expired", window=d["window"], at=int(d["at"]))
        elif d["window"] == "five_hour" and week_full:
            log(st, now, "skipped", window=d["window"], at=int(d["at"]), why="每週已滿")
        elif d["window"] != "resume":             # R6 每次按目前停卡與 ack 重建，送失敗時仍可重送
            pauses = d.get("pauses")
            if pauses is None:
                pauses = legacy_pauses(stops, d["at"], d["why"])
            pauses = {c: u for c, u in pauses.items() if still(d["window"], c, u) and c not in covered}
            d["why"] = [s for s in d["why"] if not s.startswith(PAUSED)]
            if pauses:
                d["why"].append(PAUSED + "、".join(pauses))
                d["pauses"] = pauses
            else:
                d.pop("pauses", None)
            if not d["why"]:
                continue
            keep.append(d)
            covered.update(pauses)
    return keep, covered


def overdue(st: dict, now: float, available: dict, covered: set, any_full: bool, week_full: bool, keep: list) -> list:
    """R6：沒有重置會帶到的到期停卡 → resume 項目；同一輪有 Claude 重置要送就併進那一則。"""
    for k, w in st["win"].items():
        if not w["done"] and not (k == "five_hour" and week_full):
            covered.update(c for c, u in (w.get("pauses") or {}).items() if available.get(c) == u)
    over, out = {}, []
    if any_full:                                    # 暫緩只登記 CONFIRM 秒、每次重核：按券後立刻照送，排程停了監看接手
        for c, u in available.items():
            if c not in covered and u + GRACE <= now:
                if rkey(c, u) not in (st.get("held") or {}):
                    log(st, now, "skipped", window="resume", at=int(u), why="Claude 額度已滿，恢復後再叫")
                hold(st, [rkey(c, u)], now + CONFIRM)
        return out
    for c, u in available.items():
        if c not in covered and u + GRACE <= now <= u + GIVE_UP:
            over.setdefault(u, []).append(c)
    reset = next((d for d in keep if d["window"] in Q.WINDOWS), None)
    if reset and over:
        pauses = {**(reset.get("pauses") or {}), **{c: u for u, cards in over.items() for c in cards}}
        reset.update(pauses=pauses, why=[*(s for s in reset["why"] if not s.startswith(PAUSED)), PAUSED + "、".join(pauses)])
        return out
    for u, cards in sorted(over.items()):
        out.append({"window": "resume", "at": u, "why": ["、".join(cards)], "cards": cards})
    return out


def compose(st: dict, keep: list, now: float):
    """→ 這次要送的 {key, msg, items}｜None。"""
    if st.get("check"):
        keep = [d for d in keep if not d.get("to") and d["window"] != "resume"]
    if any(not d.get("to") for d in keep):          # 指定對象的演練不和真的重置混送
        keep = [d for d in keep if not d.get("to")]
    soon = any((w["need"] or w.get("pauses")) and not w["done"] and not w.get("to")
               and w["at"] + GRACE - now <= NEAR for w in st["win"].values())
    grace = any(now < d["at"] + GRACE for d in keep if d["window"] != "boot")  # 新一輪已出現，舊窗仍要等足寬限期
    if not keep or soon or grace:
        return None
    last = max(keep, key=lambda d: d["at"])
    lines = [f"{NAMES[d['window']]}{VERB.get(d['window'], '已重置')}：{G.clock(d['at'])}（{'；'.join(d['why'])}）" for d in keep]
    key = f"quota-wake|{last['window']}|{int(last['at'])}"
    if last["window"] == "resume":                # 同一到期時刻還可能登記其他卡
        keys = sorted(rkey(c, d["at"]) for d in keep if d["window"] == "resume" for c in d["cards"])
        key += "|" + hashlib.sha256(json.dumps(keys).encode()).hexdigest()[:16]
    return {"key": key, "items": keep, "msg": "QUOTA_WAKE " + "\n".join(lines)}


def step(st: dict, snap: dict, cfg: dict, paused: dict, now: float, rows=(), *, acked=()):
    """純函式 → (新狀態, 這次要送的 {key, msg, items}｜None)。送成功後由 sent() 記帳。"""
    st = copy.deepcopy(st)
    st.setdefault("win", {})
    st.setdefault("due", [])
    stops = ends(paused)
    told = st["told"] = {k: u for k, u in (st.get("told") or {}).items() if now - u <= 2 * GIVE_UP}
    migrate(st, stops, told)
    available = {c: u for c, u in stops.items() if rkey(c, u) not in acked and rkey(c, u) not in told}

    def still(k, c, u):
        if k == "day" and c not in stops:         # 午夜沿用已登記的需求，包含本輪沒有讀到停卡清單時
            key = rkey(c, u)
            return key not in acked and key not in told
        return available.get(c) == u

    update_windows(st, snap, cfg, now, rows, stops, still)
    # Q.WINDOWS 是 Claude 的窗。報表的 Codex、agy 與每日上限不擋 R6。
    full = {k: e["state"] in ("ok", "stale") and e["full"] for k in Q.WINDOWS for e in [Q.evaluate(k, snap, now, G.MAX_AGE)]}
    st["held"] = {k: t for k, t in (st.get("held") or {}).items() if k not in acked and t > now}
    keep, covered = filter_due(st, now, full["seven_day"], stops, still)
    keep += overdue(st, now, available, covered, any(full.values()), full["seven_day"], keep)
    st["due"] = keep
    return st, compose(st, keep, now)
