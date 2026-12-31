#!/usr/bin/env python3
"""hub_para.py — 近似重複三態＋行為校準（ParaFold／ParaTune）。
擁有者：卡 260101-demo-0e386e。調研：tasks/260101-demo-2b533c/references/260101-demo-d29955_research-audit-chain.formula.md（P3／P4）。

D393.1 三態 → ParaHintOnly（I50 #10）：
  逐字重複（實質行 ≥ 90% 已送出／身分已送出）→ 照舊直接藏（hub_once 前段，不經本檔）；
  近似 sim ≥ floor → 不藏、不折，標題下加一行提示「與 {uid} 相似 NN%」，本文全留；sim < floor → 不算重複。
  floor＝min(PARA_MIN 0.55, hide_min)。你展開過（判錯）的單位之後不再提示。
D393.2 行為校準（全部記在卷軸事件帳 SCROLL-events.ndjson，scroll_events）：
  每次近似判斷（藏／折）記一筆 para_judge（uid、像誰、sim、決定；同單位同結論不重記）；
  之後你展開（pin 事件）＝判錯 wrong；沒展開就送出／已閱／刪塊＝略過＝判對 right → 記 para_verdict；
  上次調整後累積 TUNE_N（30）筆 verdict → 自動微調 hide_min（±STEP，限 LO–HI 0.4–0.95），記 para_tune（from／to／依據），可查：
  `scroll unit {中心} list --history`、`session_views.py scroll unit {中心} rules`（附現行門檻）。"""
import os
import re

HIDE_DEFAULT = 0.8
LO, HI, STEP = 0.4, 0.95, 0.05
TUNE_N = 30
FOLD_KEY = "para_fold"
PENDING = {}   # {中心路徑: [para_judge 事件]}：判斷當下暫存，存檔（scroll_events.flush）才落帳；乾跑不留帳


def key(d):
    return os.path.realpath(str(d))


def _hs():
    import hub_seen
    return hub_seen


def _ev():
    import scroll_events
    return scroll_events


# ---------------------------------------------------------------- 事件帳推導
def state(rows):
    """事件 → {hide_min, judge{uid}, verdict{uid}, since[...]（上次調整後的 verdict）, tunes[...]}。"""
    hide_min, judge, verdict, since, tunes = HIDE_DEFAULT, {}, {}, [], []
    for r in rows:
        ev, u = r.get("ev"), r.get("uid")
        if ev == "para_tune":
            hide_min = float(r.get("to") or hide_min)
            tunes.append(r)
            since = []
        elif ev == "para_judge":
            judge[u] = r
        elif ev == "para_verdict":
            verdict[u] = r
            since.append(r)
    return {"hide_min": hide_min, "judge": judge, "verdict": verdict, "since": since, "tunes": tunes}


_VIEW = {}


def view(center_dir):
    ev = _ev()
    p = ev.path_of(center_dir)
    try:
        st = p.stat()
        key = (st.st_size, st.st_mtime_ns)
    except OSError:
        return state([])
    hit = _VIEW.get(str(p))
    if hit and hit[0] == key:
        return hit[1]
    v = state([r for r in ev.read(center_dir) if str(r.get("ev", "")).startswith("para_")])
    _VIEW[str(p)] = (key, v)
    return v


def threshold(center_dir):
    return view(center_dir)["hide_min"]


# ---------------------------------------------------------------- 判斷（hub_seen.para_seen 委派）
def fold_of(e):
    return e.get(FOLD_KEY) or (e.get("hub") or {}).get(FOLD_KEY)


def _set_fold(e, hit, sim):
    f = {"of": hit, "sim": round(sim, 2)}
    if e.get("hub") is not None:
        e["hub"][FOLD_KEY] = f
    else:
        e[FOLD_KEY] = f


def clear_fold(e):
    e.pop(FOLD_KEY, None)
    (e.get("hub") or {}).pop(FOLD_KEY, None)


def _note(center_dir, e, hit, sim, decision):
    v = view(center_dir)
    old = v["judge"].get(e.get("uid"))
    if old and old.get("decision") == decision and old.get("of") == hit:
        return
    q = PENDING.setdefault(key(center_dir), [])
    if any(x.get("uid") == e.get("uid") for x in q):
        return
    q.append(_ev().rec(e.get("uid"), "para_judge", of=hit, sim=round(sim, 3), decision=decision, hide_min=v["hide_min"]))


def judge(e, lines, sent_g, ledger_dir):
    """單位與近期送出過的某單位換句話重複 → 標提示（para_fold：像誰、相似度），恆回 None（ParaHintOnly：不藏、不折）。"""
    hs = _hs()
    if not sent_g or e.get("group") == "待批" or (e.get("item") or "").startswith("D"):
        clear_fold(e)
        return None
    g = hs.para_grams("\n".join(lines))
    me = {e.get("uid"), e.get("alias") or hs.sc.alias_of(e, ledger_dir)} - {None}
    best, hit = 0.0, None
    if len(g) >= hs.PARA_MIN_GRAMS:
        for uid, src, sg in sent_g:
            if uid in me or (src and src in me):
                continue
            r = hs.para_overlap(g, sg)
            if r > best:
                best, hit = r, uid
    v = view(ledger_dir)
    hide_min = v["hide_min"]
    floor = min(hs.PARA_MIN, hide_min)
    wrong = (v["verdict"].get(e.get("uid")) or {}).get("label") == "wrong"
    if hit is None or best < floor or wrong:   # 你展開過（判錯）→ 之後不再藏／折
        clear_fold(e)
        return None
    _set_fold(e, hit, best)   # ParaHintOnly（I50 #10，以 2162 為主）：換句話重複只提示、不藏也不折，塊照畫全文
    _note(ledger_dir, e, hit, best, "hint")
    return None


