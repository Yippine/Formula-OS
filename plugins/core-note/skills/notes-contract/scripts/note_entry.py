#!/usr/bin/env python3
"""note_entry — EntryLaw 入口清單掃描器（skills-contract G5.EntryLaw；i02 P1，261105，零 LLM）。

入口清單不手寫：各子 skill 在 SKILL.md frontmatter 自宣告，本檔每次掃描生成。
  entry: note-from-note | [note-from-video, note-from-note]   # 1..n 個入口（8 入口＝note-{from,to}-{note,image,audio,video}）
  accepts: [docx, docm, doc]   # 選填：副檔名（小寫無點）；網址特徵不放這裡（trigger-map 為 SSOT）
  extract: scripts/extract.py  # 選填：零 LLM 轉錄腳本；檔名 extract.py＝extract＋convert 成對 JSON 契約，
                               #       其他檔名＝單腳本 `<script> <src> <out-md>`；缺＝AI 模式（--twin）
  priority: 0                  # 選填：同副檔名多擁有者時小者先（預設 0）
  tiebreak: "ffprobe 幀數>1→video"   # 選填：同副檔名同 priority 時的內容判定註記（有註記才不算撞格）

掃描根＝XpkgLocateLaw 同一組佈局（KC 平鋪 .claude/skills｜FOS 工作樹 plugins/*/skills｜快取各包最高版），只列已安裝。

用法：
  note_entry.py [--root 包根]                 # 印完整對照表 JSON（entries／exts）
  note_entry.py list [ENTRY] [--root R]       # 某入口的子 skill（JSON）；省略 ENTRY＝全部入口
  note_entry.py resolve --ext X [--entry E]   # 副檔名 → 擁有者 skill（JSON）；無擁有者 exit 3
  note_entry.py --check [--json] [--root R]   # lint：0 錯誤 exit 0，否則 exit 1（警告不擋）；--json＝單一 JSON 結果
Exit：0 ok｜1 lint 有錯｜2 用法錯｜3 resolve 查無
"""
import argparse
import json
import re
import sys
from pathlib import Path

