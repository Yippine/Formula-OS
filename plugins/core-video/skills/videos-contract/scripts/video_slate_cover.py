"""video_slate_cover.py — CoverCheckLaw（i489）：每部片「封面掛了沒／標題看過沒／說明欄看過沒」（寫手仍是 video_slate.py）。

slate.cover_check＝{cover|title|desc: {by（誰）, at（何時）}}；缺欄／缺項＝未確認，改回未確認＝移除該項。
這是使用者（或代看者）親眼確認；程式自動換封面的結果是另一件事，只在影片帳本頁並列顯示、不寫入本欄：由 program_thumb 讀該片
publish/*result*.json 的 thumb（寫手＝video-publish yt_shorts 的 finish_thumb／note_thumb）。
確認紀錄是資料不是改片：已公開（凍結）片也可寫，不走 freeze_guard、不觸發重渲、不動 Drive。
"""
import json
import re
from pathlib import Path

from video_slate_core import C, items, now, _put

FIELD = "cover_check"
ITEMS = (("cover", "封面掛上"), ("title", "標題看過"), ("desc", "說明欄看過"))
RECENT_DAYS = 14   # 已公開片只追近 14 天（含第 14 天）


def checks(entry):
    """→ {項: {by, at}}；舊帳本無欄位＝{}。"""
    c = (entry or {}).get(FIELD)
    return c if isinstance(c, dict) else {}


def done(chk):
    return all(chk.get(k) for k, _ in ITEMS)


def _read(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def program_thumb(vd, links=()):
    """程式最近一次換封面的結果（ok｜失敗代碼｜None＝無紀錄）。只認現行影片：yt.result.json 的 videoId ≻ 帳本連結；
    兩者都沒有（剛上傳、還沒登記）→ 取上傳時間最新的那支。publish/archive/ 的舊檔不看。"""
    if not vd:
        return None
    pub = Path(vd) / "publish"
    recs = [r for r in map(_read, sorted(pub.glob("*result*.json"))) if r.get("videoId")]
    cur = {_read(pub / "yt.result.json").get("videoId")} - {None, ""} or \
        {m.group(1) for m in (re.search(r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]+)", str(x.get("url") or "")) for x in links) if m}
    if not cur and recs:
        cur = {max(recs, key=lambda r: str(r.get("uploadedAt") or ""))["videoId"]}
    hit = [r for r in recs if r["videoId"] in cur and r.get("thumb")]
    return max(hit, key=lambda r: str(r.get("thumbAt") or ""))["thumb"] if hit else None


def _slate(doc, target):
    v = next((x for x in items(doc, "slate") if target in (x.get("id"), x.get("video"), "V-" + target)), None)
    if v is None:
        raise C.LedgerError(C.EXIT_MISSING, "slate 查無：%s" % target)
    return v


def set_checks(doc, targets, keys, by=None, at=None, undo=False):
    """設定或改回未確認；任一片查無 → 整批不寫。同一人重設且沒指定時間 → 保留原時間。"""
    if not keys:
        raise C.LedgerError(C.EXIT_ARGS, "須指定項目：--cover／--title／--desc／--all")
    by = (by or "").strip()[:40]
    if not undo and not by:
        raise C.LedgerError(C.EXIT_ARGS, "確認須帶 --by（誰看的）")
    out = []
    for v in [_slate(doc, t) for t in targets]:
        chk = dict(checks(v))
        for k in keys:
            if undo:
                chk.pop(k, None)
            elif at or (chk.get(k) or {}).get("by") != by:
                chk[k] = {"by": by, "at": at or now()}
        new = {k: x for k, x in v.items() if k not in ("since", "updated", FIELD)}
        new["since"] = v.get("since")
        if chk:
            new[FIELD] = chk
        _put(doc, new)
        out.append({"id": v["id"], "video": v.get("video"), FIELD: chk})
    return {"rows": out}


def line(row):
    chk = row[FIELD]
    return "%s %s｜%s" % ("✔" if done(chk) else "⚠", row.get("video") or row["id"], "｜".join(
        "%s：%s %s" % (zh, chk[k]["by"], chk[k]["at"]) if chk.get(k) else "%s：未確認" % zh for k, zh in ITEMS))


def register(sub, common):
    p = common(sub.add_parser("cover"))
    p.add_argument("targets", nargs="*", help="V-x｜製作 slug（可多個）")
    for k, zh in ITEMS:
        p.add_argument("--" + k, action="store_true", help=zh)
    p.add_argument("--all", action="store_true", help="三項一起")
    p.add_argument("--undo", action="store_true", help="改回未確認")
    p.add_argument("--by", help="誰確認的")
    p.add_argument("--at", help="何時確認（ISO 8601；省略＝現在）")


def cmd_cover(a, VS):
    """`cover 片… --cover|--title|--desc|--all --by 誰 [--undo]`；不帶項目＝查詢指定片。"""
    ctx = VS.ctx_of(a)
    keys = [k for k, _ in ITEMS if a.all or getattr(a, k)]
    if not a.targets:
        raise C.LedgerError(C.EXIT_ARGS, "cover 須指定片（V-x｜slug）；還沒掛好的清單看影片帳本頁（board）")
    if not (keys or a.undo or a.by or a.at):
        doc = VS.read_doc(ctx)
        rs = [{"id": v["id"], "video": v.get("video"), FIELD: checks(v)} for v in (_slate(doc, t) for t in a.targets)]
        VS.emit(a, {"rows": rs}, "\n".join(map(line, rs)))
        return 0
    if a.at and VS.PF._stamp(a.at) is None:
        raise C.LedgerError(C.EXIT_ARGS, "--at 須為 ISO 8601：%s" % a.at)
    if not VS.type_has_field(ctx, FIELD):
        raise C.LedgerError(C.EXIT_INVALID, "發片帳本型別 video-slate 尚未宣告 %s 欄（fields.properties 加 type: object）" % FIELD)
    info = VS.mutate(ctx, lambda doc: set_checks(doc, a.targets, keys, a.by, a.at, a.undo),
                     {"op": "cover", "targets": a.targets, "items": keys, "undo": a.undo, "by": a.by})
    VS.emit(a, info, "\n".join(map(line, info["rows"])) + ("" if info["changed"] else "（無變更）"))
    return 0
