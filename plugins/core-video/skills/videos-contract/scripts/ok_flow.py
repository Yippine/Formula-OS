#!/usr/bin/env python3
"""ok_flow.py — OkFlowLaw：使用者只要說 OK，審片流程自己往下走（律文 SSOT＝videos-contract/references/ok-flow-law.formula.md）。

判定一部片現在等使用者審哪一關（影片稿→樣片→全片→YouTube），把使用者的 OK 落到那一關，並給出下一步。
  gate_of      目前哪一關（讀發片帳本＋審稿包＋樣片核可＋YouTube 上傳紀錄；不另存狀態）
  apply_accept 一句 OK → 影片稿勾審｜樣片核可｜YouTube 排程；全片回 None＝交回 video_slate accept
  notices      YouTube 關的通知：待排程的給開發端，已排程／沒成功的轉告使用者（yt_publish 寫 publish/yt.review.json，h40 帶進對話）
一句原話對同一部片只算一關：記在製作目錄 design/ok-flow.json。判不出＝不動作、只提醒；YouTube 關寧可不排程。
CLI：`gate SLUG [--root R]`｜`notices [--root R]`（唯讀，不記已通知）
"""
import argparse
import contextlib
import io
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _d in (HERE, HERE.parents[1] / "video-audit" / "scripts", HERE.parents[1] / "video-create" / "scripts"):   # 同包 core-video
    if str(_d) not in sys.path:
        sys.path.append(str(_d))
import publish_freeze as PF  # noqa: E402
import video_slate_status as LS  # noqa: E402
import yt_gate as G  # noqa: E402
import yt_store as ST  # noqa: E402

GATES = {"script": "影片稿", "sample": "樣片", "film": "全片", "youtube": "YouTube"}
SHORT_FORMATS = ("short", "micro")
FILMISH = ("in_progress", "in_review", "changes_requested", "approved", "on_hold")
EVENTS = Path("design") / "ok-flow.json"
NOTICE = Path("publish") / "yt.review.json"
BUSY = "別的視窗正在寫紀錄，下次收工再試"
REMIND = timedelta(hours=24)      # 待排程的片：每天最多提醒一次
# 影片稿／樣片關除同意字外還容許的字；有剩字＝只提醒（比照 yt_gate 的白名單）
GATE_WORDS = re.compile(r"影片稿|講稿|稿子|稿|樣片|中文圖|圖|中文|看起來|不錯|審過|可發布|驗收|好看|就這樣|發|[（）()|]")
PATHS = re.compile(r"`?[^\s`()\[\]]*resources/[^\s`()\[\]]*`?")


def next_line(gate, slug, missing_en=(), short=False):
    """這一關 OK 之後，開發端接著做什麼（不用再問使用者）。"""
    if gate == "script" and missing_en:
        t = "做英文圖（%s），重跑 review_pack_gate.py links；再出%s" % ("、".join(missing_en), "整支短片送審" if short else "樣片送審")
    elif gate == "script":
        t = "出整支短片送審（短片沒有另外的樣片）" if short else "出樣片送審（render.py full --sample＋stills auto）"
    elif gate == "sample":
        t = "把全片做完：render.py full → 稽核 → 影片與三語封面上雲端送審"
    elif gate == "film":
        t = "自動不公開上傳 YouTube（背景），完成後由開發端挑時段排程（不用再請使用者回 OK；封面事後可補）"
    else:
        t = "自動排到下一個空檔（背景），完成後讀回時間"
    return "NEXT %s｜%s已通過 → %s" % (slug, GATES[gate], t)


# ── 讀狀態 ────────────────────────────────────────────────────────────────────────────

def _json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_write = ST.write


def is_short(e):
    """短片：樣片＝全片，不走樣片關。"""
    return (e or {}).get("format") in SHORT_FORMATS


def dir_of(root, slug):
    return next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % slug))), None) if slug else None


def _has_film(e, vd):
    return bool((e.get("drive") or {}).get("file_id")) or bool(vd and any(
        not p.name.endswith(".part.mp4") for p in [*vd.glob("out/*.mp4"), *vd.glob("v*/out/*.mp4")]))