SIDES, KINDS = ("from", "to"), ("note", "image", "audio", "video")
ENTRIES = tuple(f"note-{s}-{k}" for s in SIDES for k in KINDS)   # 生成文法 note-{from,to}-{四實體}，非路由表
# D015.2：note-to-{image,audio,video} 不另建 skill，由 {四大}-create 檔頭宣告 entry 擔任入口（只保留 note-to-note 一支）
CREATE_HOSTS = {f"note-to-{k}": f"{k}-create" for k in ("image", "audio", "video")}
COPY_EXTS = {"md", "txt"}   # note-import 自管（直接複製正文），子 skill 不得宣告
# 副檔名 → 實體分類（媒體型別學，供 lint 與「無擁有者」提示；非分派表）
EXT_ENTITY = {
    "image": {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff", "heic", "svg"},
    "audio": {"mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "wma", "webm"},
    "video": {"mp4", "mov", "mkv", "avi", "m4v", "flv", "wmv", "ts", "webm", "gif", "vtt", "srt", "ass"},
}
FIELDS = ("name", "type", "entry", "accepts", "extract", "priority", "tiebreak")
VER_RE = re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")


def ext_entities(ext):
    """副檔名所屬實體集合；不在媒體集＝note（文件類）。"""
    s = {k for k, v in EXT_ENTITY.items() if ext in v}
    return s or {"note"}


def entry_entity(e):
    return e.rsplit("-", 1)[-1]


def pkg_root():
    """本檔（{包根}/skills/notes-contract/scripts/note_entry.py）→ 包根。"""
    return Path(__file__).resolve().parents[3]


def skill_dirs(root):
    """XpkgLocateLaw 同佈局枚舉全部 skill 目錄：同根 → FOS 工作樹 plugins/* → 快取各包最高版；同名先到先得。"""
    root = Path(root).resolve()
    groups = [sorted((root / "skills").glob("*/SKILL.md"))]
    if root.parent.name == "plugins":
        groups.append(sorted(root.parent.glob("*/skills/*/SKILL.md")))
    elif VER_RE.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.\-+]", p.name))  # noqa: E731
        for pkg in sorted(root.parents[1].glob("*")):
            vers = sorted((v for v in pkg.glob("*") if v.is_dir() and VER_RE.match(v.name)), key=key, reverse=True)
            if vers:
                groups.append(sorted(vers[0].glob("skills/*/SKILL.md")))
    seen = {}
    for g in groups:
        for md in g:
            seen.setdefault(md.parent.name, md.parent)
    return seen


def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def parse_fm(md):
    """只讀 frontmatter 頂層 FIELDS（字串或 flow list），免 PyYAML。"""
    lines = md.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for ln in lines[1:200]:
        if ln.strip() == "---":
            break
        m = re.match(r"^([a-z][\w-]*):\s*(.*?)\s*(?:#.*)?$", ln)
        if not m or m.group(1) not in FIELDS:
            continue
        k, v = m.group(1), m.group(2)
        if v.startswith("[") and v.endswith("]"):
            out[k] = [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
        else:
            out[k] = _scalar(v)
    return out


def _as_list(v):
    if v in (None, ""):
        return []
    return list(v) if isinstance(v, list) else [v]


def scan(root=None):
    """→ {skill: {dir, entry[], accepts[], extract(Path|None), priority, tiebreak, type}}（只收有 entry 或 type: entry 者＋全部 note-from/to-*）。"""
    out = {}
    for name, d in skill_dirs(root or pkg_root()).items():
        fm = parse_fm(d / "SKILL.md")
        if not (fm.get("entry") or fm.get("type") == "entry" or re.match(r"^note-(from|to)-", name)):
            continue
        try:
            prio = int(fm.get("priority", 0) or 0)
        except ValueError:
            prio = None
        out[name] = {"dir": d, "type": fm.get("type", ""), "entry": _as_list(fm.get("entry")),
                     "accepts": [a.lower().lstrip(".") for a in _as_list(fm.get("accepts"))],
                     "extract": (d / fm["extract"]) if fm.get("extract") else None,
                     "priority": prio, "tiebreak": fm.get("tiebreak") or ""}
    return out


def members(skills, e):
    return sorted(n for n, s in skills.items() if e in s["entry"])


def owners(skills, ext, entry=None):
    """副檔名擁有者，priority 小者先、同 priority 依名稱。"""
    ext = ext.lower().lstrip(".")
    c = [n for n, s in skills.items() if ext in s["accepts"] and (entry is None or entry in s["entry"])]
    return sorted(c, key=lambda n: (skills[n]["priority"] or 0, n))


def _info(skills, n):
    s = skills[n]
    return {"skill": n, "dir": str(s["dir"]), "entry": s["entry"], "accepts": s["accepts"],
            "extract": str(s["extract"]) if s["extract"] else None,
            "mode": ("script" if s["extract"] else "ai") if s["accepts"] else "delegate",
            "priority": s["priority"] or 0}


def resolve(ext, entry=None, root=None, skills=None):
    """→ 擁有者 info dict 或 None（argmin priority）。"""
    skills = skills if skills is not None else scan(root)
    o = owners(skills, ext, entry)
    return _info(skills, o[0]) if o else None


def table(root=None, skills=None):
    skills = skills if skills is not None else scan(root)
    ents = {}
    for e in ENTRIES:
        host = skills.get(e)
        ents[e] = {"entry_skill": str(host["dir"]) if host else None, "members": members(skills, e)}
    exts = {}
    for n in skills:
        for x in skills[n]["accepts"]:
            exts.setdefault(x, owners(skills, x))
    return {"entries": ents, "exts": dict(sorted(exts.items())), "copy_exts": sorted(COPY_EXTS)}


def _entry_built(e, skills, m):
    """入口已建＝同名 skill 存在，或由 {四大}-create 宿主擔任（D015.2）。"""
    return e in skills or CREATE_HOSTS.get(e) in m


def lint(root=None, skills=None):
    """→ (errors, warnings)。規則見 skills-contract G5.EntryLaw。"""
    skills = skills if skills is not None else scan(root)
    err, warn = [], []
    for n, s in sorted(skills.items()):
        if s["type"] == "entry" and n not in ENTRIES:
            err.append(f"{n}: type: entry 但不在 8 入口（{', '.join(ENTRIES)}）")
        if n in ENTRIES:
            continue
        if not s["entry"]:
            warn.append(f"{n}: note-from/to-* 未宣告 entry（無入口可列；明示排除者可忽略）")
        for e in s["entry"]:
            if e not in ENTRIES:
                err.append(f"{n}: entry「{e}」不在 8 入口")
        if s["priority"] is None:
            err.append(f"{n}: priority 須為整數")
        if s["extract"] is not None and not s["extract"].is_file():
            err.append(f"{n}: extract 指向不存在的檔 {s['extract']}")
        if s["extract"] is not None and not s["accepts"]:
            err.append(f"{n}: 有 extract 卻無 accepts")
        ents = {entry_entity(e) for e in s["entry"] if e.startswith("note-from-")}
        for x in s["accepts"]:
            if x in COPY_EXTS:
                err.append(f"{n}: accepts 含 {x}（md／txt 由 note-import 自管）")
            elif ents and not (ext_entities(x) & ents):
                err.append(f"{n}: accepts {x}（實體 {'/'.join(sorted(ext_entities(x)))}）不屬其入口實體 {'/'.join(sorted(ents))}")
            elif not ents:
                err.append(f"{n}: accepts {x} 但未掛任何 note-from-* 入口")
    for x, own in table(skills=skills)["exts"].items():
        if len(own) < 2:
            continue
        prios = [skills[o]["priority"] or 0 for o in own]
        if len(set(prios)) != len(prios) and not all(skills[o]["tiebreak"] for o in own):
            err.append(f"撞格 .{x}：{', '.join(own)} 同 priority 且未全註 tiebreak（內容判定）")
    for e in ENTRIES:
        m = members(skills, e)
        if not m:
            err.append(f"{e}: 入口 0 子 skill")
        if not _entry_built(e, skills, m):
            host = f"；暫由唯一成員 {m[0]} 擔任" if len(m) == 1 else ""
            warn.append(f"{e}: 入口 skill 未建{host}")
    return err, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description="EntryLaw 入口清單掃描（frontmatter 自宣告 → 對照表）")
    ap.add_argument("cmd", nargs="?", choices=["list", "resolve", "table"], default="table")
    ap.add_argument("entry_pos", nargs="?", help="list 的入口名")
    ap.add_argument("--ext")
    ap.add_argument("--entry")
    ap.add_argument("--root", help="包根（預設＝本檔所在包；KC 為 .claude）")
    ap.add_argument("--check", action="store_true", help="lint：0 錯誤 exit 0")
    ap.add_argument("--json", action="store_true", help="--check 結果以單一 JSON 輸出（list／resolve／table 恆為 JSON）")
    a = ap.parse_args(argv)
    skills = scan(a.root)
    if a.check:
        err, warn = lint(skills=skills)
        if a.json:
            t = table(skills=skills)
            print(json.dumps({"ok": not err, "errors": err, "warnings": warn,
                              "members": {k: len(v["members"]) for k, v in t["entries"].items()},
                              "exts": len(t["exts"])}, ensure_ascii=False))
            return 1 if err else 0
        for w in warn:
            print(f"WARN {w}")
        for e in err:
            print(f"ERROR {e}")
        t = table(skills=skills)
        sizes = ", ".join(f"{k}={len(v['members'])}" for k, v in t["entries"].items())
        print(f"note_entry --check：{len(err)} 錯誤／{len(warn)} 警告；"
              f"入口子數 {sizes}；副檔名 {len(t['exts'])} 種")
        return 1 if err else 0
    if a.cmd == "list":
        e = a.entry_pos or a.entry
        if e and e not in ENTRIES:
            print(json.dumps({"ok": False, "error": f"未知入口 {e}", "entries": list(ENTRIES)}, ensure_ascii=False))
            return 2
        es = [e] if e else list(ENTRIES)
        print(json.dumps({x: [_info(skills, n) for n in members(skills, x)] for x in es}, ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "resolve":
        if not a.ext:
            print(json.dumps({"ok": False, "error": "resolve 需 --ext"}, ensure_ascii=False))
            return 2
        ext = a.ext.lower().lstrip(".")
        r = resolve(ext, a.entry, skills=skills)
        print(json.dumps({"ok": bool(r), "ext": ext, "copy": ext in COPY_EXTS, "entities": sorted(ext_entities(ext)),
                          "owner": r}, ensure_ascii=False, indent=1))
        return 0 if (r or ext in COPY_EXTS) else 3
    print(json.dumps(table(skills=skills), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
