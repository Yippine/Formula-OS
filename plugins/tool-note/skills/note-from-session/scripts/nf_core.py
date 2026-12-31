#!/usr/bin/env python3
"""nf_core — nf_entity／nf_cite 共用基礎：repo 根、frontmatter、Ctx（實體定位／sessions／cards／既有筆記索引）、指紋、下層摘要。"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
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

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

TZ = dt.timezone(dt.timedelta(hours=8))
LABEL = {"session": "ACS", "task": "Task", "project": "Project", "card": "Card", "hub": "Hub"}
DATA_EXT = {".json", ".ndjson", ".jsonl", ".csv", ".tsv", ".log", ".db", ".sqlite", ".xlsx", ".pdf", ".png", ".jpg",
            ".jpeg", ".webp", ".gif", ".mp4", ".mp3", ".wav", ".zip", ".html"}
BIG = 200_000          # 超過即只列存在（tier C）
ROLE_W = {"user": 1.0, "plain": 0.6, "writer": 0.3, "ai": 0.2, "other": 0.1, "system": -1.0}
TURN_RE = re.compile(r"^(\d{3,})[-.](.+)\.md$")
UNSAFE = re.compile(r'[\\/:*?"<>|]')
SKILLS = Path(__file__).resolve().parents[2]   # …/skills（5 支 note-from-{實體} 同包同層）
MANIFEST_SUFFIX = ".sources.json"             # 筆記旁的來源指紋側檔（RenewLaw）


class NFError(Exception):
    pass


# ------------------------------------------------------------------ 基礎
def find_root(arg=None):
    cands = [arg] if arg else []
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        cands.append(os.environ["CLAUDE_PROJECT_DIR"])
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        cands.append(r.stdout.strip())
    cands.append(os.getcwd())
    for c in cands:
        if c and (Path(c) / ".ai-core").is_dir():
            return Path(c).resolve()
    raise NFError("找不到含 .ai-core 的 repo 根（--root 指定）")


def read_fm(p):
    try:
        t = Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not t.startswith("---"):
        return {}
    end = t.find("\n---", 3)
    block = t[3:end if end > 0 else len(t)]
    d = {}
    if yaml:
        try:
            d = yaml.safe_load(block) or {}
        except Exception:
            d = {}
    if not isinstance(d, dict) or not d:
        d = dict(m.groups() for m in re.finditer(r"^([A-Za-z_][\w-]*):\s*\"?(.*?)\"?\s*$", block, re.M))
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in d.items()}


def as_list(v):
    if v in (None, "", []):
        return []
    if isinstance(v, dict):
        return [x for x in v.values() if x]
    return [x for x in (v if isinstance(v, list) else [v]) if x]


def iso(ts):
    return dt.datetime.fromtimestamp(ts, TZ).isoformat(timespec="seconds") if ts else None


def to_epoch(s):
    try:
        return dt.datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return 0.0


class Ctx:
    def __init__(self, root):
        self.root = Path(root)
        self.ai = self.root / ".ai-core"
        self._sessions = self._cards = self._notes = None

    def rel(self, p):
        try:
            return str(Path(os.path.abspath(p)).relative_to(self.root))
        except ValueError:
            return str(p)

    def src(self, p, kind, tier=None, rank=0.0, **kw):
        p = Path(p)
        st = p.stat()
        big = st.st_size > BIG or p.suffix.lower() in DATA_EXT
        t = tier or ("C" if big else "B")
        chars = None
        if big:
            sig = "m%d-%d" % (int(st.st_mtime), st.st_size)      # 大檔／資料檔只比 mtime＋size
        else:
            raw = p.read_bytes()
            chars = len(raw.decode("utf-8", errors="replace"))
            sig = hashlib.sha1(raw).hexdigest()[:16]
        d = {"path": self.rel(p), "kind": kind, "tier": "C" if big else t, "bytes": st.st_size, "chars": chars,
             "mtime": iso(st.st_mtime), "rank": round(rank, 3), "sig": sig}
        d.update(kw)
        return d

    # ---------------- 實體定位
    def entity_dir(self, kind, name):
        base = self.ai / {"session": "sessions", "task": "tasks", "project": "projects"}[kind]
        if (base / name).is_dir():
            return base / name
        hits = sorted(base.glob("archived/%s" % name)) + sorted(base.glob("archived/*/%s" % name))
        if hits:
            return hits[0]
        if kind == "session":
            subs = [d for d in base.iterdir() if d.is_dir() and name in d.name and (d / "SESSION.md").exists()]
            if len(subs) == 1:
                return subs[0]
            if len(subs) > 1:
                raise NFError("ACS 歧義：%s" % ", ".join(d.name for d in subs[:8]))
        raise NFError("找不到 %s：%s（已查 active 與 archived/）" % (kind, name))

    def sessions(self):
        if self._sessions is None:
            out = {}
            base = self.ai / "sessions"
            for sm in list(base.glob("*/SESSION.md")) + list(base.glob("archived/*/SESSION.md")):
                fm = read_fm(sm)
                out.setdefault(sm.parent.name, {"dir": sm.parent, "fm": fm})
            self._sessions = out
        return self._sessions

    def cards(self):
        """[(center, group, name, card_dict)]；底線鍵（_notes、_帳密、_takeover）一律略過，值不讀入。"""
        if self._cards is None:
            out = []
            for y in sorted(PP.hub_cards_files(self.ai)):
                center = PP.hub_of_cards_path(y)
                d = yaml.safe_load(y.read_text(encoding="utf-8")) if yaml else {}
                for g, cs in (d or {}).items():
                    if str(g).startswith("_") or not isinstance(cs, dict):
                        continue
                    for n, c in cs.items():
                        if str(n).startswith("_") or not isinstance(c, dict):
                            continue
                        out.append((center, g, n, {k: v for k, v in c.items() if not str(k).startswith("_")}))
            self._cards = out
        return self._cards

    def notes_index(self):
        """既有「完整整理」筆記：(kind, id) → 最新一份 {path, snapshot}。"""
        if self._notes is None:
            idx = {}
            pats = ["tasks/*/references/*完整整理*.md", "tasks/archived/*/*/references/*完整整理*.md",
                    "projects/*/references/*完整整理*.md", "notes/*/references/*完整整理*.md"]
            for pat in pats:
                for p in self.ai.glob(pat):
                    fm = read_fm(p)
                    kind, sid = fm.get("source_kind"), fm.get("source_id")
                    if not kind and fm.get("source_acs"):
                        kind, sid = "session", Path(str(fm["source_acs"]).rstrip("/")).name
                    if not kind or not sid:
                        continue
                    snap = to_epoch(fm["source_snapshot"]) if fm.get("source_snapshot") else p.stat().st_mtime
                    cur = idx.get((kind, str(sid)))
                    if not cur or snap > cur["snap"]:
                        idx[(kind, str(sid))] = {"path": p, "snap": snap}
            self._notes = idx
        return self._notes

    def note_info(self, kind, sid, fp):
        n = self.notes_index().get((kind, str(sid)))
        if not n:
            return None
        fm = read_fm(n["path"])
        mp = manifest_path(n["path"])
        return {"path": self.rel(n["path"]), "fresh": n["snap"] + 1 >= fp, "snapshot": iso(n["snap"]),
                "onepage": onepage_range(n["path"]), "template_version": _int(fm.get("template_version")),
                "manifest": self.rel(mp) if mp.exists() else None}


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ 迭代式 template（TemplateLaw）
def template_info(kind):
    """note-from-{kind}/references/note-template.md → {path, version}；版本＝frontmatter template_version。"""
    p = SKILLS / ("note-from-%s" % kind) / "references" / "note-template.md"
    if not p.exists():
        return None
    return {"path": str(p), "version": _int(read_fm(p).get("template_version")) or 1}


# ------------------------------------------------------------------ 增量 renew（RenewLaw）
def manifest_path(note):
    note = Path(note)
    return note.with_name(note.stem + MANIFEST_SUFFIX)


def load_manifest(note):
    p = manifest_path(note)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("sigs"), dict) else None


def sig_delta(old, new):
    """old／new＝{key: sig} → added／changed／removed（排序）＋unchanged 數。"""
    added = sorted(k for k in new if k not in old)
    changed = sorted(k for k in new if k in old and old[k] != new[k])
    removed = sorted(k for k in old if k not in new)
    return {"added": added, "changed": changed, "removed": removed,
            "unchanged": sum(1 for k in new if k in old and old[k] == new[k])}


def atomic_write(p, text):
    """暫存檔 → os.replace（禁 open(p,'w') 後再讀同檔）。"""
    p = Path(p)
    tmp = p.with_name(".%s.tmp-%d" % (p.name, os.getpid()))
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def onepage_range(p):
    """筆記「一頁結論」段落行號（1 起算，含標題）→ 上層只讀這段。"""
    lines = Path(p).read_text(encoding="utf-8", errors="replace").splitlines()
    s = next((i for i, l in enumerate(lines) if l.startswith("## ") and "一頁結論" in l), None)
    if s is None:
        return None
    e = next((i for i in range(s + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return {"offset": s + 1, "limit": e - s, "chars": sum(len(x) for x in lines[s:e])}


def max_mtime(paths):
    return max((p.stat().st_mtime for p in paths if p.exists()), default=0.0)


def handoff_now(path):
    """交接包 Now 段最新一則（⟪…⟫ 起到空行）＋Verdicts 筆數。"""
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"⟪[^⟫]*⟫\n(.*?)(?:\n\s*\n|\Z)", t, re.S)
    sec = t.split("## 3 Verdicts", 1)
    verdicts = len(re.findall(r"^\[.+\.md\]$", sec[1].split("\n## ", 1)[0], re.M)) if len(sec) > 1 else 0
    return {"now": (m.group(1).strip()[:800] if m else None), "verdicts": verdicts}


def task_dir_of(ctx, slug):
    try:
        return ctx.entity_dir("task", slug)
    except NFError:
        return None


def handoff_path(ctx, task_slug, acs):
    td = task_dir_of(ctx, task_slug) if task_slug else None
    p = td / "references" / ("handoff_%s.formula.md" % acs) if td else None
    return p if p and p.exists() else None


# ------------------------------------------------------------------ 指紋（fresh 判定）
def session_fp(sdir, fm=None):
    fm = fm or read_fm(sdir / "SESSION.md")
    files = [sdir / "SESSION.md", sdir / "SCROLL.md", sdir / "SESSIONLIST.json"]
    t = sdir / "turns"
    if t.is_dir():
        files += list(t.glob("*.md")) + list(t.glob("*/*.md"))
    return max_mtime(files)


def task_fp(td):
    return max_mtime([td / "TASK.md", td / "TASKLIST.json"] +
                     [p for p in (td / "references").glob("*") if p.is_file() and "完整整理" not in p.name])


# ------------------------------------------------------------------ 共用片段
def refs_listing(ctx, rdir, depth=2, cap=60):
    """references/：頂層與子目錄 md 列為 B（≤ cap 筆），資料檔 C；子目錄另給彙總。"""
    out, dirs = [], []
    if not rdir.is_dir():
        return out, dirs
    for p in sorted(rdir.iterdir()):
        if p.is_file() and not p.name.startswith(("handoff_", "handoff-history_")) and "完整整理" not in p.name:
            out.append(ctx.src(p, "ref", rank=0.4 if p.suffix == ".md" else 0.0))
        elif p.is_dir():
            files = [f for f in p.rglob("*") if f.is_file()]
            dirs.append({"dir": ctx.rel(p), "files": len(files), "bytes": sum(f.stat().st_size for f in files),
                         "md": sum(1 for f in files if f.suffix == ".md")})
            for f in sorted(x for x in files if x.suffix == ".md" and len(x.relative_to(p).parts) < depth)[:20]:
                out.append(ctx.src(f, "ref", rank=0.3))
    return out[:cap], dirs


def tasklist_progress(td):
    p = td / "TASKLIST.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    items = d.get("items", []) if isinstance(d, dict) else d
    done = sum(1 for i in items if i.get("status") == "completed")
    open_ = [{"id": i.get("id"), "status": i.get("status"), "title": str(i.get("title", ""))[:60]}
             for i in items if i.get("status") not in ("completed", "archived", "cancelled")]
    return {"done": done, "total": len(items), "open": open_, "modified": d.get("modified") if isinstance(d, dict) else None}


def child_session(ctx, sid):
    s = ctx.sessions().get(sid)
    if not s:
        return {"kind": "session", "id": sid, "missing": True}
    fp = session_fp(s["dir"], s["fm"])
    hp = handoff_path(ctx, (as_list(s["fm"].get("task")) or [None])[0], sid)
    return {"kind": "session", "id": sid, "title": s["fm"].get("title"), "status": s["fm"].get("status"),
            "fingerprint": iso(fp), "_fp": fp, "note": ctx.note_info("session", sid, fp),
            "handoff": (dict(handoff_now(hp), path=ctx.rel(hp)) if hp else None)}


def child_task(ctx, slug):
    td = task_dir_of(ctx, slug)
    if not td:
        return {"kind": "task", "id": slug, "missing": True}
    fm = read_fm(td / "TASK.md")
    fp = task_fp(td)
    return {"kind": "task", "id": slug, "title": fm.get("title"), "status": fm.get("status"), "fingerprint": iso(fp),
            "_fp": fp, "progress": tasklist_progress(td), "note": ctx.note_info("task", slug, fp)}


def child_project(ctx, slug):
    try:
        pd = ctx.entity_dir("project", slug)
    except NFError:
        return {"kind": "project", "id": slug, "missing": True}
    fm = read_fm(pd / "PROJECT.md")
    fp = max_mtime([pd / "PROJECT.md"] + [p for p in (pd / "references").glob("*") if p.is_file()])
    return {"kind": "project", "id": slug, "title": fm.get("name") or fm.get("title"), "status": fm.get("status"),
            "fingerprint": iso(fp), "_fp": fp, "note": ctx.note_info("project", slug, fp)}


def acs_card_name(ctx, sid):
    return next((n for _, _, n, c in ctx.cards() if sid in [str(x) for x in as_list(c.get("ACS"))]), None)
