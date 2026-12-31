#!/usr/bin/env python3
r"""sample_verdict.py — SampleFirstLaw 樣片核可紀錄與機械閘。

律文 SSOT＝video-create/references/sample-gate.formula.md（SampleGate；本檔管「有無使用者核可」＋「樣片是否全片縮影」）。

$$\text{render.py full}（\neg\texttt{--sample}\wedge\neg\texttt{--only}）\Rightarrow\text{check}：
\begin{cases}\text{approved}\vee\text{waived}（\texttt{design/sample-verdict.json}）&\to\text{放行}\\
\text{rejected}&\to\text{擋（exit 6）}\\
\text{豁免}：\text{製作目錄建立日}<\text{SINCE}\;\vee\;\text{已有成片（重渲／換版）}\;\vee\;\text{已排程／已公開}&\to\text{放行}\\
\text{其餘}&\to\text{擋（exit 6）}\end{cases}$$

核可紀錄只由本腳本寫，且 approve／reject／waive 一律要 `--src`（使用者原話出處）
與 `--quote`（原話節錄）；AI 不得在沒有使用者原話時寫 approved。

SampleForm 涵蓋閘（R1／R4，2026-12-20 i194：爆炸循環 v2 樣片只做第 3、5 段沒被擋）：
$$\text{coverage}(S,F)=\text{Parts}(F)\setminus\text{Covered}(S)=\varnothing\;\vee\;\text{PartialWaiver}(F)\;\vee\;\text{Parts}(F)=\varnothing（只警告）$$
  F＝全片製作目錄：--film ≻ S/design/sample-form.json 的 film ≻ S 名 {名}-sample 的兄弟 {名} ≻ S 自己
  Parts(F)：design/parts.json ≻ design/timeline.json shots[].part ≻ design/script.json [].part（第一段＝開場、最後一段＝收尾）
  Covered(S)：motion-log scenes[].part ≻（S≠F）S 自己的段落資料 ≻（--only）幕中點落在哪段 ≻ 整支 comp＝全部 ≻ sample-form.json parts
  render.py full --sample 與 approve 都經 coverage()；缺段 → exit 6；越過只有 partial（使用者原話入檔），無 AI 自放旗標。

子命令：
  check   VIDEO_DIR [--slug S] [--json]                     exit 0 放行｜6 擋（印原因與下一步）
  approve VIDEO_DIR --src ACS/TURN --quote 原話 [--sample 樣片路徑]
  reject  VIDEO_DIR --src ACS/TURN --quote 原話              使用者否決樣片（改完重出樣片再 approve）
  waive   VIDEO_DIR --src ACS/TURN --quote 原話              使用者明說本片免樣片（理由入檔）
  partial VIDEO_DIR --src ACS/TURN --quote 原話              使用者明說本片樣片只做部分段落即可（寫 F/design/sample-form-waiver.json）
  coverage VIDEO_DIR [--only ids] [--film F] [--json]        查樣片是否全片縮影（exit 0｜6）
退出碼：0 通過｜2 參數／檔案｜6 閘未過（含 SampleForm 缺段）
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

SINCE = "261217"          # 生效日（yyMMdd）：製作目錄建立日早於此日＝舊片不追溯
EXIT_BLOCK = 6
REL = Path("design") / "sample-verdict.json"
VDIR = re.compile(r"^v(\d+)$")
DATED = re.compile(r"^(\d{6})-")
SRC_RE = re.compile(r"^[\w.\-]+/[\w.\-]+$")
PASS_STATES = ("approved", "waived")
WAIVER = Path("design") / "sample-form-waiver.json"
FORM = Path("design") / "sample-form.json"
SAMPLE_MAN = Path("work") / "sample.manifest.json"
FILLER = re.compile(r"^(gap|trans|xfade|blank|black)", re.I)   # 段間轉場填充鏡：timeline 常隨手標 part（e1 v2 樣片 gap＝part 0），不算涵蓋該段
FULL_RATIO = 0.95     # 同目錄無 --only：comp 片長 ≥ 全片段落總長 95%＝整支當樣片（自然全涵蓋）


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def resolve(vd):
    """→ (製作根目錄, 版本目錄)。{slug}/vN/ 視為同一部的第 N 版。"""
    vd = Path(vd).resolve()
    return (vd.parent if VDIR.match(vd.name) else vd), vd


def created_yymmdd(root):
    """製作目錄建立日：目錄名 {yyMMdd}- 前綴（new.py 命名）≻ 骨架檔最早 mtime（無日期前綴的舊式目錄）。"""
    m = DATED.match(root.name)
    if m:
        return m.group(1), "dir-name"
    cands = [p for p in (root, root / "design", root / "scenes.json", root / "comp") if p.exists()]
    if not cands:
        return None, None
    ts = min(p.stat().st_mtime for p in cands)
    return datetime.datetime.fromtimestamp(ts).strftime("%y%m%d"), "mtime"


def has_film(root):
    """已有正式成片（任一版 out/*.mp4，不含 .part）＝重渲／換版既有片，不需新樣片。"""
    return any(not p.name.endswith(".part.mp4") for p in root.glob("**/out/*.mp4"))


def air_state(root, vd):
    """PublishedFreezeLaw 判定（帳本既有紀錄）：frozen／scheduled／open；模組不在＝None。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
    try:
        import publish_freeze as pf
        return pf.check(str(vd) if "resources" in vd.parts else root.name).get("state")
    except Exception:  # noqa: BLE001
        return None


def is_short(root):
    """發片帳本 format＝short／micro。帳本根從製作目錄推（{根}/videos/{頻道}/resources/{slug}）；推不出或讀不到＝False。"""
    if len(root.parents) < 4 or root.parent.name != "resources" or root.parents[2].name != "videos":
        return False
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
    try:
        import publish_freeze as pf
        e = pf.find_entry(pf.load_ledger(root.parents[3]), root.name) or {}
    except Exception:  # noqa: BLE001
        return False
    return e.get("format") in ("short", "micro")


def read_verdict(root, vd):
    for d in (vd, root):
        p = d / REL
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8")), p
            except ValueError:
                return {"verdict": "corrupt"}, p
    return None, None


def check(vd, slug=None):
    root, vd = resolve(vd)
    res = {"ok": False, "slug": slug or root.name, "state": "missing", "reason": [], "verdict_file": None}
    if is_short(root):     # 短片整支就是樣片，沒有樣片關（ok-flow-law）
        res.update(ok=True, state="exempt", exempt="short")
        return res
    v, p = read_verdict(root, vd)
    if v is not None:
        res["verdict_file"] = str(p)
        st = v.get("verdict")
        if st in PASS_STATES:
            res.update(ok=True, state=st, src=v.get("src"))
            return res
        if st == "rejected":
            res.update(state="rejected", src=v.get("src"))
            res["reason"].append("使用者否決樣片（%s）：改完重出樣片（render.py full --sample）再送審" % v.get("src"))
            return res
        res["reason"].append("核可紀錄無法判讀（verdict=%r）：重跑 sample_verdict.py approve／reject" % st)
        return res
    day, via = created_yymmdd(root)
    if day and day < SINCE:
        res.update(ok=True, state="exempt", exempt="legacy-dir", created=day, created_via=via)
        return res
    if has_film(root):
        res.update(ok=True, state="exempt", exempt="rerender")
        return res
    air = air_state(root, vd)
    if air in ("frozen", "scheduled"):
        res.update(ok=True, state="exempt", exempt="aired:" + air)
        return res
    res["reason"].append("SampleFirstLaw：整支正式渲染前要先出樣片給使用者審過（建立日 %s ≥ %s，無成片、未排程）" % (day or "?", SINCE))
    return res


# ───────────────────────── SampleForm 涵蓋（R1：全片縮影） ─────────────────────────
def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _key(x):
    return str(x).strip()


def _order(keys):
    ks = list(dict.fromkeys(_key(k) for k in keys if k is not None and _key(k) != ""))
    try:
        return sorted(ks, key=lambda k: float(k))
    except ValueError:
        return ks


def film_dir(vd, film=None):
    """樣片 S 所屬的全片製作目錄 F：--film ≻ sample-form.json film ≻ {名}-sample 兄弟 ≻ S 自己。"""
    vd = Path(vd).resolve()
    if film:
        f = Path(film)
        return (f if f.is_absolute() else (Path.cwd() / f)).resolve(), "--film"
    form = _load(vd / FORM) or {}
    if form.get("film"):
        f = Path(form["film"])
        return (f if f.is_absolute() else vd / f).resolve(), "sample-form.json"
    if vd.name.endswith("-sample"):
        sib = vd.with_name(vd.name[: -len("-sample")])
        if sib.is_dir():
            return sib, "sibling"
    return vd, "self"


def part_spans(d):
    """→ (段落鍵依序, [(t0,t1,part)] 時間區間, 來源)；無段落資料 → ([], [], None)。"""
    d = Path(d)
    pj = (_load(d / "design" / "parts.json") or {}).get("parts")
    tl = _load(d / "design" / "timeline.json") or {}
    shots = [s for s in (tl.get("shots") or []) if isinstance(s, dict) and s.get("part") is not None
             and not FILLER.match(str(s.get("n", "")))]
    spans = [(float(s["t0"]), float(s["t1"]), _key(s["part"])) for s in shots if "t0" in s and "t1" in s]
    if isinstance(pj, dict) and pj:
        if not spans:
            spans = [(float(v[0]), float(v[1]), _key(k)) for k, v in pj.items() if isinstance(v, (list, tuple)) and len(v) == 2]
        return _order(pj.keys()), spans, "design/parts.json"
    if shots:
        return _order(s["part"] for s in shots), spans, "design/timeline.json"
    sc = _load(d / "design" / "script.json")
    if isinstance(sc, list):
        ks = _order(x.get("part") for x in sc if isinstance(x, dict))
        if ks:
            return ks, [], "design/script.json"
    return [], [], None


def _scenes(d, only=None):
    ml = _load(Path(d) / "comp" / "motion-log.json") or {}
    sc = [s for s in (ml.get("scenes") or []) if isinstance(s, dict)]
    if only:
        ids = [i.strip() for i in (only.split(",") if isinstance(only, str) else only) if i.strip()]
        sc = [s for s in sc if s.get("id") in ids]
    return sc, ml


def _by_time(scenes, spans):
    out, unmapped = [], []
    for s in scenes:
        try:
            mid = (float(s["t0"]) + float(s["t1"])) / 2
        except (KeyError, TypeError, ValueError):
            unmapped.append(s.get("id")); continue
        hit = [p for (a, b, p) in spans if a <= mid < b]
        if hit:
            out.append(hit[0])
        else:
            unmapped.append(s.get("id"))
    return _order(out), unmapped


def covered_parts(sd, fd, only=None):
    """樣片 S 實際涵蓋哪些段 → (段落鍵, 依據)；判不出 → (None, 原因)。"""
    sd, fd = Path(sd).resolve(), Path(fd).resolve()
    scenes, ml = _scenes(sd, only)
    if only and not scenes:
        return None, "--only %s 在 comp/motion-log.json 找不到對應幕" % only
    tagged = [s.get("part") for s in scenes if s.get("part") is not None]
    if scenes and len(tagged) == len(scenes):
        return _order(tagged), "comp/motion-log.json scenes[].part"
    own, own_spans, own_src = part_spans(sd)
    if only:
        if not own_spans:
            return None, "--only 幕無法對應到段（%s 缺 design/parts.json 或 timeline.json shots 時間區間）" % sd.name
        got, _ = _by_time(scenes, own_spans)
        return got, "--only 幕中點 × %s 段落時間區間" % sd.name
    if sd != fd:
        if own:
            return own, "%s/%s" % (sd.name, own_src)
    else:
        _, fspans, _ = part_spans(fd)
        span = max((b for (_, b, _) in fspans), default=0) - min((a for (a, _, _) in fspans), default=0)
        dur = float(ml.get("dur") or (_load(sd / "comp" / "page.meta.json") or {}).get("dur") or 0)
        if span and dur >= FULL_RATIO * span:
            return part_spans(fd)[0], "整支 comp 當樣片（%.1f s ≥ 全片 %.1f s × %.0f%%）" % (dur, span, FULL_RATIO * 100)
    declared = (_load(sd / FORM) or {}).get("parts")
    if declared:
        return _order(declared), "%s/design/sample-form.json parts（自報）" % sd.name
    return None, "判不出樣片涵蓋哪些段（%s：comp 不是整支、scenes 無 part、無 sample-form.json parts）" % sd.name


def read_waiver(fd, sd=None):
    for d in [x for x in (fd, sd) if x]:
        w = _load(Path(d) / WAIVER)
        if isinstance(w, dict) and w.get("src") and w.get("quote"):
            return w, str(Path(d) / WAIVER)
    return None, None


def coverage(sd, only=None, film=None):
    """SampleForm R1 涵蓋判定（render.py full --sample 與 approve 共用）。ok=False → exit 6。"""
    sd = Path(sd).resolve()
    fd, via = film_dir(sd, film)
    parts, _, psrc = part_spans(fd)
    res = {"ok": False, "sample_dir": str(sd), "film_dir": str(fd), "film_via": via, "only": only,
           "parts": parts, "parts_src": psrc, "covered": None, "missing": [], "state": None, "reason": []}
    if not fd.is_dir():
        res.update(state="no-film")
        res["reason"].append("全片目錄不存在：%s（--film 或 design/sample-form.json film 指錯）" % fd)
        return res
    if not parts:
        res.update(ok=True, state="no-parts",
                   warn="⚠ SampleForm：%s 無段落資料（design/parts.json／timeline.json shots.part／script.json part），無法機械驗全片縮影；請自查開場＋每段 1 鏡＋收尾" % fd.name)
        return res
    got, basis = covered_parts(sd, fd, only)
    res["basis"] = basis
    if got is None:
        res["state"] = "unknown"
        res["reason"].append(basis)
    else:
        res["covered"] = got
        res["missing"] = [p for p in parts if p not in got]
        if not res["missing"]:
            res.update(ok=True, state="full")
            return res
        res["state"] = "partial"
        res["reason"].append("樣片缺段：%s（全片 %d 段 %s；樣片只有 %s，依據 %s）"
                             % ("、".join(_label(p, parts) for p in res["missing"]), len(parts), "／".join(parts), "／".join(got) or "無", basis))
    w, wp = read_waiver(fd, sd)
    if w:
        res.update(ok=True, state="waived-partial", waiver=wp, src=w.get("src"))
    return res


def _label(p, parts):
    if p == parts[0]:
        return "%s（開場）" % p
    if p == parts[-1]:
        return "%s（收尾）" % p
    return p


def coverage_message(r):
    return ("✖ SampleForm 擋樣片（%s → 全片 %s，%s）：\n  - %s\n"
            "  規則：樣片＝全片縮影（開場定場＋第 1 段實速講解＋其餘每段 1 個關鍵鏡＋收尾），"
            "video-create/references/sample-gate.formula.md R1 SampleForm（D78.1）／R4 MechGate\n"
            "  下一步：補齊缺段的關鍵鏡重出樣片；使用者明說「這部樣片只看某幾段就好」才可 "
            "sample_verdict.py partial <全片目錄> --src {acs}/{turn} --quote 原話（AI 不得自擬）"
            % (Path(r["sample_dir"]).name, Path(r["film_dir"]).name, r["state"], "\n  - ".join(r["reason"]) or "未涵蓋"))


def find_samples(root, vd, sample=None):
    """approve 要驗的樣片製作目錄（含 work/sample.manifest.json）：--sample 路徑 ≻ 本目錄 ≻ {名}-sample 兄弟。"""
    cands = []
    if sample:
        p = Path(sample)
        p = p if p.is_absolute() else (vd / p)
        for d in [p] + list(p.parents):
            if (d / SAMPLE_MAN).is_file():
                cands.append(d.resolve()); break
    for d in (vd, root, vd.with_name(vd.name + "-sample"), root.with_name(root.name + "-sample")):
        if (d / SAMPLE_MAN).is_file() and d.resolve() not in cands:
            cands.append(d.resolve())
    return cands


def approve_coverage(root, vd, sample=None):
    """approve 前驗樣片全片縮影 → (ok, 紀錄, 訊息)。全片有段落資料卻找不到 render.py 樣片 manifest＝擋（ffmpeg 等旁路出的樣片驗不到）。"""
    parts = part_spans(vd)[0] or part_spans(root)[0]
    cands = find_samples(root, vd, sample)
    if not cands:
        w, wp = read_waiver(vd, root)
        if not parts:
            return True, {"state": "no-parts"}, None
        if w:
            return True, {"state": "waived-partial", "waiver": wp}, None
        return False, None, ("✖ SampleForm 拒寫 approved：%s 有 %d 段，但找不到 render.py full --sample 產生的 work/sample.manifest.json"
                             "（本目錄、{名}-sample 兄弟、--sample 路徑皆無），無法驗樣片是否全片縮影。\n"
                             "  規則：video-create/references/sample-gate.formula.md R1 SampleForm／R4 MechGate\n"
                             "  下一步：用 render.py full <vd> --sample 出樣片（同目錄或 {名}-sample）再 approve；"
                             "使用者明說只看部分段落 → sample_verdict.py partial" % (vd.name, len(parts)))
    for sd in cands:
        man = _load(sd / SAMPLE_MAN) or {}
        only = (man.get("sample_form") or {}).get("only")
        r = coverage(sd, only=only, film=str(vd) if sd != vd else None)
        rec = {k: r.get(k) for k in ("state", "parts", "covered", "missing", "basis", "waiver") if r.get(k) is not None}
        rec["sample_dir"] = str(sd)
        if not r["ok"]:
            return False, rec, coverage_message(r).replace("擋樣片", "拒寫 approved")
        return True, rec, r.get("warn")
    return True, None, None


def block_message(r):
    return ("✖ 樣片閘擋渲染（%s，%s）：\n  - %s\n  下一步：render.py full <vd> --sample（或 --only 幾幕）＋render.py stills <vd> auto（全鏡定格表）"
            " → 交使用者審 → 使用者說 OK 後 sample_verdict.py approve <vd> --src {acs}/{turn} --quote 原話"
            % (r["slug"], r["state"], "\n  - ".join(r["reason"]) or "未核可"))


def write(vd, verdict, src, quote, sample=None):
    if not src or not SRC_RE.match(src):
        sys.exit("✖ --src 必填且須為使用者原話出處 {acs}/{turn}（例 260101-demo-d392d3/077）")
    if not quote or not quote.strip():
        sys.exit("✖ --quote 必填：使用者原話節錄（不得由 AI 自擬）")
    root, vd = resolve(vd)
    if not vd.is_dir():
        print("✖ 製作目錄不存在：%s" % vd, file=sys.stderr)
        sys.exit(2)
    rec = {"verdict": verdict, "at": now(), "src": src, "quote": quote.strip(), "by": "sample_verdict.py"}
    if verdict == "approved":   # SampleForm（R1／R4）：樣片不是全片縮影 → 拒寫 approved
        ok, form, msg = approve_coverage(root, vd, sample)
        if msg:
            print(msg, file=sys.stderr)
        if not ok:
            return EXIT_BLOCK
        if form:
            rec["sample_form"] = form
    p = vd / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    if sample:
        rec["sample"] = sample
    old, _ = read_verdict(root, vd)
    if old and old.get("verdict") in ("approved", "rejected", "waived"):
        rec["history"] = (old.get("history") or []) + [{k: old.get(k) for k in ("verdict", "at", "src")}]
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("✔ %s → %s（%s）" % (verdict, p, src))
    refresh_board(vd)
    if verdict == "approved":
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
        try:
            import ok_flow
            print(ok_flow.next_line("sample", root.name))
        except ImportError:
            pass
    return 0


def refresh_board(vd):
    """VideoBoardLaw：裁定後重產使用者看的影片帳本頁（製作目錄在 {根}/videos/{頻道}/resources/ 下才做；失敗不影響裁定）。"""
    ps = vd.parts
    if "resources" not in ps or ps.index("resources") < 3 or ps[ps.index("resources") - 2] != "videos":
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "videos-contract" / "scripts"))
    try:
        import video_slate_board
    except ImportError:
        return
    video_slate_board.refresh(Path(*ps[:ps.index("resources") - 2]))


def write_partial(vd, src, quote, film=None):
    """使用者原話：本片樣片只做部分段落即可 → F/design/sample-form-waiver.json（render --sample 與 approve 都認）。"""
    if not src or not SRC_RE.match(src):
        sys.exit("✖ --src 必填且須為使用者原話出處 {acs}/{turn}（例 260101-demo-d392d3/203）")
    if not quote or not quote.strip():
        sys.exit("✖ --quote 必填：使用者原話節錄（不得由 AI 自擬）")
    fd, _ = film_dir(vd, film)
    if not fd.is_dir():
        print("✖ 全片目錄不存在：%s" % fd, file=sys.stderr)
        sys.exit(2)
    p = fd / WAIVER
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"waiver": "partial-sample", "at": now(), "src": src, "quote": quote.strip(), "by": "sample_verdict.py"},
                            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("✔ partial → %s（%s）" % (p, src))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sample_verdict.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("video_dir")
    c.add_argument("--slug")
    c.add_argument("--json", action="store_true")
    cv = sub.add_parser("coverage")
    cv.add_argument("video_dir")
    cv.add_argument("--only")
    cv.add_argument("--film")
    cv.add_argument("--json", action="store_true")
    pw = sub.add_parser("partial")
    pw.add_argument("video_dir")
    pw.add_argument("--src", required=True, help="使用者原話出處 {acs}/{turn}")
    pw.add_argument("--quote", required=True, help="使用者原話節錄（明說樣片只看部分段落即可）")
    pw.add_argument("--film")
    for name in ("approve", "reject", "waive"):
        w = sub.add_parser(name)
        w.add_argument("video_dir")
        w.add_argument("--src", required=True, help="使用者原話出處 {acs}/{turn}")
        w.add_argument("--quote", required=True, help="使用者原話節錄")
        if name == "approve":
            w.add_argument("--sample", help="審過的樣片檔（相對製作目錄）")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        r = check(a.video_dir, a.slug)
        if a.json:
            print(json.dumps(r, ensure_ascii=False))
        elif r["ok"]:
            print("✔ 樣片閘：%s%s" % (r["state"], "（%s）" % r.get("exempt") if r.get("exempt") else ""))
        else:
            print(block_message(r), file=sys.stderr)
        return 0 if r["ok"] else EXIT_BLOCK
    if a.cmd == "coverage":
        r = coverage(a.video_dir, a.only, a.film)
        if a.json:
            print(json.dumps(r, ensure_ascii=False))
        elif r["ok"]:
            print(r.get("warn") or "✔ SampleForm：%s%s" % (r["state"], "（%s）" % r.get("src") if r.get("src") else ""))
        else:
            print(coverage_message(r), file=sys.stderr)
        return 0 if r["ok"] else EXIT_BLOCK
    if a.cmd == "partial":
        return write_partial(a.video_dir, a.src, a.quote, a.film)
    verdict = {"approve": "approved", "reject": "rejected", "waive": "waived"}[a.cmd]
    return write(a.video_dir, verdict, a.src, a.quote, getattr(a, "sample", None))


if __name__ == "__main__":
    sys.exit(main())
