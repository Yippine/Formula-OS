#!/usr/bin/env python3
"""部落格文章帳本（型別 blog-article，實例 ray:blog-article）薄包裝。寫入一律經 ledger_store.py（L8 SingleWrite）。

一本帳只存別處查不到的事：文章走到哪個階段、配哪支影片（影片帳本的 id）。其餘顯示時才讀，不重抄：
  標題＝稿件 frontmatter；是否上線＝網站 src/data/series.json＋正文檔；影片審核與發布狀態＝影片帳本 video-slate；
  嵌片與公開時間＝網站 src/data/video.json。

  series ID --title T --site DIR --url U --view FILE.md      登記／更新一個系列（S-…）
  add    SLUG --series S-… --order N --zh FILE [--en FILE] [--stage draft]
  stage  SLUG 階段 [--ref ACS:NNN --quote 原話] [--note 一句]   階段可寫中文；approved 必帶原話
  video  SLUG [--ref-id V-…] [--script FILE] [--remove]        掛影片（V-… 必須在影片帳本裡）／掛影片稿
  figures SLUG --ref ACS:NNN --quote 原話 | --reset            圖審過（改圖後 --reset）
  next   [--series S-…]                                        列出現在就能上架的：文字／圖／影片
  show   [--series S-…]                                        印總表
  view   [--series S-…]                                        總表寫成 md（路徑＝系列的 view；每次寫帳自動重出）
  check  [--series S-…]                                        帳本↔網站↔影片帳本對帳；exit 1＝有出入
"""
import argparse, datetime, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


def _pkg(skill, rel):
    for d in _xpkg_dirs(skill, HERE.parents[2]):
        if (d / rel).exists():
            return d / rel
    return None


TYPE, PERSONA = "blog-article", "ray"
STAGES = (("planned", "待寫"), ("draft", "撰寫中"), ("review", "待你審"), ("changes", "待修改"),
          ("approved", "審過待上線"), ("published", "已上線"), ("hold", "暫緩"), ("dropped", "已捨棄"))
ZH = dict(STAGES)
KEYS = tuple(ZH)
ALIAS = {z: k for k, z in STAGES}
FIELDS = {
    "type": "object", "required": ["id", "section"], "additionalProperties": False,
    "properties": {
        "id": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9-]*$", "maxLength": 80},
        "section": {"enum": ["series", "articles"]},
        "title": {"type": "string", "maxLength": 80}, "site": {"type": "string"}, "url": {"type": "string"},
        "view": {"type": "string"},
        "series": {"type": "string"}, "order": {"type": "integer", "minimum": 0}, "stage": {"enum": list(KEYS)},
        "stage_since": {"type": "string"}, "zh": {"type": "string"}, "en": {"type": "string"},
        "video": {"type": "string", "pattern": "^V-[A-Za-z0-9][A-Za-z0-9-]*$"}, "script": {"type": "string"},
        "note": {"type": "string", "maxLength": 160}, "figs": {"type": "string", "maxLength": 160},
        "since": {"type": "string"}, "until": {"type": "string"}, "ref": {"type": "string"}, "quote": {"type": "string"},
    },
}


def die(msg, code=2):
    print("✗ " + msg, file=sys.stderr)
    raise SystemExit(code)


def store(*args):
    p = _pkg("ledgers-contract", "scripts/ledger_store.py")
    if not p:
        die("XPKG_MISSING: skills/ledgers-contract（core-foundation 未安裝或過舊 → /formula-os-deploy）")
    r = subprocess.run([sys.executable, str(p), *args, "--json"], capture_output=True, text=True)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        die(r.stderr or r.stdout)
    return out


def result(out):
    return out["result"] if out.get("ok") else die(str(out.get("error")), 4)


def ensure_type():
    cur = store("read", TYPE, "--type")
    if cur.get("ok"):
        have = (cur.get("result") or {}).get("fields") or {}
        if set(FIELDS["properties"]) - set(have.get("properties") or {}):
            result(store("type-set", TYPE, "--set", "fields=" + json.dumps(FIELDS, ensure_ascii=False), "--bump", "minor"))
        return
    result(store("type-create", TYPE, "--kind", "state", "--shape", "state", "--title", "部落格文章帳本",
                 "--desc", "部落格每篇文章走到哪個階段、配哪支影片；影片狀態只引用影片帳本 id",
                 "--owner", "persona:" + PERSONA, "--writer", "blog_ledger.py",
                 "--reader", "note-to-blog", "--reader", "ledger-read",
                 "--fields", json.dumps(FIELDS, ensure_ascii=False),
                 "--set", "limits=" + json.dumps({"budget_chars": None, "max_items": 200})))