def _script_pack(vd):
    """已過交審閘、還沒勾完的審稿包 → Path｜None。"""
    import review_pack_gate as RPG
    pk = RPG.find_pack(vd) if vd else None
    if not pk or not RPG.ready(str(pk))[0]:
        return None
    st = (RPG.tick_state(pk / "script.md")[0], RPG.diagram_tick_state(pk)[0])
    return None if all(x in ("ok", "adopt", "na") for x in st) else pk


def gate_of(e, root):
    """→ (關｜None, 說明, 這一關的檔案)。None＝現在沒有東西等使用者審。"""
    e, vd = e or {}, dir_of(root, (e or {}).get("video"))
    st = LS.current(e)[0]
    res = _json(vd / "publish" / "yt.result.json") if vd else {}
    air = PF.state(e, res)[0]
    if air in (PF.FROZEN, PF.SCHEDULED) or st in ("published", "dropped"):
        return None, "已排程／已公開／已捨棄", None
    if st == "approved":
        if res.get("videoId") and res.get("privacy") == "unlisted" and not e.get("publish_hold"):
            return "youtube", "", vd / NOTICE
        return None, "全片已過審，還沒有不公開版可看", None
    if vd and not _has_film(e, vd):
        if not is_short(e):
            import video_slate_board as BD
            smp = BD.pending_samples(root).get(e.get("video"))
            if smp:
                return "sample", "", smp["file"]
        pk = _script_pack(vd)
        if pk:
            return "script", "", pk
    if st in FILMISH:
        return "film", "", None
    return None, "狀態 %s，沒有等你審的東西" % LS.ZH.get(st, st), None


# ── 一句原話只算一關 ──────────────────────────────────────────────────────────────────

def used(vd, source):
    """這句原話已經算過哪一關 → 關名｜None。"""
    return next((x.get("gate") for x in _json(vd / EVENTS).get("events") or [] if x.get("src") == source), None) if vd else None


def mark(vd, gate, source, quote):
    if not vd or used(vd, source):
        return
    d = _json(vd / EVENTS)
    d["events"] = (d.get("events") or []) + [{"gate": gate, "src": source, "quote": (quote or "")[:300],
                                               "at": datetime.now().astimezone().isoformat(timespec="seconds")}]
    _write(vd / EVENTS, d)


# ── 落關 ─────────────────────────────────────────────────────────────────────────────

