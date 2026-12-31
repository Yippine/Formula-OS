#!/usr/bin/env python3
r"""video_slate_order.py — PrereqOrderLaw 純函式（261121 i143；只依賴同目錄 video_channels／video_slate_status，video_slate_core.check 與 cfg_gate.py 共用）＋
ReleaseNextLaw（261226 i540）：「下一部發哪支」唯一查法＝`line()`／`after()`（CLI `video_slate.py next`）；`order` 只是排序建議。

使用者回饋。
→ 帳本只排「發片序」（slate.release_seq，頻道×片種各自一條序列），**不寫發片日期**；序號 serial 是 Drive 檔名，不重編。

$$\text{PrereqOrderLaw}:\;\forall v\in slate_{\ge ready},\;\forall p\in\text{Dep}(v)=\big(\bigcup_{t\in topic(v)\cup covers(v)}\text{Anc}(t)\big)^{slate}\cup after(v):\;
published(p)\vee rank(p)<rank(v)\;\text{否則 error}；\;rank=release\_seq\;(\text{雙方皆有})\;\text{否則 serial}；\;\text{跨 lane 不比}$$
$$\text{CallbackScan}:\;script(v)\ni\{上一集,上一支,那集講過,上集,前一集\}\wedge\nexists p\in\text{Dep}(v):\,rank(p)<rank(v)\Rightarrow warn$$
"""
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_freeze as PF  # noqa: E402  發布時間的讀法（_links／_stamp）
import video_channels as VC  # noqa: E402
import video_slate_status as LS  # noqa: E402  審片狀態

STAGE_DONE = ("ready", "scheduled", "published")
STAGE_MADE = ("production",) + STAGE_DONE
CALLBACK = re.compile(r"上一集|上一支(?:影片)?|上集|前一集|那集講過|那一集講過|上次講過|之前那集")
PRELUDE = re.compile(r"上一集|上一支|上集|前一集|那集|之前講過|上次講過|前面講過|還記得")
PRELUDE_LINES = 5
PREVIEW = re.compile(r"下一步|下一部|下一支|下一集|\bnext\b", re.I)
PREVIEW_TAIL = 6   # 預告只會在片尾：片中的「who decides the next step」不算
TPE = timezone(timedelta(hours=8))
PUBLIC, SCHEDULED, PARKED, PENDING = "已公開", "已排程", "暫緩", "未公開"


def lane(x, tops=None):
    """頻道×片種（同 video_slate_core.serial_key）；圖片池／實驗條目（ExperimentKindLaw）＝None。"""
    if x.get("kind") == "experiment" or x.get("channel") == "experiment":
        return None
    if x.get("channel") in VC.SERIAL_TYPE:
        return (x["channel"], VC.SERIAL_TYPE[x["channel"]])
    g = x.get("genre")
    if g not in ("lesson", "lecture", "story", "micro", "image"):
        t = (tops or {}).get(x.get("topic")) or {}
        g = "story" if str(x.get("topic") or "").startswith("T-story-") else \
            "image" if (t.get("pool") == "image" or x.get("channel") in VC.IMAGE) else "lesson"
    return (x.get("channel") or "", g) if g != "image" else None


def rank_pair(a, b):
    """→ (ra, rb) 可比較的名次；不可比（跨 lane／缺號）→ None。"""
    if a.get("release_seq") and b.get("release_seq"):
        return int(a["release_seq"]), int(b["release_seq"])
    if a.get("serial") and b.get("serial"):
        return int(a["serial"]), int(b["serial"])
    return None


def ancestors(tops, tids):
    seen, todo = set(), [p for t in tids for p in (tops.get(t) or {}).get("prereqs") or []]
    while todo:
        n = todo.pop()
        if n in seen or n not in tops:
            continue
        seen.add(n)
        todo.extend(tops[n].get("prereqs") or [])
    return seen


def own_topics(v):
    return {t for t in [v.get("topic")] + list(v.get("covers") or []) if t}


