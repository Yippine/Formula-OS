#!/usr/bin/env python3
"""video_slate_board.py — `video_slate.py board`：發片帳本 → 給使用者看的一頁（VideoBoardLaw）。

頁面＝{AI Core 根}/videos/VIDEO-LEDGER.md（同部落格帳本 BLOG-LEDGER.md 慣例：由帳本產生、手改會被蓋掉）。本檔只讀不記狀態：
  審核／發布狀態＝發片帳本；影片稿勾審＝審稿包（review_pack_gate）；樣片核可＝design/sample-verdict.json（sample_verdict.check）；
  樣片雲端連結＝上傳帳本 drive-folders.ledger.json 的 samples；該片雲端資料夾＝同帳本 review_folders（沒有就寫缺，不拿檔案網址頂替）；文章對應＝部落格帳本 articles[].video（只存影片 id V-…）。
一部片只出現在一區：待審正片 ≻ 待審樣片 ≻ 待修改 ≻ 待審影片稿；待修改＝輪到開發端改（使用者退回，或渲染失敗待補做；列出意見與進度，免得送出後看不到）；其餘不輪到使用者的只給件數。
檔案連結一律寫 `/.ai-core/…`（從 repo 根起算，編輯器點得開、複製出來就是完整路徑）。
更新時機：帳本寫入（video_slate.mutate）、樣片裁定（sample_verdict.py）、lifecycle --sync-wip --apply（對話期間約每 10 分鐘，
順帶接住新樣片、交審、排程到點）。內容沒變不改檔；失敗只警告、不擋寫帳；env VIDEO_SLATE_NO_BOARD=1 關閉。
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import publish_freeze as PF  # noqa: E402
import video_channels as VC  # noqa: E402
import video_slate_cover as CV  # noqa: E402
import video_slate_order as O  # noqa: E402  下一部唯一查法
import video_slate_status as LS  # noqa: E402
from review_notes import PENDING, stage_of  # noqa: E402  意見未關閉的狀態與階段以意見帳為準（verified／wontfix＝已關閉）

NAME = "VIDEO-LEDGER.md"
RECENT = 10
QUOTE = 60
OFF = ("published", "dropped", "on_hold")
STAMP_RE = re.compile(r"內容最後變動 [\d: -]+")
CH_ZH = dict(VC.ZH, **{VC.EXPERIMENT: VC.EXPERIMENT_ZH})


def page_path(root):
    return Path(root) / "videos" / NAME


# ── 讀來源 ────────────────────────────────────────────────────────────────────────────

def _json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _yaml(p):
    import yaml_fast
    try:
        return yaml_fast.load_file(p) or {}
    except Exception:  # noqa: BLE001 — 沒有部落格帳本＝沒有文章片
        return {}


def _sample_mod():
    d = str(HERE.parents[1] / "video-create" / "scripts")
    if d not in sys.path:
        sys.path.append(d)
    import sample_verdict
    return sample_verdict


def _mtime(p):
    return datetime.fromtimestamp(Path(p).stat().st_mtime).astimezone()


def _dir_of(root, slug):
    return next(iter(sorted((Path(root) / "videos").glob("*/resources/%s" % slug))), None) if slug else None


def _film_file(vd):
    """製作目錄內最新的正式成片（不含 .part）；無 → None。"""
    fs = [p for p in list(vd.glob("out/*.mp4")) + list(vd.glob("v*/out/*.mp4")) if not p.name.endswith(".part.mp4")] if vd else []
    return max(fs, key=lambda p: p.stat().st_mtime) if fs else None


def _short_sample_state(SV, user_root, film):
    """短片樣片要不要列待審 → 同 sample_verdict.check 的形狀。任一版有成片、帳本已裁定 → 不列；退回後沒重出 → 不列。"""
    root, vd = SV.resolve(film)
    e = PF.find_entry(PF.load_ledger(user_root), root.name) or {}
    status = LS.current(e)[0]
    drive = e.get("drive") or {}
    v, p = SV.read_verdict(root, vd)
    verdict = (v or {}).get("verdict")
    if (SV.has_film(root) or (drive.get("file_id") and str(drive.get("path")).endswith(".mp4"))
            or status in ("approved", "published", "dropped", "on_hold") or verdict in SV.PASS_STATES):
        return {"ok": True}
    rejected = []
    for path in [root / SV.REL, *root.glob(f"v*/{SV.REL}")]:
        record = _json(path) or {}
        if record.get("verdict") == "rejected" and (at := PF._stamp(record.get("at"))):
            rejected.append((at, path))
    if rejected:   # 退回事實跨版本保留；刪除被退版本也不會讓舊樣片重新列回待審
        return {"ok": False, "state": "rejected", "verdict_file": str(max(rejected)[1])}
    if verdict == "rejected":   # 舊裁定缺時間時仍照既有方式顯示
        return {"ok": False, "state": "rejected", "verdict_file": str(p)}
    return {"ok": status == "changes_requested"}   # 沒有退回紀錄的待修改＝等 AI


def sample_outputs(manifests):
    """依樣片檔出檔時間供看板和退回指令選同一版。"""
    for man in sorted(manifests):
        sd, m = man.parents[1], _json(man)
        mp4 = sd / str(m.get("out") or "")
        if mp4.is_file():
            yield sd, {"file": mp4, "at": _mtime(mp4), "secs": (m.get("spec") or {}).get("dur_s")}


def _pending_sample(out, slug, row, st):
    if st["ok"]:
        return
    redo = st.get("state") == "rejected"
    if redo:
        ruled = PF._stamp((_json(st["verdict_file"]) or {}).get("at"))
        if ruled and row["at"] <= ruled:   # 否決後還沒重出＝輪到 AI
            return
    if slug not in out or out[slug]["at"] < row["at"]:
        out[slug] = dict(row, redo=redo)


def pending_samples(root):
    """→ {slug: {file, at, secs, redo}}：有樣片檔、樣片閘判定還沒核可（或否決後已重出）者。"""
    SV, out, shorts = _sample_mod(), {}, {}
    base = Path(root) / "videos"
    mans = list(base.glob("*/resources/*/work/sample.manifest.json")) + list(base.glob("*/resources/*/v*/work/sample.manifest.json"))
    for sd, row in sample_outputs(mans):
        film = SV.film_dir(sd)[0]
        slug, st = SV.resolve(film)[0].name, SV.check(film)
        if st.get("exempt") == "short":   # 先選最新版，再判定短片是否待審
            if slug not in shorts or shorts[slug][1]["at"] < row["at"]:
                shorts[slug] = film, row
        else:
            _pending_sample(out, slug, row, st)
    for slug, (film, row) in shorts.items():
        _pending_sample(out, slug, row, _short_sample_state(SV, root, film))
    return out


def pending_scripts(doc, root):
    """已過交審閘而未勾的審稿包（同 `review --paths`）→ {slate id: row}。"""
    import video_slate_review_paths as RP
    return {r["slate"]: r for r in RP.rows(doc, 0, root=Path(root) / "videos")}


# ── 歸區 ──────────────────────────────────────────────────────────────────────────────

def _air_row(b, x, row, st, vd, now):
    """發布進度與不列的片（已公開／已排程／可發布／暫緩／捨棄）→ True＝已處理。"""
    res = _json(vd / "publish" / "yt.result.json") if vd else {}
    air, links = PF.state(x, res, now)[0], PF._links(x)
    row = dict(row, checks=CV.checks(x), thumb=CV.program_thumb(vd, links))
    if air == PF.FROZEN or st == "published":
        lk = [y for y in links if y.get("at") or y.get("date")]
        first = min(lk, key=lambda y: PF._stamp(y.get("at") or y["date"]) or now) if lk else {}
        b["published"].append(dict(row, at=PF._stamp(first.get("at") or first.get("date")), url=first.get("url")))
    elif st in OFF:
        pass
    elif air == PF.SCHEDULED or (x.get("publish_on") and st == "approved"):
        ts = [PF._stamp(y.get("at") or y.get("date")) for y in links] + [PF._stamp(res.get("publishAt")), PF._stamp(x.get("publish_on"))]
        b["scheduled"].append(dict(row, at=min((s for s in ts if s), default=None)))
    elif st == "approved" and res.get("videoId") and res.get("privacy") == "unlisted" and not x.get("publish_hold"):
        b["youtube"].append(dict(row, url="https://youtu.be/%s" % res["videoId"]))
    elif st == "approved":
        b["ready"].append(dict(row, hold=x.get("publish_hold")))
    else:
        return False
    return True


def folder_link(root, fid):
    """影片 file_id → 該片專屬雲端資料夾（內含影片與封面）的 (標籤, 連結目標)；查不到 → 明講缺（目標 None）。"""
    drive = _json(Path(root) / "personas" / "fos" / "ledgers" / "drive-folders.ledger.json")
    did = (drive.get("review_folders") or {}).get(fid) if fid else None
    return ("雲端資料夾", "gdrive-folder:" + did) if did else ("雲端資料夾：缺（這部還沒有專屬資料夾）", None)


def _film_row(row, x, vd, root):
    dr, f = x.get("drive") or {}, _film_file(vd)
    links = ([("雲端正片檔", "gdrive:" + dr["file_id"])] if dr.get("file_id") else []) + ([("本機正片", f)] if f else [])
    row["links"] = [folder_link(root, dr.get("file_id"))] + links if links else []
    row["at"] = PF._stamp(dr.get("verified")) or (_mtime(f) if f else None)
    return bool(links)


def _todo(vd):
    """現在輪到開發端改的審片意見：未關閉、且不是發布階段備註（stage=publish 在審片階段只提示、不擋，同 review_notes gate）。"""
    return [n for n in (_json(vd / "review-notes.json").get("items") or []) if n.get("status") in PENDING and stage_of(n) != "publish"] if vd else []


def _fix_row(row, vd):
    """待修改：意見帳 review-notes.json 內最近一批未關閉的意見 → 摘要與進度（較早批次還沒改的只給條數）；沒有意見帳 → 照實寫。"""
    items = _todo(vd)
    last = max((str(n.get("at") or "") for n in items), default="")
    batch = [n for n in items if str(n.get("at") or "") == last]
    row["quotes"] = [q if q.startswith(tc) else "%s %s" % (tc, q) for q, tc in ((str(n.get("quote") or "").strip(), str(n.get("tc") or "")) for n in batch)]
    row["fixed"], row["total"] = sum(n.get("status") == "fixed" for n in batch), len(batch)
    row["older"] = sum(n.get("status") == "open" for n in items if str(n.get("at") or "") != last)
    row["at"] = PF._stamp("20%s-%s-%s" % (last[:2], last[2:4], last[4:6])) if re.fullmatch(r"\d{6}", last) else None


def _noted_after(vd, at):
    """樣片出檔之後使用者才提的意見（未關閉）→ True＝這版樣片已看過，輪到開發端。"""
    ts = [PF._stamp(h.get("at")) for n in _todo(vd) for h in n.get("history") or []
          if h.get("to") == "open" and "stage" not in h]   # 帶 stage 的歷程＝defer 改階段，不是使用者提意見
    return any(t and t >= at for t in ts)


def _script_row(row, r, art, st, root):
    if r:
        charts = [d["zh"] or d["en"] for d in r["diagrams"] if d["zh"] or d["en"]]
        stamp = Path(r["pack"]) / "submit-stamp.json"
        row.update(links=[("影片稿", r["files"]["script.md"])] + [("圖 %d" % i, c) for i, c in enumerate(charts, 1)], charts=len(charts),
                   at=_mtime(stamp if stamp.is_file() else r["files"]["script.md"]))
        return True
    if st == "plan_review" and (art or {}).get("script"):   # 文章片：稿在部落格帳本，沒有審稿包
        f = _expand(art["script"], root)
        if f.is_file():
            row.update(links=[("影片稿", f)], charts=0, at=_mtime(f))
            return True
    return False


def collect(doc, root, now=None):
    now, root = PF._now(now), Path(root)
    channels, bad_prefs = VC.publish_channels_or_warn(root)      # 設定寫壞：看板照出，只警告（排程端照樣擋）
    tops = {t["id"]: t for t in doc.get("items") or [] if t.get("section") == "topics"}
    slate = [x for x in doc.get("items") or [] if x.get("section") == "slate"]
    drive = _json(root / "personas" / "fos" / "ledgers" / "drive-folders.ledger.json")
    uploaded = dict(drive.get("uploaded") or {}, **(drive.get("samples") or {}))   # samples＝drive-upload 自動上傳的樣片
    blog = {a["video"]: a for a in _yaml(root / "personas" / "ray" / "ledgers" / "blog-article.yaml").get("items") or [] if a.get("video")}
    b = {k: [] for k in ("script", "sample", "film", "youtube", "fix", "ready", "scheduled", "published", "lost")}
    b["wait"] = {}
    b["next"] = []
    lanes = sorted({O.lane(x, tops) for x in slate if x.get("release_seq") and not O.is_short(x)} - {None})
    for ch, g in lanes:
        r = next((r for r in O.line(doc.get("items") or [], ch, g, now, channels) if r["next"]), None)
        if r:
            b["next"].append({"channel": ch, "genre": g, "n": r["n"], "title": _title(r["entry"], tops, root),
                              "state": r["state"], "stuck": O.stuck(r["entry"]),
                              **({"blocked": r["blocked"]} if r.get("blocked") else {})})
    try:
        samples = pending_samples(root)
    except ImportError:
        samples = {}
        b["warn"] = "讀不到樣片閘（video-create 未安裝），待審樣片未列"
    if bad_prefs:
        b["warn"] = "；".join(filter(None, [b.get("warn"), bad_prefs]))
    scripts = pending_scripts(doc, root)

    def cloud(p):
        u = uploaded.get(str(p)) or {}
        at = PF._stamp(u.get("at"))
        if at and Path(p).is_file() and _mtime(p) > at:   # 本機已重出、雲端還是上一版 → 先不給舊連結
            return None
        return u["file_id"] if u.get("file_id") and not u.get("trashed_at") else None

    for x in slate:
        st, rnd = LS.current(x)
        slug, vd = x.get("video"), _dir_of(root, x.get("video"))
        art = blog.get(x["id"])
        row = {"id": x["id"], "video": slug, "title": _title(x, tops, root), "channel": x.get("channel"), "round": rnd,
               "article": (art or {}).get("id"), "links": [], "at": None}
        smp = samples.pop(slug, None) if slug else None
        if _air_row(b, x, row, st, vd, now):
            continue
        if st == "in_review" and _film_row(row, x, vd, root):
            b["film"].append(row)
        elif smp and not (st == "changes_requested" and _noted_after(vd, smp["at"])):
            b["sample"].append(_sample_row(row, smp, cloud))
        elif st == "changes_requested":   # 使用者退回或渲染失敗待補做，都輪到開發端：舊審稿包沒打勾也不列「待審影片稿」
            _fix_row(row, vd)
            b["fix"].append(row)
        elif _script_row(row, scripts.get(x["id"]), art, st, root):
            b["script"].append(row)
        elif st == "in_review":
            b["lost"].append(row)
        else:
            b["wait"][st] = b["wait"].get(st, 0) + 1
    for slug, smp in sorted(samples.items()):   # 樣片做好了、發片帳本還沒有這部
        b["sample"].append(_sample_row({"id": None, "video": slug, "title": _title({"video": slug}, {}, root), "channel": None,
                                        "round": 0, "article": None, "links": []}, smp, cloud))
    late = datetime.max.replace(tzinfo=now.tzinfo)
    for k in ("script", "sample", "film", "fix", "scheduled"):
        b[k].sort(key=lambda r: (r["at"] or late, r["title"]))   # 等最久的在前；排程依公開時間
    b["published"].sort(key=lambda r: r["at"].timestamp() if r["at"] else 0, reverse=True)
    return b


def _expand(p, root):
    s = str(p)
    return Path(root) / s[len("~/.ai-core/"):] if s.startswith("~/.ai-core/") else Path(s).expanduser()


def _sample_row(row, smp, cloud):
    fid = cloud(smp["file"])
    row["links"] = [("雲端資料夾：缺（樣片是單檔，沒有專屬資料夾）", None)] + ([("雲端樣片檔", "gdrive:" + fid)] if fid else []) + [("本機樣片", smp["file"])]
    row.update(at=smp["at"], secs=smp["secs"], redo=smp["redo"])
    return row


def _title(x, tops, root):
    zh, en = x.get("title_zh"), x.get("title_en")
    if not (zh and en) and x.get("video"):
        import video_title as VT
        md = VT.main_md(x["video"], root)
        fm = VT.read_fm(md) if md else {}
        zh, en = zh or fm.get("title_zh"), en or fm.get("title_en")
    zh = zh or (x.get("fdef") or {}).get("title") or (tops.get(x.get("topic")) or {}).get("title") or x.get("video") or x.get("id")
    return "%s｜%s" % (zh, en) if en else "%s（英文片名未定）" % zh


# ── 排版 ──────────────────────────────────────────────────────────────────────────────

def _cell(s):
    return str(s).replace("|", "｜").replace("\n", " ")


def _core_path(target, page):
    """本機檔 → `/.ai-core/…`（page＝{AI Core 根}/videos/頁面）；不在 AI Core 根內 → 絕對路徑。"""
    t, root = Path(os.path.abspath(str(target))), Path(os.path.abspath(str(page))).parent.parent
    for base in (root, root.resolve()):
        if t.is_relative_to(base):
            return quote("/.ai-core/%s" % t.relative_to(base))
    return quote(str(t))


def _link(label, target, page):
    if target is None:
        return label
    if isinstance(target, str) and target.startswith("gdrive-folder:"):
        url = "https://drive.google.com/drive/folders/%s" % target[14:]
    elif isinstance(target, str) and target.startswith("gdrive:"):
        url = "https://drive.google.com/file/d/%s/view" % target[7:]
    elif isinstance(target, str) and target.startswith("http"):
        url = target
    else:
        url = _core_path(target, page)
    return "[%s](%s)" % (label, url)


def _wait(at, now):
    if not at:
        return "—"
    d = (now.astimezone().date() - at.astimezone().date()).days
    return "%s 起<br>%s" % (at.astimezone().strftime("%m/%d"), "今天" if d <= 0 else "%d 天" % d)


def _name(r):
    tail = [CH_ZH.get(r["channel"], r["channel"])] if r["channel"] else ["⚠ 發片帳本還沒登記"]
    if r["article"]:
        tail.append("文章 %s" % r["article"])
    return "%s<br>%s" % (_cell(r["title"]), _cell("・".join(tail)))


def _table(rows, what, nxt, page, now):
    if not rows:
        return ["目前沒有。"]
    out = ["| 片名 | 要看什麼 | 連結 | 等多久 | 下一步 |", "|---|---|---|---|---|"]
    return out + ["| %s | %s | %s | %s | %s |" % (_name(r), what(r), "、".join(_link(a, t, page) for a, t in r["links"]), _wait(r["at"], now),
                                                   nxt if r["id"] else "開發端先登記進發片帳本，登記後才會傳到雲端")
                  for r in rows]


def _thumb_cell(r):
    """程式自動換封面的結果（video_slate_cover.program_thumb）；與使用者確認分欄。"""
    t = r.get("thumb")
    return "已換上" if t == "ok" else "沒換成（%s）" % _cell(t) if t else "無紀錄"


def _check_cells(r):
    cells = [_thumb_cell(r)]
    for k, _ in CV.ITEMS:
        c = r["checks"].get(k)
        at = PF._stamp(c.get("at")) if c else None
        cells.append("✔ %s %s" % (_cell(c.get("by") or "未記"), at.astimezone().strftime("%m/%d") if at else "") if c else "未確認")
    return " | ".join(cells)


CHECK_HEAD = "程式換封面 | " + " | ".join(zh for _, zh in CV.ITEMS)
CHECK_RULE = "---|" * (len(CV.ITEMS) + 1)


def _uncovered(b, now):
    """未全部確認且在追蹤範圍（可發布、已排程、近 RECENT_DAYS 天公開）→ [(row, 進度)]。"""
    today = now.astimezone().date()
    rows = [(r, "已排程") for r in b["scheduled"]] + [(r, "可發布") for r in b["ready"]]
    rows += [(r, "%s 已公開" % r["at"].astimezone().strftime("%m/%d")) for r in b["published"]
             if r["at"] and (today - r["at"].astimezone().date()).days <= CV.RECENT_DAYS]
    return [(r, s) for r, s in rows if not CV.done(r["checks"])]


def _fix_table(rows, now):
    if not rows:
        return ["目前沒有。"]
    out = ["| 片名 | 你提的意見 | 進度 | 等多久 |", "|---|---|---|---|"]
    for r in rows:
        qs = "<br>".join(_cell(q[:QUOTE] + ("……" if len(q) > QUOTE else "")) for q in r["quotes"]) or "未逐條登記"
        tail = "，另有較早 %d 條未改" % r["older"] if r["older"] else "，等重新出片" if r["fixed"] == r["total"] else ""
        prog = "—" if not r["total"] else "已改 %d／%d 條%s" % (r["fixed"], r["total"], tail)
        out.append("| %s | %s | %s | %s |" % (_name(r), qs, prog, _wait(r["at"], now)))
    return out


def render(b, page, now=None):
    now = PF._now(now)
    n = {k: len(b[k]) for k in ("script", "sample", "film", "fix", "ready", "scheduled", "published")}
    out = ["# 影片帳本", "", "> 由發片帳本自動產生，手改會被蓋掉。內容最後變動 %s" % now.astimezone().strftime("%Y-%m-%d %H:%M"), "",
           "待你審：影片稿 %d、樣片 %d、正片 %d｜修改中 %d｜可發布 %d、已排程 %d、已公開 %d" % tuple(n[k] for k in ("script", "sample", "film", "fix", "ready", "scheduled", "published")), "",
           "看完直接回覆：片名＋「可以」，或寫要改哪裡（影片請附幾分幾秒）。", ""]
    if b.get("warn"):
        out += ["⚠ " + b["warn"], ""]
    if b["next"]:
        out += ["## 下一部", ""] + ["- %s（%s）：第 %d 部 %s｜%s・%s%s" % (
            CH_ZH.get(r["channel"], r["channel"]), {"lesson": "教學", "lecture": "講座", "story": "故事"}.get(r["genre"], r["genre"]),
            r["n"], _cell(r["title"]), r["state"], r["stuck"],
            "｜" + _cell(r["blocked"]) if r.get("blocked") else "") for r in b["next"]] + [""]
    out += ["## 待審影片稿（%d）" % n["script"], ""]
    out += _table(b["script"], lambda r: "整份稿" + ("＋%d 張圖" % r["charts"] if r["charts"] else ""), "你說可以後做樣片（短片直接做整支）", page, now)
    out += ["", "## 待審樣片（%d）" % n["sample"], ""]
    out += _table(b["sample"], lambda r: ("重做後的樣片" if r["redo"] else "樣片") + ("，約 %d 秒" % round(r["secs"]) if r["secs"] else ""),
                  "你說可以後做正片", page, now)
    out += ["", "## 待審正片（%d）" % n["film"], ""]
    out += _table(b["film"], lambda r: "整支影片（第 %d 輪）" % max(r["round"], 1), "你說可以後不公開上傳 YouTube", page, now)
    if b.get("youtube"):
        out += ["", "## 待看 YouTube（%d）" % len(b["youtube"]), "", "開發端挑時段排程，你不用回覆；封面、標題與說明欄事後可補，要暫緩請直接說。", "",
                "| 片名 | 連結 |", "|---|---|"]
        out += ["| %s | %s |" % (_name(r), _link("YouTube", r["url"], page)) for r in b["youtube"]]
    out += ["", "## 待修改（%d，開發端在改，不用你處理）" % n["fix"], ""] + _fix_table(b["fix"], now)
    todo = _uncovered(b, now)
    out += ["", "## 還沒掛好封面（%d）" % len(todo), "", "範圍＝可發布、已排程、近 %d 天公開；看過後回覆片名＋哪幾項（封面、標題、說明欄）。" % CV.RECENT_DAYS, ""]
    if todo:
        out += ["| 片名 | 進度 | %s |" % CHECK_HEAD, "|---|---|" + CHECK_RULE]
        out += ["| %s | %s | %s |" % (_name(r), s, _check_cells(r)) for r, s in todo]
    else:
        out.append("目前沒有。")
    out += ["", "## 可發布與已排程（%d）" % (n["ready"] + n["scheduled"]), ""]
    if b["scheduled"] or b["ready"]:
        out += ["| 片名 | 進度 | %s |" % CHECK_HEAD, "|---|---|" + CHECK_RULE]
        out += ["| %s | 已排程，%s 公開 | %s |" % (_name(r), r["at"].astimezone().strftime("%Y-%m-%d %H:%M") if r["at"] else "時間未記", _check_cells(r))
                for r in b["scheduled"]]
        out += ["| %s | %s | %s |" % (_name(r), "可發布，先不發：" + _cell(r["hold"]) if r["hold"] else "可發布，還沒排時間", _check_cells(r)) for r in b["ready"]]
    else:
        out.append("目前沒有。")
    out += ["", "## 最近已公開（%d，列最近 %d 部）" % (n["published"], min(RECENT, n["published"])), ""]
    if b["published"]:
        out += ["| 片名 | 公開時間 | 連結 | %s |" % CHECK_HEAD, "|---|---|---|" + CHECK_RULE]
        out += ["| %s | %s | %s | %s |" % (_name(r), r["at"].astimezone().strftime("%Y-%m-%d") if r["at"] else "未記",
                                      _link("觀看", r["url"], page) if r.get("url") else "未記", _check_cells(r)) for r in b["published"][:RECENT]]
    else:
        out.append("目前沒有。")
    out += ["", "## 不用你處理", "", "、".join("%s %d" % (LS.ZH[k], b["wait"][k]) for k in LS.KEYS if b["wait"].get(k)) or "目前沒有。"]
    if b["wait"].get("plan_review"):
        out += ["", "待定稿＝影片稿還沒寫好或還沒過自查，過了才會出現在上面。"]
    if b["lost"]:
        out += ["", "帳本標待審、但找不到成片（開發端要查）：" + "、".join(_cell(r["title"]) for r in b["lost"])]
    return "\n".join(out) + "\n"


def write(doc, root, out=None, now=None):
    """→ (路徑, 是否改檔)。內容（不計時間戳）沒變就不動檔。"""
    page = page_path(root)
    txt = render(collect(doc, root, now), page, now)   # 連結一律以正式頁位置算，--out 只換寫到哪
    p = Path(out or page)
    old = p.read_text(encoding="utf-8") if p.is_file() else ""
    if STAMP_RE.sub("", old) == STAMP_RE.sub("", txt):
        return p, False
    tmp = p.with_name(".%s.%d.tmp" % (p.name, os.getpid()))
    tmp.write_text(txt, encoding="utf-8")
    os.replace(tmp, p)
    return p, True


def refresh(root, doc=None):
    """寫入點呼叫：失敗只警告（帳本已寫入）；沒有 videos/ 目錄（非本機、測試根）→ 略過。"""
    if os.environ.get("VIDEO_SLATE_NO_BOARD") == "1" or not (Path(root) / "videos").is_dir() or not PF.ledger_path(root).is_file():
        return None
    try:
        if doc is None:
            import video_slate as V
            doc = V.read_doc(V.S.Ctx(root=str(root), persona=V.PERSONA, by=V.BY))
        return write(doc, root)
    except Exception as ex:  # noqa: BLE001 — 視圖壞不能擋寫帳
        print("⚠ 影片帳本頁未更新：%s（帳本不受影響；重跑 video_slate.py board）" % ex, file=sys.stderr)
        return None


def cmd_board(a, V):
    """`board [--out 檔] [--stdout]`：重產頁面；--out＝寫到別處（預覽）。"""
    ctx = V.ctx_of(a)
    doc = V.read_doc(ctx)
    if a.stdout:
        print(render(collect(doc, ctx.root), page_path(ctx.root)))
        return 0
    p, changed = write(doc, ctx.root, a.out)
    print("✔ %s%s" % (p, "" if changed else "（內容沒變）"))
    return 0


def register(sub, common):
    p = common(sub.add_parser("board"))
    p.add_argument("--out", help="寫到指定檔（預覽）；省略＝固定頁 videos/%s" % NAME)
    p.add_argument("--stdout", action="store_true")
