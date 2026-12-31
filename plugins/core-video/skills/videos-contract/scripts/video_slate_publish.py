#!/usr/bin/env python3
r"""video_slate_publish.py — PublishStampLaw（一片可發多平台、一天可發多部 → 發片記錄要到時間戳）。

$$link=\{platform,\;at\!:\!\text{ISO 8601 含時區，至少到分鐘},\;url\};\;\text{同一片多平台}\to\text{各自一筆（鍵＝platform+url）}；\;\text{舊資料只有 date}\to\text{相容讀取（視為當日 00:00，不改寫）}$$

帳本 `published`＝{platform, date（首筆的日期，給舊讀者）, at（首筆時間戳）, url, links[]}；主檔 `published:[{platform, at, url}]`。
純函式，無 IO；video_slate.py 的 publish／check 呼叫。
例外：`unlink`（RetiredLinkLaw 261127 i324）經 video_slate 的 mutate 寫帳本＋主檔；CLI `video_slate_publish.py unlink VIDEO --url URL [--root R]`（yt_publish 刪舊版後自動呼叫）。
"""
import re
from datetime import datetime, timedelta, timezone

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def now_stamp(now=None):
    """現在時間（本機時區），到秒：2026-11-23T14:05:09+08:00。"""
    d = now or datetime.now().astimezone()
    return d.replace(microsecond=0).isoformat()


def normalize(value, now=None):
    """使用者給的時間 → ISO 8601 含時區。None→現在；`YYYY-MM-DD`→當日 00:00（本機時區，標舊式補齊）；
    `YYYY-MM-DDTHH:MM`（無時區）→補本機時區；已含時區→原樣（標準化）。無法解析 → ValueError。"""
    if not value:
        return now_stamp(now)
    v = str(value).strip().replace(" ", "T", 1) if re.match(r"^\d{4}-\d{2}-\d{2} \d", str(value).strip()) else str(value).strip()
    tz = (now or datetime.now().astimezone()).tzinfo
    if DATE_RE.match(v):
        d = datetime.strptime(v, "%Y-%m-%d").replace(tzinfo=tz)
    elif ISO_RE.match(v):
        v2 = v.replace("Z", "+00:00")
        if re.search(r"[+-]\d{4}$", v2):
            v2 = v2[:-2] + ":" + v2[-2:]
        d = datetime.fromisoformat(v2)
    elif re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$", v):
        d = datetime.fromisoformat(v).replace(tzinfo=tz)
    else:
        raise ValueError("時間格式須為 ISO 8601（例 2026-11-23T14:05+08:00）：%r" % value)
    return d.replace(microsecond=0).isoformat()