def deps(v, slates, tops):
    """v 的前備片（主題祖先所對應的片＋after 片）；→ [(slate, why)]。"""
    mine = own_topics(v)
    anc = ancestors(tops, mine) - mine
    out, seen = [], set()
    for s in slates:
        if s is v or s.get("stage") == "dropped" or s["id"] in seen:
            continue
        hit = anc & own_topics(s)
        if hit:
            out.append((s, "前備主題 " + "、".join(sorted(hit))))
            seen.add(s["id"])
    for sid in v.get("after") or []:
        s = next((x for x in slates if x.get("id") == sid), None)
        if s is not None and sid not in seen:
            out.append((s, "after（片對片依賴）"))
            seen.add(sid)
    return out


def violations(items):
    """→ (errors, warnings)：PrereqOrderLaw。"""
    tops = {x["id"]: x for x in items if x.get("section") == "topics"}
    slates = [x for x in items if x.get("section") == "slate"]
    errs, warns = [], []
    for v in slates:
        if v.get("stage") not in ("ready", "scheduled"):
            continue
        for p, why in deps(v, slates, tops):
            if p.get("stage") == "published":
                continue
            if p.get("stage") not in STAGE_DONE:
                warns.append("%s: 前備片 %s 尚未完成（%s；%s）——發片前要先做出並發布" % (v["id"], p["id"], p.get("stage"), why))
                continue
            if lane(p, tops) != lane(v, tops):
                continue
            r = rank_pair(p, v)
            if r and r[0] >= r[1]:
                errs.append("%s: 前備片 %s 排在後面（%s %d ≥ %d；%s）——`video_slate.py order` 看建議序，`seq` 寫發片序" % (
                    v["id"], p["id"], "發片序" if p.get("release_seq") and v.get("release_seq") else "序號", r[0], r[1], why))
    for v, sid in [(v, s) for v in slates for s in v.get("after") or []]:
        if not any(x.get("id") == sid for x in slates):
            errs.append("%s: after %s 不存在" % (v["id"], sid))
    return errs, warns


def suggest(items, channel, genre):
    """依前備拓撲排出建議發片序（lane 內；已發布在前、同層依現行 release_seq／serial）。→ [slate]。"""
    tops = {x["id"]: x for x in items if x.get("section") == "topics"}
    slates = [x for x in items if x.get("section") == "slate"]
    pool = [x for x in slates if lane(x, tops) == (channel, genre) and x.get("stage") in STAGE_MADE]
    ids = {x["id"] for x in pool}
    need = {x["id"]: {p["id"] for p, _ in deps(x, slates, tops) if p["id"] in ids} for x in pool}

    def key(x):
        return (x.get("stage") != "published", x.get("release_seq") or 10 ** 6, x.get("serial") or 10 ** 6, x["id"])

    out, done = [], set()
    while len(out) < len(pool):
        ready = sorted((x for x in pool if x["id"] not in done and need[x["id"]] <= done), key=key)
        if not ready:   # 環（理論上 topo_depth 已擋）→ 剩餘照現序
            ready = sorted((x for x in pool if x["id"] not in done), key=key)
        out.append(ready[0])
        done.add(ready[0]["id"])
    return out


def is_short(x):
    """看製作 slug（-short-／-micro-），不看帳本 format 欄：261226 實查多部長片仍標著 short。"""
    return bool({"short", "shorts", "micro"} & set(str(x.get("video") or "").split("-")))


def parked(x):
    """帳上暫緩／捨棄／使用者裁不排程的片：不擋後面，也不是下一部。"""
    return LS.current(x)[0] in ("on_hold", "dropped") or bool(x.get("publish_hold"))


def topics_of(items):
    return {t.get("id"): t for t in items if t.get("section") == "topics"}


def long_films(items, ln):
    """同一條發片序（頻道×片種 ln）上有 release_seq 的長片，依序。"""
    tops = topics_of(items)
    return sorted((x for x in items if x.get("section", "slate") == "slate" and x.get("release_seq")
                   and not is_short(x) and lane(x, tops) == ln), key=lambda x: (int(x["release_seq"]), str(x.get("id"))))


