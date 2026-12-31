#!/usr/bin/env python3
"""nt_topics.py — note-to-topics 機械層（零 LLM，Law 22）。

SSOT：notes-contract/references/note-topics.formula.md（§2 範圍、§3 proxy、§4 段落、§5 staleness、§6 NextLaw、§7 ExpressedLaw）。
「是否成形、怎麼聚類、一句真理、前備是誰」屬模型判斷，不在本腳本。

子命令：
  stale   [--topics MD] [--root DIR]                 topics.md 是否過期（Ω 內 note 或 graph.db 比 generated_at 新）
  signals [--min 0.5] [--limit N] [--root DIR]       notes 代理成形分數 m1–m7（候選，非定案）
  shot    [--root DIR]                               note.expressed ↔ video.sources 對照（已講區回填用）
  next    [--topics MD] [--limit N] [--root DIR]     NextLaw：提案序第一個可排題（前備未發→改取根原子）；拍過沒以發片帳為準
退出碼：0 成功｜2 參數／找不到 repo｜5 topics.md 不存在｜6 發片帳讀不出來（不退回舊判法，免得推薦已拍過的題）。stdout 一律 JSON。
"""
import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path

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

OK, USAGE, NOT_FOUND, BAD_SLATE = 0, 2, 5, 6
SLATE_GLOB = "personas/*/ledgers/video-slate.yaml"
SLATE_RANK = {"parked": 1, "planned": 2, "expressed": 3}
DEFAULT_TOPICS = Path(".ai-core/notes/_topics/topics.md")
MEDIA = ("images", "videos", "audio", "docs")
TOPIC_ID = re.compile(r"^[A-Z]\d+$")
PATH_IN_TICKS = re.compile(r"`(\.ai-core/[^`]+?\.md)`")
FOUR_SLOT = (("定義", "what", "是什麼"), ("機制", "how", "原理", "怎麼"),
             ("例", "example", "案例"), ("反例", "pitfall", "陷阱", "誤解", "限制"))


def emit(obj, code=OK):
    print(json.dumps(obj, ensure_ascii=False, indent=1))
    return code


def find_root(arg):
    d = Path(arg).resolve() if arg else Path.cwd().resolve()
    for c in (d, *d.parents):
        if (c / ".ai-core" / "notes").is_dir():
            return c
    return None


def system_dir(rel_parts):
    """SystemDirLaw：archived 或 `_` 前綴目錄（_inbox、_topics…）。"""
    return any(p == "archived" or p.startswith("_") for p in rel_parts)


def frontmatter(path):
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}, ""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    fm, key = {}, None
    for line in text[3:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).split(" #")[0].strip()
            if val.startswith("[") and val.endswith("]"):
                fm[key] = [v.strip().strip("\"'") for v in val[1:-1].split(",") if v.strip()]
            elif val == "":
                fm[key] = []
            else:
                fm[key] = val.strip("\"'")
        elif key and line.lstrip().startswith("- ") and isinstance(fm.get(key), list):
            fm[key].append(line.lstrip()[2:].strip().strip("\"'"))
    return fm, text[end + 4:]


def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def omega(root):
    """§2 Ω（全庫）：notes 各 domain、四實體 references、self、personas；排除 SystemDir。"""
    base = root / ".ai-core"
    out = []
    notes = base / "notes"
    for f in notes.glob("*/references/**/*.md"):
        if not system_dir(f.relative_to(notes).parts[:-1]):
            out.append(f)
    for e in MEDIA:
        d = base / e
        if d.is_dir():
            for f in d.glob("*/references/**/*.md"):
                if not system_dir(f.relative_to(d).parts[:-1]):
                    out.append(f)
    for f in (PP.self_path(base, "BIOGRAPHY.md"), PP.self_path(base, "SOUL.md")):
        if f.is_file():
            out.append(f)
    out += sorted((base / "personas").glob("*.formula.md")) if (base / "personas").is_dir() else []
    return out