def load_yaml(ref):
    out = store("read", ref, "--persona", PERSONA)
    path = (out.get("result") or {}).get("path") if out.get("ok") else None
    if not path or not Path(path).exists():
        return {"rev": 0, "items": []}
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=loader) or {"rev": 0, "items": []}


def items(doc, section):
    return [i for i in doc.get("items", []) if i.get("section") == section]


def get(doc, iid, section):
    for i in items(doc, section):
        if i["id"] == iid:
            return i
    die("帳本查無 %s" % iid, 3)


def write(doc, item, ref=None, quote=None):
    data = {k: v for k, v in item.items() if k in FIELDS["properties"] and k not in ("id", "since", "ref", "quote") and v not in (None, "")}
    ref, quote = ref or item.get("ref"), quote or item.get("quote")
    args = ["set", TYPE, "--persona", PERSONA, "--item", item["id"], "--rev", str(doc.get("rev", 0)),
            "--data", json.dumps(data, ensure_ascii=False)]
    if ref:
        args += ["--ref", ref]
    if quote:
        args += ["--quote", quote]
    result(store(*args))


def full(p):
    return Path(os.path.expanduser(p)) if p else None


def title_of(path):
    """稿件標題：frontmatter title，沒有就取第一個 # 標題。"""
    if not path or not full(path).is_file():
        return None
    t = full(path).read_text(encoding="utf-8")
    m = re.search(r'^title:\s*"?(.+?)"?\s*$', t.split("\n---", 1)[0], re.M) if t.startswith("---") else None
    m = m or re.search(r"^# (.+)$", t, re.M)
    return m.group(1).strip() if m else None


def read_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def site_facts(ser):
    """網站現況 → {slug: {zh, en, embed}}；讀不到網站回 None（顯示「查不到」，不當成沒上線）。"""
    root = full(ser.get("site"))
    if not root or not (root / "src/data/series.json").is_file():
        return None
    out = {}
    for lang, idx, d in (("zh", "series.json", "fos"), ("en", "series.en.json", "fos-en")):
        for r in read_json(root / "src/data" / idx, []):
            live = bool(r.get("written")) and (root / "src/content" / d / (r["slug"] + ".md")).is_file()
            out.setdefault(r["slug"], {})[lang] = live
            if live:
                text = (root / "src/content" / d / (r["slug"] + ".md")).read_text(encoding="utf-8")
                out[r["slug"]]["figs_" + lang] = bool(re.search(r"!\[[^\]]*\]\(/img/|<img\s", text))
    vid = read_json(root / "src/data/video.json", {})
    posts = dict(vid.get("posts") or {})
    if vid.get("id"):
        posts.setdefault("00-overview", vid["id"])
    for slug, v in posts.items():
        out.setdefault(slug, {})["embed"] = v if isinstance(v, dict) else {"id": v}
    return out


def slate():
    """影片帳本 → {V-id: (狀態中文, 影片代號, [網址])}；讀不到回 None。"""
    p = _pkg("videos-contract", "scripts/video_slate_status.py")
    doc = load_yaml("video-slate")
    if not p or not doc.get("items"):
        return None
    sys.path.insert(0, str(p.parent))
    import video_slate_status as LS
    out = {}
    for e in doc["items"]:
        if e.get("section") == "slate":
            links = [x.get("url") for x in (e.get("published") or {}).get("links") or [] if x.get("url")]
            out[e["id"]] = (LS.ZH[LS.current(e)[0]], e.get("video"), links)
    return out


def collect(doc, sid=None, facts=site_facts, videos=None):
    videos = slate() if videos is None else videos
    groups = []
    for ser in items(doc, "series"):
        if sid and ser["id"] != sid:
            continue
        rows = sorted((i for i in items(doc, "articles") if i.get("series") == ser["id"]), key=lambda i: i["order"])
        groups.append((ser, rows, facts(ser)))
    return groups, videos


def link(text, path, base):
    if not path:
        return "—"
    p = full(path)
    return "[%s](%s)" % (text, os.path.relpath(p, base) if base else path) if p.is_file() else "%s（檔案不在）" % text