def release_state(x, now=None):
    """已排程（YouTube 連結時間在未來）／已公開／暫緩／未公開。不看 stage=hold、待審、處理中。"""
    now = now or datetime.now(TPE)
    ats = [t for t in (PF._stamp(k.get("at") or k.get("date")) for k in PF._links(x)
                       if k.get("platform") == "youtube") if t]   # 手改壞的時間讀不出來 → 略過，改看 stage
    if ats and min(ats) > now:
        return SCHEDULED
    if ats or x.get("stage") == "published" or LS.current(x)[0] == "published":
        return PUBLIC
    if not ats and x.get("stage") == "scheduled" and not parked(x):   # 已排程但時間讀不出來：仍是已排程，不可當成還沒排
        return SCHEDULED
    return PARKED if parked(x) else PENDING


def first_video_block(x, items, channels, now=None, tops=None):
    """同頻道長片等設定的首部片公開。缺片或指錯頻道、短片時回報設定錯誤。"""
    ch = x.get("channel")
    slug = (channels.get(ch) or {}).get("first_video")
    if slug is None or not x.get("video") or is_short(x) or x.get("genre") == "micro" or x.get("video") == slug:
        return None
    first = next((v for v in items if v.get("section", "slate") == "slate" and v.get("channel") == ch
                  and v.get("video") and v["video"] == slug and not is_short(v) and v.get("genre") != "micro"), None)
    if not first:
        return "設定錯誤：channels.%s.first_video 指向 %r，發片帳本找不到該頻道的這部長片" % (ch, slug)
    links = PF._links(first)
    if any(k.get("platform") for k in links):
        now = (now or datetime.now(TPE)).astimezone(TPE)
        publicly_aired = any(t and t.astimezone(TPE) <= now for t in
                             (PF._stamp(k.get("at") or k.get("date"), default_tz=TPE) for k in links if k.get("platform") == "youtube"))
    else:                       # 舊帳本只有 stage／status 時沿用原判斷
        publicly_aired = first.get("stage") != "scheduled" and release_state(first, now) == PUBLIC
    if not publicly_aired:
        return "等〈%s〉公開" % film_name(first, tops if tops is not None else topics_of(items))
    return None


def mismatch(x):
    """stage 與 status 講法不一致 → 一句話；一致 → None。"""
    st, status = x.get("stage"), LS.current(x)[0]
    want = {"hold": ("on_hold",), "dropped": ("dropped",), "published": ("published",), "scheduled": ("approved", "published")}
    back = {"published": ("published",), "dropped": ("dropped",)}
    if (st in want and status not in want[st]) or (status in back and st not in back[status]):
        return "stage=%s 但 status=%s" % (st, status)
    return None


def line(items, channel, genre, now=None, channels=None):
    """ReleaseNextLaw：lane 內長片依發片序列出；next＝第一部非已公開、非暫緩者，受首部片阻擋時附 blocked。"""
    rows = [{"n": int(x["release_seq"]), "state": release_state(x, now), "next": False, "entry": x}
            for x in long_films(items, (channel, genre))]
    first = next((r for r in rows if r["state"] not in (PUBLIC, PARKED)), None)
    if first:
        first["next"] = True
    if channels:
        tops = topics_of(items)
        for r in rows:
            if r["state"] not in (PUBLIC, PARKED):
                why = first_video_block(r["entry"], items, channels, now, tops)
                if why:
                    r["blocked"] = why
    return rows


def find_film(items, key):
    return next((x for x in items if x.get("section", "slate") == "slate" and key in (x.get("id"), x.get("video"))), None)


def after(items, film):
    """本片（條目／V-id／slug）之後第一部非暫緩的片（片尾預告用）；沒有發片序或沒有下一部 → None。"""
    me = film if isinstance(film, dict) else find_film(items, film)
    if not me or not me.get("release_seq") or is_short(me):
        return None
    ln = lane(me, topics_of(items))
    later = [x for x in long_films(items, ln) if int(x["release_seq"]) > int(me["release_seq"])] if ln else []
    return next((x for x in later if not parked(x)), None)


def film_name(x, tops):
    return x.get("title_zh") or (tops.get(x.get("topic")) or {}).get("title") or x.get("video") or x.get("id")


