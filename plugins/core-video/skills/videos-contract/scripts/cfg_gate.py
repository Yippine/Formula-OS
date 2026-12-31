#!/usr/bin/env python3
r"""cfg_gate.py — FormulaReviewGate（教學片 CFG 機械閘，261120 i129）。

使用者回饋。
教學片（帳本 genre＝lesson／lecture〔實驗片除外〕，或主檔 type＝lecture／explainer）不論新做或重出改內容，都要先有
`{製作目錄}/design/formula-def.md`（舊長表模板已封存於 references/archived/），
使用者看過說 OK → `approve --quote` 記下原話與內容指紋；之後內容一改指紋就不符＝要重審。
MiniDefLaw（261120 i140）：正本改為發片帳本 slate.fdef（video_slate.py fdef／review）；fdef state=ok 即過閘，
pending／redo 一律擋（故事片有 fdef 也照擋）；design/formula-def.md 長表停產，只供 002 等已核准舊片沿用。
render.py full 進場呼叫 check，未過 exit 5 擋渲染；寫稿前也先跑 check（video-create Step 0.2、video-update Step 0.5）。

版本對齊：目標版＝製作目錄名 vN（在 {slug}/vN/ 下渲染）≻ 發片帳本 slate.version；formula 的 version 須等於目標版。
重出但內容不變（只換片尾、調速、修字幕）→ `carry --to N --why` 把上一版的通過沿用到新版（理由入檔、check 會印出）。

子命令：
  new   （已退役）只印提示：改走 video_slate.py fdef；--legacy 才產舊長表
  check VIDEO_DIR [--slug S] [--version N] [--json]               exit 0 通過或非教學片｜5 擋（印原因）；
                                                                   PrereqPreludeGate（i143）：前備片未製作／未排前且講稿前 5 行無前情一句 → ⚠（不擋）
  lint  VIDEO_DIR                                                  只查格式（未填格、片長、真理四拍）
  approve VIDEO_DIR --quote 使用者原話                              使用者說 OK 後才准跑：cfg: approved＋指紋
  carry VIDEO_DIR --to N --why 理由                                 內容不變的新版沿用通過
退出碼：0 通過｜2 參數／檔案｜5 閘未過
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_channels as VC  # noqa: E402
import video_slate_order as O  # noqa: E402

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve()
TEMPLATE = HERE.parents[1] / "references" / "archived" / "formula-def-list.template.md"   # 已封存；僅 lint 舊片長表與測試夾具讀
LESSON_TYPES = ("lecture", "explainer")
VDIR = re.compile(r"^v(\d+)$")
FM = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)
REQUIRED_ROWS = ("主原子", "範圍判定", "預估片長", "What", "Why", "How", "演化鏈", "引子", "真理", "人性對應", "接回")
LEN_RE = re.compile(r"(\d{1,2})[:：](\d{2})")
EXIT_BLOCK = 5


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def ai_core():
    return Path.home() / ".ai-core"


def resolve(vd, slug=None):
    """→ (製作根目錄, slug, 目錄版號|None)。{slug}/vN/ 視為同一部的第 N 版。"""
    vd = Path(vd).resolve()
    m = VDIR.match(vd.name)
    root = vd.parent if m else vd
    return root, slug or root.name, (int(m.group(1)) if m else None)


_ITEMS = []   # 最近一次讀到的帳本條目（PrereqPreludeGate 用）


def slate_entry(slug, ledger=None):
    try:
        import yaml
        d = ledger if ledger is not None else yaml.safe_load(
            (ai_core() / "personas" / "ray" / "ledgers" / "video-slate.yaml").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None, {}
    its = d.get("items") or []
    _ITEMS[:] = its
    tops = {x["id"]: x for x in its if x.get("section") == "topics"}
    return next((x for x in its if x.get("section") == "slate" and x.get("video") == slug), None), tops


def main_type(slug):
    for p in (ai_core() / "videos").glob("*/references/%s.md" % slug):
        m = re.search(r"^type:\s*([a-z-]+)", p.read_text(encoding="utf-8", errors="replace"), re.M)
        return m.group(1) if m else None
    return None


def is_lesson(slug, entry, tops, mtype):
    """帳本 genre（同 video_slate_core.genre_of）優先；無條目看主檔 type。"""
    if entry is not None:
        if entry.get("genre"):
            return entry["genre"] == "lesson" or (entry["genre"] == "lecture" and "experiment" not in (entry.get("kind"), entry.get("channel")))
        if str(entry.get("topic") or "").startswith("T-story-"):
            return False
        t = tops.get(entry.get("topic")) or {}
        if t.get("pool") == "image" or entry.get("channel") in VC.IMAGE:
            return False
        return True
    return mtype in LESSON_TYPES


def parse(path):
    txt = Path(path).read_text(encoding="utf-8")
    m = FM.match(txt)
    if not m:
        return {}, txt
    fm = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        if _ and not line.startswith(" "):
            v = v.strip()
            if v.startswith('"'):
                try:
                    v = json.loads(v)
                except ValueError:
                    v = v.strip('"')
            else:
                v = v.split(" #", 1)[0].strip()
            fm[k.strip()] = v
    return fm, m.group(2)


def body_sha(body):
    norm = "\n".join(x.rstrip() for x in body.strip().splitlines())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _row(body, key):
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and key in cells[0]:
            return cells[1]
    return None


def lint(body):
    """→ 問題清單：必填格空白／仍是模板佔位、片長未估或超出 2:30–3:45。"""
    probs = []
    for k in REQUIRED_ROWS:
        v = _row(body, k)
        if v is None:
            probs.append("缺「%s」列" % k)
        elif not v or "{" in v or v in ("—", "-", "…"):
            probs.append("「%s」未填" % k)
    v = _row(body, "預估片長") or ""
    m = LEN_RE.search(v)
    if m:
        s = int(m.group(1)) * 60 + int(m.group(2))
        if not 150 <= s <= 225:
            probs.append("預估片長 %s 不在約 3 分鐘範圍（2:30–3:45；過薄併相鄰原子、過厚拆題）" % m.group(0))
    elif "預估片長" not in " ".join(p for p in probs):
        probs.append("預估片長要寫成 m:ss（例 3:00）")
    return probs


def write_fm(path, fm, body):
    plain = re.compile(r"^[\w.+-]+$")
    lines = ["---"] + ["%s: %s" % (k, v if not isinstance(v, str) or plain.match(v) else json.dumps(v, ensure_ascii=False))
                       for k, v in fm.items()] + ["---", ""]
    Path(path).write_text("\n".join(lines) + "\n" + body.lstrip("\n"), encoding="utf-8")


def fdef_gate(res, fdef, root, slug):
    """MiniDefLaw（i140）：帳本 slate.fdef 是正本。→ True＝已判定（ok 過；redo 或無已核准舊長表的 pending 擋）。"""
    if fdef.get("state") == "ok":
        res["via"] = "slate.fdef"
        return True
    old = root / "design" / "formula-def.md"
    legacy_ok = old.is_file() and parse(old)[0].get("cfg") == "approved"
    if fdef.get("state") == "redo" or (fdef.get("state") == "pending" and not legacy_ok):
        res.update(ok=False, via="slate.fdef")
        res["reason"].append("極簡 formula def 未通過（slate.fdef state: %s）：`video_slate.py review` 送使用者審，OK 後 "
                             "`video_slate.py fdef %s --ok --quote 原話`" % (fdef["state"], slug))
        return True
    return False


def prelude_warn(vd, root, entry):
    """PrereqPreludeGate（261121 i143，只警告不擋）：有前備但前備片未製作／未排前，且講稿前 5 行無前情一句 → warn。
    同時做 NextPreview（i540）：講稿有預告句 → 列出發片序上的下一部請人核對。"""
    vd = Path(vd).resolve()
    cands = [vd / "design" / "script.md"] + sorted(root.glob("v*/design/script.md"), reverse=True) + [root / "design" / "script.md"]
    f = next((c for c in cands if c.is_file()), None)
    try:
        text = f.read_text(encoding="utf-8", errors="replace") if f else ""
        return O.prelude_warn(entry, list(_ITEMS), text) + O.next_preview_warn(entry, list(_ITEMS), text)
    except Exception as e:  # noqa: BLE001 — 警告閘不得讓主閘崩
        return ["前備前情檢查失敗：%s" % e]


_ZH_CULTURE = ("八字", "紫微", "易經", "干支", "節氣", "五行", "民俗", "繞境", "太歲", "佛", "淨土", "念佛", "農曆", "閏月", "命理")


def lang_table(profile_text):
    """creator-profile〈語言規則〉表 → [(關鍵字[], lang|None)]；lang 欄非 `en`／`zh` 開頭＝依場景（None）。"""
    sec = re.search(r"^## 語言規則.*?(?=^## )", profile_text, re.S | re.M)
    rows = []
    for line in (sec.group(0) if sec else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not line.startswith("|") or set(cells[0]) <= set("-: ") or cells[0] == "題材":
            continue
        m = re.match(r"(?:歸\s*`ai-brain`，\s*)?`(en|zh)`", cells[1])
        kws = [k for k in re.split(r"[、，（）()\s；]|→", re.sub(r"`", "", cells[0])) if len(k) >= 2]
        rows.append((kws, m.group(1) if m else None))
    return rows


def film_lang(vd):
    """成片人聲語言：design/spec.py `lang` ≻ design/endcard.yaml `lang` ≻ subs/*.clauses.json voice_lang；不明＝None。"""
    vd = Path(vd)
    for f, rx in ((vd / "design" / "spec.py", r"""['"]lang['"]\s*:\s*['"](en|zh)['"]"""), (vd / "design" / "endcard.yaml", r"""^lang:\s*['"]?(en|zh)"""),):
        if f.is_file():
            m = re.search(rx, f.read_text(encoding="utf-8", errors="replace"), re.M)
            if m:
                return m.group(1)
    for f in sorted((vd / "subs").glob("*.clauses.json")) if (vd / "subs").is_dir() else []:
        try:
            v = json.loads(f.read_text(encoding="utf-8")).get("voice_lang")
        except Exception:  # noqa: BLE001
            v = None
        if v in ("en", "zh"):
            return v
    return None


def lang_verdict(channel, lesson, text, lang, table):
    """VoiceLangGate（i156 W41／W49）純函式 → (fails[], warns[])。
    ai-brain 教學片＝en；表上命中題材且 lang 不符＝FAIL；mind-science 未命中卻用 zh 且非中華文化題＝WARN（預設 en）。故事片依場景，不判。"""
    if not lang or not lesson:
        return [], []
    if channel == "ai-brain":
        return ([] if lang == "en" else ["VoiceLangGate：AI 大腦教學片一律英文人聲（目前 %s）" % lang]), []
    hit = next(((k, v) for kws, v in table for k in kws if v and k in text), None)
    if hit and hit[1] != lang:
        return ["VoiceLangGate：題材「%s」依 creator-profile 語言規則應為 %s，成片是 %s（W49：只有中華文化相關或西方人聽不懂才用中文）" % (hit[0], hit[1], lang)], []
    if not hit and lang == "zh" and not any(k in text for k in _ZH_CULTURE):
        return [], ["VoiceLangGate：題材未列在語言規則表、預設 en，成片卻是 zh；確認是中華文化專屬題材，否則改英文人聲"]
    return [], []


_TITLE_REF = re.compile(r"(下一步|下一集|next)[^\n]{0,12}(請看|看|watch)[^\n]{0,4}[〈《「]([^〉》」]+)[〉》」]", re.I)


def next_channel_warn(vd, channel, items):
    """NextCardSameChannel（i156 W48）：講稿／endcard.yaml 以片名導流到別頻道的片＝WARN（跨頻道走 CrossLaneEvolutionLaw）。"""
    vd = Path(vd); out = []
    txt = "".join(f.read_text(encoding="utf-8", errors="replace") for f in (vd / "design" / "script.md", vd / "design" / "endcard.yaml") if f.is_file())
    for m in _TITLE_REF.finditer(txt):
        name = m.group(3)
        other = next((x for x in items if x.get("section") == "slate" and x.get("channel") not in (None, channel)
                      and name in (str(x.get("title_zh") or "") + str(x.get("title_en") or ""))), None)
        out.append("NextCardSameChannel：「%s」%s；下一步卡只導同頻道延續，跨頻道放說明欄＋口頭「另一個頻道」" %
                   (m.group(0)[:30], "屬 %s 頻道" % other["channel"] if other else "以片名導流（OutroBlock 禁〈片名〉）"))
    return out


def check(vd, slug=None, version=None, ledger=None, mtype=None):
    """→ {ok, lesson, reason[], file, target, carried}。"""
    root, slug, dver = resolve(vd, slug)
    entry, tops = slate_entry(slug, ledger)
    mtype = mtype if mtype is not None else main_type(slug)
    res = {"ok": True, "slug": slug, "lesson": is_lesson(slug, entry, tops, mtype), "reason": [], "file": None}
    res["warn"] = prelude_warn(vd, root, entry)
    try:
        ptxt = _aic_cfg("creator-profile.md", ai_core(), user=True).read_text(encoding="utf-8")
    except OSError:
        ptxt = ""
    ch = (entry or {}).get("channel")
    topic = tops.get((entry or {}).get("topic")) or {}
    text = " ".join(str(x) for x in ((entry or {}).get("title_zh"), (entry or {}).get("title_en"), topic.get("title"), slug) if x)
    lf, lw = lang_verdict(ch, res["lesson"], text, film_lang(vd), lang_table(ptxt))
    res["reason"] += lf; res["warn"] += lw + (next_channel_warn(vd, ch, _ITEMS) if ch else [])
    if fdef_gate(res, (entry or {}).get("fdef") or {}, root, slug) or not res["lesson"]:
        res["ok"] = res["ok"] and not res["reason"]
        return res
    target = version or dver or (entry or {}).get("version")
    res["target"] = target
    f = root / "design" / "formula-def.md"
    res["file"] = str(f)
    if not f.is_file():
        res["reason"].append("教學片缺極簡 formula def：`video_slate.py fdef %s --data '{…}'` 寫進帳本 → `video_slate.py review` 交使用者，"
                             "OK 才寫稿／渲染（舊 `cfg_gate.py new %s` 長表已停產，僅保留舊片）" % (slug, root))
    else:
        fm, body = parse(f)
        if fm.get("cfg") != "approved":
            res["reason"].append("formula def list 未通過（cfg: %s）：送使用者審，說 OK 後 `cfg_gate.py approve --quote`" % fm.get("cfg"))
        elif fm.get("approved_sha") != body_sha(body):
            res["reason"].append("formula 通過後內容又改過（指紋不符）＝要重審")
        if target and str(fm.get("version")).isdigit() and int(fm["version"]) > int(target):
            res["reason"].append("formula 是 v%s，帳本仍記 v%s：重出先 `video_slate.py version %s --bump`（成片檔名才會帶新版號）"
                                 % (fm.get("version"), target, slug))
        elif target and str(fm.get("version")) != str(target):
            res["reason"].append("formula 是 v%s，這次要出 v%s：內容有改→新 formula 重審；內容不變→`cfg_gate.py carry --to %s --why`"
                                 % (fm.get("version"), target, target))
        res["carried"] = fm.get("carried_why")
        res["reason"] += ["格式：" + p for p in lint(body)]
    res["ok"] = not res["reason"]
    return res


def cmd_new(a):
    if not getattr(a, "legacy", False):
        print("✖ cfg_gate.py new 已退役（MiniDefLaw）：改用 `video_slate.py fdef {片 id} --data '{JSON}'` 寫極簡 formula def，"
              "`video_slate.py review {id…}` 產總表送審，OK 後 `fdef --ok --quote`；舊長表只供舊片，需要請加 --legacy", file=sys.stderr)
        return 2
    root, slug, dver = resolve(a.video_dir)
    f = root / "design" / "formula-def.md"
    if f.exists() and not a.force:
        print("✖ 已存在 %s（--force 覆寫）" % f, file=sys.stderr)
        return 2
    entry, _ = slate_entry(slug)
    ver = a.version or dver or (entry or {}).get("version") or 1
    body = TEMPLATE.read_text(encoding="utf-8")
    fm, tbody = parse(TEMPLATE)
    fm.update(video=slug, title=a.title or fm.get("title", ""), version=ver, kind=a.kind, cfg="pending",
              created=datetime.date.today().strftime("%y%m%d"))
    f.parent.mkdir(parents=True, exist_ok=True)
    write_fm(f, fm, (tbody if fm else body).replace("{片名}", fm.get("title") or "{片名}"))
    print("✔ %s（v%s，cfg: pending）→ 填完交使用者審" % (f, ver))
    return 0


def cmd_check(a):
    r = check(a.video_dir, a.slug, a.version)
    for w in r.get("warn") or []:
        print("⚠ %s" % (w if w.startswith(("VoiceLangGate", "NextCardSameChannel", "NextPreview")) else "PrereqPrelude：" + w), file=sys.stderr)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif not r["lesson"]:
        print("✔ CFG：%s 非教學片，不設 formula 審查閘" % r["slug"])
    elif r["ok"]:
        print("✔ CFG：%s v%s formula 已通過%s" % (r["slug"], r.get("target") or "?",
                                              "（沿用上一版：%s）" % r["carried"] if r.get("carried") else ""))
    else:
        print("✖ CFG 擋：%s v%s\n  - %s" % (r["slug"], r.get("target") or "?", "\n  - ".join(r["reason"])), file=sys.stderr)
    return 0 if r["ok"] else EXIT_BLOCK


def cmd_lint(a):
    root, _, _ = resolve(a.video_dir)
    _, body = parse(root / "design" / "formula-def.md")
    probs = lint(body)
    print("\n".join("✖ " + p for p in probs) or "✔ 格式完整")
    return EXIT_BLOCK if probs else 0


def cmd_approve(a):
    root, _, _ = resolve(a.video_dir)
    f = root / "design" / "formula-def.md"
    if not f.is_file():
        print("✖ 無 %s" % f, file=sys.stderr)
        return 2
    if not (a.quote or "").strip():
        print("✖ approve 必須附使用者原話（--quote）", file=sys.stderr)
        return 2
    fm, body = parse(f)
    probs = lint(body)
    if probs:
        print("✖ 格式未完整，不能標通過：\n  - " + "\n  - ".join(probs), file=sys.stderr)
        return EXIT_BLOCK
    fm.update(cfg="approved", approved_sha=body_sha(body), approved_at=now(), approved_quote=a.quote.strip()[:200])
    write_fm(f, fm, body)
    print("✔ %s v%s 已通過（指紋 %s）" % (fm.get("video"), fm.get("version"), fm["approved_sha"]))
    return 0


def cmd_carry(a):
    root, _, _ = resolve(a.video_dir)
    f = root / "design" / "formula-def.md"
    fm, body = parse(f) if f.is_file() else ({}, "")
    if fm.get("cfg") != "approved" or fm.get("approved_sha") != body_sha(body):
        print("✖ 只有已通過且未改過的 formula 才能沿用", file=sys.stderr)
        return EXIT_BLOCK
    fm.update(carried_from=fm.get("version"), version=a.to, carried_why=a.why.strip()[:200], carried_at=now())
    write_fm(f, fm, body)
    print("✔ v%s 沿用 v%s 的通過：%s" % (a.to, fm["carried_from"], fm["carried_why"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cfg_gate.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("video_dir")
    p.add_argument("--version", type=int)
    p.add_argument("--kind", default="new", choices=("new", "remake"))
    p.add_argument("--title")
    p.add_argument("--force", action="store_true")
    p.add_argument("--legacy", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("video_dir")
    p.add_argument("--slug")
    p.add_argument("--version", type=int)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("lint")
    p.add_argument("video_dir")
    p = sub.add_parser("approve")
    p.add_argument("video_dir")
    p.add_argument("--quote", required=True)
    p = sub.add_parser("carry")
    p.add_argument("video_dir")
    p.add_argument("--to", type=int, required=True)
    p.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    return {"new": cmd_new, "check": cmd_check, "lint": cmd_lint, "approve": cmd_approve, "carry": cmd_carry}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