def video_cell(a, embed, videos, base):
    parts = []
    if a.get("video"):
        v = (videos or {}).get(a["video"])
        parts.append("%s｜%s" % (v[0], a["video"]) if v else "%s（影片帳本查不到）" % a["video"])
    elif embed or a.get("script"):
        parts.append("影片帳本還沒登記")
    if embed:
        at = embed.get("at")
        parts.append("[YouTube](https://youtu.be/%s)%s" % (embed["id"], "，排 %s 公開" % at[:16].replace("T", " ")
                     if at and datetime.datetime.fromisoformat(at) > datetime.datetime.now().astimezone() else ""))
    if a.get("script"):
        parts.append(link("影片稿", a["script"], base))
    return "<br>".join(parts) or "還沒排片"


def figs_cell(a, f):
    if f.get("figs_zh"):
        return "圖已上線"
    if a.get("figs"):
        return "圖審過待上架"
    return "圖待審" if f.get("zh") else ""


def next_steps(groups, videos):
    """三條線各自審過就能上：文字、圖、影片。回 [(slug, 動作)]。"""
    out = []
    for _, rows, site in groups:
        for r in rows:
            f = (site or {}).get(r["id"], {})
            if r["stage"] == "approved":
                out.append((r["id"], "上%s" % ("文字和圖" if r.get("figs") else "文字版（圖還沒審）")))
            if r["stage"] != "published" or site is None:
                continue
            if r.get("figs") and f.get("zh") and not f.get("figs_zh"):
                out.append((r["id"], "補上審過的圖"))
            v = (videos or {}).get(r.get("video"))
            if v and v[2] and not f.get("embed"):
                out.append((r["id"], "嵌影片 %s（已排程或公開）" % r["video"]))
    return out


