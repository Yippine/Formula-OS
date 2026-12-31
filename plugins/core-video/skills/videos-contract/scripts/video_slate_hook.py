"""video_slate_hook.py — 開頭鉤子回饋（261126 開頭鉤子調研 C2／C4；純函式，寫手仍是 video_slate.py）。

選題檢查 C2：標題承諾須能在前 30 秒兌現（SKILL 選題清單＋video-audit HookGate H3 機械擋）。
發布後 Intro 值回寫 C4：YouTube 後台「前 30 秒看完比例」寫進 slate `published.intro`（published 是開放物件，免改型別檔）：
  {pct（0–100）, window_s（30）, at（量測日）, hook_type（教學：成品／反差／痛點／問題／事實；故事：衝突）, median_pct（頻道中位數，可空）}
A10：pct 比頻道中位數低 INTRO_GAP_PTS（起始值 10 個百分點，無出處，待自家資料校準）→ 標記「需檢討開頭」。
Intro 回寫是資料不是改片：已公開（凍結）片也可寫，不走 freeze_guard、不觸發重渲。
"""
from video_slate_core import C, items, now, _put

INTRO_GAP_PTS = 10   # 起始值，待自家 A/B 校準
INTRO_STAGES = ("scheduled", "published")


def _slate(doc, target):
    v = next((x for x in items(doc, "slate") if target in (x.get("id"), x.get("video"), "V-" + target)), None)
    if v is None:
        raise C.LedgerError(C.EXIT_MISSING, "slate 查無：%s" % target)
    return v


def flag(intro):
    """低於頻道中位數 INTRO_GAP_PTS 以上 → 需檢討開頭；缺中位數 → None（只記錄不判）。"""
    m = intro.get("median_pct")
    return None if m is None else float(intro["pct"]) <= float(m) - INTRO_GAP_PTS


def set_intro(doc, target, pct, hook_type=None, median_pct=None, window_s=30, at=None):
    """寫 published.intro；pct 須 0–100；片須已排程或已發布（沒上 YouTube 沒有後台數字）。"""
    if not 0 <= float(pct) <= 100:
        raise C.LedgerError(C.EXIT_ARGS, "Intro 值須為 0–100 的百分比")
    if median_pct is not None and not 0 <= float(median_pct) <= 100:
        raise C.LedgerError(C.EXIT_ARGS, "頻道中位數須為 0–100 的百分比")
    v = _slate(doc, target)
    if v.get("stage") not in INTRO_STAGES:
        raise C.LedgerError(C.EXIT_ARGS, "%s 階段 %s：Intro 值只寫排程／已發布片" % (v["id"], v.get("stage")))
    intro = {"pct": float(pct), "window_s": int(window_s), "at": at or now()[:10]}
    if hook_type:
        intro["hook_type"] = hook_type[:20]
    if median_pct is not None:
        intro["median_pct"] = float(median_pct)
    pub = dict(v.get("published") or {})
    if pub.get("intro") == intro:
        return {"id": v["id"], "intro": intro, "flag": flag(intro)}
    pub["intro"] = intro
    new = {k: x for k, x in v.items() if k not in ("since", "updated")}
    new["published"], new["since"] = pub, v.get("since")
    _put(doc, new)
    return {"id": v["id"], "intro": intro, "flag": flag(intro)}


def rows(doc):
    out = []
    for v in items(doc, "slate"):
        i = v["published"].get("intro") if isinstance(v.get("published"), dict) else None
        if i:
            out.append({"id": v["id"], "video": v.get("video"), **i, "flag": flag(i)})
    return out


def check_warns(doc):
    """check 用：Intro 低於中位數的片列「需檢討開頭」（只警告，已公開片不重渲，教訓回選題與寫稿）。"""
    return ["%s: Intro %g%% 低於頻道中位數 %g%% 達 %d 點 → 需檢討開頭（只回寫選題與寫稿規則，已公開片不重渲）" % (
        r["id"], r["pct"], r["median_pct"], INTRO_GAP_PTS) for r in rows(doc) if r["flag"]]


def register(sub, common):
    p = common(sub.add_parser("intro"))
    p.add_argument("target", nargs="?", help="V-x｜製作 slug｜list（省略＝list）")
    p.add_argument("--pct", type=float, help="YouTube 後台 Intro 值（前 30 秒看完比例，0–100）")
    p.add_argument("--type", dest="hook_type", help="鉤子類型（成品／反差／痛點／問題／事實／衝突）")
    p.add_argument("--median", type=float, help="頻道中位數 Intro（百分比，供 A10 比較）")


def cmd_intro(a, VS):
    """C4：發布後 Intro 值回寫；無 --pct＝列出已回寫的片（含需檢討開頭旗標）。"""
    ctx = VS.ctx_of(a)
    if a.pct is None:
        rs = rows(VS.read_doc(ctx))
        VS.emit(a, {"rows": rs}, "\n".join("%s %s Intro %g%%%s%s" % ("⚠" if r["flag"] else "✔", r["id"], r["pct"],
                                                                "｜%s" % r["hook_type"] if r.get("hook_type") else "",
                                                                "｜中位數 %g%%" % r["median_pct"] if r.get("median_pct") is not None else "")
                                           for r in rs) or "（尚無 Intro 回寫）")
        return 0
    if not a.target or a.target == "list":
        raise C.LedgerError(C.EXIT_ARGS, "intro --pct 須指定片（V-x｜slug）")
    info = VS.mutate(ctx, lambda doc: set_intro(doc, a.target, a.pct, a.hook_type, a.median),
                     {"op": "intro", "target": a.target, "pct": a.pct})
    VS.emit(a, info, "✔ %s Intro %g%%%s" % (info["id"], a.pct, "｜需檢討開頭" if info["flag"] else ""))
    return 0