def _quiet(fn, *a, **k):
    """跑同包函式並收走輸出（h40 的 stdout 只能有一份 JSON）→ (回傳值, 輸出)。sys.exit／例外 → 回傳 None。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            rc = fn(*a, **k)
        except SystemExit as ex:
            rc = None
            buf.write(str(ex.code or ""))
        except Exception as ex:  # noqa: BLE001
            rc = None
            buf.write("%s: %s" % (type(ex).__name__, ex))
    return rc, buf.getvalue().strip()[:400]


def _script(e, pk, item):
    """點名片名＝整份稿；點名檔案＝只勾那份（講稿；圖要每張中文圖都點到）。"""
    import review_pack_gate as RPG
    arts = item.get("arts")
    which = ["all"]
    if arts is not None:
        zh = {n for n, v in RPG.diagram_stems(pk / "diagrams").items() if v["zh"]} if (pk / "diagrams").is_dir() else set()
        which = (["script"] if "script" in arts else []) + (["diagrams"] if zh and zh <= set(arts) else [])
        if not which:
            return "uncertain", "只點到部分圖（全部中文圖：%s）" % "、".join(sorted(zh))
    for w in which:
        rc, out = _quiet(RPG.approve, pk, w)
        if rc is None:
            return "failed", out
    line = _quiet(RPG.next_step, pk)[0] or ""
    return "applied", line


def _sample(e, root, smp, item, source):
    import sample_verdict as SV
    film = SV.film_dir(Path(smp).parents[1])[0]
    rc, out = _quiet(SV.write, film, "approved", source, item["quote"] or "OK", str(smp))
    return ("applied", next_line("sample", e["video"])) if rc == 0 else ("failed", out or "sample_verdict exit %s" % rc)


def _mt(p):
    try:
        return Path(p).stat().st_mtime
    except OSError:
        return 0.0


def _extra(text):
    """原話扣掉片子參照與允許字後剩下的字（非空＝看不懂或有保留）。"""
    for rx in (G.NAME_RE, PATHS, G.URL_RE, G.VID_RE, G.SLUG_RE):
        text = rx.sub(" ", text or "")
    return G.FILLER.sub("", GATE_WORDS.sub(" ", G.YES.sub(" ", text)))


def apply_accept(e, item, source, turn_at, root, yt_runner=None):
    """使用者對這部片說 OK → {gate, action, out, hint?}；None＝全片關（呼叫端照常跑 video_slate accept）。
    item：{quote, text（本片片段全文）, said（整則原話，YouTube 關判字用）, want（點名的東西屬哪幾關，None＝只點片名）, arts}"""
    vd = dir_of(root, e.get("video"))
    if not vd:
        return None     # 沒有製作目錄（實驗條目等）：照舊只記帳
    gate, why, obj = gate_of(e, root)
    was = used(vd, source)
    if was:
        return {"gate": was, "action": "recorded", "out": "這句已算在%s" % GATES.get(was, was)}
    if gate is None:
        if LS.current(e)[0] == "approved" or why.startswith("已排程"):
            return {"gate": None, "action": "skipped", "out": why}
        return {"gate": None, "action": "uncertain", "out": why}
    want = item.get("want")
    if want and gate not in want and not (gate == "film" and "sample" in want and is_short(e)):
        return {"gate": gate, "action": "uncertain", "out": "點名的是%s，但這部現在等的是%s" % ("／".join(GATES[w] for w in want), GATES[gate])}
    if gate == "film":
        return None
    if gate == "youtube":
        text = item.get("text") or ""
        bad = G.check(root, e, turn_text=text)[0] or (G.turn_refusal(root, e, item["said"]) if "said" in item else None)
        if bad:
            return {"gate": gate, "action": "uncertain", "out": "不排程：" + bad}
        try:
            with ST.locked(root):       # 最後一次檢查、送出、記已送出在同一把鎖內：這中間進來的話不會漏
                return _send_yt_ok(e, vd, root, text, source, item, yt_runner)
        except ST.Busy:
            return {"gate": gate, "action": "failed", "out": "不排程：" + BUSY}
    made = _mt(obj / "submit-stamp.json") if gate == "script" else _mt(obj)
    if turn_at < made:
        return {"gate": gate, "action": "uncertain", "out": "這句話早於目前這版%s" % GATES[gate]}
    left = _extra(item.get("all") or item.get("text") or "")
    if left:
        return {"gate": gate, "action": "uncertain", "out": "有看不懂或保留的字：%s" % left[:20]}
    act, out = _script(e, obj, item) if gate == "script" else _sample(e, root, obj, item, source)
    if act == "applied":
        mark(vd, gate, source, item["quote"])
    return {"gate": gate, "action": act, "out": out}


def _send_yt_ok(e, vd, root, text, source, item, yt_runner):
    bad, raw = G.check(root, e, turn_text=text)
    if bad:
        return {"gate": "youtube", "action": "uncertain", "out": "不排程：" + bad}
    vid = _json(vd / "publish" / "yt.result.json").get("videoId")
    if G.sent(vd, raw, vid):
        return {"gate": "youtube", "action": "recorded", "out": "這句已送出排程"}
    import video_slate_lifecycle_cmds as LC
    if not LC.publish_bg(["yt-ok", e["video"], "--src", source, "--quote", raw], runner=yt_runner):
        return {"gate": "youtube", "action": "failed", "out": "排程指令沒跑起來"}
    G.mark_sent(vd, raw, vid)
    mark(vd, "youtube", source, item["quote"])
    return {"gate": "youtube", "action": "applied", "out": next_line("youtube", e["video"])}


def on_feedback(e, item, source, turn_at, root):
    """意見：樣片關另記樣片否決（改完重出再送審）；其餘關照舊只走 video_slate feedback。→ 提示｜None。"""
    gate, _, obj = gate_of(e, root)
    vd = dir_of(root, e.get("video"))
    if gate != "sample" or turn_at < _mt(obj) or used(vd, source):
        return None
    import sample_verdict as SV
    rc, out = _quiet(SV.write, SV.film_dir(Path(obj).parents[1])[0], "rejected", source, item["quote"] or "意見")
    if rc == 0:
        mark(vd, gate, source, item["quote"])
        return "NEXT %s｜樣片有意見 → 改完重出樣片送審" % e["video"]
    return out


# ── 通知 ─────────────────────────────────────────────────────────────────────────────

def put_notice(vd, state, text, video_id=None):
    """yt_publish 寫：wait（待開發端排程）｜failed（上傳或排程沒成功）｜scheduled（已排好）。同一支保留已提醒／看過時間。"""
    p, new = Path(vd) / NOTICE, {"state": state, "videoId": video_id, "text": text}
    try:
        with ST.locked(ST.root_of(vd), wait=30):     # 背景指令才會寫，等得起
            old = _json(p)
            if all(old.get(k) == v for k, v in new.items()):
                return
            keep = {k: old[k] for k in ("offered_at", "seen_at") if k in old and state == "wait" and old.get("videoId") == video_id}
            _write(p, dict(new, at=datetime.now().astimezone().isoformat(timespec="seconds"), **keep))
    except ST.Busy:
        ST.warn("通知沒寫進去（等鎖逾時）：%s" % text[:200])


def _offer(root, p, n, stamp):
    """鎖內重讀：還是同一則才記已附出。拿不到鎖＝不記，之後照樣再附。→ 這則還有沒有效。"""
    try:
        with ST.locked(root):
            cur = _json(p)
            if any(cur.get(k) != n.get(k) for k in ("state", "videoId", "text")):
                return False
            _write(p, dict(cur, offered_at=cur.get("offered_at") or stamp, reminded_at=stamp))
    except ST.Busy:
        pass
    return True


def notices(root=None, now=None, doc=None, mark_shown=True):
    """→ [通知文字]。wait（待開發端排程）：每天一次；failed／scheduled 各一次。
    附出只記 offered_at；「看過」由 yt_gate.mark_seen 在 Stop 記。"""
    root, now, out = Path(root or PF.aicore()), PF._now(now), []
    for p in sorted((root / "videos").glob("*/resources/*/" + str(NOTICE))):
        n = _json(p)
        last = PF._stamp(n.get("reminded_at"))
        wait = n.get("state") == "wait"
        if not n.get("text") or (last and not wait) or (wait and last and now - last < REMIND):
            continue
        text = n["text"]
        if wait:
            doc = doc if doc is not None else PF.load_ledger(root)
            e = PF.find_entry(doc, p.parents[1].name)
            res = _json(p.with_name("yt.result.json"))
            if not e or gate_of(e, root)[0] != "youtube" or res.get("videoId") != n.get("videoId"):
                continue
            text += ("\n本窗不是這部片的開發端就轉交，不要排。開發端：先查使用者對這部的原話，有喊停、暫緩或條件就先 video_slate.py hold；"
                     "沒有才挑時段（短片 yt_publish.py slots、長片 yt_publish.py schedule）"
                     "→ yt_publish.py release %s --publish-at ISO" % p.parents[1].name)
        if not mark_shown or _offer(root, p, n, now.isoformat(timespec="seconds")):
            out.append(text)
    return out


def notice_block(texts):
    return ("⟪OkFlow⟫ 過審片不用使用者再回 OK：待排程的由開發端排，排好與沒成功的告訴使用者（網址與檔名不要省略）：\n\n" + "\n\n".join(texts)) if texts else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument("slug")
    n = sub.add_parser("notices")
    for p in (g, n):
        p.add_argument("--root")
    a = ap.parse_args(argv)
    root = Path(a.root) if a.root else PF.aicore()
    if a.cmd == "notices":
        print("\n\n".join(notices(root, mark_shown=False)) or "（沒有待通知）")
        return 0
    e = PF.find_entry(PF.load_ledger(root), a.slug)
    if not e:
        print("✖ 發片帳本查無 %s" % a.slug, file=sys.stderr)
        return 3
    gate, why, obj = gate_of(e, root)
    print(json.dumps({"slug": a.slug, "gate": gate, "name": GATES.get(gate), "why": why, "file": str(obj) if obj else None}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