def tail_lines(script_text):
    """片尾幾句台詞（只有【靜…】的行不算句）：有編號（`31. …`）取最後 PREVIEW_TAIL 句。
    編號行太少（正文沒編號、編號的是備註）→ 連同非備註行的最後 PREVIEW_TAIL 行一起看，寧可多提醒。"""
    lines = [ln for ln in _body(script_text or "").splitlines()
             if ln.strip() and not re.fullmatch(r"\s*(?:\d+\.\s*)?(?:【靜[^】]*】\s*)+", ln)]
    said = [ln for ln in lines if re.match(r"\s*\d+\.\s", ln)]
    tail = said[-PREVIEW_TAIL:]
    if len(said) < 2 * PREVIEW_TAIL:
        tail += [ln for ln in lines if ln not in tail and not re.match(r"\s*(?:[-*#|>]|\d+\.\s)", ln)][-PREVIEW_TAIL:]
    return "\n".join(tail)


def next_preview_warn(entry, items, script_text):
    """cfg_gate 用：講稿有預告句 → 印出帳上本片之後那一部請人核對。"""
    m = PREVIEW.search(tail_lines(script_text))
    x = after(items, entry) if m and entry else None
    if not x:
        return []
    return ["NextPreview：講稿有預告句「%s」；發片序上本片之後是第 %d 部〈%s〉（%s），請核對預告的是這一部" % (
        m.group(0), int(x["release_seq"]), film_name(x, topics_of(items)), x.get("video") or x.get("id"))]


def stuck(x):
    status, rnd = LS.current(x)
    return LS.ZH[status] + ("（第 %d 輪）" % rnd if status in LS.LOOP and rnd else "")


def _cloud(root, x):
    """雲端專屬資料夾；沒有 → 正片檔；都沒有 → None。"""
    import video_slate_board as BD   # 延後載入：board 也引用本檔
    fid = (x.get("drive") or {}).get("file_id")
    if not fid:
        return None
    target = BD.folder_link(root, fid)[1]
    return "https://drive.google.com/drive/folders/" + target.split(":", 1)[1] if target else \
        "https://drive.google.com/file/d/%s/view" % fid


def split_lanes(raw, cmd):
    """--lane 頻道/片種 → [(頻道, 片種)]；格式不對印白話錯誤 → None。"""
    out = [tuple(p.strip() for p in x.split("/")) for x in raw]
    bad = [x for x, p in zip(raw, out) if len(p) != 2 or not all(p)]
    if bad:
        print("✖ video_slate %s：--lane 要寫成「頻道/片種」，例如 ai-brain/lesson；讀不懂：%s" % (cmd, "、".join(bad)), file=sys.stderr)
        return None
    return out


def cmd_next(a, VS):
    """唯讀：各 lane 下一部起的 n 部（--after＝某片之後的 n 部）。"""
    ctx = VS.ctx_of(a)
    its = VS.read_doc(ctx).get("items") or []
    tops = topics_of(its)
    (channels, warn), now = VC.publish_channels_or_warn(ctx.root), datetime.now(TPE)
    if warn:
        print("⚠ video_slate next：" + warn, file=sys.stderr)
    base = find_film(its, a.after) if a.after else None
    if a.after and not (base and base.get("release_seq") and not is_short(base) and lane(base, tops)):
        print("✖ video_slate next：--after %s 查無此片，或它沒有長片發片序" % a.after, file=sys.stderr)
        return 2
    if base:
        lanes = [lane(base, tops)]
    elif a.lane:
        lanes = split_lanes(a.lane, "next")
        if lanes is None:
            return 2
    else:
        lanes = sorted({lane(x, tops) for x in its if x.get("section") == "slate" and x.get("release_seq")
                        and not is_short(x)} - {None})
    out, txt = {}, []
    for ch, g in lanes:
        rows = line(its, ch, g, now, channels)
        if base:
            rows = [r for r in rows if r["n"] > int(base["release_seq"])]
        todo = [r for r in rows if r["state"] not in (PUBLIC, PARKED)][:a.n]
        held = [r for r in rows if r["state"] == PARKED and (not todo or len(todo) < a.n or r["n"] < todo[-1]["n"])]
        out["%s/%s" % (ch, g)] = got = [{
            "n": r["n"], "id": r["entry"].get("id"), "video": r["entry"].get("video"), "title": film_name(r["entry"], tops),
            "state": r["state"], "stuck": stuck(r["entry"]), "link": _cloud(ctx.root, r["entry"]),
            "mismatch": mismatch(r["entry"]), **({"blocked": r["blocked"]} if r.get("blocked") else {})} for r in todo]
        txt.append("## %s/%s（%s）" % (ch, g, "%s 之後" % base["id"] if base else "第一列＝下一部"))
        txt += ["第 %d 部〈%s〉｜%s%s｜%s｜%s｜%s%s" % (
            r["n"], r["title"], r["state"], "｜" + r["blocked"] if r.get("blocked") else "",
            r["stuck"], r["video"] or r["id"], r["link"] or "雲端連結：無",
            "\n    ⚠ " + r["mismatch"] if r["mismatch"] else "") for r in got] or ["（沒有未公開的片）"]
        if held:
            txt.append("暫緩略過：" + "、".join("第 %d 部〈%s〉" % (r["n"], film_name(r["entry"], tops)) for r in held))
    VS.emit(a, out, "\n".join(txt) or "（沒有排了發片序的長片）")
    return 0