def parse_iso(s):
    try:
        t = _dt.datetime.fromisoformat(str(s).strip())
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def rel(root, p):
    try:
        return str(Path(p).relative_to(root))
    except ValueError:
        return str(p)


# ---------- stale ----------

def cmd_stale(a, root):
    tp = root / (a.topics or DEFAULT_TOPICS)
    if not tp.is_file():
        return emit({"stale": True, "reason": "topics.md 不存在", "topics": rel(root, tp)})
    fm, _ = frontmatter(tp)
    gen = parse_iso(fm.get("generated_at", ""))
    if gen is None:
        return emit({"stale": True, "reason": "缺 generated_at", "topics": rel(root, tp)})
    ts = gen.timestamp()
    newer = sorted((f for f in omega(root) if f.stat().st_mtime > ts),
                   key=lambda f: -f.stat().st_mtime)
    g = PP.index_path(root / ".ai-core", "graph.db")
    graph_newer = g.is_file() and g.stat().st_mtime > ts
    return emit({"stale": bool(newer) or graph_newer, "generated_at": fm.get("generated_at"),
                 "newer_count": len(newer), "graph_newer": graph_newer,
                 "examples": [rel(root, f) for f in newer[:5]], "topics": rel(root, tp)})


# ---------- signals ----------

def proxy(path):
    fm, body = frontmatter(path)
    size = path.stat().st_size
    h1 = len(re.findall(r"(?m)^# \S", body))
    h2 = re.findall(r"(?m)^## (.+)$", body)
    low = body.lower()
    slots = sum(1 for kws in FOUR_SLOT if any(k in low for k in kws))
    links = len(re.findall(r"\]\(|\[\[", body)) + len(as_list(fm.get("related")))
    lvl = fm.get("level")
    m = {
        "m1": 1.0 if lvl in ("whole", "sharp", "plain") else (0.0 if lvl == "split" else 0.5),
        "m2": 1.0 if h1 <= 1 else 0.0,
        "m3": 1.0 if 3 <= len(h2) <= 12 and len(set(h2)) == len(h2) else 0.0,
        "m4": 1.0 if slots >= 3 else 0.0,
        "m5": 1.0 if links >= 1 else 0.0,
        "m6": 1.0 if 3 * 1024 <= size <= 60 * 1024 else 0.0,
        "m7": 1.0 if (path.name.endswith(".plain.md") or fm.get("status") == "published"
                      or path.with_name(path.name.replace(".md", ".formula.md")).exists()) else 0.0,
    }
    w = {"m1": .25, "m2": .15, "m3": .15, "m4": .15, "m5": .10, "m6": .10, "m7": .10}
    return round(sum(m[k] * w[k] for k in w), 3), m


def cmd_signals(a, root):
    notes = root / ".ai-core" / "notes"
    rows = []
    for f in notes.glob("*/references/**/*.md"):
        if system_dir(f.relative_to(notes).parts[:-1]):
            continue
        s, m = proxy(f)
        if s >= a.min:
            rows.append({"path": rel(root, f), "score": s, "signals": m})
    rows.sort(key=lambda r: (-r["score"], r["path"]))
    return emit({"min": a.min, "count": len(rows), "items": rows[:a.limit]})


# ---------- shot ----------

def videos(root):
    base = root / ".ai-core" / "videos"
    out = []
    if base.is_dir():
        for f in base.glob("*/references/*.md"):
            if not system_dir(f.relative_to(base).parts[:-1]):
                fm, _ = frontmatter(f)
                out.append((f, fm))
    return out


def shot_map(root):
    notes = root / ".ai-core" / "notes"
    expressed = {}
    for f in notes.glob("*/references/**/*.md"):
        if system_dir(f.relative_to(notes).parts[:-1]):
            continue
        try:
            head = f.read_text(encoding="utf-8", errors="replace")[:4000]
        except OSError:
            continue
        if "expressed:" not in head:
            continue
        fm, _ = frontmatter(f)
        ex = as_list(fm.get("expressed"))
        if ex:
            expressed[rel(root, f)] = ex
    vsrc = {}
    for f, fm in videos(root):
        srcs = [s for s in as_list(fm.get("sources")) + as_list(fm.get("source"))
                if s.startswith(".ai-core/")]
        vsrc[f.stem] = {"sources": srcs, "status": fm.get("status", ""),
                        "topic_id": fm.get("topic_id", "")}
    return expressed, vsrc