def stamp_of(link):
    """link（新 at／舊 date）→ 可排序的 aware datetime（舊式只有 date＝當日 00:00 本機時區）；查無 → None。"""
    if not isinstance(link, dict):
        return None
    v = link.get("at") or link.get("date")
    if not v:
        return None
    try:
        return datetime.fromisoformat(normalize(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def date_of(link):
    """舊讀者用：link → YYYY-MM-DD（取 at 的本地日期字串前 10 碼，或舊 date）。"""
    v = (link or {}).get("at") or (link or {}).get("date") or ""
    return str(v)[:10] or None


def make_link(platform, url, at=None, now=None):
    return {"platform": platform, "at": normalize(at, now), "url": url}


def link_from_args(a):
    """argparse（--at／--date／--platform／--url）→ link；時間格式錯 → 印錯誤回 None。"""
    try:
        return make_link(a.platform, a.url, getattr(a, "at", None) or getattr(a, "date", None))
    except ValueError as ex:
        import sys
        print("✖ %s" % ex, file=sys.stderr)
        return None


def append_link(links, link):
    """同 (platform,url) 不重複；其他（含同片另一平台、同平台另一網址）一律新增。回新串列（依時間排序，舊式 date 件排前）。"""
    out = [x for x in (links or []) if isinstance(x, dict)]
    if not any((x.get("platform"), x.get("url")) == (link.get("platform"), link.get("url")) for x in out):
        out.append(link)
    out.sort(key=lambda x: (stamp_of(x) or datetime.min.replace(tzinfo=timezone.utc)))
    return out


def aired(entry, link, PF):
    links = append_link(((entry or {}).get("published") or {}).get("links"), link)
    return PF.first_stamp({"published": {"links": links}}) <= PF._now()


def ledger_published(pub, links):
    """帳本 published 欄：links 為正本；date／at／platform／url 取最早一筆鏡像（舊讀者相容）。"""
    pub = dict(pub or {})
    pub["links"] = links
    if links:
        f = links[0]
        pub["at"] = f.get("at") or pub.get("at")
        pub["date"] = date_of(f) or pub.get("date")
        pub["platform"] = pub.get("platform") or f.get("platform")
        pub["url"] = pub.get("url") or f.get("url")
    return pub


def check_links(fm_links, ledger_links):
    """一致性警告串列：缺時間戳／舊式只有 date／主檔↔帳本 (platform,url,at) 不符。"""
    w = []
    for lab, ls in (("主檔", fm_links), ("帳本", ledger_links)):
        for x in ls or []:
            if not isinstance(x, dict):
                continue
            if not x.get("at"):
                w.append("%s published 缺時間戳 at（舊式只有 date，`publish --at` 補齊）：%s" % (lab, x.get("url")))
            elif not ISO_RE.match(str(x["at"])):
                w.append("%s published.at 非 ISO 8601 含時區：%s" % (lab, x["at"]))
    key = lambda ls: {(x.get("platform"), x.get("url"), x.get("at") or x.get("date")) for x in ls or [] if isinstance(x, dict)}
    a, b = key(fm_links), key(ledger_links)
    if (a or b) and a != b:
        w.append("主檔 published 與帳本 published.links 不一致（platform／url／時間戳；`publish` 重跑）")
    return w


def drop_url(ls, url):
    return [x for x in (ls or []) if not (isinstance(x, dict) and x.get("url") == url) and x != url]


def unlink(video, url, root=None, persona=None):
    """RetiredLinkLaw（261127 i324）：舊版 videoId 已刪 → 帳本 published.links／url 鏡像與主檔 published／publish_urls 移除該網址；冪等。回 changed。"""
    import video_slate as V
    ctx = V.S.Ctx(root=root, persona=persona or V.PERSONA, by=V.BY)

    def fn(doc):
        e = V._slate_of(doc, video)
        pub = dict(e.get("published") or {})
        links = drop_url(pub.get("links"), url)
        if links == (pub.get("links") or []) and pub.get("url") != url:
            return {"changed": False}
        if pub.get("url") == url:
            pub["url"] = None
        new = {k: v for k, v in e.items() if k not in ("since", "updated")}
        new.update(published=ledger_published(pub, links), since=e.get("since"))
        V._put(doc, new)
        return {"changed": True}

    has = V._slate_of(V.read_doc(ctx), video) is not None
    md = V.TT.main_md(video, ctx.root)

    def fields(fm):
        for k in ("published", "publish_urls"):
            if fm.get(k):
                yield k, drop_url(fm[k], url), "title"

    with V.TT.stage_fm(md, fields):
        info = V.mutate(ctx, fn, {"op": "unlink", "video": video, "url": url}) if has else {"changed": False}
    return bool(info.get("changed")), has, md


if __name__ == "__main__":
    import argparse
    import sys
    ap = argparse.ArgumentParser(description="video_slate_publish unlink：移除已刪舊版連結（RetiredLinkLaw）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("unlink")
    u.add_argument("video")
    u.add_argument("--url", required=True)
    u.add_argument("--root")
    u.add_argument("--persona")
    a = ap.parse_args()
    try:
        changed, has, md = unlink(a.video, a.url, a.root, a.persona)
    except (ValueError, OSError, RuntimeError) as exc:
        ap.error(str(exc))
    print("✔ %s 移除舊連結 %s｜帳本%s｜主檔%s" % (a.video, a.url, "已改" if changed else "無變動", "已同步" if md else "缺"))
    sys.exit(0 if (has or md) else 3)


def reschedule(a, V, ctx):
    """UserRescheduleLaw：`publish --reason user-reschedule --by {turn}`＝同一支已上傳片只改公開時間、不換片。
    同 (platform,url) 連結的 at 換成新時間；不套重渲預估／NoPostpone；誤轉已發布（publishAt 實際未到）者改回 scheduled；已公開片照擋（78）。"""
    import sys
    PF, C, TT = V.PF, V.C, V.TT
    link = link_from_args(a)
    if not link:
        return 4
    md, has = TT.main_md(a.video, ctx.root), V._slate_of(V.read_doc(ctx), a.video) is not None
    if not str(getattr(a, "by", "") or "").strip():
        print("✖ --reason user-reschedule 須帶 --by {使用者原話 turn}（只有使用者明令才可改期）", file=sys.stderr)
        return 2
    if not has:
        print("✖ 帳本無 %s：改期只適用已入帳排程片" % a.video, file=sys.stderr)
        return 3
    key = (link["platform"], link["url"])

    def fn(doc):
        e = V._slate_of(doc, a.video)
        same = lambda x: x.get("url") == key[1] and x.get("platform") in (key[0], None)  # noqa: E731  舊式條目無 platform 欄
        links = [dict(x) for x in PF._links(e)]   # 舊式只有 published.{date,url} 也算一條連結
        if not any(same(x) for x in links):
            raise C.LedgerError(4, "改期只換同一連結的時間：帳本無 %s %s（換片／新連結走一般 publish，受 DeadlineLaw 管）" % key)
        why = PF.reschedule_block(e, PF.yt_result(a.video, ctx.root), link.get("at"))
        if why:
            raise C.LedgerError(PF.FROZEN_EXIT, PF.message(a.video, "改期（user-reschedule）", why).lstrip("✖ "))
        old = next(x.get("at") or x.get("date") for x in links if same(x))
        links = append_link([x for x in links if not same(x)], dict(link))
        new = {k: v for k, v in e.items() if k not in ("updated",)}
        pub = ledger_published(new.get("published"), links)
        pub["at"], pub["date"] = links[0].get("at"), date_of(links[0])   # 鏡像欄跟著新時間（ledger_published 不覆蓋舊值以外的欄）
        new["published"] = pub
        cur = (e.get("stage"), e.get("status"))
        if "published" in cur:   # publish-due 依舊時間誤轉已發布 → 改回可發布（AirStateLaw 同口徑）
            new["stage"], new["status"] = "scheduled", "approved"
        else:
            new["stage"] = "scheduled"
        pub["reschedules"] = list(pub.get("reschedules") or []) + [   # 出處留在 published（自由物件欄；slate 條目 schema 不收新欄）
            {"from": old, "to": link.get("at"), "by": a.by, "at": PF._now().isoformat(timespec="seconds")}]
        V._put(doc, new)
        return {"slate": e["id"], "from": old, "to": link.get("at"), "stage": "%s/%s → %s/%s" % (cur + (new["stage"], new.get("status")))}

    def fields(fm):
        ls = [x for x in (fm.get("published") or []) if isinstance(x, dict) and (x.get("platform"), x.get("url")) != key]
        yield "published", append_link(ls, dict(link)), "title_en"

    with TT.stage_fm(md, fields):
        info = V.mutate(ctx, fn, {"op": "publish-reschedule", "video": a.video, "url": a.url, "by": a.by})   # LedgerError（78 已公開／4 無此連結）由 main 統一轉 exit
    info.update(video=a.video, link=link, main=str(md) if md else None, ledger=True, aired=False)
    V.emit(a, info, "✔ 改期 %s：%s → %s（by %s；只改時間、不換片）" % (a.video, info.get("from"), info.get("to"), a.by))
    if info.get("changed"):
        V.LC.drive_reconcile("publish→reschedule")
    return 0
