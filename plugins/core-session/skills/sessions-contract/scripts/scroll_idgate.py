"""IdGate（261114 dual-hub D478.1／481）：渲染前檢查每塊「標頭指標的 item」與「標題 `## {item}｜…` 的編號」是否同一字串，
不一致 → 不畫（標「結構補件」藏起，可逆）＋總帳記 shape_gap（hub_restructure 退回來源卡開發端補件）；來源改好（兩邊一致）→ 自動放回。
兩中心都生效、不依賴 ScrollQuery。你改過未送／等答／你的動作一律不碰。任何錯誤吞掉（WorkFirst）。"""

from pathlib import Path

GAP = "編號不一致"


def head_item(e):
    """標頭指標的 item（畫面第一行 `[{acs} | {turn} | {item}]`）＝scroll_model.disp_uid 的第三段：有 item 恆取單位 item
    （OneIdLaw D478.1：中心轉寫 N1 帶子卡 Q1 來源標記時，標頭畫 N1）；無 item 才取 alias／uid 第三段。
    HeadAsDrawn：舊版取 alias 的 item（Q1），而 alias 只在子卡原文不在正本時才掛——同一轉寫塊
    在「子卡原文在→一致放回／被 CenterFirst 移出→不一致藏起」之間來回，藏起又讓子卡原文被收回、再移出（add／gone 循環）。"""
    if e.get("item"):
        return str(e["item"])
    p = str(e.get("alias") or e.get("uid") or "").split("/")
    return p[2] if len(p) > 2 and p[2] else ""


def title_item(body):
    import hub_kinds as hk
    for ln in (body or "").split("\n"):
        m = hk.HEAD_RE.match(ln.strip())
        if m:
            return m.group("id") or ""
    return ""


def same_id(h, t):
    """標頭 item 與標題編號是否同一單位：逐字相同；或完整編號寫法（標頭 `D`／`N4`＝標題 `D{輪}.{k}`／`N132.4`；FullIdLaw 261116 起中心白話六類標題一律完整編號）。"""
    if h == t:
        return True
    import re
    m = re.fullmatch(r"([A-Z])(\d+)\.(\d+)", t)
    return bool(m and h in (m.group(1), "%s%s" % (m.group(1), m.group(3))))


def mismatch(e, body):
    """→ (標頭 item, 標題 item)｜None；任一邊空（沒編號的標題）不判。"""
    h, t = head_item(e), title_item(body)
    return (h, t) if h and t and not same_id(h, t) else None


def id_out(data, center_dir, name, protect=(), record=True):
    """→ 藏起的 uid set。FormGate（261123，scroll_formgate）併入：總結／無結果 → 標該籤藏起（不補件）；不合七類格式 → 同編號不一致，
    標「結構補件」＋總帳 shape_gap（hub_restructure 退中心開發端）；來源已了結或已被中心版取代 → 標已過期（不補件）；合格 → 放回。"""
    import scroll_formgate as fg
    import scroll_query as sq
    import scroll_state as st
    hid, recs, gone, asked = set(), [], None, set(st.asked_map(data))
    for e in data.get("entries") or []:
        if e.get("group") != "plain" or not e.get("item") or e["uid"] in protect or e["uid"] in asked:   # 等答／已答待閱：你的動作優先
            continue
        mine = st.hide_tag(e) == sq.SHAPE_TAG   # 已藏的補件塊只判放回；總結／無結果與其他舊標籤藏著的不重新拉進補件（免舊帳整批退件）
        live = st.state_of(e) in ("pending", "shown") or e.get("vis_why") == fg.WHY["rewrite"]   # 本次選取 FormGate 剛判不合格（apply 已先藏）
        if not (mine or live):
            continue
        src = sq._src(e, center_dir)
        if not src or not src[2]:
            continue
        try:
            body = sq._body(e, center_dir)
            bad = mismatch(e, body)   # 舊 ShapeGate（可見性版）藏起的同標籤塊：編號一致即放回（I49 S3 移寫入閘，OnScreenStays）
            kind, why = fg.verdict(e, body, center_dir)
        except Exception:  # noqa: BLE001 — 判不出不藏
            continue
        uid = "%s/%d/%s" % src
        gaps = (["%s（標頭 %s≠標題 %s）" % (GAP, bad[0], bad[1])] if bad else []) + (why if kind == "rewrite" else [])
        closed = False
        if kind == "drop":   # 總結／無結果：不顯示、不補件（曾標結構補件的清掉缺口）
            recs += [{"uid": uid, "shape_gap": []}] if st.hide_tag(e) == sq.SHAPE_TAG else []
            tag = why[0]
        elif gaps:
            gone = _gone(data, center_dir) if gone is None else gone
            closed = e["uid"] in gone or sq.status(e, center_dir) in sq.EXIT   # 已了結／已被中心版取代：不必補件，標已過期
            recs += [] if closed or not live else [{"uid": uid, "shape_gap": gaps}]
            tag = sq.SHAPE_TAG
        if kind == "drop" or (gaps and not closed):
            if st.hide_tag(e) != tag:
                st.hide(e, tag)
            e["rendered"] = False
            hid.add(e["uid"])
        elif gaps or mine:
            recs += [{"uid": uid, "shape_gap": []}] if mine else []
            try:   # ReleaseFactCheck（work 中心急件 495）：放回前先看來源事實；已裁／已完成／已取代（含補件已回）→ 改標已了結，不放回
                closed = closed or sq.status(e, center_dir) in sq.EXIT
            except Exception:  # noqa: BLE001 — 判不出照放回
                closed = False
            if closed:
                st.expire(e, "closed:已取代" if gaps else "closed:補件期間來源已了結")
                e["rendered"] = False
                hid.add(e["uid"])
                continue
            e["rendered"] = False
            st.unhide(e)
    if record and recs:
        try:
            import hub_ledgers as hl
            c = hl.ctx_center(center_dir)
            if c is not None:
                hl.record(c, recs, node="select.idgate")
        except Exception:  # noqa: BLE001 — 帳寫不進不擋排版
            pass
    return hid


def _gone(data, center_dir):
    """已被中心 hub plain 改寫取代的子卡原塊（scroll_select._replaced）；判不出 → 空。"""
    try:
        return __import__("scroll_select")._replaced(data, center_dir, Path(center_dir).name)
    except Exception:  # noqa: BLE001
        return set()