def render(ser, rows, site, videos, base=None):
    count = {k: sum(1 for r in rows if r["stage"] == k) for k in KEYS}
    out = ["# 部落格文章帳本：%s" % ser["title"], "",
           "> 由帳本產生，手改會被蓋掉。產生時間 %s；影片狀態是當下從影片帳本讀的。"
           % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "",
           "共 %d 篇：" % len(rows) + "、".join("%s %d" % (ZH[k], n) for k, n in count.items() if n), "",
           "| 順序 | 文章 | 進度 | 稿件 | 網站 | 影片 | 備註 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        f = (site or {}).get(r["id"], {})
        live = [("[%s](%s)" % (n, ser["url"].rstrip("/") + pre + r["id"] + "/")) for lang, n, pre in
                (("zh", "中文", "/fos/"), ("en", "英文", "/en/fos/")) if f.get(lang)]
        drafts = [link(n, r.get(k), base) for k, n in (("zh", "中文"), ("en", "英文")) if r.get(k)]
        cells = [str(r["order"]), title_of(r.get("zh")) or r["id"],
                 "<br>".join(x for x in (ZH[r["stage"]], r.get("stage_since"), figs_cell(r, f)) if x),
                 "、".join(drafts) or "—", "查不到網站" if site is None else "、".join(live) or "未上線",
                 video_cell(r, f.get("embed"), videos, base), r.get("note") or ""]
        out.append("| " + " | ".join(c.replace("|", "｜").replace("\n", " ") for c in cells) + " |")
    return "\n".join(out) + "\n"


def write_view(doc, sid=None):
    groups, videos = collect(doc, sid)
    for ser, rows, site in groups:
        if ser.get("view"):
            p = full(ser["view"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(render(ser, rows, site, videos, p.parent), encoding="utf-8")
            print("✓ 總表 %s" % p)


def problems(groups, videos):
    out = []
    for ser, rows, site in groups:
        if site is None:
            out.append("%s：讀不到網站 %s" % (ser["id"], ser.get("site")))
        known = {r["id"] for r in rows}
        out += ["%s：網站清單有、帳本沒有" % s for s in sorted(site or {}) if s not in known]
        for r in rows:
            f = (site or {}).get(r["id"], {})
            if site is not None:
                pub = r["stage"] == "published"
                for lang, n in (("zh", "中文"), ("en", "英文")):
                    if pub and not f.get(lang):
                        out.append("%s：帳本寫已上線，網站沒有%s版" % (r["id"], n))
                    if f.get(lang) and not pub:
                        out.append("%s：網站已有%s版，帳本卻是%s" % (r["id"], n, ZH[r["stage"]]))
            out += ["%s：稿件不在 %s" % (r["id"], r[k]) for k in ("zh", "en", "script") if r.get(k) and not full(r[k]).is_file()]
            v = (videos or {}).get(r.get("video"))
            if r.get("video") and not v:
                out.append("%s：影片帳本查不到 %s" % (r["id"], r["video"]))
            if f.get("embed") and not r.get("video"):
                out.append("%s：網站嵌了影片，影片帳本還沒登記" % r["id"])
            if v and f.get("embed") and v[2] and not any(f["embed"]["id"] in u for u in v[2]):
                out.append("%s：網站嵌的影片和影片帳本的網址不同" % r["id"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("series"); p.add_argument("id")
    for k in ("title", "site", "url", "view"):
        p.add_argument("--" + k, required=True)
    p = sp.add_parser("add"); p.add_argument("id"); p.add_argument("--series", required=True)
    p.add_argument("--order", type=int, required=True); p.add_argument("--zh"); p.add_argument("--en")
    p.add_argument("--stage", default="planned"); p.add_argument("--note"); p.add_argument("--since")
    p = sp.add_parser("stage"); p.add_argument("id"); p.add_argument("to")
    p.add_argument("--ref"); p.add_argument("--quote"); p.add_argument("--note"); p.add_argument("--since")
    p = sp.add_parser("video"); p.add_argument("id"); p.add_argument("--ref-id"); p.add_argument("--script")
    p.add_argument("--remove", action="store_true")
    p = sp.add_parser("figures"); p.add_argument("id"); p.add_argument("--ref"); p.add_argument("--quote")
    p.add_argument("--reset", action="store_true")
    for n in ("show", "view", "check", "next"):
        sp.add_parser(n).add_argument("--series")
    a = ap.parse_args(argv)
    if a.cmd in ("show", "view", "check", "next"):
        doc = load_yaml(TYPE)
        if a.series:
            get(doc, a.series, "series")
        if a.cmd == "view":
            return write_view(doc, a.series) or 0
        groups, videos = collect(doc, a.series)
        if a.cmd == "show":
            for g in groups:
                print(render(*g, videos))
            return 0
        if a.cmd == "next":
            print("\n".join("%s：%s" % x for x in next_steps(groups, videos)) or "現在沒有可上架的")
            return 0
        bad = problems(groups, videos)
        print("\n".join("✗ " + b for b in bad) or "✓ 帳本、網站、影片帳本一致")
        return 1 if bad else 0
    ensure_type()
    doc = load_yaml(TYPE)
    today = datetime.date.today().isoformat()
    if a.cmd == "series":
        write(doc, {"id": a.id, "section": "series", "title": a.title, "site": a.site, "url": a.url, "view": a.view})
    elif a.cmd == "add":
        get(doc, a.series, "series")
        if any(i["id"] == a.id for i in doc["items"]):
            die("%s 已在帳本；改階段用 stage" % a.id, 4)
        write(doc, {"id": a.id, "section": "articles", "series": a.series, "order": a.order, "zh": a.zh, "en": a.en,
                    "stage": norm(a.stage), "stage_since": a.since or today, "note": a.note})
    else:
        it = dict(get(doc, a.id, "articles"))
        if a.cmd == "stage":
            to = norm(a.to)
            if to == "approved" and not (a.ref and a.quote):
                die("審過是使用者的決定：要帶 --ref 與 --quote 原話", 4)
            if to != it["stage"] or a.since:
                it["stage_since"] = a.since or today
            it["stage"] = to
            if a.note is not None:
                it["note"] = a.note
            write(doc, it, a.ref, a.quote)
        elif a.cmd == "figures":
            if a.reset:
                it.pop("figs", None)
            elif a.ref and a.quote:
                it["figs"] = ("%s｜%s" % (a.ref, a.quote))[:160]
            else:
                die("圖審過是使用者的決定：要帶 --ref 與 --quote 原話", 4)
            write(doc, it)
        else:
            if a.remove:
                it.pop("video", None)
            if a.ref_id:
                if a.ref_id not in (slate() or {}):
                    die("影片帳本查無 %s：先由影片帳本登記" % a.ref_id, 3)
                it["video"] = a.ref_id
            if a.script:
                it["script"] = a.script
            write(doc, it)
    print("✓ %s:%s %s" % (PERSONA, TYPE, a.id))
    write_view(load_yaml(TYPE))
    return 0


def norm(s):
    s = ALIAS.get(s, s)
    return s if s in KEYS else die("階段須為 " + "／".join("%s(%s)" % x for x in STAGES))


if __name__ == "__main__":
    sys.exit(main())