# ---------------------------------------------------------------- 渲染（hub_collect.decorate）
def _manual(e):
    return bool(e.get("manual") or (e.get("hub") or {}).get("basis") == "manual")


def fold_body(entry, ledger_dir, body):
    """ParaHintOnly（I50 #10）：近似重複只在 item 標題行下加一行提示「與 {uid} 相似 NN%」，本文照原文全留（舊：整塊藏／本文換成折疊行）。"""
    f = fold_of(entry)
    if not f or _manual(entry) or entry.get("state") in ("edited", "asked"):
        return body
    lines = (body or "").splitlines()
    n = 1 if lines and re.match(r"\s*#{1,6}\s", lines[0]) else 0
    tip = "⤷ 提示：與 `%s` 相似 %d%%（只提示，不隱藏）" % (f.get("of"), round(float(f.get("sim") or 0) * 100))
    return "\n".join(lines[:n] + [tip] + lines[n:]) + "\n"


# ---------------------------------------------------------------- 回饋＋自動調門檻（scroll_events.collect 呼叫）
def _label(r, opened):
    ev = r.get("ev")
    if ev == "pin":
        return "wrong"
    if ev == "sent" or (ev in ("state", "add") and r.get("to") == "deleted"):
        return "right"
    if ev == "state" and r.get("to") in ("pending", "shown") and r.get("reopen") == "reopen" and opened.get("decision") == "hide":
        return "wrong"   # 被藏的換句話重複單位，你點名顯示
    return None


def feedback(center_dir, evs):
    """本次要落帳的事件 → 追加 para_judge（PENDING）、para_verdict（展開＝錯、略過送出＝對）、到量時 para_tune。"""
    out = list(PENDING.pop(key(center_dir), None) or [])
    v = view(center_dir)
    judge = dict(v["judge"])
    judge.update({x["uid"]: x for x in out})
    done = set(v["verdict"])
    since = list(v["since"])
    for r in evs:
        u = r.get("uid")
        if u not in judge or u in done:
            continue
        lab = _label(r, judge[u])
        if lab:
            j = judge[u]
            vr = _ev().rec(u, "para_verdict", label=lab, sim=j.get("sim"), decision=j.get("decision"), by=r.get("ev"))
            out.append(vr)
            since.append(vr)
            done.add(u)
    if len(since) >= TUNE_N:
        out.append(tune(v["hide_min"], since))
    return out


def tune(cur, labeled):
    """依上次調整後的回饋微調 hide_min：
    ① 藏掉（sim ≥ 門檻）的有 > 10% 被你展開 → 門檻 +STEP（少藏）；
    ② 折疊的 ≥ 90% 你都略過 → 門檻 −STEP（多藏）；折疊的 ≤ 50% 略過（多半你要看）→ +STEP；
    其餘不動（仍記一筆，計數歸零）。限 LO–HI。"""
    hid = [x for x in labeled if (x.get("sim") or 0) >= cur]
    fold = [x for x in labeled if (x.get("sim") or 0) < cur]
    w_hid = sum(1 for x in hid if x.get("label") == "wrong")
    r_fold = sum(1 for x in fold if x.get("label") == "right")
    to, why = cur, "持平"
    if hid and w_hid / len(hid) > 0.1:
        to, why = cur + STEP, "藏掉的 %d/%d 被展開（>10%%）→ 少藏" % (w_hid, len(hid))
    elif len(fold) >= 10 and r_fold / len(fold) >= 0.9:
        to, why = cur - STEP, "折疊的 %d/%d 你都略過（≥90%%）→ 多藏" % (r_fold, len(fold))
    elif len(fold) >= 10 and r_fold / len(fold) <= 0.5:
        to, why = cur + STEP, "折疊的只 %d/%d 略過（≤50%%）→ 少藏" % (r_fold, len(fold))
    to = round(min(HI, max(LO, to)), 2)
    return _ev().rec(None, "para_tune", **{"from": cur, "to": to, "n": len(labeled), "hid_wrong": w_hid, "fold_right": r_fold,
                                           "why": why})


def report(center_dir):
    v = view(center_dir)
    return {"hide_min": v["hide_min"], "floor": min(_hs().PARA_MIN, v["hide_min"]), "since_tune": len(v["since"]),
            "tune_at": TUNE_N, "tunes": v["tunes"][-10:], "open_judgments": len(set(v["judge"]) - set(v["verdict"]))}