def register(sub, common):
    p = common(sub.add_parser("order"))
    p.add_argument("--lane", action="append", help="channel/genre，如 ai-brain/lesson；省略＝全部")
    p = common(sub.add_parser("next"))
    p.add_argument("--lane", action="append", help="channel/genre；省略＝全部有發片序的")
    p.add_argument("-n", type=int, default=3)
    p.add_argument("--after", help="製作 slug 或 V-id：列它之後的片")


def script_path(root, slug):
    """videos/*/resources/{slug}/[vN/]design/script.md：最新 vN ≻ 根 design。"""
    for base in sorted(Path(root).glob("videos/*/resources/%s" % slug)):
        vs = sorted((d for d in base.glob("v*") if re.fullmatch(r"v\d+", d.name)), key=lambda d: int(d.name[1:]), reverse=True)
        for d in vs + [base]:
            f = d / "design" / "script.md"
            if f.is_file():
                return f
    return None


def _body(text):
    m = re.match(r"\A---\n.*?\n---\n?", text, re.S)
    return text[m.end():] if m else text


def callback_warns(items, root):
    """CallbackScan＋未跑 note-prereq 的已製作主題。"""
    tops = {x["id"]: x for x in items if x.get("section") == "topics"}
    slates = [x for x in items if x.get("section") == "slate"]
    warns = []
    for v in slates:
        if v.get("stage") not in STAGE_MADE or v.get("stage") == "published":
            continue
        if v.get("video"):
            f = script_path(root, v["video"])
            m = CALLBACK.search(_body(f.read_text(encoding="utf-8", errors="replace"))) if f else None
            if m:
                earlier = [p for p, _ in deps(v, slates, tops) if p.get("stage") == "published" or
                           (lane(p, tops) == lane(v, tops) and (rank_pair(p, v) or (1, 0))[0] < (rank_pair(p, v) or (1, 0))[1])]
                if not earlier:
                    warns.append("%s: 講稿有 callback「%s」，但帳本沒有排在它前面的前備片（補 prereqs／`after`，或改台詞）" % (v["id"], m.group(0)))
        t = tops.get(v.get("topic"))
        if t and lane(v, tops) and lane(v, tops)[1] == "lesson" and not t.get("prereqs") \
                and not any("prereq" in str(s) for s in (t.get("from") or [])):
            warns.append("%s: 主題 %s 沒跑過 note-prereq（prereqs 與 from 皆無前備樹）——補 `/note-prereq` 後回寫帳本" % (v["id"], t["id"]))
    return warns


