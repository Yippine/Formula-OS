#!/usr/bin/env python3
"""nf_entity — note-from-{session,task,project,card,hub} 共用機械引擎（261102；SSOT＝note-from-session/references/nf-engine.formula.md）。

AI 只做 Distill＋CiteGate 判讀；本腳本零 LLM，負責：
  collect KIND TARGET  列來源清單＋字數＋指紋 → 新舊／使用者原話排序（rank、tier）→ 下層既有筆記（fresh 判定）
                       → 增量 renew 差集（RenewLaw）→ template 版本 → 落點 → 分段建議＋模型分工（ModelFitLaw）
  cite MD              引用 turn 存在性＋裁決無來源＋機敏樣式＋歷史堆疊段（只印行號與類別，不印值）
  stamp MD --collect J 落檔後寫來源指紋側檔 {stem}.sources.json＋回填 frontmatter（下次 renew 只看差集）＋登記進卡 References

用法：
  nf_entity.py collect {session|task|project|card|hub} TARGET [--root R] [--topic 主題] [-t SLUG|-p SLUG|-n DOMAIN] [--budget N] [--new] [--full]
  nf_entity.py cite MD [--root R] [--acs ACS_ID] [--base 容器]…
  nf_entity.py stamp MD --collect collect.json [--root R] [--no-register]
  nf_entity.py --selftest
TARGET：session＝ACS id（或唯一子字串）；task／project＝slug；card＝卡名或 {center}:{group}/{卡名}；hub＝中心名（personal｜work）或 yaml 路徑
stdout＝一個 JSON；人讀行走 stderr。Exit：0 ok｜2 用法／找不到實體／歧義／stamp 來源不符｜4 cite 有缺或機敏命中
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nf_core import (LABEL, ROLE_W, TURN_RE, TZ, UNSAFE, Ctx, NFError, acs_card_name, as_list, child_project,  # noqa: E402
                     child_session, child_task, find_root, handoff_now, handoff_path, iso, load_manifest, manifest_path,
                     max_mtime, read_fm, refs_listing, session_fp, sig_delta, task_dir_of, task_fp, tasklist_progress,
                     template_info, atomic_write)

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader


# ------------------------------------------------------------------ 各實體 Collect
def turn_role(f, suf):
    role = ("user" if suf in ("user", "writer-main") else "plain" if suf.endswith("plain") else
            "ai" if suf == "ai" else "writer" if suf.startswith("writer-") else "other")
    if role == "user":
        with open(f, encoding="utf-8", errors="replace") as fh:
            if "系統通知" in fh.readline():
                return "system"
    return role


def scan_turns(sdir):
    """[(idx, lane, role, path)]；lane＝turns 子目錄名（develop／discuss…），平鋪舊制＝root。"""
    out = []
    for f in sorted((sdir / "turns").glob("*.md")) + sorted((sdir / "turns").glob("*/*.md")):
        m = TURN_RE.match(f.name)
        if m:
            out.append((int(m.group(1)), f.parent.name if f.parent.name != "turns" else "root", turn_role(f, m.group(2)), f))
    return out


def collect_session(ctx, target):
    sdir = ctx.entity_dir("session", target)
    sid = sdir.name
    fm = read_fm(sdir / "SESSION.md")
    task = (as_list(fm.get("task")) or [None])[0]
    srcs = [ctx.src(sdir / "SESSION.md", "meta", "A", 2.0)]
    if (sdir / "SCROLL.md").exists():
        srcs.append(ctx.src(sdir / "SCROLL.md", "scroll", "A", 2.5))
    hp = handoff_path(ctx, task, sid)
    if hp:
        srcs.append(ctx.src(hp, "handoff", "A", 3.0, **handoff_now(hp)))
    turns = scan_turns(sdir)
    mx = max((t[0] for t in turns), default=1) or 1
    for idx, lane, role, f in turns:
        tier = "A" if role in ("user", "plain") else "C" if role == "system" else "B"
        srcs.append(ctx.src(f, "turn", tier, idx / mx + ROLE_W[role], lane=lane, idx=idx, role=role))
    bound = {"task": task, "project": (as_list(fm.get("project")) or [None])[0]}
    td = task_dir_of(ctx, task) if task else None
    if td:
        srcs.append(ctx.src(td / "TASK.md", "task", "A", 2.2))
    for r in as_list(fm.get("references")):
        p = ctx.root / str(r)
        if p.is_file():
            srcs.append(ctx.src(p, "ref", rank=0.5))
    fp = session_fp(sdir, fm)
    ent = {"kind": "session", "id": sid, "title": fm.get("title"), "status": fm.get("status"),
           "turn_count": fm.get("turn_count"), "bound": bound, "card": acs_card_name(ctx, sid),
           "progress": tasklist_progress(td) if td else None, "fingerprint": iso(fp)}
    return ent, srcs, [], fp, {"fm": fm, "td": td}


def collect_task(ctx, target):
    td = ctx.entity_dir("task", target)
    fm = read_fm(td / "TASK.md")
    srcs = [ctx.src(td / "TASK.md", "task", "A", 2.2)]
    for hp in sorted((td / "references").glob("handoff_*.formula.md")):
        srcs.append(ctx.src(hp, "handoff", "A", 3.0, **handoff_now(hp)))
    refs, dirs = refs_listing(ctx, td / "references")
    srcs += refs
    kids = [child_session(ctx, sid) for sid, s in sorted(ctx.sessions().items())
            if td.name in [str(x) for x in as_list(s["fm"].get("task"))]]
    fp = max([task_fp(td)] + [k.get("_fp", 0) for k in kids])
    ent = {"kind": "task", "id": td.name, "title": fm.get("title"), "status": fm.get("status"),
           "progress": tasklist_progress(td), "ref_dirs": dirs, "fingerprint": iso(fp)}
    return ent, srcs, kids, fp, {"fm": fm, "td": td}


def _related_ids(fm, prefix):
    out = []
    for r in as_list(fm.get("related")):
        r = str(r)
        m = re.match(r"^%s:(.+)$" % prefix, r) or re.search(r"/%s/([^/]+)/" % {"task": "tasks", "session": "sessions"}[prefix], r)
        if m:
            out.append(m.group(1))
    return out


def collect_project(ctx, target):
    pd = ctx.entity_dir("project", target)
    fm = read_fm(pd / "PROJECT.md")
    srcs = [ctx.src(pd / "PROJECT.md", "project", "A", 2.2)]
    refs, dirs = refs_listing(ctx, pd / "references")
    srcs += refs
    sids = set(_related_ids(fm, "session")) | {sid for sid, s in ctx.sessions().items()
                                                 if pd.name in [str(x) for x in as_list(s["fm"].get("project"))]}
    tids = set(_related_ids(fm, "task")) | {str(t) for _, _, _, c in ctx.cards()
                                             if pd.name in [str(x) for x in as_list(c.get("Project"))]
                                             for t in as_list(c.get("Task"))}
    kids = [child_task(ctx, t) for t in sorted(tids)] + [child_session(ctx, s) for s in sorted(sids)]
    fp = max([max_mtime([pd / "PROJECT.md"])] + [k.get("_fp", 0) for k in kids])
    ent = {"kind": "project", "id": pd.name, "title": fm.get("name") or fm.get("title"), "status": fm.get("status"),
           "ref_dirs": dirs, "fingerprint": iso(fp)}
    return ent, srcs, kids, fp, {"fm": fm}


def find_card(ctx, target):
    m = re.match(r"^(\w+):(.+?)/(.+)$", target)
    cs = ctx.cards()
    hits = ([c for c in cs if (c[0], c[1], c[2]) == (m.group(1), m.group(2), m.group(3))] if m else
            [c for c in cs if c[2] == target] or [c for c in cs if target in str(c[2])])
    if not hits:
        raise NFError("找不到卡片：%s" % target)
    if len(hits) > 1:
        raise NFError("卡片歧義：%s" % ", ".join("%s:%s/%s" % h[:3] for h in hits[:8]))
    return hits[0]


def card_sig(c):
    """卡片本身欄位（不含底線鍵）的指紋：欄位改了（下一步、狀態、References）也算變動。"""
    return hashlib.sha1(json.dumps(c, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]


def card_children(ctx, c):
    return ([child_task(ctx, str(t)) for t in as_list(c.get("Task"))] +
            [child_project(ctx, str(p)) for p in as_list(c.get("Project"))] +
            [child_session(ctx, str(s)) for s in as_list(c.get("ACS"))])


def collect_card(ctx, target):
    center, group, name, c = find_card(ctx, target)
    srcs = []
    for r in as_list(c.get("References")):
        for x in as_list(r):
            p = ctx.root / str(x)
            if p.is_file():
                srcs.append(ctx.src(p, "ref", rank=0.5))
    kids = card_children(ctx, c)
    fp = max([k.get("_fp", 0) for k in kids] or [0])
    meta = {k: v for k, v in c.items() if k not in ("Task", "Project", "References", "ACS", "Scroll")}
    ent = {"kind": "card", "id": "%s:%s/%s" % (center, group, name), "title": name, "center": center, "group": group,
           "blocked_by": name.split(" | ", 1)[1] if " | " in name else None, "meta": meta, "fingerprint": iso(fp)}
    return ent, srcs, kids, fp, {"center": center, "self_sig": card_sig(c), "card": c}


def summary_source(k_list, card_note):
    if card_note and card_note.get("fresh"):
        return "card-note"
    if any(k.get("note") and k["note"].get("fresh") for k in k_list if k["kind"] == "session"):
        return "acs-note"
    if any(k.get("handoff") and k["handoff"].get("now") for k in k_list if k["kind"] == "session"):
        return "handoff-now"
    return "meta-only"


def turn_bytes(ctx, sid):
    s = ctx.sessions().get(sid)
    t = s["dir"] / "turns" if s else None
    return sum(p.stat().st_size for p in t.rglob("*.md")) if t and t.is_dir() else 0


def onepage_chars(src, cn, ks):
    """分層成本估計：該卡實際會讀的一頁結論字數（card-note｜acs-note 段落｜Now｜meta 約 300）。"""
    if src == "card-note":
        return (cn.get("onepage") or {}).get("chars", 0)
    for k in (k for k in ks if k["kind"] == "session"):
        if src == "acs-note" and (k.get("note") or {}).get("fresh"):
            return (k["note"].get("onepage") or {}).get("chars", 0)
        if src == "handoff-now" and (k.get("handoff") or {}).get("now"):
            return len(k["handoff"]["now"])
    return 300


def hub_card(ctx, center, group, name, c):
    ks = card_children(ctx, c)
    fp = max([k.get("_fp", 0) for k in ks] or [0])
    cid = "%s:%s/%s" % (center, group, name)
    cn = ctx.note_info("card", cid, fp)
    src = summary_source(ks, cn)
    kid = {"kind": "card", "id": cid, "group": group, "title": name, "fingerprint": iso(fp), "_fp": fp, "note": cn,
           "card_sig": card_sig(c),
           "summary_source": src, "acs": [k["id"] for k in ks if k["kind"] == "session"],
           "tasks": [k["id"] for k in ks if k["kind"] == "task"]}
    return kid, sum(turn_bytes(ctx, a) for a in kid["acs"]), onepage_chars(src, cn, ks)


def collect_hub(ctx, target):
    center = (PP.hub_of_cards_path(target) or Path(target).stem) if target.endswith(".yaml") else target
    rows = [hub_card(ctx, center, g, n, c) for cen, g, n, c in ctx.cards() if cen == center]
    if not rows:
        raise NFError("找不到中心：%s（hub-cards-%s.yaml）" % (target, target))
    kids = [r[0] for r in rows]
    fp = max(k["_fp"] for k in kids)
    groups = list(dict.fromkeys(k["group"] for k in kids))
    stats = {"groups": len(groups), "cards": len(kids), "acs": sum(len(k["acs"]) for k in kids),
             "tasks": sum(len(k["tasks"]) for k in kids), "flat_turn_bytes": sum(r[1] for r in rows),
             "layered_est_chars": sum(r[2] for r in rows),
             "summary_sources": {s: sum(1 for k in kids if k["summary_source"] == s)
                                 for s in ("card-note", "acs-note", "handoff-now", "meta-only")}}
    ent = {"kind": "hub", "id": center, "title": "%s 中心" % center, "groups": groups, "hub_stats": stats,
           "fingerprint": iso(fp)}
    return ent, [], kids, fp, {"center": center}


COLLECT = {"session": collect_session, "task": collect_task, "project": collect_project, "card": collect_card,
           "hub": collect_hub}


# ------------------------------------------------------------------ 落點（CardBoundDest）
HUB_NOTES_DOMAIN = {"work": "work", "personal": "life"}   # 卡沒綁實體時的退路：中心 → notes 領域
CARD_DOC_API = "session_views.py cards add-doc"            # 卡 References 欄寫入器（實體接管卡第 1 波，261106 已實作）
PKG_ROOT = Path(__file__).resolve().parents[3]   # 包根：KC＝.claude；外掛＝plugins/<包> 或 cache/<mkt>/<包>/<版>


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


def session_views_path():
    """session_views.py 在 core-session 包（跨包，XpkgLocateLaw）；找不到 → None（card_register 回 pending-api）。"""
    for d in _xpkg_dirs("sessions-contract", PKG_ROOT):
        q = d / "scripts" / "session_views.py"
        if q.is_file():
            return q
    return None


def card_of_acs(ctx, acs):
    """ACS 所屬卡 → (center, group, name, card)；查無 → None。"""
    return next(((cen, g, n, c) for cen, g, n, c in ctx.cards() if acs in [str(x) for x in as_list(c.get("ACS"))]), None)


def card_center(ctx, acs):
    hit = card_of_acs(ctx, acs)
    return hit[0] if hit else None


def bound_containers(ctx, kind, ent, extra):
    """卡綁定的實體容器（task ≻ project；本 ACS 自己的 SESSION.task／project 排各自類別第一）→ [(kind, slug, dir)]。
    只收目錄實際存在者（含 archived/）；hub 是多卡彙整、無單一實體 → []。"""
    card = None
    if kind == "session":
        hit = card_of_acs(ctx, ent["id"])
        card = hit[3] if hit else {}
        tasks = [ent["bound"].get("task")] + [str(t) for t in as_list(card.get("Task"))]
        projs = [ent["bound"].get("project")] + [str(p) for p in as_list(card.get("Project"))]
    elif kind == "card":
        card = extra.get("card") or {}
        tasks = [str(t) for t in as_list(card.get("Task"))]
        projs = [str(p) for p in as_list(card.get("Project"))]
    else:
        return []
    out, seen = [], set()
    for k, slugs in (("task", tasks), ("project", projs)):
        for slug in slugs:
            if not slug or (k, slug) in seen:
                continue
            seen.add((k, slug))
            d = task_dir_of(ctx, slug) if k == "task" else (ctx.ai / "projects" / slug if (ctx.ai / "projects" / slug).is_dir() else None)
            if d:
                out.append((k, slug, d))
    return out


def pick_domain(ctx, kind, extra, kids, flag, ent=None):
    """卡沒綁實體時：-n ≻ SESSION.domain ≻ 所屬卡的中心（work→work、personal→life）≻ work。"""
    doms = sorted(d.name for d in (ctx.ai / "notes").iterdir()
                  if d.is_dir() and not d.name.startswith("_") and d.name != "archived")
    cand = flag
    if not cand and kind == "session":
        cand = extra["fm"].get("domain") or HUB_NOTES_DOMAIN.get(card_center(ctx, (ent or {}).get("id")))
    elif not cand:
        cand = HUB_NOTES_DOMAIN.get(extra.get("center"))
    return cand if cand in doms else ("work" if "work" in doms else doms[0])


def card_register(ctx, kind, ent, extra, path):
    """產物登記到卡的 References 欄（md→References；Resources＝非 md／目錄／網址，本族產物恆 md）。
    collect 只算出登記內容（status＝ready＋argv）；真正寫入在 stamp（筆記已落檔後），經 session_views.py cards add-doc
    指定 --cards 為本 repo 的卡檔，不手改 cards yaml。寫入器不在 → status＝pending-api，呼叫端回報「待登記」。"""
    if kind == "session":
        hit = card_of_acs(ctx, ent["id"])
    elif kind == "card":
        cen, g, n = extra.get("center"), extra.get("group"), extra.get("name")
        hit = (cen, g, n) if cen and g and n else next(((c_, g_, n_) for c_, g_, n_, _ in ctx.cards()
                                                          if "%s:%s/%s" % (c_, g_, n_) == ent["id"]), None)
    else:
        hit = None
    if not hit:
        return None
    center, group, name = hit[:3]
    label = Path(path).stem.split("-", 1)[-1]
    cards_file = PP.hub_cards_path(ctx.ai, center)
    reg = {"card": "%s:%s/%s" % (center, group, name), "field": "References" if path.endswith(".md") else "Resources",
           "label": label, "path": path, "api": CARD_DOC_API}
    if not session_views_path() or not cards_file.is_file():
        reg["status"] = "pending-api"
        return reg
    reg["status"] = "ready"
    reg["argv"] = ["--cards", str(cards_file), "cards", "add-doc", str(group), str(name), path, "--label", label]
    return reg


def card_register_apply(ctx, reg):
    """stamp 時把筆記登記進卡（CardDocLaw；冪等：同值已在 → 無變更）。→ {status: registered|unchanged|pending-api|error}"""
    if not reg:
        return None
    out = {k: reg[k] for k in ("card", "field", "label", "path") if k in reg}
    if reg.get("status") != "ready":
        out["status"] = reg.get("status") or "pending-api"
        return out
    try:
        sv = session_views_path()
        r = subprocess.run([sys.executable, str(sv)] + reg["argv"] + ["--apply"], cwd=str(ctx.root),
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        out.update(status="error", detail=str(e))
        return out
    txt = (r.stdout or "").strip()
    if r.returncode != 0 or txt.startswith("拒絕"):
        out.update(status="error", detail=(txt or r.stderr.strip())[:300])
    else:
        out["status"] = "unchanged" if "（無變更）" in txt else "registered"
    return out


def resolve_dest(ctx, kind, ent, extra, kids, a):
    existing = ctx.notes_index().get((kind, ent["id"]))
    if existing and not a.new and not (a.t or a.p or a.n):
        path = ctx.rel(existing["path"])
        return {"mode": "update", "path": path, "container": ctx.rel(existing["path"].parent.parent), "rule": "existing",
                "candidates": [], "card_register": card_register(ctx, kind, ent, extra, path)}
    cands = bound_containers(ctx, kind, ent, extra)
    rule = "flag"
    if a.t:
        cont = task_dir_of(ctx, a.t) or ctx.ai / "tasks" / a.t
    elif a.p:
        cont = ctx.ai / "projects" / a.p
    elif a.n:
        cont = ctx.ai / "notes" / pick_domain(ctx, kind, extra, kids, a.n, ent)
    elif kind == "task":
        cont, rule = ctx.entity_dir("task", ent["id"]), "self"
    elif kind == "project":
        cont, rule = ctx.entity_dir("project", ent["id"]), "self"
    elif cands:
        cont, rule = cands[0][2], "card-bound:%s" % cands[0][0]
    else:
        cont, rule = ctx.ai / "notes" / pick_domain(ctx, kind, extra, kids, None, ent), "domain"
    topic = (a.topic or ent.get("card") or ent.get("title") or ent["id"]).strip()
    topic = UNSAFE.sub("・", topic.replace(" | ", "、"))
    name = "%s-%s %s 完整整理.md" % (dt.datetime.now(TZ).strftime("%y%m%d"), topic, LABEL[kind])
    path = ctx.rel(cont / "references" / name)
    return {"mode": "new", "path": path, "container": ctx.rel(cont), "rule": rule,
            "candidates": [{"kind": k, "id": slug, "container": ctx.rel(d)} for k, slug, d in cands],
            "card_register": card_register(ctx, kind, ent, extra, path)}


def segments(srcs, budget):
    turns = sorted((s for s in srcs if s["kind"] == "turn" and s["tier"] == "A"), key=lambda s: s["idx"])
    if not turns and sum(s["chars"] or 0 for s in srcs if s["tier"] == "A") > budget:   # task／project：大量 references
        cur, segs = None, []
        for s in sorted((s for s in srcs if s["tier"] == "A"), key=lambda s: -s["rank"]):
            if not cur or cur["chars"] + (s["chars"] or 0) > budget:
                cur = {"paths": [], "chars": 0, "files": 0}
                segs.append(cur)
            cur["paths"].append(s["path"])
            cur["chars"], cur["files"] = cur["chars"] + (s["chars"] or 0), cur["files"] + 1
        return segs
    segs, cur = [], None
    for s in turns:
        if not cur or cur["chars"] + (s["chars"] or 0) > budget:
            cur = {"from": s["idx"], "to": s["idx"], "chars": 0, "files": 0}
            segs.append(cur)
        cur["to"], cur["chars"], cur["files"] = s["idx"], cur["chars"] + (s["chars"] or 0), cur["files"] + 1
    return segs


DIRECT = 40_000   # tier A（待讀集）≤ 此字數 → sonnet 直接讀＋整理，不派 haiku 讀者


def child_key(k):
    return "child:%s:%s" % (k["kind"], k["id"])


def child_sig(k):
    """下層指紋＝原始檔最大 mtime｜下層筆記 snapshot｜卡片欄位指紋；任一變動即列入差集。"""
    if k.get("missing"):
        return "missing"
    return "%s|%s|%s" % (k.get("fingerprint"), (k.get("note") or {}).get("snapshot"), k.get("card_sig", ""))


def all_sigs(srcs, kids, extra):
    sigs = {s["path"]: s["sig"] for s in srcs}
    sigs.update({child_key(k): child_sig(k) for k in kids})
    if extra.get("self_sig"):
        sigs["self"] = extra["self_sig"]
    return sigs


def renew_plan(ctx, kind, existing, sigs, a):
    """RenewLaw：existing 筆記＋側檔 → 差集；mode＝new｜fresh｜incremental｜full（附 reason）。"""
    tpl = template_info(kind)
    if not existing or a.new:
        return {"mode": "new", "reason": "no-existing" if not existing else "--new"}
    man = load_manifest(ctx.root / existing["path"])
    tv = (tpl or {}).get("version")
    if a.full:
        return {"mode": "full", "reason": "--full"}
    if not man:   # 舊筆記無側檔：snapshot 判 fresh；不新鮮則全量重整，落檔後 stamp 補側檔
        return {"mode": "fresh" if existing.get("fresh") else "full", "reason": "no-manifest"}
    if tv and (existing.get("template_version") or man.get("template_version")) != tv:
        return {"mode": "full", "reason": "template v%s→v%s" % (existing.get("template_version") or man.get("template_version"), tv)}
    d = sig_delta(man["sigs"], sigs)
    mode = "fresh" if not (d["added"] or d["changed"] or d["removed"]) else "incremental"
    return dict(mode=mode, reason="no-change" if mode == "fresh" else "delta", base=existing["path"],
                manifest=ctx.rel(manifest_path(ctx.root / existing["path"])), **d)


def model_plan(kind, segs, read_chars, deep_hint):
    """ModelFitLaw：大量閱讀＝haiku；需判斷的整理＝sonnet；opus 只做 --deep 編排／深度裁決（main 本身，不另開 opus 子代理）。"""
    readers = len(segs) if (len(segs) > 1 or read_chars > DIRECT) else 0
    return {"read": "haiku" if readers else None, "readers": readers, "distill": "sonnet",
            "cite_check": "sonnet", "orchestrate": "main" + ("（--deep 編排可用 opus）" if deep_hint else ""),
            "escalate_opus": "僅限 sonnet 回報『來源互相矛盾無法判定』的裁決項"}


def cmd_collect(a):
    ctx = Ctx(find_root(a.root))
    ent, srcs, kids, fp, extra = COLLECT[a.kind](ctx, a.target)
    srcs.sort(key=lambda s: -s["rank"])
    for k in kids:
        k.pop("_fp", None)
    tiers = {t: {"files": sum(1 for s in srcs if s["tier"] == t), "chars": sum(s["chars"] or 0 for s in srcs if s["tier"] == t)}
             for t in "ABC"}
    existing = ctx.note_info(a.kind, ent["id"], fp)
    sigs = all_sigs(srcs, kids, extra)
    renew = renew_plan(ctx, a.kind, existing, sigs, a)
    if existing and renew["mode"] != "new":
        existing["fresh"] = renew["mode"] == "fresh"          # 有側檔時以差集為準；template 改版／--full 一律不新鮮
    delta = set(renew.get("added", []) + renew.get("changed", []))
    for s in srcs:
        s["delta"] = ("new" if s["path"] in delta and s["path"] in renew.get("added", []) else
                      "changed" if s["path"] in delta else "same") if renew["mode"] == "incremental" else None
    for k in kids:
        k["delta"] = ("changed" if child_key(k) in delta else "same") if renew["mode"] == "incremental" else None
    reading = [s for s in srcs if s["path"] in delta] if renew["mode"] == "incremental" else srcs
    if renew["mode"] == "incremental":
        renew["read"] = [s["path"] for s in reading if s["tier"] != "C"]
        renew["children_changed"] = [k["id"] for k in kids if child_key(k) in delta]
    segs = segments(reading, a.budget)
    read_chars = sum(s["chars"] or 0 for s in reading if s["tier"] == "A")
    reuse = sum(1 for k in kids if (k.get("note") or {}).get("fresh"))
    tpl = template_info(a.kind)
    out = {"entity": ent, "source_snapshot": iso(fp), "existing": existing, "renew": renew,
           "template": tpl, "dest": resolve_dest(ctx, a.kind, ent, extra, kids, a),
           "stats": {"sources": len(srcs), "tiers": tiers, "children": len(kids), "children_fresh_notes": reuse,
                     "read_chars": read_chars},
           "segments": segs, "models": model_plan(a.kind, segs, read_chars, bool(kids)),
           "children": kids, "sources": srcs, "sigs": sigs}
    out["subagents"] = bool(out["models"]["readers"])
    print(json.dumps(out, ensure_ascii=False, indent=1))
    print("✅ collect %s %s：來源 %d（A %d 字）、下層 %d（可重用 %d）、renew=%s（%s）、待讀 %d 字／分段 %d → %s" % (
        a.kind, ent["id"], len(srcs), tiers["A"]["chars"], len(kids), reuse, renew["mode"], renew["reason"],
        read_chars, len(segs), out["dest"]["path"]), file=sys.stderr)
    return 0


FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)


def set_fm(text, kv):
    """frontmatter 逐鍵覆寫／補上（只動指定鍵，其餘原樣）。"""
    m = FM_RE.match(text)
    if not m:
        raise NFError("筆記缺 frontmatter")
    lines = m.group(1).split("\n")
    for k, v in kv.items():
        row = '%s: "%s"' % (k, v) if isinstance(v, str) else "%s: %s" % (k, v)
        idx = next((i for i, l in enumerate(lines) if re.match(r"^%s:" % re.escape(k), l)), None)
        if idx is None:
            lines.append(row)
        else:
            lines[idx] = row
    return "---\n%s\n---\n" % "\n".join(lines) + text[m.end():]


def cmd_stamp(a):
    """落檔後：寫 {stem}.sources.json（collect 當下的來源指紋）＋回填 frontmatter；下次 collect 只看差集。"""
    ctx = Ctx(find_root(a.root))
    md = Path(a.md)
    col = json.loads(Path(a.collect).read_text(encoding="utf-8"))
    ent = col["entity"]
    fm = read_fm(md)
    if (fm.get("source_kind"), str(fm.get("source_id"))) != (ent["kind"], str(ent["id"])):
        raise NFError("stamp 來源不符：筆記 %s:%s ≠ collect %s:%s" % (fm.get("source_kind"), fm.get("source_id"),
                                                                 ent["kind"], ent["id"]))
    tv = (col.get("template") or {}).get("version") or 1
    man = {"source_kind": ent["kind"], "source_id": ent["id"], "source_snapshot": col["source_snapshot"],
           "template_version": tv, "stamped": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "sigs": col["sigs"]}
    mp = manifest_path(md)
    atomic_write(mp, json.dumps(man, ensure_ascii=False, indent=1) + "\n")
    text = md.read_text(encoding="utf-8")
    atomic_write(md, set_fm(text, {"source_snapshot": col["source_snapshot"], "template_version": tv,
                                   "source_manifest": mp.name}))
    reg = None if getattr(a, "no_register", False) else card_register_apply(ctx, (col.get("dest") or {}).get("card_register"))
    print(json.dumps({"ok": True, "note": ctx.rel(md), "manifest": ctx.rel(mp), "sources": len(man["sigs"]),
                      "template_version": tv, "card_register": reg}, ensure_ascii=False))
    print("✅ stamp：%s（指紋 %d 筆，template v%s）" % (ctx.rel(mp), len(man["sigs"]), tv), file=sys.stderr)
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["--selftest"]:
        import unittest
        suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent / "tests"), pattern="test_*.py")
        return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("kind", choices=sorted(COLLECT))
    c.add_argument("target")
    c.add_argument("--root")
    c.add_argument("--topic")
    c.add_argument("--budget", type=int, default=60_000, help="單段待讀 tier A 字數上限（haiku 讀者一段的量）")
    c.add_argument("--new", action="store_true", help="既有同源筆記也另開新檔（預設覆寫更新）")
    c.add_argument("--full", action="store_true", help="忽略側檔差集，全量重整（template 改版時自動）")
    c.add_argument("-t", dest="t")
    c.add_argument("-p", dest="p")
    c.add_argument("-n", dest="n")
    c.add_argument("--json", action="store_true", help="相容旗標（stdout 恆為 JSON）")
    k = sub.add_parser("cite")
    k.add_argument("--json", action="store_true", help="相容旗標（stdout 恆為 JSON）")
    k.add_argument("md")
    k.add_argument("--root")
    k.add_argument("--acs")
    k.add_argument("--base", action="append", help="草稿在暫存區時，反引號檔名改到此容器（repo 根相對）解析；可重複")
    s = sub.add_parser("stamp")
    s.add_argument("md")
    s.add_argument("--collect", required=True, help="本輪 collect 的 JSON（指紋取自其 sigs）")
    s.add_argument("--root")
    s.add_argument("--no-register", action="store_true", help="不把筆記登記進卡的 References 欄（預設登記，CardDocLaw）")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "collect":
            return cmd_collect(a)
        if a.cmd == "stamp":
            return cmd_stamp(a)
        import nf_cite
        return nf_cite.cmd_cite(a)
    except NFError as e:
        print("錯誤：%s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