def cmd_shot(a, root):
    expressed, vsrc = shot_map(root)
    one_way = []
    for note, slugs in expressed.items():
        for s in slugs:
            if s in vsrc and note not in vsrc[s]["sources"]:
                one_way.append({"note": note, "video": s, "missing": "video.sources"})
    for slug, v in vsrc.items():
        if v["status"] != "published":
            continue
        for n in v["sources"]:
            if n.startswith(".ai-core/notes/") and slug not in expressed.get(n, []):
                one_way.append({"note": n, "video": slug, "missing": "note.expressed"})
    return emit({"expressed": expressed, "videos": vsrc, "one_way": one_way})


# ---------- next ----------

def section(text, name):
    m = re.search(rf"(?m)^## {re.escape(name)}\s*$", text)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"(?m)^## ", rest)
    return rest[:n.start()] if n else rest


def parse_topics(text):
    order = []
    for line in section(text, "提案序").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not TOPIC_ID.match(cells[1]):
            continue
        prereq = [p.strip() for p in re.split(r"[,，、]", cells[3]) if p.strip() and p.strip() not in ("—", "-")]
        order.append({"seq": cells[0], "topic_id": cells[1], "title": cells[2],
                      "prereqs": prereq, "status": cells[4],
                      "note": cells[5] if len(cells) > 5 else ""})
    sources = {}
    for line in section(text, "各系列集表").splitlines():
        if not line.startswith("|"):
            continue
        first = line.strip().strip("|").split("|")[0].strip()
        if TOPIC_ID.match(first):
            sources.setdefault(first, []).extend(PATH_IN_TICKS.findall(line))
    return order, sources


def slate_state(stage):
    if stage == "idea":
        return None
    return {"published": "expressed", "hold": "parked", "dropped": "parked"}.get(stage, "planned")


def slate_states(root):
    """發片帳（出片 SSOT，只讀）→ ({topic_id: (狀態, 片名)}, 帳本路徑)；只在想法階段的題不列；同題多片取最前進者；含終態封存段；題的別名（併題前的舊編號）同狀態。
    無帳本 → ({}, [])；帳本在但讀不出來 → 丟例外，由呼叫端報錯。"""
    paths, out = sorted((root / ".ai-core").glob(SLATE_GLOB)), {}
    if not paths:
        return out, paths
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    for p in paths:
        items = []
        for f in (p, p.with_name(p.stem + ".archived.yaml")):   # 封存段：已發布的片會被搬去那裡，不併＝又當成沒拍過
            if f == p or f.exists():
                try:
                    items += yaml.load(f.read_text(encoding="utf-8"), Loader=loader)["items"]
                except Exception as e:  # noqa: BLE001 — 補上檔名再往外丟
                    raise ValueError(f"{rel(root, f)}（{type(e).__name__}: {str(e)[:160]}）") from e
        aliases = {i["id"]: i.get("aliases") or [] for i in items if i.get("section") == "topics"}
        merged = {}
        for i in items:
            if i.get("section") == "topics" and i.get("merged_into"):
                merged.setdefault(i["merged_into"], []).append(i["id"])
        for i in items:
            state = slate_state(i["stage"]) if i.get("section") == "slate" else None
            if not state:
                continue
            topics = [i["topic"], *(i.get("covers") or []), *merged.get(i["id"], [])]
            for t in topics + [a for t in topics for a in aliases.get(t, [])]:
                key = str(t).removeprefix("T-")
                if key not in out or SLATE_RANK[state] > SLATE_RANK[out[key][0]]:
                    out[key] = (state, i.get("video") or i["id"])
    return out, paths