def prelude_warn(entry, items, script_text):
    """cfg_gate 用：有前備但前備片未製作／未排前，且講稿前 5 行無前情一句 → [warn]。"""
    if not entry:
        return []
    tops = {x["id"]: x for x in items if x.get("section") == "topics"}
    slates = [x for x in items if x.get("section") == "slate"]
    if not ancestors(tops, own_topics(entry)) and not entry.get("after"):
        return []
    bad = []
    for p, why in deps(entry, slates, tops):
        if p.get("stage") == "published":
            continue
        r = rank_pair(p, entry) if lane(p, tops) == lane(entry, tops) else None
        if p.get("stage") not in STAGE_DONE or (r and r[0] >= r[1]):
            bad.append("%s（%s）" % (p["id"], p.get("stage") if p.get("stage") not in STAGE_DONE else "排在後面"))
    missing = sorted(ancestors(tops, own_topics(entry)) - {t for s in slates for t in own_topics(s) if s.get("stage") in STAGE_MADE})
    head = "\n".join([ln for ln in _body(script_text or "").splitlines() if ln.strip()][:PRELUDE_LINES])
    if (bad or missing) and not PRELUDE.search(head):
        return ["前備未鋪：%s%s；講稿前 %d 行沒有前情一句——補一句（例：「上集講過……」），或照 `video_slate.py order` 調發片序；前情句會被 video_recall R5 判為未登記回顧（每片 R1 ≤ 1 處）→ 以 `video_recall.py mark --video slug --cite V-x:prereq --apply` 登記（前備片未發＝無可引用時，本句改用非回顧措辭）" % (
            "前備片 " + "、".join(bad) if bad else "", ("；" if bad else "") + "前備主題未製作 " + "、".join(missing[:6]) +
            ("…" if len(missing) > 6 else "") if missing else "", PRELUDE_LINES)]
    return []


def cmd_order(a, VS):
    """唯讀：依前備拓撲排出各 lane 建議發片序（自 video_slate.py 移入，SizeLaw）。"""
    doc = VS.read_doc(VS.ctx_of(a))
    its = doc.get("items") or []
    if a.lane and split_lanes(a.lane, "order") is None:
        return 2
    lanes = split_lanes(a.lane, "order") if a.lane else \
        sorted({lane(x, {t["id"]: t for t in VS.items(doc, "topics")}) for x in VS.items(doc, "slate")} - {None})
    rows, skipped = {}, {}
    for ch, g in lanes:
        listed = {x["id"] for x in suggest(its, ch, g)}
        skipped["%s/%s" % (ch, g)] = ["  略過（未列入建議序，stage=%s）：第 %d 部〈%s〉%s" % (
            x.get("stage"), int(x["release_seq"]), film_name(x, topics_of(its)), x["id"])
            for x in long_films(its, (ch, g)) if x["id"] not in listed]
        rows["%s/%s" % (ch, g)] = [{"n": i, "id": x["id"], "serial": x.get("serial"), "release_seq": x.get("release_seq"),
                                    "stage": x.get("stage"), "video": x.get("video")}
                                   for i, x in enumerate(suggest(its, ch, g), 1)]
    txt = ["※ 排序建議，不是下一部；下一部看 `video_slate.py next`。"]
    for k, rs in rows.items():
        if not rs and not skipped[k]:
            continue
        txt.append("## %s（建議發片序｜現行發片序｜序號）" % k)
        txt += ["%2d. %s｜%s｜%s｜%s%s" % (r["n"], r["id"], r["release_seq"] or "—", "%03d" % r["serial"] if r["serial"] else "—",
                                         r["stage"], "" if r["release_seq"] in (None, r["n"]) else "  ← 現行不同") for r in rs]
        txt += skipped[k]
    hints = VS.evolve_hints(doc)
    if hints and not a.json:
        txt += ["## 跨頻道演進（CrossLaneEvolutionLaw：只導流，不影響上列順序）"] + ["  · " + h for h in hints]
    import video_slate_timely as TM   # TimelyLaw（1557）：時效主題的片附說明，調序有依據
    tops = {t["id"]: t for t in VS.items(doc, "topics")}
    tl = ["  · %s〈%s〉%s" % (x["id"], x.get("topic"), TM.note(tops.get(x.get("topic")))) for x in its
          if x.get("section") == "slate" and x.get("stage") not in ("published",) and TM.active(tops.get(x.get("topic")))]
    if tl and not a.json:
        txt += ["## 時效主題（TimelyLaw：說明供調序參考）"] + tl
    VS.emit(a, rows, "\n".join(txt if len(txt) > 1 else txt + ["（無已製作片）"]))
    return 0
