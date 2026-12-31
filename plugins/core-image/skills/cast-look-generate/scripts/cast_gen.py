#!/usr/bin/env python3
"""cast-look-generate：依角色造型帳圖庫判缺 → 產下一批姿勢／動作表情 prompt（含節慶旗標）。

  where                      圖庫目錄與來源（--pool ≻ env CAST_LOOK_POOL_DIR ≻ 使用者人格 cast_look_pool_dir ≻ 情境推斷）
  status [--char C] [--json] 各角色 theme×kind 計數（已生／待生）與門檻
  next   [--char C] [--json] 下一批建議（SufficiencyGate：priority 序第一個不足的 theme；全足夠＝free）
  scaffold --char C --sheet pose|actexp|duo [--theme T | --festival ID [--year Y] [--renew]] [--split A,E]
                             寫 {char}-{sheet}[-{theme}|-fest-{id}-{year}]-b{NN}.prompt.md（status: draft，描述留 TODO 給 AI 填）
  check PROMPT [--mark-ready] 驗 TODO 清空、格數＝版型、標籤不重複既有清單；通過可改 status: ready
  desk PROMPT [--wave N | --new-wave]   複製參考圖（編號＝上傳順序）＋prompt 到桌面上傳包
  festivals [--year Y]       全節慶：主日｜造型期｜連假窗｜生成提醒窗
  festival-due [--today D] [--horizon N]   接下來該先生的節慶（含每角色 pose／actexp 配額狀態）
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from castlib import REF, load_yaml, read_fm, write_atomic  # noqa: E402
from festivals import festival_doc, festival_quota, festival_window, festivals_due, print_due, print_table  # noqa: E402,F401

HERE = Path(__file__).resolve().parent
POOL_CFG = "cast-pool.yaml"
ENV_KEY, PERSONA_KEY = "CAST_LOOK_POOL_DIR", "cast_look_pool_dir"
TODO = "TODO"
SHEETS = ("pose", "actexp", "duo")   # duo＝跨角色 sheet（cast-pool.yaml pairs 區，鍵 host+uu）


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


def _import_from(name, kind, mod):
    for d in _xpkg_dirs(name, HERE.parents[2], kind):
        f = d / mod if kind == "skills" else d
        if f.is_file():
            sys.path.insert(0, str(f.parent))
            try:
                return __import__(f.stem)
            except (Exception, SystemExit):  # noqa: BLE001 — 外包載入失敗只降級
                return None
    return None


def aicore_root():
    return Path(os.environ.get("AI_CORE_ROOT") or Path.home() / ".ai-core")




# ── 圖庫目錄解析（PersonaPathKeyLaw）────────────────────────────────────────────

def _abs(v, root):
    p = Path(os.path.expanduser(str(v)))
    return p if p.is_absolute() else root / p


def infer_context(cwd, root):
    """cwd 在 .ai-core 的 tasks／projects／notes 底下 → 該容器 references/cast-look-pool；否則 notes/work。"""
    try:
        rel = Path(cwd).resolve().relative_to(root.resolve())
    except ValueError:
        rel = None
    if rel is None:
        # 從 repo 內的 .ai-core 符號連結進來
        for d in [Path(cwd), *Path(cwd).parents]:
            if (d / ".ai-core").exists():
                try:
                    rel = Path(cwd).relative_to(d / ".ai-core")
                except ValueError:
                    rel = None
                break
    parts = rel.parts if rel else ()
    if len(parts) >= 2 and parts[0] in ("tasks", "projects", "notes"):
        return root / parts[0] / parts[1] / "references" / "cast-look-pool", "context:%s" % parts[0]
    return root / "notes" / "work" / "references" / "cast-look-pool", "context:default"


def resolve_pool(cli=None, cwd=None, root=None):
    root = root or aicore_root()
    if cli:
        return _abs(cli, root), "cli"
    if os.environ.get(ENV_KEY):
        return _abs(os.environ[ENV_KEY], root), "env:%s" % ENV_KEY
    pp = _import_from("persona_paths.py", "hooks", None)
    if pp is not None and hasattr(pp, "user_setting"):
        v = pp.user_setting(root, PERSONA_KEY)
        if v:
            return _abs(v, root), "persona:%s" % PERSONA_KEY
    return infer_context(cwd or Path.cwd(), root)


def load_pool(pool):
    f = Path(pool) / POOL_CFG
    if not f.is_file():
        sys.exit("✗ %s 無 %s（角色版型與參考圖設定）；請從既有圖庫複製一份改角色段，或用 --pool 指到既有圖庫" % (pool, POOL_CFG))
    cfg = load_yaml(f)
    for k, v in (cfg.get("pairs") or {}).items():   # 跨角色 sheet 視為偽角色（pair: True），其餘流程共用
        cfg.setdefault("characters", {})[k] = dict(v, pair=True)
    return cfg


def real_chars(cfg):
    return [k for k, c in cfg["characters"].items() if not c.get("pair")]


# ── 盤點 ──────────────────────────────────────────────────────────────────────



def gallery_prompts(cfg):
    """各角色圖庫已登記 prompt 檔名集合（cast-look-ledger gallery 段）；讀不到 → 空集合（只靠 prompt status）。"""
    cl = _import_from("cast-look-ledger", "skills", "scripts/cast_look.py")
    out = {}
    for code, c in (cfg.get("characters") or {}).items():
        names = set()
        if cl is not None and c.get("persona"):
            try:
                names = {Path(r.get("prompt") or "").name for r in cl.gallery_rows(c["persona"])}
            except SystemExit:
                pass
        out[code] = names
    return out


def prompt_state(fm, name, reg):
    if name in reg or fm.get("status") == "generated":
        return "generated"
    return "planned"


def inventory(pool, cfg, reg=None):
    """每格一筆：char, kind, view, theme, festival, label, state（generated｜planned｜rejected；rejected 不計數但仍比對防重複）, src。"""
    reg = gallery_prompts(cfg) if reg is None else reg
    rows, has_slots = [], set()
    for p in sorted(Path(pool).glob("*.prompt.md")):
        fm, _ = read_fm(p)
        code = fm.get("char") or p.name.split("-")[0]
        if not fm.get("slots"):
            continue
        has_slots.add(p.name)
        st = prompt_state(fm, p.name, reg.get(code, set()))
        for s in fm["slots"]:
            rows.append({"char": code, "kind": s.get("kind"), "view": s.get("view") or "front",
                         "theme": fm.get("theme") or "daily", "festival": fm.get("festival"), "year": fm.get("year"),
                         "sheet": fm.get("sheet"), "label": s.get("label"), "state": "rejected" if s.get("rejected") else st, "src": p.name})
    for code, items in (cfg.get("inventory") or {}).items():
        for s in items:
            src = s.get("src") or "legacy"
            if src in has_slots:
                continue
            if src == "legacy":
                st = "generated"
            else:
                f = Path(pool) / src
                fm = read_fm(f)[0] if f.is_file() else {}
                st = prompt_state(fm, src, reg.get(code, set()))
            rows.append({"char": code, "kind": s["kind"], "view": s.get("view") or "front", "theme": s.get("theme") or "daily",
                         "festival": None, "year": None, "sheet": None, "label": s["label"], "state": "rejected" if s.get("rejected") else st, "src": src})
    return rows


def char_kinds(c):
    return {s: list(dict.fromkeys(c["sheets"][s]["layout"])) for s in SHEETS if s in c.get("sheets", {})}


def tally(rows, code, c, tax):
    """→ {theme: {"need": {...}, "have": {...}, "planned": {...}, "deficit": {...}}}；daily 以 kind 計，其餘以 sheet 格數計。"""
    kinds = tax["kinds"]
    sk = char_kinds(c)
    size = {s: len(c["sheets"][s]["layout"]) for s in sk}
    mine = [r for r in rows if r["char"] == code and not r.get("festival")]
    out = {}
    for tid, t in sorted(tax["themes"].items(), key=lambda kv: kv[1]["priority"]):
        if (t.get("scope") == "pair") != bool(c.get("pair")):
            continue   # duo 只給 pairs；pairs 只算 duo
        if tid == "daily":
            keys = [k for s in sk for k in sk[s]]
            need = {k: t["threshold"].get(k, 0) for k in keys}
            sel = [r for r in mine if r["theme"] == "daily" and r["view"] != "back"]
            key = lambda r: r["kind"]  # noqa: E731
        else:
            keys = list(sk)
            need = {s: t["threshold"].get(s, 0) * size[s] for s in keys}
            sel = [r for r in mine if (r["view"] == "back" and r["theme"] != "turnaround" if tid == "back" else r["theme"] == tid)]
            key = lambda r: kinds.get(r["kind"], {}).get("sheet")  # noqa: E731
        have = {k: sum(1 for r in sel if key(r) == k and r["state"] == "generated") for k in keys}
        plan = {k: sum(1 for r in sel if key(r) == k and r["state"] == "planned") for k in keys}
        out[tid] = {"label": t["label"], "tier": t["tier"], "need": need, "have": have, "planned": plan,
                    "deficit": {k: max(0, need[k] - have[k] - plan[k]) for k in keys}}
    return out


def recommend(rows, code, c, tax):
    tl = tally(rows, code, c, tax)
    kinds = tax["kinds"]
    for tid, t in tl.items():
        if not any(t["deficit"].values()):
            continue
        if tid == "daily":
            score = {}
            for s, ks in char_kinds(c).items():
                need = sum(t["need"][k] for k in ks) or 1
                score[s] = sum(t["deficit"][k] for k in ks) / need
        else:
            score = {s: t["deficit"][s] / max(1, t["need"][s]) for s in t["deficit"]}
        sheet = max(score, key=lambda s: (score[s], s == "pose"))
        return {"char": code, "mode": "gap", "theme": tid, "sheet": sheet, "why": "%s 不足：%s" % (
            t["label"], "、".join("%s 缺 %d" % (kinds[k]["label"] if k in kinds else k, v) for k, v in t["deficit"].items() if v))}
    ratio = {tid: (sum(t["have"].values()) + sum(t["planned"].values())) / max(1, sum(t["need"].values())) for tid, t in tl.items()}
    low = min(ratio, key=ratio.get)
    return {"char": code, "mode": "free", "theme": low, "sheet": None,
            "why": "所有類型皆達門檻 → AI 自選（建議最少的 %s，或在 taxonomy.yaml 新增類型）" % tl[low]["label"]}


# ── scaffold／check／desk ────────────────────────────────────────────────────

def next_batch(pool, code, sheet):
    n = [int(m.group(1)) for p in Path(pool).glob("%s-%s-*.prompt.md" % (code, sheet))
         for m in [re.search(r"-b(\d+)\.prompt\.md$", p.name)] if m]
    return "%02d" % (max(n + [0]) + 1)


def _q(s):
    return json.dumps(s, ensure_ascii=False)


def _layout(sh, tax, theme, split):
    layout = list(sh["layout"])
    if not split:
        return layout
    a, e = split
    if a + e != len(layout):
        sys.exit("✗ --split 合計須＝%d 格" % len(layout))
    flex = (tax["themes"].get(theme) or {}).get("flex_actexp")
    if not flex:
        sys.exit("✗ theme %s 不允許改 actexp 比例（只有 back 可）" % theme)
    if not (flex["action"][0] <= a <= flex["action"][1] and flex["expression"][0] <= e <= flex["expression"][1]):
        sys.exit("✗ --split 超出 %s 允許範圍 %s" % (theme, flex))
    return ["action"] * a + ["expression"] * e


def _views(tax, theme, n):
    """每格 view：back→全 back；有 views 的 theme（turnaround）依序均分；其餘 front。"""
    if theme == "back":
        return ["back"] * n
    vs = (tax["themes"].get(theme) or {}).get("views")
    return [vs[i * len(vs) // n] for i in range(n)] if vs else ["front"] * n


def _slots(layout, sheet, views):
    slots, cnt = [], {}
    for i, k in enumerate(layout):
        view = views[i]
        cnt[k] = cnt.get(k, 0) + 1
        code = ("A%d" % cnt[k] if k == "action" else "E%d" % cnt[k]) if sheet == "actexp" else "F%d" % (i + 1)
        slots.append({"code": code, "kind": k, "view": view, "label": TODO})
    return slots


def _frontmatter(pool, cfg, tax, code, sheet, theme, fest, year, batch, slots, layout):
    c, sh = cfg["characters"][code], cfg["characters"][code]["sheets"][sheet]
    tag = ("・%s" % fest["name"]) if fest else ("" if theme == "daily" else "・%s" % tax["themes"][theme]["label"])
    kinds_zh = "＋".join("%d %s" % (layout.count(k), tax["kinds"][k]["label"]) for k in dict.fromkeys(layout))
    fm = ["---",
          "title: %s" % _q("%s・%s%s 第 %s 批（%s）" % (c.get("label", code), {"pose": "姿勢", "actexp": "動作表情", "duo": "雙人同框"}[sheet], tag, batch, kinds_zh)),
          "status: draft   # draft→AI 填完 TODO 並 check --mark-ready→ready→生圖後填 result、gallery 登記→generated",
          'batch: "%s"' % batch, "char: %s" % code, "sheet: %s" % sheet, "theme: %s" % theme]
    fm += ["festival: %s" % fest["id"], "year: %d" % year] if fest else []
    fm += ["mode: new-chat-single-type   # 開新對話，只做這一種圖", "generator: %s" % cfg.get("generator", "OpenAI image"), "refs:"]
    for n, r in enumerate(sh["refs"], 1):
        fm += ["  - order: %d" % n, "    role: %s" % r["role"], "    path: %s" % (Path(pool) / r["file"])]
    fm += ["slots:   # 每格一條：label＝中文短名（進既有清單比對），kind／view 固定；生圖後剔除格加 rejected: true"]
    fm += ["  - {code: %s, kind: %s, view: %s, label: %s}" % (s["code"], s["kind"], s["view"], s["label"]) for s in slots]
    return fm + ["result: []", "---", ""]


def _theme_line(tax, theme, fest):
    if fest:
        return ["%s 譯成英文並具體化 — Festival theme: %s；服飾 %s；道具 %s；色系 %s；氛圍 %s。" % (
            TODO, fest["name"], fest.get("outfit", ""), fest.get("props", ""), fest.get("palette", ""), fest.get("mood", "")), ""]
    if theme == "daily":
        return []
    t = tax["themes"][theme]
    return ["%s 譯成英文並具體化 — Theme: %s。%s" % (TODO, t["label"], t.get("note", "")), ""]


def _body(sh, sheet, slots, layout, costume, theme_lines, show_view=False):
    lt = sh["layout_text"]
    if layout != list(sh["layout"]):
        lt = "%s 依 split %d 動作＋%d 表情改寫版面分區：%s" % (TODO, layout.count("action"), layout.count("expression"), lt)
    body = [sh["intro"] + " " + (sh["lock_costume"] if costume else sh["lock"]), "", lt, ""] + theme_lines
    pos, en = sh.get("positions") or [], sh.get("label_en") or {}
    for i, s in enumerate(slots):
        if sheet == "actexp" and s["code"] in ("A1", "E1"):
            body += ([] if s["code"] == "A1" else [""]) + [sh["action_head" if s["code"] == "A1" else "expression_head"]]
        body.append(sh["slot_fmt"].format(n=i + 1, code=s["code"], kind_en=en.get(s["kind"], s["kind"]),
                                          pos=pos[i] if i < len(pos) else "",
                                          desc=TODO + ("（%s view）" % s["view"] if show_view else "")))
    return body + ["", sh["style"], sh["negative"], ""]


def build_prompt(pool, cfg, tax, code, sheet, theme="daily", fest=None, year=None, split=None, batch="01"):
    sh = cfg["characters"][code]["sheets"][sheet]
    layout = _layout(sh, tax, theme, split if sheet == "actexp" else None)
    slots = _slots(layout, sheet, _views(tax, theme, len(layout)))
    fm = _frontmatter(pool, cfg, tax, code, sheet, theme, fest, year, batch, slots, layout)
    body = _body(sh, sheet, slots, layout, bool(fest) or theme == "cosplay", _theme_line(tax, theme, fest),
                 show_view=bool((tax["themes"].get(theme) or {}).get("views")))
    return "\n".join(fm + body)


def cmd_scaffold(a, pool, cfg, tax):
    if a.char not in cfg["characters"]:
        sys.exit("✗ 無角色 %s（cast-pool.yaml characters：%s）" % (a.char, ", ".join(cfg["characters"])))
    c = cfg["characters"][a.char]
    if bool(c.get("pair")) != (a.sheet == "duo"):
        sys.exit("✗ duo sheet 只用於 pairs 區的跨角色鍵（例 host+uu），其餘角色用 pose／actexp")
    if a.sheet not in c["sheets"]:
        sys.exit("✗ %s 無 %s 版型" % (a.char, a.sheet))
    fest, year, theme = None, None, a.theme or ("duo" if c.get("pair") else "daily")
    if c.get("pair") and (a.festival or theme != "duo"):
        sys.exit("✗ 跨角色 sheet 只能用 theme duo，不支援節慶")
    if a.festival:
        doc = festival_doc()
        fest = next((f for f in doc["festivals"] if f["id"] == a.festival), None)
        if not fest:
            sys.exit("✗ 無節慶 %s（festivals 看清單）" % a.festival)
        if fest.get("enabled") is False:
            sys.exit("✗ %s 設為不換造型（enabled: false）" % fest["name"])
        year = a.year or dt.date.today().year
        q = festival_quota(pool, fest["id"]).get((a.char, a.sheet), [])
        if year in q or (q and not a.renew):
            sys.exit("✗ FestivalQuota：%s %s %s 已有 %s 年版（每節慶每角色限 1 張 pose＋1 張 actexp）；沿用舊版，要換新加 --renew" % (
                a.char, a.sheet, fest["name"], ",".join(map(str, q))))
        theme = "festival"
    elif theme not in tax["themes"] or (theme == "duo") != bool(c.get("pair")):
        sys.exit("✗ theme 須為 %s" % ", ".join(tax["themes"]))
    split = tuple(int(x) for x in a.split.split(",")) if a.split else None
    batch = next_batch(pool, a.char, a.sheet)
    mid = ("-fest-%s-%d" % (fest["id"], year)) if fest else ("" if theme == "daily" or c.get("pair") else "-%s" % theme)
    out = Path(pool) / ("%s-%s%s-b%s.prompt.md" % (a.char, a.sheet, mid, batch))
    write_atomic(out, build_prompt(pool, cfg, tax, a.char, a.sheet, theme, fest, year, split, batch))
    rows = inventory(pool, cfg)
    sk = set(cfg["characters"][a.char]["sheets"][a.sheet]["layout"])
    print("✓ %s" % out)
    print("既有標籤（同角色同類，勿重複）：")
    for k in sk:
        print("  %s：%s" % (tax["kinds"][k]["label"], "、".join(r["label"] for r in rows if r["char"] == a.char and r["kind"] == k and not r.get("festival") and r["label"] != TODO)))
    print("下一步：填 TODO（slots.label 中文、各格描述英文：姿勢＋臉部肌肉細節、每格表情不同）→ check --mark-ready → desk")


def cmd_check(a, pool, cfg, tax):
    p = Path(a.prompt)
    fm, text = read_fm(p)
    errs, warns = [], []
    if TODO in text:
        errs.append("仍有 %d 處 TODO" % text.count(TODO))
    c = cfg["characters"].get(fm.get("char"))
    if not c:
        errs.append("frontmatter char 不在 cast-pool.yaml")
    else:
        sh = c["sheets"].get(fm.get("sheet"))
        slots = fm.get("slots") or []
        if not sh or len(slots) != len(sh["layout"]):
            errs.append("slots 格數 %d ≠ 版型 %s" % (len(slots), len(sh["layout"]) if sh else "?"))
        if fm.get("theme") != "back" and sh and [s.get("kind") for s in slots] != list(sh["layout"]):
            errs.append("slots kind 序與版型不符（只有 back 可 --split）")
        for r in sh.get("refs", []) if sh else []:
            if not (Path(pool) / r["file"]).is_file():
                errs.append("參考圖不存在：%s" % r["file"])
        labels = [s.get("label") for s in slots]
        if len(set(labels)) != len(labels):
            errs.append("同張內標籤重複")
        old = {(r["kind"], r["label"]) for r in inventory(pool, cfg) if r["char"] == fm.get("char") and r["src"] != p.name}
        warns += ["與既有清單同名：%s（%s）" % (s.get("label"), s.get("kind")) for s in slots if (s.get("kind"), s.get("label")) in old]
        n_lines = len(re.findall(r"^(?:Figure \d+|[AE]\d+ )", text, re.M))
        if n_lines != len(slots):
            errs.append("內文格描述 %d 行 ≠ slots %d" % (n_lines, len(slots)))
    for w in warns:
        print("⚠ " + w)
    for e in errs:
        print("✗ " + e)
    if errs:
        return 1
    if a.mark_ready and fm.get("status") == "draft":
        write_atomic(p, re.sub(r"^status: draft\b.*$", "status: ready   # 待生成；生圖後填 result、gallery 登記並改 generated", text, count=1, flags=re.M))
        print("✓ status → ready")
    print("✓ check 通過")
    return 0


def desk_dir(cfg, wave=None, new=False):
    tpl = cfg.get("desk_dir")
    if not tpl:
        sys.exit("✗ cast-pool.yaml 無 desk_dir")
    if "{wave}" not in tpl:
        return Path(tpl)
    have = [int(m.group(1)) for p in Path(tpl).parent.glob(Path(tpl).name.replace("{wave}", "*"))
            for m in [re.search(r"(\d+)$", p.name)] if m]
    w = wave or ((max(have + [0]) + 1) if new else max(have + [1]))
    return Path(tpl.replace("{wave}", str(w)))


def cmd_desk(a, pool, cfg):
    p = Path(a.prompt)
    fm, text = read_fm(p)
    if fm.get("status") not in ("ready", "generated"):
        sys.exit("✗ 先 check --mark-ready（status 現為 %s）" % fm.get("status"))
    stem = p.name[: -len(".prompt.md")]
    d = desk_dir(cfg, a.wave, a.new_wave) / stem
    d.mkdir(parents=True, exist_ok=True)
    for r in fm.get("refs") or []:
        src = Path(r["path"])
        shutil.copy2(src, d / ("%d-%s" % (r["order"], src.name)))
    shutil.copy2(p, d / p.name)
    print("✓ 桌面上傳包：%s" % d)


# ── 輸出 ──────────────────────────────────────────────────────────────────────

def chars_of(cfg, a):
    cs = list(cfg["characters"])
    return [a.char] if getattr(a, "char", None) else cs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", help="圖庫目錄（覆寫一切設定）")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("where")
    for n in ("status", "next"):
        s = sp.add_parser(n); s.add_argument("--char"); s.add_argument("--json", action="store_true")
    s = sp.add_parser("scaffold"); s.add_argument("--char", required=True); s.add_argument("--sheet", required=True, choices=SHEETS)
    s.add_argument("--theme"); s.add_argument("--festival"); s.add_argument("--year", type=int); s.add_argument("--renew", action="store_true")
    s.add_argument("--split", help="back theme 的 actexp 動作,表情 格數（例 6,4）")
    s = sp.add_parser("check"); s.add_argument("prompt"); s.add_argument("--mark-ready", action="store_true")
    s = sp.add_parser("desk"); s.add_argument("prompt"); s.add_argument("--wave", type=int); s.add_argument("--new-wave", action="store_true")
    s = sp.add_parser("festivals"); s.add_argument("--year", type=int)
    s = sp.add_parser("festival-due"); s.add_argument("--today"); s.add_argument("--horizon", type=int, default=45); s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    tax = load_yaml(REF / "taxonomy.yaml")
    pool, src = resolve_pool(a.pool)
    if a.cmd == "where":
        print("%s\t%s\t%s" % (pool, src, "存在" if (pool / POOL_CFG).is_file() else "無 %s" % POOL_CFG))
        return 0
    if a.cmd == "festivals":
        return print_table(festival_doc(), a.year or dt.date.today().year)
    cfg = load_pool(pool)
    if a.cmd == "festival-due":
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        rows = festivals_due(festival_doc(), today, a.horizon, pool, real_chars(cfg))
        print(json.dumps(rows, ensure_ascii=False, indent=1)) if a.json else print_due(rows)
        return 0
    if a.cmd in ("status", "next"):
        rows = inventory(pool, cfg)
        res = {}
        for code in chars_of(cfg, a):
            c = cfg["characters"][code]
            res[code] = tally(rows, code, c, tax) if a.cmd == "status" else recommend(rows, code, c, tax)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
            return 0
        for code, v in res.items():
            if a.cmd == "next":
                cmd = ("scaffold --char %s --sheet %s%s" % (code, v["sheet"], "" if v["theme"] == "daily" else " --theme %s" % v["theme"])) if v["sheet"] else "（AI 自選 theme／sheet）"
                print("%s｜%s｜%s｜→ %s" % (code, v["mode"], v["why"], cmd))
                continue
            print("## %s\n| theme | 級 | 項 | 門檻 | 已生 | 待生 | 缺 |\n|---|---|---|---|---|---|---|" % code)
            for tid, t in v.items():
                for k in t["need"]:
                    lab = tax["kinds"][k]["label"] if k in tax["kinds"] else k
                    print("| %s | %s | %s | %d | %d | %d | %d |" % (t["label"], t["tier"], lab, t["need"][k], t["have"][k], t["planned"][k], t["deficit"][k]))
        return 0
    if a.cmd == "scaffold":
        return cmd_scaffold(a, pool, cfg, tax)
    if a.cmd == "check":
        return cmd_check(a, pool, cfg, tax)
    if a.cmd == "desk":
        return cmd_desk(a, pool, cfg)


if __name__ == "__main__":
    sys.exit(main() or 0)