def cmd_next(a, root):
    tp = root / (a.topics or DEFAULT_TOPICS)
    if not tp.is_file():
        return emit({"error": f"topics.md 不存在：{rel(root, tp)}（先跑 /note-to-topics）"}, NOT_FOUND)
    order, sources = parse_topics(tp.read_text(encoding="utf-8"))
    by_id = {r["topic_id"]: r for r in order}
    expressed, vsrc = shot_map(root)
    try:
        slate, slate_paths = slate_states(root)
    except Exception as e:  # noqa: BLE001 — 帳本壞了要講出來，不可默默當作沒拍過
        return emit({"error": f"發片帳讀不出來：{str(e)[:300]}"}, BAD_SLATE)

    def is_expressed(t):
        return slate.get(t, ("",))[0] == "expressed" or any(p in expressed for p in sources.get(t, []))

    def planned_by(t):
        if t in slate:
            return slate[t][1] + ("；暫緩或捨棄" if slate[t][0] == "parked" else "")
        srcs = set(sources.get(t, []))
        for slug, v in vsrc.items():
            if v["topic_id"] == t or srcs & set(v["sources"]):
                return slug
        return None

    def root_of(t, seen):
        """前備皆已發布的最深未發題；回傳 (topic_id | None, 阻擋原因)。"""
        if t in seen:
            return None, f"前備成環：{t}"
        seen = seen | {t}
        for p in by_id.get(t, {}).get("prereqs", []):
            if not TOPIC_ID.match(p):
                return None, f"知識缺口：{p}（先 /note-create）"
            if p not in by_id and p not in sources:
                return None, f"前備 {p} 不在主題池"
            if not is_expressed(p):
                return root_of(p, seen)
        return t, ""

    picks, skipped, gaps, seen_pick = [], [], [], set()
    for r in order:
        t = r["topic_id"]
        if r["status"] != "可排":
            continue
        if is_expressed(t):
            skipped.append({"topic_id": t, "reason": "已講（expressed）"})
            continue
        cand, why = root_of(t, frozenset())
        if cand is None:
            (gaps if why.startswith("知識缺口") else skipped).append({"topic_id": t, "reason": why})
            continue
        if cand in seen_pick:
            continue
        slug = planned_by(cand)
        if slug:
            skipped.append({"topic_id": t, "reason": f"{'前備 ' + cand + ' ' if cand != t else ''}已企劃未發（{slug}）"})
            continue
        cr = by_id.get(cand, {})
        if cand != t and cr.get("status", "可排") != "可排":
            skipped.append({"topic_id": t, "reason": f"前備 {cand} 狀態＝{cr.get('status')}"})
            continue
        seen_pick.add(cand)
        picks.append({"topic_id": cand, "title": cr.get("title", ""), "sources": sources.get(cand, []),
                      "redirected_from": t if cand != t else None})
        if len(picks) >= a.limit:
            break
    return emit({"next": picks[0] if picks else None, "candidates": picks,
                 "skipped": skipped, "gaps": gaps, "topics": rel(root, tp),
                 "slate": [rel(root, p) for p in slate_paths]})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("stale", "signals", "shot", "next"):
        p = sub.add_parser(name)
        p.add_argument("--root")
        p.add_argument("--json", action="store_true", help="相容旗標：stdout 恆為 JSON")
        if name in ("stale", "next"):
            p.add_argument("--topics", help="repo 根相對路徑（預設 .ai-core/notes/_topics/topics.md）")
        if name == "signals":
            p.add_argument("--min", type=float, default=0.5)
            p.add_argument("--limit", type=int, default=50)
        if name == "next":
            p.add_argument("--limit", type=int, default=3)
    a = ap.parse_args(argv)
    root = find_root(a.root)
    if root is None:
        return emit({"error": "找不到 .ai-core/notes（用 --root 指定 repo 根）"}, USAGE)
    return {"stale": cmd_stale, "signals": cmd_signals, "shot": cmd_shot, "next": cmd_next}[a.cmd](a, root)


if __name__ == "__main__":
    sys.exit(main())
